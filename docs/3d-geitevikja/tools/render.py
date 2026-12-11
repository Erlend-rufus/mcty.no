#!/usr/bin/env python3
"""
Kontrollrender for Geitevikja.

En liten z-buffer-renderer i ren numpy. Den finnes for at modellen skal kunne
sammenlignes med tegningene i et hvilket som helst miljø, uten Blender. Den er ikke
ment for markedsføring: film og stillbilder lages i Blender i fase 4.

Lager, i utmappen:
  fase1-fasade-<himmelretning>.png   tegning øverst, modell nederst, samme målestokk
  fase1-oversikt-<navn>.png          perspektiv av hele tomta

Bruk:
    python3 render.py <modell.json> <mappe-med-pdf-er> -o <utmappe>
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import bygg_modell as bm  # noqa: E402

LYS = np.array([-0.35, 0.80, 0.50]); LYS = LYS / np.linalg.norm(LYS)
HIMMEL = np.array([0.93, 0.94, 0.95])
BORD_MM = 148 / 1000.0   # synlig bordbredde i stående kledning, kun for kontrollrenderen


def rasteriser(deler: dict, materialer: dict, pos, mal, opp=(0, 1, 0), *, bredde=1600, hoyde=900,
               orto_m: float | None = None, fov: float = 40.0, ss: int = 2, lys=None) -> Image.Image:
    W, H = bredde * ss, hoyde * ss
    pos, mal, opp = (np.asarray(a, dtype=float) for a in (pos, mal, opp))
    frem = mal - pos; frem /= np.linalg.norm(frem)
    hoyre = np.cross(frem, opp); hoyre /= np.linalg.norm(hoyre)
    oppv = np.cross(hoyre, frem)
    lysretning = LYS if lys is None else np.asarray(lys, dtype=float) / np.linalg.norm(lys)
    bilde = np.tile(HIMMEL, (H, W, 1))
    zbuf = np.full((H, W), np.inf)
    f = (H / 2) / np.tan(np.radians(fov) / 2)
    skala = H / orto_m if orto_m else None

    def projiser(v):
        r = v - pos
        xc, yc, zc = r @ hoyre, r @ oppv, r @ frem
        if orto_m:
            return W / 2 + xc * skala, H / 2 - yc * skala, zc, np.ones_like(zc)
        zs = np.maximum(zc, 1e-6)
        return W / 2 + f * xc / zs, H / 2 - f * yc / zs, zc, 1.0 / zs

    def tegn(v, flater, mat, gjennomsiktig):
        m = materialer[mat]
        farge, alfa = np.array(m["farge"]), m.get("alfa", 1.0)
        sx, sy, zc, w = projiser(v)
        tri = v[flater]
        nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        lengde = np.linalg.norm(nrm, axis=1); ok = lengde > 1e-12
        nrm[ok] /= lengde[ok][:, None]
        rekke = np.argsort(-zc[flater].mean(axis=1)) if gjennomsiktig else range(len(flater))
        for i in rekke:
            if not ok[i]:
                continue
            a, b, c = flater[i]
            if min(zc[a], zc[b], zc[c]) < 0.05:
                continue
            x0, x1 = int(max(np.floor(min(sx[a], sx[b], sx[c])), 0)), int(min(np.ceil(max(sx[a], sx[b], sx[c])), W - 1))
            y0, y1 = int(max(np.floor(min(sy[a], sy[b], sy[c])), 0)), int(min(np.ceil(max(sy[a], sy[b], sy[c])), H - 1))
            if x0 > x1 or y0 > y1:
                continue
            px, py = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            den = (sy[b] - sy[c]) * (sx[a] - sx[c]) + (sx[c] - sx[b]) * (sy[a] - sy[c])
            if abs(den) < 1e-9:
                continue
            l0 = ((sy[b] - sy[c]) * (px - sx[c]) + (sx[c] - sx[b]) * (py - sy[c])) / den
            l1 = ((sy[c] - sy[a]) * (px - sx[c]) + (sx[a] - sx[c]) * (py - sy[c])) / den
            l2 = 1 - l0 - l1
            inne = (l0 >= 0) & (l1 >= 0) & (l2 >= 0)
            if not inne.any():
                continue
            ws = l0 * w[a] + l1 * w[b] + l2 * w[c]
            dyp = (l0 * w[a] * zc[a] + l1 * w[b] * zc[b] + l2 * w[c] * zc[c]) / ws
            delz = zbuf[y0:y1 + 1, x0:x1 + 1]
            synlig = inne & (dyp < delz)
            if not synlig.any():
                continue
            n = nrm[i] if nrm[i] @ frem < 0 else -nrm[i]
            lys = 0.62 + 0.38 * max(0.0, float(n @ lysretning))
            col = np.broadcast_to(farge * lys, px.shape + (3,)).copy()
            if mat == "kledning" and abs(n[1]) < 0.3:  # stående bord, kun som tegnehjelp
                t = np.cross([0, 1, 0], n); t /= np.linalg.norm(t)
                u = sum((l * w[k] * (v[k] @ t)) for l, k in ((l0, a), (l1, b), (l2, c))) / ws
                col[(np.mod(u, BORD_MM) < 0.020)] *= 0.80
            del_b = bilde[y0:y1 + 1, x0:x1 + 1]
            if gjennomsiktig:
                del_b[synlig] = del_b[synlig] * (1 - alfa) + col[synlig] * alfa
            else:
                del_b[synlig] = col[synlig]
                delz[synlig] = dyp[synlig]

    for gj in (False, True):
        for _, (v, flater, mat) in deler.items():
            if (materialer[mat].get("alfa", 1.0) < 1.0) == gj:
                tegn(v, flater, mat, gj)
    im = Image.fromarray((np.clip(bilde, 0, 1) * 255).astype(np.uint8))
    return im.resize((bredde, hoyde), Image.LANCZOS)


def typologi_som_deler(modell: dict) -> dict:
    """Ett hus alene, i lokale akser: x langs terrassefasaden, y opp, z mot betrakter fra terrassesiden."""
    ut = {}
    for mat, (v, f) in bm.bygg_hus(modell["typologi"]).nett().items():
        ut[mat] = (np.column_stack([v[:, 0], v[:, 2], -v[:, 1]]) / 1000.0, f, mat)
    return ut


# Hvor huset ligger på hvert fasadeark, lest fra fyllflatene: arkets x for modellens
# nullpunkt langs fasaden, arkets y for gulv 1. etasje, og om aksen er speilvendt.
FASADER = {
    "sor":  {"pdf": "A40-02", "x0": 12650.0, "gulv_y": 12078.0, "kamera": (0, 0, 1),  "akse": "x", "snu": False},
    "ost":  {"pdf": "A40-02", "x0": 9291.0,  "gulv_y": 26769.0, "kamera": (1, 0, 0),  "akse": "y", "snu": False},
    "nord": {"pdf": "A40-01", "x0": 13349.0, "gulv_y": 12328.0, "kamera": (0, 0, -1), "akse": "x", "snu": True},
    "vest": {"pdf": "A40-01", "x0": 11978.5, "gulv_y": 26549.0, "kamera": (-1, 0, 0), "akse": "y", "snu": True},
}
PX_PER_M = 60


def fasadeark(modell: dict, mappe: Path, navn: str) -> Image.Image:
    fa = FASADER[navn]
    L = modell["typologi"]["ytre_mal"]["lengde"] / 1000
    D = modell["typologi"]["ytre_mal"]["dybde"] / 1000
    lengde = L if fa["akse"] == "x" else D
    marg, under, over = 3.0, 1.0, 7.6
    bred_m, hoy_m = lengde + 2 * marg, under + over
    Wp, Hp = int(bred_m * PX_PER_M), int(hoy_m * PX_PER_M)

    # Modell
    senter = np.array([L / 2, (over - under) / 2, -D / 2])
    k = np.array(fa["kamera"], dtype=float)
    rend = rasteriser(typologi_som_deler(modell), modell["materialer"], senter + k * 60, senter,
                      bredde=Wp, hoyde=Hp, orto_m=hoy_m, lys=k + np.array([0.0, 0.6, 0.0]))

    # Tegning, samme utsnitt og samme målestokk
    pdf = sorted(mappe.glob(f"*{fa['pdf']}*.pdf"))[0]
    side = pymupdf.open(pdf)[0]
    pt = 72 / 25.4 / 100  # pt per mm i virkeligheten ved 1:100
    x_a, x_b = fa["x0"] - marg * 1000, fa["x0"] + (lengde + marg) * 1000
    y_a, y_b = fa["gulv_y"] - over * 1000, fa["gulv_y"] + under * 1000
    klipp = pymupdf.Rect(x_a * pt, y_a * pt, x_b * pt, y_b * pt)
    zoom = PX_PER_M / (1000 * pt)
    pm = side.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=klipp, alpha=False)
    tegn = Image.frombytes("RGB", (pm.width, pm.height), pm.samples).resize((Wp, Hp))

    ark = Image.new("RGB", (Wp, Hp * 2 + 60), "white")
    ark.paste(tegn, (0, 30)); ark.paste(rend, (0, Hp + 60))
    d = ImageDraw.Draw(ark)
    d.text((10, 8), f"Tegning {fa['pdf']}, fasade {navn}", fill="black")
    d.text((10, Hp + 38), "Modell, bygget fra data/geitevikja.modell.json. Kontrollrender, ikke for publisering.", fill="black")
    return ark


def oversikt(modell: dict, pos, mal, **kw) -> Image.Image:
    deler = bm.bygg(modell)
    return rasteriser(deler, modell["materialer"], pos, mal, **kw)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("modell", type=Path)
    ap.add_argument("tegninger", type=Path)
    ap.add_argument("-o", "--ut", type=Path, default=Path("kontroll"))
    args = ap.parse_args()
    modell = json.loads(args.modell.read_text(encoding="utf-8"))
    args.ut.mkdir(parents=True, exist_ok=True)
    for navn in FASADER:
        sti = args.ut / f"fase1-fasade-{navn}.png"
        fasadeark(modell, args.tegninger, navn).save(sti, optimize=True)
        print("skrev", sti)
    # Oversikter. Modellkoordinater: x øst, y kote, z sør.
    for navn, pos, mal in (("fra-vest", (-75, 48, 25), (2, 25, -3)),
                           ("fra-sorost", (48, 62, 62), (2, 24, -3)),
                           ("ovenfra", (2, 130, -2.9), (2, 24, -3))):
        sti = args.ut / f"fase1-oversikt-{navn}.png"
        opp = (0, 0, -1) if navn == "ovenfra" else (0, 1, 0)
        oversikt(modell, pos, mal, opp=opp, bredde=1600, hoyde=1000).save(sti, optimize=True)
        print("skrev", sti)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
