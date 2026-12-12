#!/usr/bin/env python3
"""Lager web-utgavene av himlene (HDRI fra Poly Haven, CC0) og måler sola i hver av dem.

Per himmel i assets/3d/bibliotek/himmel/:
  <navn>_lys.hdr        192 x 96 Radiance RGBE til belysning (PMREM i three.js). Sola er klippet
                        bort og oppgis som retning og styrke i himmel.json, så den kan legges
                        inn som retningslys med skarp skygge.
  <navn>_bakgrunn.webp  2048 x 1024, tonemappet til sRGB, til bakgrunn.
Cycles bruker 4k-filene direkte fra <ressurser>/himmel/.

    python3 docs/3d-geitevikja/tools/bibliotek/lag_himmel.py
"""
import argparse
import json
import math
import os

import bpy
import numpy as np
from PIL import Image

ROT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
HIMLER = {
    "overskyet": ("overcast_soil_puresky", "Helt overskyet, mykt lys uten skygger"),
    "lettskyet": ("kloofendal_48d_partly_cloudy_puresky", "Lett skyet med høy sol, klart sommerlys"),
    "ettermiddag": ("qwantani_late_afternoon_puresky", "Lav ettermiddagssol, varmt lys og lange skygger"),
}
KLIPP = 40.0   # stråling over dette regnes som sol


def les_hdr(sti):
    b = bpy.data.images.load(sti)
    w, h = b.size
    a = np.empty(w * h * 4, np.float32)
    b.pixels.foreach_get(a)
    bpy.data.images.remove(b)
    return a.reshape(h, w, 4)[::-1, :, :3].astype(np.float64)   # rad 0 = senit


def krymp(a, w, h):
    fy, fx = a.shape[0] // h, a.shape[1] // w
    return a[:h * fy, :w * fx].reshape(h, fy, w, fx, 3).mean((1, 3))


def skriv_rgbe(sti, a):
    h, w, _ = a.shape
    m = np.maximum(a.max(-1), 1e-32)
    e = np.ceil(np.log2(m))
    skala = 256.0 / 2.0 ** e
    rgbe = np.zeros((h, w, 4), np.uint8)
    rgbe[..., :3] = np.clip(a * skala[..., None], 0, 255).astype(np.uint8)
    rgbe[..., 3] = (e + 128).astype(np.uint8)
    with open(sti, "wb") as f:
        f.write(b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n" + f"-Y {h} +X {w}\n".encode())
        f.write(rgbe.tobytes())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ressurser", default="/home/user/mcty-ressurser")
    p.add_argument("--web", default=os.path.join(ROT, "assets/3d/bibliotek/himmel"))
    a = p.parse_args()
    os.makedirs(a.web, exist_ok=True)
    ut = {"_merknad": "Laget av docs/3d-geitevikja/tools/bibliotek/lag_himmel.py. sol.u er solas plass i bildet "
                      "(0 til 1 fra venstre). sol.blender_retning er retningen mot sola i Blender (z opp) med "
                      "himmelen urotert. Roter himmelen om loddlinja til sola står der sol-modulen sier, og legg "
                      "sola inn som retningslys med oppgitt styrke (bestråling, samme enhet som _lys.hdr).",
          "himler": {}}
    for navn, (rid, tekst) in HIMLER.items():
        d = os.path.join(a.ressurser, "himmel", rid)
        sti = [os.path.join(d, f) for f in os.listdir(d) if f.endswith("_4k.hdr")][0]
        hdr = les_hdr(sti)
        H, W, _ = hdr.shape
        lum = hdr @ [0.2126, 0.7152, 0.0722]
        v = (np.arange(H) + 0.5) / H
        dom = (2 * math.pi / W) * (math.pi / H) * np.sin(v * math.pi)[:, None] * np.ones((1, W))
        sol = None
        if lum.max() > KLIPP * 5:
            over = np.maximum(hdr - KLIPP * hdr / np.maximum(lum, 1e-9)[..., None], 0) * (lum > KLIPP)[..., None]
            E = (over * dom[..., None]).sum((0, 1))
            vekt = (over @ [0.2126, 0.7152, 0.0722]) * dom
            yy, xx = np.nonzero(vekt)
            ys = (yy * vekt[yy, xx]).sum() / vekt.sum() + 0.5
            xs = (xx * vekt[yy, xx]).sum() / vekt.sum() + 0.5
            hoyde = 90 - ys / H * 180
            u = xs / W
            fi = (u - 0.5) * 2 * math.pi           # Cycles: u = -atan2(y, x) / 2pi + 0,5
            ch = math.cos(math.radians(hoyde))
            sol = {"u": round(float(u), 4), "hoyde_grader": round(float(hoyde), 1),
                   "blender_retning": [round(math.cos(fi) * ch, 4), round(-math.sin(fi) * ch, 4), round(math.sin(math.radians(hoyde)), 4)],
                   "styrke_rgb": [round(float(x), 2) for x in E],
                   "farge": [round(float(x), 3) for x in E / E.max()]}
            hdr = np.minimum(hdr, hdr * (KLIPP / np.maximum(lum, KLIPP))[..., None])
        liten = krymp(hdr, 192, 96)
        skriv_rgbe(os.path.join(a.web, f"{navn}_lys.hdr"), liten)
        bak = krymp(hdr, 2048, 1024) * 0.55
        l = bak @ [0.2126, 0.7152, 0.0722]
        bak = bak * ((1 + l / 9.0) / (1 + l))[..., None]
        srgb = np.where(bak <= 0.0031308, bak * 12.92, 1.055 * np.clip(bak, 0, 1) ** (1 / 2.4) - 0.055)
        Image.fromarray((np.clip(srgb, 0, 1) * 255 + 0.5).astype(np.uint8)).save(
            os.path.join(a.web, f"{navn}_bakgrunn.webp"), "WEBP", quality=72, method=6)
        Eh = (hdr * (dom * np.clip(np.cos(v * math.pi), 0, None)[:, None])[..., None]).sum((0, 1))
        ut["himler"][navn] = {
            "beskrivelse": tekst, "kilde": f"Poly Haven: {rid} (CC0)",
            "lys": f"{navn}_lys.hdr", "bakgrunn": f"{navn}_bakgrunn.webp", "bakgrunn_eksponering": 0.55,
            "cycles": f"himmel/{rid}/{os.path.basename(sti)}",
            "himmellys_vannrett_rgb": [round(float(x), 2) for x in Eh], "sol": sol,
        }
        print(navn, ut["himler"][navn]["sol"], ut["himler"][navn]["himmellys_vannrett_rgb"],
              os.path.getsize(os.path.join(a.web, f"{navn}_bakgrunn.webp")) // 1000, "kB", flush=True)
    json.dump(ut, open(os.path.join(a.web, "himmel.json"), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
