#!/usr/bin/env python3
"""Terrengoppskriften: hvilket materiale terrenget får ut fra helning, høyde over sjø og kurvatur.

Geometrien røres ikke. Oppskriften gir bare vekter per punkt for fem materialer:
berg, lyng, gress, mose og fjære. Summen er alltid 1.

Inndata per punkt
  hoyde     meter over sjø (kote)
  helning   grader fra vannrett
  kurvatur  meter. Snittet av terrenget rundt punktet (5 x 5 m) minus punktet selv, på et
            terreng glattet med 2 m. Positiv i søkk, negativ på rygger og knauser.
  stoy      -1 til 1, valgfri. Gjør overgangene ujevne.
  trehoyde  meter vegetasjon over bakken (DOM minus DTM), valgfri.

Regelen (ss er en myk trapp fra 0 til 1 mellom to grenser)
  fjaere = 1 - ss(0,4 , 1,4 , hoyde + 0,3 stoy)             tang og vått berg ved kote 0
  strand = 1 - ss(2,0 , 4,5 , hoyde + 0,8 stoy)             bølgevasket sone: bart berg
  bratt  = ss(18 , 34 , helning + 5 stoy)                   jorda blir ikke liggende
  rygg   = ss(0,02 , 0,07 , -kurvatur)                      knauser: tynt eller ikke noe jorddekke
  skrinn = ss(0,45 , 0,90 , stoy)                           flekker der berget stikker fram i lyngen
  skog   = ss(2 , 6 , trehoyde)                             under trær ligger det strø, lyng og mose
  berg   = maks(maks(bratt, 0,9 rygg, 0,6 skrinn) * (1 - 0,7 skog), strand)
  sokk   = ss(0,02 , 0,08 , kurvatur)
  jord   = 1 - berg
  gress  = jord * (1 - ss(6 , 16 , helning)) * (0,35 + 0,65 sokk)
  mose   = (jord - gress) * maks(sokk * ss(10 , 22 , helning), 0,6 skog)
  lyng   = jord - gress - mose
  til slutt ganges berg, lyng, gress og mose med (1 - fjaere).

Samme regel finnes tre steder og skal holdes like:
  vekter() her (numpy), nodegruppe() her (Blender, «MCTY_Terrengoppskrift») og
  assets/3d/bibliotek/terreng/terrengoppskrift.js (nettleser).

Kjørt som skript lages kartene fra Kartverkets 1 m-modell rundt tomta:
  assets/3d/bibliotek/terreng/terreng-splat.png   R berg, G gress, B mose. Lyng er resten, fjære
                                                  regnes fra høyden i shaderen. 400 x 400 m, 1 m.
  <ressurser>/terreng/terrengkart.png             R helning / 90, G 0,5 + 2,5 kurvatur, B trehøyde / 25.
                                                  Leses av Cycles-materialet.
"""
import argparse
import json
import os

import numpy as np

ROT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
MATERIALER = ("berg", "lyng", "gress", "mose", "fjaere")


