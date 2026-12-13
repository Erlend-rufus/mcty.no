#!/usr/bin/env python3
"""
Geometribygger for Geitevikja.

Leser data/geitevikja.modell.json og bygger husene, murene og terrenget som trekantnett.
Skriver assets/3d/geitevikja.glb. Ingen tall står i denne filen: alt hentes fra
modelldataene, slik at neste prosjekt kan bygges ved å bytte datafil.

Vegger bygges som sammensatte bokser rundt åpningene, aldri som boolske subtraksjoner.

Bruk:
    pip install numpy scipy trimesh matplotlib
    python3 bygg_modell.py <modell.json> [-o geitevikja.glb] [--terreng nytt|eksisterende]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

try:
    import trimesh
    from matplotlib.path import Path as Polygon
    from scipy.interpolate import RBFInterpolator
except ImportError as e:
    sys.exit(f"Mangler bibliotek ({e.name}). Installer med: pip install numpy scipy trimesh matplotlib mapbox_earcut")


# ---------------------------------------------------------------------------------
# Grunnleggende geometri. Alt lokalt i millimeter, x langs terrassefasaden, y mot
# bakveggen, z opp fra gulv 1. etasje.
# ---------------------------------------------------------------------------------
class Deler:
    """Samler bokser per gruppe, materiale og del. Gruppen brukes av etasjevelgeren i
    webviseren. Delen er nøkkelen i seksjonen "kilder" i modelldataene, og brukes av
    kildelaget i webviseren til å vise hvor geometrien kommer fra."""

    def __init__(self):
        self.gruppe = ""
        self.kilde = ""
        self.v: dict[tuple, list[np.ndarray]] = {}
        self.f: dict[tuple, list[np.ndarray]] = {}
        self.n: dict[tuple, int] = {}

    def boks(self, mat: str, x, y, z):
        x0, x1 = sorted(x); y0, y1 = sorted(y); z0, z1 = sorted(z)
        if x1 - x0 < 1e-6 or y1 - y0 < 1e-6 or z1 - z0 < 1e-6:
            return
        v = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
                      [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], dtype=float)
        f = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4],
                      [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
        self.legg_til(mat, v, f)

    def sylinder(self, mat: str, cx, cy, r, z0, z1, n=16):
        vink = np.linspace(0, 2 * math.pi, n, endpoint=False)
        ring = np.stack([cx + r * np.cos(vink), cy + r * np.sin(vink)], axis=1)
        v = np.vstack([np.column_stack([ring, np.full(n, z0)]), np.column_stack([ring, np.full(n, z1)]),
                       [[cx, cy, z1]]])
        f = []
        for i in range(n):
            j = (i + 1) % n
            f += [[i, j, n + j], [i, n + j, n + i], [n + i, n + j, 2 * n]]
        self.legg_til(mat, v, np.array(f))

    def flate(self, mat: str, ytre, hull, z):
        """Vannrett flate med vilkårlig omriss, og eventuelle hull."""
        import mapbox_earcut
        ringer = [np.asarray(ytre, dtype=float)] + [np.asarray(h, dtype=float) for h in hull]
        pkt = np.vstack(ringer)
        f = mapbox_earcut.triangulate_float64(pkt, np.cumsum([len(r) for r in ringer]).astype(np.uint32))
        self.legg_til(mat, np.column_stack([pkt, np.full(len(pkt), float(z))]), np.asarray(f).reshape(-1, 3))

    def prisme(self, mat: str, ytre, hull, z0, z1):
        """Loddrett ekstrudert omriss: toppflate og sider. Bunnen står mot et gulv og utelates."""
        self.flate(mat, ytre, hull, z1)
        for r in [ytre] + list(hull):
            r = np.asarray(r, dtype=float)
            n = len(r)
            v = np.vstack([np.column_stack([r, np.full(n, float(z0))]), np.column_stack([r, np.full(n, float(z1))])])
            f = [[i, (i + 1) % n, n + (i + 1) % n] for i in range(n)] + [[i, n + (i + 1) % n, n + i] for i in range(n)]
            self.legg_til(mat, v, np.array(f))

    def legg_til(self, mat: str, v: np.ndarray, f: np.ndarray):
        k = (self.gruppe, mat, self.kilde)
        off = self.n.get(k, 0)
        self.v.setdefault(k, []).append(v)
        self.f.setdefault(k, []).append(f + off)
        self.n[k] = off + len(v)

    def nett_gruppert(self) -> dict[tuple, tuple[np.ndarray, np.ndarray]]:
        """{(gruppe, materiale, del): (hjørner, flater)}"""
        return {k: (np.vstack(self.v[k]), np.vstack(self.f[k])) for k in self.v}

    def nett(self) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        """{materiale: (hjørner, flater)}, gruppene og delene slått sammen."""
        ut: dict[str, tuple[list, list, int]] = {}
        for (_, mat, _), (v, f) in self.nett_gruppert().items():
            vs, fs, off = ut.get(mat, ([], [], 0))
            ut[mat] = (vs + [v], fs + [f + off], off + len(v))
        return {m: (np.vstack(vs), np.vstack(fs)) for m, (vs, fs, _) in ut.items()}


def vegg(d: Deler, t: dict, akse: str, linje: float, ut: int, langs: tuple, z: tuple, apninger: list[dict]):
    """
    Én yttervegg med åpninger, bygget av bokser.
    akse: 'x' betyr at veggen ligger i et plan x = linje og løper langs y. 'y' omvendt.
    ut: +1 eller -1, retningen ut av huset langs aksen.
    """
    kl, tyk, karm = t["vegg"]["kledning_utenfor_mallinje"], t["vegg"]["tykkelse_innover"], t["karm"]
    ytre, indre = linje + ut * kl, linje - ut * tyk
    a0, a1 = langs[0] - kl, langs[1] + kl  # hjørnene dekkes av at veggene overlapper
    z0, z1 = z

    def b(mat, lo, hi, zz, dybde=None):
        d.kilde = "yttervegg" if mat == "kledning" else "apninger"
        dyb = dybde if dybde else (ytre, indre)
        if akse == "x":
            d.boks(mat, dyb, (lo, hi), zz)
        else:
            d.boks(mat, (lo, hi), dyb, zz)

    ap = sorted(apninger, key=lambda o: o["senter"])
    pos = a0
    for o in ap:
        lo, hi = o["senter"] - o["b"] / 2, o["senter"] + o["b"] / 2
        bunn, topp = o["bryst"], o["bryst"] + o["h"]
        b("kledning", pos, lo, (z0, z1))             # pilar foran åpningen
        b("kledning", lo, hi, (z0, bunn))            # brystning
        b("kledning", lo, hi, (topp, z1))            # overdekning
        # Karm og glass, trukket litt inn fra kledningsflaten
        f0, f1 = ytre - ut * 40, ytre - ut * 140
        if o["type"] == "dor":
            b("mork", lo, hi, (bunn, topp), (f0, f1))
        else:
            b("mork", lo, lo + karm, (bunn, topp), (f0, f1))
            b("mork", hi - karm, hi, (bunn, topp), (f0, f1))
            b("mork", lo + karm, hi - karm, (bunn, bunn + karm), (f0, f1))
            b("mork", lo + karm, hi - karm, (topp - karm, topp), (f0, f1))
            if o["type"] == "skyvedor":  # midtpost
                m = o["senter"]
                b("mork", m - karm / 2, m + karm / 2, (bunn + karm, topp - karm), (f0, f1))
            if o.get("losholt"):  # vannrett sprosse mellom nedre og øvre felt
                lh = bunn + o["losholt"]
                b("mork", lo + karm, hi - karm, (lh - karm / 2, lh + karm / 2), (f0, f1))
            g0, g1 = ytre - ut * 80, ytre - ut * 100
            b("glass", lo + karm, hi - karm, (bunn + karm, topp - karm), (g0, g1))
        pos = hi
    b("kledning", pos, a1, (z0, z1))


def rektangel_uten_hull(x, y, hull: list) -> list[tuple]:
    """Deler et rektangel i bokser rundt rektangulære hull [x0, y0, x1, y1]."""
    xs = sorted({x[0], x[1], *[v for h in hull for v in (h[0], h[2]) if x[0] < v < x[1]]})
    ut = []
    for xa, xb in zip(xs, xs[1:]):
        sperret = sorted((h[1], h[3]) for h in hull if h[0] < xb and h[2] > xa)
        ya = y[0]
        for h0, h1 in sperret:
            if h0 > ya:
                ut.append(((xa, xb), (ya, h0)))
            ya = max(ya, h1)
        if ya < y[1]:
            ut.append(((xa, xb), (ya, y[1])))
    return ut


def bygg_hus(t: dict, trappehull: list | None = None) -> Deler:
    d = Deler()
    h = t["hoyder"]
    L, D = t["ytre_mal"]["lengde"], t["ytre_mal"]["dybde"]
    kl = t["vegg"]["kledning_utenfor_mallinje"]
    ap = {}
    for o in t["apninger"]:
        ap.setdefault(o["vegg"], []).append(o)

    sor, kropp = t["etasje1"]["blokker"]
    sy1 = sor["y"][1]
    kx0, kx1 = kropp["x"]

    # Gruppene styrer etasjevelgeren i webviseren: e1 er alt opp til underkant av det
    # mørke båndet, e2 er etasjeskilleren og 2. etasje, tak er gesimskassen og pipene.
    d.gruppe = "e1"
    # Sokkel og gulv under 1. etasje
    d.kilde = "sokkel"
    for blk in (sor, kropp):
        d.boks("sokkel", (blk["x"][0] - kl, blk["x"][1] + kl), (blk["y"][0] - kl, blk["y"][1] + kl),
               (h["underkant_sokkel"], h["gulv1"]))

    # 1. etasje
    z1 = (h["gulv1"], h["underkant_band"])
    vegg(d, t, "y", 0, -1, (0, L), z1, ap.get("sor1", []))
    vegg(d, t, "x", 0, -1, (0, sy1), z1, ap.get("vest1", []))
    vegg(d, t, "x", L, +1, (0, sy1), z1, ap.get("ost1", []))
    vegg(d, t, "y", sy1, +1, (0, kx0), z1, [])        # bakvegg i carport, vest
    vegg(d, t, "y", sy1, +1, (kx1, L), z1, [])        # bakvegg i carport, øst
    vegg(d, t, "x", kx0, -1, (sy1, D), z1, ap.get("kropp_vest1", []))
    vegg(d, t, "x", kx1, +1, (sy1, D), z1, ap.get("kropp_ost1", []))
    vegg(d, t, "y", D, +1, (kx0, kx1), z1, ap.get("nord1", []))

    # Carport: søyle i ytre hjørne og dekke på bakken
    cp = t["carport"]
    d.kilde = "carport"
    for s in cp["soyler"]:
        d.boks("mork", s["x"], s["y"], (h["planert"], h["underkant_band"]))
    for dk in cp["dekker"]:
        d.boks("dekke", dk["x"], dk["y"], (h["planert"], h["planert"] + 30))
    # Søylene under terrassen
    te = t["terrasse"]
    y_ut = -te["dybde"]
    d.kilde = "terrasse"
    for sx in te["soyler"]:
        d.boks("mork", sx, (y_ut, y_ut + te["soyle"]), (h["planert"], h["underkant_band"]))

    d.gruppe = "e2"
    # Etasjeskiller med det mørke båndet. Går ut under terrassen.
    bd = t["band"]
    d.kilde = "band"
    # Trappehullene fra interiøret skjæres ut, ellers står trappa inne i dekket.
    for bx, by in rektangel_uten_hull(bd["x"], bd["y"], trappehull or []):
        d.boks("mork", bx, by, (h["underkant_band"], h["overkant_band"]))
    # Terrassegulvet oppå båndet
    d.kilde = "terrasse"
    d.boks("dekke", (bd["x"][0], bd["x"][1]), (bd["y"][0], 0), (h["overkant_band"], h["gulv2"]))

    # 2. etasje
    z2 = (h["overkant_band"], h["topp_vegg2"])
    vegg(d, t, "y", 0, -1, (0, L), z2, ap.get("sor2", []))
    vegg(d, t, "y", D, +1, (0, L), z2, ap.get("nord2", []))
    vegg(d, t, "x", 0, -1, (0, D), z2, ap.get("vest2", []))
    vegg(d, t, "x", L, +1, (0, D), z2, ap.get("ost2", []))

    # Mørke hjørnebord på bakveggen, og midtfelt i begge etasjer
    hb = t["hjornebord"]["bredde"]
    d.kilde = "hjornebord"
    for x0 in (-kl - 5, L + kl + 5 - hb):
        d.boks("mork", (x0, x0 + hb), (D + kl, D + kl + 15), z2)
    d.boks("mork", (L / 2 - hb / 2, L / 2 + hb / 2), (D + kl, D + kl + 15), (h["overkant_band"], h["topp_vegg2"]))
    d.gruppe = "e1"
    d.boks("mork", (L / 2 - hb / 2, L / 2 + hb / 2), (D + kl, D + kl + 15), (h["gulv1"], h["underkant_band"]))

    # Tak: flat gesimskasse med utstikk hele veien rundt
    d.gruppe = "tak"
    u = t["tak"]["utstikk"]
    d.kilde = "tak"
    d.boks("mork", (-u, L + u), (-u, D + u), (h["topp_vegg2"], h["topp_gesims"]))
    d.kilde = "piper"
    for p in t["piper"]:
        d.sylinder("mork", p["x"], p["y"], p["diameter"] / 2, h["topp_gesims"], p["topp"])

    # Terrasse: skillevegg og glassrekkverk. Skilleveggen deles ved båndet.
    sk = te["skillevegg"]
    d.kilde = "terrasse"
    d.gruppe = "e1"
    d.boks("mork", sk["x"], (y_ut, -kl), (sk["z"][0], h["underkant_band"]))
    d.gruppe = "e2"
    d.boks("mork", sk["x"], (y_ut, -kl), (h["underkant_band"], sk["z"][1]))
    g0, g1 = te["rekkverk_glass"]
    rt = te["rekkverk_topp"]
    x0, x1 = te["x"]
    for xa, xb in ((x0, sk["x"][0]), (sk["x"][1], x1)):
        d.boks("rekkverk", (xa, xb), (y_ut, y_ut + 20), (g0, g1))
        d.boks("mork", (xa, xb), (y_ut - 10, y_ut + 30), (g1, rt))
    for xe in (x0, x1 - 20):
        d.boks("rekkverk", (xe, xe + 20), (y_ut, -kl), (g0, g1))
        d.boks("mork", (xe - 10, xe + 30), (y_ut, -kl), (g1, rt))
    d.gruppe = d.kilde = ""
    return d


# ---------------------------------------------------------------------------------
# Interiør: innervegger, romgulv og trapp, fra seksjonen "interior" i modelldataene
# ---------------------------------------------------------------------------------
GULV_OVER = 5  # romflatene ligger 5 mm over dekket, så de ikke flimrer mot det


def trappehull(modell: dict) -> list:
    i = modell.get("interior")
    return [b["hull"] for b in i["trapp"]["boliger"].values()] if i else []


def bygg_interior(modell: dict) -> tuple[Deler, dict]:
    """Returnerer delene og materialene til romgulvene. Gruppene er e1, e2, trapp og himling-<etasje>,
    materialnavnet på et romgulv er rom-<id>, slik at webviseren kan finne rommet."""
    i, h = modell["interior"], modell["typologi"]["hoyder"]
    d = Deler()
    mat = {}
    for e in i["etasjer"]:
        d.gruppe = e["id"]
        forste = e["gulv"] == h["gulv1"]
        z0 = e["gulv"] if forste else h["overkant_band"]
        z1 = e["gulv"] + e["takhoyde"]
        d.kilde = "innervegg"
        for v in e["vegger"]:
            d.prisme("innervegg", v["ytre"], v.get("hull", []), z0, z1)
        for dor in e["dorer"]:                      # veggfeltet over døra
            d.prisme("innervegg", dor, [], e["gulv"] + i["dor_hoyde"], z1)
        hull = [] if forste else trappehull(modell)
        d.kilde = "romgulv"
        for r in e["rom"]:
            navn = f"rom-{r['id']}"
            mat[navn] = {"farge": r.get("farge", modell["materialer"]["dekke"]["farge"])}
            ute = r["type"] == "ute"
            z = (h["planert"] + 30 if forste else e["gulv"]) if ute else e["gulv"]
            inni = []
            for x0, y0, x1, y1 in hull:             # trappehullet ligger inne i stuesonen
                xs, ys = [p[0] for p in r["polygon"]], [p[1] for p in r["polygon"]]
                if min(xs) <= x0 and x1 <= max(xs) and min(ys) <= y0 and y1 <= max(ys) and r["type"] == "stue":
                    inni.append([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
            d.flate(navn, r["polygon"], inni, z + GULV_OVER)
    # Himlinger til «Gå inn» i webviseren (FASE7-inne.md). De ligger i egne grupper,
    # himling-e1 og himling-e2, så etasjevisningen ovenfra ikke får dem med. Himlingen i
    # 1. etasje har hull der trappa går opp.
    for e in i["etasjer"]:
        d.gruppe = f"himling-{e['id']}"
        hull = trappehull(modell) if e["gulv"] == h["gulv1"] else []
        for r in e["rom"]:
            if r["type"] == "ute":
                continue
            xs, ys = [p[0] for p in r["polygon"]], [p[1] for p in r["polygon"]]
            inni = [[[x0, y0], [x1, y0], [x1, y1], [x0, y1]] for x0, y0, x1, y1 in hull
                    if min(xs) <= x0 and x1 <= max(xs) and min(ys) <= y0 and y1 <= max(ys)]
            d.flate("innervegg", r["polygon"], inni, e["gulv"] + e["takhoyde"])
    # Møblering som illustrasjon, se seksjonen "mobler". Bolig B speiles om skilleveggen.
    mob = modell.get("mobler")
    if mob:
        sp = mob["speil_om_x"]
        for e in i["etasjer"]:
            d.gruppe = e["id"]
            d.kilde = "mobler"
            for o in mob.get(e["id"], []):
                z = (e["gulv"] + o["z"][0], e["gulv"] + o["z"][1])
                d.boks(o["mat"], o["x"], o["y"], z)
                d.boks(o["mat"], (2 * sp - o["x"][0], 2 * sp - o["x"][1]), o["y"], z)
    d.gruppe = d.kilde = "trapp"
    stig = h["gulv2"] / i["trapp"]["opptrinn"]
    for b in i["trapp"]["boliger"].values():
        for n, trinn in enumerate(b["trinn"][:-1], start=1):   # det siste inntrinnet er gulvet i 2. etasje
            d.prisme("trapp", trinn, [], (n - 1) * stig, n * stig)
    return d, mat


def interior_deler(modell: dict) -> tuple[dict, dict]:
    d, mat = bygg_interior(modell)
    ut = {}
    for b in modell["bygg"]:
        for (grp, m, kilde), (v, f) in d.nett_gruppert().items():
            ut[f"{b['id']}__{grp}__{m}__{kilde}"] = (plasser(modell, v, b["id"]), f, m)
    return ut, mat


def kontroller_interior(modell: dict) -> list[str]:
    """Fase 3: hvert rom skal ha arealet som står på tegningen."""
    feil = []
    d, _ = bygg_interior(modell)
    nett = d.nett()
    hull = sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in trappehull(modell)[:1])
    for e in modell["interior"]["etasjer"]:
        for r in e["rom"]:
            v, f = nett[f"rom-{r['id']}"]
            t = v[f]
            bygget = float(np.abs(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])[:, 2]).sum()) / 2e6
            if r["type"] == "stue":
                bygget += hull / 1e6
            avvik = bygget - r["areal_tegning"]
            grense = 0.45 if r["type"] == "ute" else 0.06
            print(f"  {r['id']:<18} tegning {r['areal_tegning']:>5.1f}  bygget {bygget:>6.2f}  avvik {avvik:+.2f}")
            if abs(avvik) > grense:
                feil.append(f"{r['id']}: bygget areal {bygget:.2f} avviker fra tegningens {r['areal_tegning']}")
    return feil


# ---------------------------------------------------------------------------------
# Plassering i terrenget
# ---------------------------------------------------------------------------------
def til_modell(modell: dict, e, n, kote):
    """UTM og kote til GLB-koordinater: x øst, y opp, z sør. Meter."""
    o = modell["modellorigo"]
    return np.column_stack([np.asarray(e) - o["utm"][0], np.asarray(kote) - o["kote"],
                            -(np.asarray(n) - o["utm"][1])])


def plasser(modell: dict, v_lokal_mm: np.ndarray, bygg_id: str) -> np.ndarray:
    tb = next(b for b in modell["tomt"]["bygg"] if b["id"] == bygg_id)
    hb = next(b for b in modell["bygg"] if b["id"] == bygg_id)
    x, y, z = (v_lokal_mm[:, i] / 1000.0 for i in range(3))
    e = tb["origo_utm"][0] + x * tb["x_retning"][0] + y * tb["y_retning"][0]
    n = tb["origo_utm"][1] + x * tb["x_retning"][1] + y * tb["y_retning"][1]
    return til_modell(modell, e, n, hb["gulv_kote"] + z)


# ---------------------------------------------------------------------------------
# Terreng
# ---------------------------------------------------------------------------------
def avstand_til_segmenter(p: np.ndarray, seg: list) -> np.ndarray:
    best = np.full(len(p), 1e9)
    for a, b in seg:
        a, b = np.asarray(a), np.asarray(b)
        ab = b - a
        t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
        best = np.minimum(best, np.linalg.norm(p - (a + t[:, None] * ab), axis=1))
    return best


def venstre_for(p: np.ndarray, kjede: np.ndarray) -> np.ndarray:
    """Sant der punktet ligger til venstre for nærmeste segment i kjeden."""
    best = np.full(len(p), 1e9)
    side = np.zeros(len(p), dtype=bool)
    for a, b in zip(kjede[:-1], kjede[1:]):
        ab = b - a
        t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
        dist = np.linalg.norm(p - (a + t[:, None] * ab), axis=1)
        kryss = ab[0] * (p[:, 1] - a[1]) - ab[1] * (p[:, 0] - a[0])
        naer = dist < best
        side[naer] = kryss[naer] > 0
        best = np.minimum(best, dist)
    return side


def langs_kjede(p: np.ndarray, kjede: np.ndarray):
    """Nærmeste punkt på kjeden for hvert punkt. Gir avstand, fotpunkt, stasjon langs kjeden,
    om punktet ligger til venstre, og om fotpunktet er en av kjedens to ender."""
    best = np.full(len(p), 1e9)
    fot = np.zeros((len(p), 2))
    stasjon = np.zeros(len(p))
    venstre = np.zeros(len(p), dtype=bool)
    s0 = 0.0
    for a, b in zip(kjede[:-1], kjede[1:]):
        ab = b - a
        lengde = float(np.linalg.norm(ab))
        t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
        q = a + t[:, None] * ab
        dist = np.linalg.norm(p - q, axis=1)
        kryss = ab[0] * (p[:, 1] - a[1]) - ab[1] * (p[:, 0] - a[0])
        naer = dist < best
        fot[naer], stasjon[naer], venstre[naer] = q[naer], s0 + t[naer] * lengde, kryss[naer] > 0
        best = np.minimum(best, dist)
        s0 += lengde
    ende = (stasjon <= 1e-6) | (stasjon >= s0 - 1e-6)
    return best, fot, stasjon, venstre, ende


def mot_mur(modell: dict, t: dict, hoyder) -> dict:
    """Legger terrengkanten inn mot støttemurene.

    Rutenettet følger ikke murene. Der en mur går på skrå gjennom rutene, går spranget mellom
    nivåene i trapp, og de skrå trekantene stikker ut foran muren som sagtenner. Der muren står
    innenfor tomtegrensen, går platået dessuten forbi muren og faller først ved grensen.

    1. Punkter på lav side av en mur som har fått murens eget platånivå, regnes som terrenget
       utenfor. Muren holder platået: overkant mur er platånivå, og høyden er ned til
       eksisterende terreng (modelldataene, "murer").
    2. Hjørnene i trekanter som går på tvers av et sprang ved en mur, flyttes vannrett inn til
       murens midtlinje. Høyden regnes på nytt i det nye punktet med samme regel som ellers.
       Platåene er dermed flate helt inn til muren på begge sider.
    3. Trekantene som da står loddrett inne i muren, fjernes der muren dekker dem i hele høyden.

    Ingen nivåer endres og murene røres ikke. Rekkevidden er to og tre ruter i rutenettet.
    """
    tomt, tr, mm = modell["tomt"], modell["terreng"], modell["murer"]
    steg = tr["rutenett_m"]
    lengst, utenfor = 2 * steg, 3 * steg
    p, flater = t["p"].copy(), t["flater"]
    inne, er_ovre = t["inne"].copy(), t["er_ovre"]
    klasse = lambda: np.where(inne, np.where(er_ovre, 2, 1), 0)   # 0 utenfor, 1 nedre platå, 2 øvre platå

    n = len(p)
    avst = np.full(n, 1e9)
    fot, stasjon = np.zeros((n, 2)), np.zeros(n)
    ende, kjede_nr = np.zeros(n, dtype=bool), np.full(n, -1)
    kjeder = []
    for nr, kj in enumerate(tomt["murlinjer"]):
        spes = mm[kj["kjede"]]
        d, f, s, venstre, e = langs_kjede(p, np.array(kj["punkter"]))
        kjeder.append((spes, d, venstre, e))
        naer = d < avst
        avst[naer], fot[naer], stasjon[naer], ende[naer], kjede_nr[naer] = d[naer], f[naer], s[naer], e[naer], nr

    # 1. Platå på feil side av muren
    omklassifisert = np.zeros(n, dtype=bool)
    for nr, (spes, d, venstre, e) in enumerate(kjeder):
        eget = next((k for k, niva in ((1, tr["plata_nedre"]), (2, tr["plata_ovre"])) if abs(spes["topp_kote"] - niva) < 1e-6), None)
        if eget is None:
            continue
        ved = (d <= 2 * utenfor) & ~e & (klasse() == eget)
        hoy_venstre = venstre[ved].sum() * 2 >= ved.sum()
        feil = (kjede_nr == nr) & (d <= utenfor) & ~e & (klasse() == eget) & (venstre != hoy_venstre)
        inne[feil] = False
        omklassifisert |= feil

    # 2. Hjørnene i sprangtrekantene flyttes inn til murens midtlinje
    kf = klasse()[flater]
    sprang = np.unique(flater[kf.max(axis=1) != kf.min(axis=1)])
    flytt = np.zeros(n, dtype=bool)
    flytt[sprang[(avst[sprang] <= lengst) & ~ende[sprang]]] = True
    # Ved enden av en mur kan en trekant bli vrengt når to av hjørnene flyttes. De hjørnene blir stående.
    while True:
        v2 = np.where(flytt[:, None], fot, p)[flater]
        k1, k2 = v2[:, 1] - v2[:, 0], v2[:, 2] - v2[:, 0]
        vrengt = (k1[:, 0] * k2[:, 1] - k1[:, 1] * k2[:, 0] < -1e-9) & ~flytt[flater].all(axis=1)
        if not vrengt.any():
            break
        flytt[flater[vrengt]] = False
    lengste_flytting = float(avst[flytt].max()) if flytt.any() else 0.0
    p[flytt] = fot[flytt]

    endret = flytt | omklassifisert
    eks, ny, plata = t["eks"].copy(), t["ny"].copy(), t["plata"].copy()
    eks[endret], ny[endret], plata[endret] = hoyder(p[endret], inne[endret], er_ovre[endret], t["ovre_bak"][endret])

    # 3. Loddrette trekanter inne i muren, og trekanter uten areal
    topp = np.array([mm[kj["kjede"]]["topp_kote"] for kj in tomt["murlinjer"]])[kjede_nr]
    hoyde = np.zeros(n)
    for nr, kj in enumerate(tomt["murlinjer"]):
        hs = np.array(mm[kj["kjede"]]["hoyde"])
        hoyde[kjede_nr == nr] = np.interp(stasjon[kjede_nr == nr], hs[:, 0], hs[:, 1]) / 1000.0
    i_mur = flytt & (ny <= topp + 0.005) & (ny >= topp - hoyde - 0.3 - 0.005)   # murens bunn som i murer()
    loddrett = flytt[flater].all(axis=1)
    skjult = loddrett & i_mur[flater].all(axis=1) & (kjede_nr[flater].min(axis=1) == kjede_nr[flater].max(axis=1))
    v3 = np.column_stack([p, ny])[flater]
    areal = np.linalg.norm(np.cross(v3[:, 1] - v3[:, 0], v3[:, 2] - v3[:, 0]), axis=1) / 2
    behold = ~skjult & (areal > 1e-9)
    info = {"omklassifisert": int(omklassifisert.sum()), "flyttet": int(flytt.sum()), "lengste_flytting_m": round(lengste_flytting, 3),
            "loddrett": int(loddrett.sum()), "fjernet_i_mur": int(skjult.sum()), "fjernet_uten_areal": int((~skjult & (areal <= 1e-9)).sum()),
            "loddrett_beholdt": int((loddrett & behold).sum())}
    return {**t, "p": p, "eks": eks, "ny": ny, "plata": plata, "inne": inne, "flater": flater[behold], "mot_mur": info}


def terreng(modell: dict, kant_mot_mur: bool = False):
    """Terrenget på tomta som rutenett. Med kant_mot_mur legges kanten inn mot støttemurene
    (mot_mur). Uten er rutenettet regelmessig, slik de andre skriptene forventer."""
    tomt, tr = modell["tomt"], modell["terreng"]
    grense = np.array(tomt["grense"])
    m, steg = tr["margin_m"], tr["rutenett_m"]
    e = np.arange(grense[:, 0].min() - m, grense[:, 0].max() + m + steg, steg)
    n = np.arange(grense[:, 1].min() - m, grense[:, 1].max() + m + steg, steg)
    E, N = np.meshgrid(e, n)
    p = np.column_stack([E.ravel(), N.ravel()])

    # Eksisterende terreng: interpolert mellom profilene
    pkt = np.array([q for pr in tomt["profiler"] for q in pr["eksisterende"]])
    _, unike = np.unique(np.round(pkt[:, :2], 1), axis=0, return_index=True)
    pkt = pkt[np.sort(unike)]
    rbf = RBFInterpolator(pkt[:, :2], pkt[:, 2], kernel="linear", smoothing=0.05)

    # Nytt terreng: to platåer innenfor tomtegrensen
    inne = Polygon(grense).contains_points(p)
    ovre_hus = next(b for b in tomt["bygg"] if b["id"] == "hus-ovre")
    o = np.array(ovre_hus["origo_utm"])
    lx = (p - o) @ np.array(ovre_hus["x_retning"])
    ost = np.array(next(k for k in tomt["murlinjer"] if k["kjede"] == "ost")["punkter"])
    bak_y = tr["bakkant"]["lokal_y_m"]
    stig = tr["bakkant"]["skraning_stigning"]
    er_ovre = venstre_for(p, ost) & (lx <= tr["ovre_grense_lokal_x_m"])
    ovre_bak = lx <= tr["ovre_grense_lokal_x_m"]

    # Myk overgang mot eksisterende terreng der grensen ikke har mur
    murpkt = [np.array(k["punkter"]) for k in tomt["murlinjer"]]
    murseg = [(a, b) for k in murpkt for a, b in zip(k[:-1], k[1:])]
    myke = []
    for i in range(len(grense)):
        a, b = grense[i], grense[(i + 1) % len(grense)]
        prover = np.linspace(a, b, 7)
        if np.mean(avstand_til_segmenter(prover, murseg) < 1.2) < 0.5:
            myke.append((a, b))

    def hoyder(q, inne, er_ovre, ovre_bak):
        """Eksisterende og nytt terreng i punktene q. Hvilken side av murene og grensen et punkt
        hører til, gis inn, så et punkt som ligger på en mur, beholder siden sin."""
        eks = np.clip(rbf(q), pkt[:, 2].min(), pkt[:, 2].max())
        ly = (q - o) @ np.array(ovre_hus["y_retning"])
        niva = np.where(er_ovre, tr["plata_ovre"], tr["plata_nedre"])
        bak = ly > bak_y
        niva_bak = np.where(ovre_bak, tr["plata_ovre"], tr["plata_nedre"])
        db = np.maximum(ly - bak_y, 0)
        skraning = np.where(eks >= niva_bak, np.minimum(eks, niva_bak + stig * db), np.maximum(eks, niva_bak - stig * db))
        ny = np.where(bak, skraning, niva)
        w = np.clip(avstand_til_segmenter(q, myke) / tr["overgang_ved_grense_m"], 0, 1)
        ny = eks + (ny - eks) * w
        ny = np.where(inne, ny, eks)
        return eks, ny, inne & ~bak & (w > 0.99)

    eks, ny, plata = hoyder(p, inne, er_ovre, ovre_bak)

    # Trekantnett
    nx, nn = len(e), len(n)
    idx = np.arange(nx * nn).reshape(nn, nx)
    a, b, c, d_ = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
    flater = np.vstack([np.column_stack([a, b, c]), np.column_stack([a, c, d_])])
    t = {"p": p, "eks": eks, "ny": ny, "flater": flater, "plata": plata, "inne": inne, "er_ovre": er_ovre, "ovre_bak": ovre_bak}
    return mot_mur(modell, t, hoyder) if kant_mot_mur else t


def murer(modell: dict, d: Deler):
    """Støttemurer og gjerde. Bygges direkte i modellkoordinater (meter)."""
    mm = modell["murer"]
    tyk = mm["tykkelse"] / 1000.0
    gj = mm["gjerde_hoyde"] / 1000.0
    for kj in modell["tomt"]["murlinjer"]:
        spes = mm[kj["kjede"]]
        pkt, st = np.array(kj["punkter"]), np.array(kj["stasjon_m"])
        hs = np.array(spes["hoyde"])
        # jevn inndeling langs kjeden
        s = np.unique(np.concatenate([np.arange(0, st[-1], 0.25), st]))
        ee, nn = np.interp(s, st, pkt[:, 0]), np.interp(s, st, pkt[:, 1])
        hoyde = np.interp(s, hs[:, 0], hs[:, 1]) / 1000.0
        topp = spes["topp_kote"]
        ret = np.gradient(np.column_stack([ee, nn]), axis=0)
        ret /= np.linalg.norm(ret, axis=1)[:, None]
        norm = np.column_stack([-ret[:, 1], ret[:, 0]])
        for mat, bredde, z_lo, z_hi in (("mur", tyk, topp - hoyde - 0.3, np.full(len(s), topp)),
                                        ("mork", 0.04, np.full(len(s), topp), np.full(len(s), topp + gj))):
            v_ = []
            for sgn in (-1, 1):
                e2, n2 = ee + sgn * bredde / 2 * norm[:, 0], nn + sgn * bredde / 2 * norm[:, 1]
                v_.append(til_modell(modell, e2, n2, z_lo))
                v_.append(til_modell(modell, e2, n2, z_hi))
            k = len(s)
            d.kilde = "mur" if mat == "mur" else "gjerde"
            v = np.vstack(v_)  # rekkefølge: venstre bunn, venstre topp, høyre bunn, høyre topp
            f = []
            for i in range(k - 1):
                lb, lt, rb, rt = i, k + i, 2 * k + i, 3 * k + i
                f += [[lb, lb + 1, lt + 1], [lb, lt + 1, lt], [rb, rt + 1, rb + 1], [rb, rt, rt + 1],
                      [lt, lt + 1, rt + 1], [lt, rt + 1, rt]]
            f += [[0, k, 3 * k], [0, 3 * k, 2 * k], [k - 1, 4 * k - 1, 2 * k - 1], [k - 1, 3 * k - 1, 4 * k - 1]]
            d.legg_til(mat, v, np.array(f))


# ---------------------------------------------------------------------------------
# Sammenstilling
# ---------------------------------------------------------------------------------
def bygg(modell: dict, terrengvariant: str = "nytt", med_terreng: bool = True) -> dict:
    """Returnerer {navn: (hjørner i meter, flater, materialnavn)} i modellkoordinater."""
    ut = {}
    # Navnene er <objekt>__<gruppe>__<materiale>__<del>. Webviseren leser gruppen av
    # navnet, og kildelaget leser delen, som er en nøkkel i "kilder" i modelldataene.
    hus = bygg_hus(modell["typologi"], trappehull(modell)).nett_gruppert()
    for b in modell["bygg"]:
        for (grp, mat, kilde), (v, f) in hus.items():
            ut[f"{b['id']}__{grp}__{mat}__{kilde}"] = (plasser(modell, v, b["id"]), f, mat)
    md = Deler()
    murer(modell, md)
    for (_, mat, kilde), (v, f) in md.nett_gruppert().items():
        ut[f"murer__ute__{mat}__{kilde}"] = (v, f, mat)
    if med_terreng:
        t = terreng(modell, kant_mot_mur=terrengvariant == "nytt")
        z = t["ny"] if terrengvariant == "nytt" else t["eks"]
        v = til_modell(modell, t["p"][:, 0], t["p"][:, 1], z)
        if terrengvariant == "nytt":
            i = t["mot_mur"]
            print(f"Terrengkant mot mur: {i['flyttet']} punkter flyttet inn til murens midtlinje (lengst {i['lengste_flytting_m']:.2f} m), "
                  f"{i['omklassifisert']} punkter utenfor mur satt til eksisterende terreng, "
                  f"{i['fjernet_i_mur']} trekanter inne i muren fjernet, {i['loddrett_beholdt']} loddrette beholdt")
            pf = t["plata"][t["flater"]].all(axis=1)
            ut["terreng__ute__plata__plata"] = (v, t["flater"][pf], "plata")
            ut["terreng__ute__terreng__terreng"] = (v, t["flater"][~pf], "terreng")
        else:
            ut["terreng__ute__terreng__terreng"] = (v, t["flater"], "terreng")
    return ut


def kontroller(modell: dict) -> list[str]:
    """Akseptansekriteriene for fase 0 og 1, målt på den ferdige geometrien."""
    feil = []
    hus = bygg_hus(modell["typologi"]).nett()
    kled = hus["kledning"][0]
    kl = modell["typologi"]["vegg"]["kledning_utenfor_mallinje"]
    lx = kled[:, 0].max() - kled[:, 0].min() - 2 * kl
    ly = kled[:, 1].max() - kled[:, 1].min() - 2 * kl
    h = modell["typologi"]["hoyder"]
    print(f"  fotavtrykk: {lx:.0f} x {ly:.0f} mm")
    if abs(lx - 14400) > 1 or abs(ly - 8400) > 1:
        feil.append("fotavtrykket er ikke 14 400 x 8 400")
    for b in modell["bygg"]:
        gesims = b["gulv_kote"] + h["topp_gesims"] / 1000
        over_planert = gesims - b["planert_kote"]
        print(f"  {b['id']}: gulv {b['gulv_kote']:.2f}, gesims {gesims:.2f}, {over_planert:.2f} m over planert terreng")
        if abs(gesims - b["gesims_kote"]) > 0.005:
            feil.append(f"{b['id']}: gesims {gesims:.2f} avviker fra tegningens {b['gesims_kote']:.2f}")
        if abs(over_planert - 6.49) > 0.005:
            feil.append(f"{b['id']}: gesims ligger ikke 6,49 m over planert terreng")
    return feil


def kontroller_kilder(modell: dict, deler: dict) -> list[str]:
    """Hver del i GLB-filen skal ha en kildeklasse i seksjonen "kilder" i modelldataene.
    En ny del uten oppføring stopper bygget, slik at ingenting havner i visningen uten
    at noen har tatt stilling til hvor det kommer fra."""
    k = modell.get("kilder")
    if not k:
        return ['modelldataene mangler seksjonen "kilder"']
    feil = []
    for navn in deler:
        ledd = navn.split("__")
        d = k["deler"].get(ledd[3]) if len(ledd) == 4 else None
        if d is None:
            feil.append(f'{navn}: delen står ikke i "kilder.deler"')
        elif d.get("klasse") not in k["klasser"]:
            feil.append(f'{navn}: ukjent kildeklasse {d.get("klasse")!r}')
        elif not d.get("tekst") or not d.get("begrunnelse"):
            feil.append(f'{navn}: delen mangler tekst eller begrunnelse i "kilder.deler"')
        elif d["klasse"] == "tegning" and not d.get("tegning"):
            feil.append(f'{navn}: klassen tegning krever tegningsnummer')
    return feil


def skriv_glb(deler: dict, materialer: dict, sti: Path):
    scene = trimesh.Scene()
    for navn, (v, f, mat) in deler.items():
        m = materialer[mat]
        rgba = [*m["farge"], m.get("alfa", 1.0)]
        pbr = trimesh.visual.material.PBRMaterial(
            name=mat, baseColorFactor=rgba, metallicFactor=0.0,
            roughnessFactor=0.15 if mat in ("glass", "rekkverk") else 0.9,
            alphaMode="BLEND" if rgba[3] < 1 else "OPAQUE")
        nett = trimesh.Trimesh(vertices=v, faces=f, process=False)
        nett.visual = trimesh.visual.TextureVisuals(material=pbr)
        scene.add_geometry(nett, node_name=navn, geom_name=navn)
    sti.parent.mkdir(parents=True, exist_ok=True)
    sti.write_bytes(scene.export(file_type="glb"))


def main() -> int:
    ap = argparse.ArgumentParser(description="Bygg 3D-modellen fra modelldataene")
    ap.add_argument("modell", type=Path)
    ap.add_argument("-o", "--ut", type=Path, default=Path("geitevikja.glb"))
    ap.add_argument("--terreng", choices=["nytt", "eksisterende"], default="nytt")
    ap.add_argument("--interior", type=Path, help="skriv innervegger, romgulv og trapp til en egen GLB-fil")
    args = ap.parse_args()
    modell = json.loads(args.modell.read_text(encoding="utf-8"))

    print("Kontroll mot tegningene:")
    feil = kontroller(modell)
    if feil:
        sys.exit("AVBRUTT:\n  " + "\n  ".join(feil))

    deler = bygg(modell, args.terreng)
    feil = kontroller_kilder(modell, deler)
    if feil:
        sys.exit("AVBRUTT:\n  " + "\n  ".join(feil))
    skriv_glb(deler, modell["materialer"], args.ut)
    trekanter = sum(len(f) for _, f, _ in deler.values())
    print(f"Skrev {args.ut} ({args.ut.stat().st_size / 1024:.0f} kB, {trekanter} trekanter, {len(deler)} deler)")

    if args.interior:
        if "interior" not in modell:
            sys.exit("Modelldataene mangler seksjonen interior. Kjør tools/interior.py først.")
        print("Kontroll av romarealer:")
        feil = kontroller_interior(modell)
        if feil:
            sys.exit("AVBRUTT:\n  " + "\n  ".join(feil))
        inne, rommat = interior_deler(modell)
        feil = kontroller_kilder(modell, inne)
        if feil:
            sys.exit("AVBRUTT:\n  " + "\n  ".join(feil))
        skriv_glb(inne, {**modell["materialer"], **rommat}, args.interior)
        trekanter = sum(len(f) for _, f, _ in inne.values())
        print(f"Skrev {args.interior} ({args.interior.stat().st_size / 1024:.0f} kB, {trekanter} trekanter, {len(inne)} deler)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