def ss(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def vekter(hoyde, helning, kurvatur, stoy=0.0, trehoyde=0.0):
    """Vekter for berg, lyng, gress, mose og fjære. Tar tall eller numpy-tabeller."""
    fj = 1 - ss(0.4, 1.4, hoyde + 0.3 * stoy)
    strand = 1 - ss(2.0, 4.5, hoyde + 0.8 * stoy)
    bratt = ss(18, 34, helning + 5 * stoy)
    rygg = ss(0.02, 0.07, -np.asarray(kurvatur, float))
    skrinn = ss(0.45, 0.90, stoy)
    skog = ss(2, 6, trehoyde)
    berg = np.maximum(np.maximum(np.maximum(bratt, 0.9 * rygg), 0.6 * skrinn) * (1 - 0.7 * skog), strand)
    sokk = ss(0.02, 0.08, kurvatur)
    jord = 1 - berg
    gress = jord * (1 - ss(6, 16, helning)) * (0.35 + 0.65 * sokk)
    mose = (jord - gress) * np.maximum(sokk * ss(10, 22, helning), 0.6 * skog)
    lyng = jord - gress - mose
    t = 1 - fj
    return {"berg": berg * t, "lyng": lyng * t, "gress": gress * t, "mose": mose * t, "fjaere": fj}


def terrengkart(dtm, dom=None, rute_m=1.0):
    """Helning (grader), kurvatur (m) og trehøyde (m) fra høyderutenett. Rad 0 er lengst nord."""
    from scipy import ndimage as nd
    g = nd.gaussian_filter(dtm, 1.0 / rute_m)
    gy, gx = np.gradient(g, rute_m)
    helning = np.degrees(np.arctan(np.hypot(gx, gy)))
    g2 = nd.gaussian_filter(dtm, 2.0 / rute_m)
    kurv = nd.uniform_filter(g2, max(1, int(round(5 / rute_m)))) - g2
    tre = np.zeros_like(dtm) if dom is None else np.clip(nd.median_filter(dom - dtm, 3), 0, None)
    return helning, kurv, tre


def les_omgivelser():
    from PIL import Image
    d = os.path.join(ROT, "docs/3d-geitevikja/data")
    meta = json.load(open(os.path.join(d, "omgivelser.json")))
    les = lambda f: np.asarray(Image.open(os.path.join(d, f))).astype(float) / 100 - meta["null_cm"] / 100
    return meta, les(meta["dtm"]), les(meta["dom"])


# ---------------------------------------------------------------- Blender

def nodegruppe():
    """Lager (eller henter) nodegruppa «MCTY_Terrengoppskrift». Samme regel som vekter()."""
    import bpy
    navn = "MCTY_Terrengoppskrift"
    if navn in bpy.data.node_groups:
        return bpy.data.node_groups[navn]
    g = bpy.data.node_groups.new(navn, "ShaderNodeTree")
    for n, std in (("Høyde", 10.0), ("Helning", 10.0), ("Kurvatur", 0.0), ("Støy", 0.0), ("Trehøyde", 0.0)):
        s = g.interface.new_socket(n, in_out="INPUT", socket_type="NodeSocketFloat")
        s.default_value = std
    for n in ("Berg", "Lyng", "Gress", "Mose", "Fjære"):
        g.interface.new_socket(n, in_out="OUTPUT", socket_type="NodeSocketFloat")
    inn, ut = g.nodes.new("NodeGroupInput"), g.nodes.new("NodeGroupOutput")
    I = inn.outputs

    def sett(sokkel, v):
        if isinstance(v, (int, float)):
            sokkel.default_value = v
        else:
            g.links.new(v, sokkel)

    def M(op, a, b=0.0):
        n = g.nodes.new("ShaderNodeMath")
        n.operation = op
        sett(n.inputs[0], a)
        sett(n.inputs[1], b)
        return n.outputs[0]

    def SS(a, b, x):
        n = g.nodes.new("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        sett(n.inputs["Value"], x)
        n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = a, b
        return n.outputs[0]

    h, s, k, st, tre = I["Høyde"], I["Helning"], I["Kurvatur"], I["Støy"], I["Trehøyde"]
    fj = M("SUBTRACT", 1.0, SS(0.4, 1.4, M("ADD", h, M("MULTIPLY", st, 0.3))))
    strand = M("SUBTRACT", 1.0, SS(2.0, 4.5, M("ADD", h, M("MULTIPLY", st, 0.8))))
    bratt = SS(18, 34, M("ADD", s, M("MULTIPLY", st, 5.0)))
    rygg = SS(0.02, 0.07, M("MULTIPLY", k, -1.0))
    skrinn = SS(0.45, 0.90, st)
    skog = SS(2, 6, tre)
    berg = M("MAXIMUM", M("MAXIMUM", bratt, M("MULTIPLY", rygg, 0.9)), M("MULTIPLY", skrinn, 0.6))
    berg = M("MAXIMUM", M("MULTIPLY", berg, M("SUBTRACT", 1.0, M("MULTIPLY", skog, 0.7))), strand)
    sokk = SS(0.02, 0.08, k)
    jord = M("SUBTRACT", 1.0, berg)
    gress = M("MULTIPLY", M("MULTIPLY", jord, M("SUBTRACT", 1.0, SS(6, 16, s))), M("ADD", 0.35, M("MULTIPLY", sokk, 0.65)))
    mose = M("MULTIPLY", M("SUBTRACT", jord, gress),
             M("MAXIMUM", M("MULTIPLY", sokk, SS(10, 22, s)), M("MULTIPLY", skog, 0.6)))
    lyng = M("SUBTRACT", M("SUBTRACT", jord, gress), mose)
    t = M("SUBTRACT", 1.0, fj)
    for n, v in (("Berg", berg), ("Lyng", lyng), ("Gress", gress), ("Mose", mose)):
        g.links.new(M("MULTIPLY", v, t), ut.inputs[n])
    g.links.new(fj, ut.inputs["Fjære"])
    return g


def main():
    from PIL import Image
    p = argparse.ArgumentParser()
    p.add_argument("--ressurser", default="/home/user/mcty-ressurser")
    p.add_argument("--web", default=os.path.join(ROT, "assets/3d/bibliotek/terreng"))
    a = p.parse_args()
    os.makedirs(a.web, exist_ok=True)
    os.makedirs(os.path.join(a.ressurser, "terreng"), exist_ok=True)
    meta, dtm, dom = les_omgivelser()
    helning, kurv, tre = terrengkart(dtm, dom, meta["rute_m"])
    from lag_materialer import stoy
    n = stoy(dtm.shape[0], 45, 45, 3) * 0.45
    w = vekter(dtm, helning, kurv, np.clip(n, -1, 1), tre)
    splat = np.stack([w["berg"], w["gress"], w["mose"]], -1) / np.maximum(1 - w["fjaere"], 1e-3)[..., None]
    Image.fromarray((np.clip(splat, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(a.web, "terreng-splat.png"), optimize=True)
    kart = np.stack([helning / 90, 0.5 + 2.5 * kurv, tre / 25], -1)
    Image.fromarray((np.clip(kart, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(a.ressurser, "terreng", "terrengkart.png"))
    land = dtm > 0.4
    andel = {k: round(float(v[land].mean()), 3) for k, v in w.items()}
    info = {
        "_merknad": "Laget av docs/3d-geitevikja/tools/bibliotek/terrengoppskrift.py. Regelen står i terrengoppskrift.js og i RESSURSER.md.",
        "splat": "terreng-splat.png", "kanaler": {"R": "berg", "G": "gress", "B": "mose", "rest": "lyng"},
        "fjaere": "regnes fra høyden: 1 - smoothstep(0.4, 1.4, kote)",
        "vest": meta["vest"], "sor": meta["sor"], "side_m": meta["side_m"], "rute_m": meta["rute_m"],
        "koordinatsystem": meta["koordinatsystem"], "forste_rad": "nord", "forste_kolonne": "vest",
        "andel_av_land": andel, "kilde": meta["kilde"],
    }
    json.dump(info, open(os.path.join(a.web, "terreng.json"), "w"), indent=1, ensure_ascii=False)
    print("andel av land:", andel, os.path.getsize(os.path.join(a.web, "terreng-splat.png")) // 1000, "kB")


if __name__ == "__main__":
    main()
