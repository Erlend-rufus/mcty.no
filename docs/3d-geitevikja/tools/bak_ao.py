#!/usr/bin/env python3
"""
Baker omgivelseslys (ambient occlusion) inn i GLB-filene til webviseren, per hjørne.

Hvert hjørne får et tall som sier hvor fritt det ligger: 0 er helt inneklemt, 255 er
helt fritt. Tallet lagres i hjørneattributtet _AO. Viseren (assets/3d/viser-lys.js)
bruker det til å dempe lyset fra himmelen, ikke lyset fra sola. Sola og skyggene fra
den regnes i nettleseren og er ikke med her. Programmer som ikke kjenner attributtet,
ser bort fra det og viser modellen som før.

Dette er illustrasjon av lys, ikke en måling. Geometrien endres ikke, men store flater
deles i mindre trekanter så lyset kan variere over flaten.

Bruk, etter bygg_modell.py og bygg_omgivelser.py og før Draco-komprimering:
    pip install numpy bpy
    python3 bak_ao.py --hus /tmp/raa.glb /tmp/hus-ao.glb --inne /tmp/inne.glb /tmp/inne-ao.glb \\
        --omgivelser /tmp/omg.glb /tmp/omg-ao.glb

Alle tre filene leses samlet, så husene kaster omgivelseslys-skygge på terrenget og
trærne på husene. Filene som ikke oppgis, er ikke med. Resultatet er det samme hver
gang: retningene er faste, ingenting er tilfeldig.

Nodenavnene er <objekt>__<gruppe>__<materiale>__<del> og beholdes uendret.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

import numpy as np

try:
    import bpy  # noqa: F401  (mathutils følger med bpy)
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
except ImportError as e:
    sys.exit(f"Mangler bibliotek ({e.name}). Installer med: pip install numpy bpy")

STRALER = 32               # retninger per halvkule, cosinusvektet
UT_M = 12.0                # ute: det som ligger nærmere enn dette, skygger. Virkningen avtar med avstanden
INNE_M = 2.2               # inne: bare kroker og møbler
LOFT_M = 0.02              # startpunktet løftes så mye ut fra flaten
INNELUKKET = 0.15          # har et punkt i huset færre frie retninger enn dette, regnes det som inne
MAKS_KANT_M = {"hus": 1.6, "inne": 1.6, "omgivelser": None}   # lengste trekantkant etter oppdeling
UDELT = {"mur", "gjerde"}  # murene er allerede delt i korte stykker
TRINN = 32                 # antall lysnivåer som lagres. Færre nivåer gir mindre fil
ATTRIBUTT = "_AO"          # ett tall per hjørne, 0 til 255. Leses av assets/3d/viser-lys.js
GJENNOMSIKTIG = {"glass", "rekkverk", "sjo"}          # skygger ikke, og får ikke bakt lys
MYKE = {"terreng", "plata", "fjernterreng", "vegetasjon"}   # delte hjørner og myke normaler
UTEN_AO = {"fjernterreng"}                              # for grovt nett til at det gir mening


# ---------- GLB inn og ut ----------

KOMPONENT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
ANTALL = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def les_glb(sti: Path) -> list[dict]:
    b = sti.read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + n])
    if "KHR_draco_mesh_compression" in j.get("extensionsUsed", []):
        sys.exit(f"{sti} er Draco-komprimert. bak_ao.py skal kjøres før komprimeringen.")
    bin_ = b[20 + n + 8:]

    def les(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        k = ANTALL[a["type"]]
        start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        d = np.frombuffer(bin_, KOMPONENT[a["componentType"]], a["count"] * k, start)
        return d.reshape(-1, k) if k > 1 else d

    deler = []
    for node in j["nodes"]:
        if "mesh" not in node:
            continue
        if any(k in node for k in ("matrix", "translation", "rotation", "scale", "children")):
            sys.exit(f"{sti}: noden {node.get('name')} har transformasjon eller barn. Det støttes ikke.")
        for p in j["meshes"][node["mesh"]]["primitives"]:
            v = les(p["attributes"]["POSITION"]).astype(np.float64)
            f = les(p["indices"]).astype(np.int64).reshape(-1, 3)
            mat = dict(j["materials"][p["material"]])
            deler.append({"navn": node["name"], "v": v, "f": f, "mat": mat})
    return deler


def skriv_glb(deler: list[dict], sti: Path):
    bin_, visninger, aksessorer, nett, noder, materialer, matnr = bytearray(), [], [], [], [], [], {}

    def legg(data: np.ndarray, mal: int, typ: str, komponent: int, minmaks: bool = False):
        bin_.extend(b"\0" * (-len(bin_) % 4))
        visninger.append({"buffer": 0, "byteOffset": len(bin_), "byteLength": data.nbytes, "target": mal})
        bin_.extend(data.tobytes())
        a = {"bufferView": len(visninger) - 1, "componentType": komponent, "count": len(data), "type": typ}
        if minmaks:
            a["min"], a["max"] = data.min(axis=0).tolist(), data.max(axis=0).tolist()
        aksessorer.append(a)
        return len(aksessorer) - 1

    for d in deler:
        prim = {"attributes": {"POSITION": legg(d["v"].astype(np.float32), 34962, "VEC3", 5126, True)},
                "indices": legg(d["f"].astype(np.uint32).reshape(-1), 34963, "SCALAR", 5125), "mode": 4}
        if d.get("ao") is not None:
            nr = legg(np.round(d["ao"] * 255).astype(np.uint8), 34962, "SCALAR", 5121)
            aksessorer[nr]["normalized"] = True
            prim["attributes"][ATTRIBUTT] = nr
        # Like materialer deles.
        nokkel = json.dumps(d["mat"], sort_keys=True)
        if nokkel not in matnr:
            matnr[nokkel] = len(materialer)
            materialer.append(d["mat"])
        prim["material"] = matnr[nokkel]
        nett.append({"name": d["navn"], "primitives": [prim]})
        noder.append({"name": d["navn"], "mesh": len(nett) - 1})
    bin_.extend(b"\0" * (-len(bin_) % 4))
    gltf = {"asset": {"version": "2.0", "generator": "bak_ao.py"}, "scene": 0,
            "scenes": [{"nodes": list(range(len(noder)))}], "nodes": noder, "meshes": nett, "materials": materialer,
            "accessors": aksessorer, "bufferViews": visninger, "buffers": [{"byteLength": len(bin_)}]}
    js = json.dumps(gltf, separators=(",", ":"), ensure_ascii=False).encode()
    js += b" " * (-len(js) % 4)
    sti.parent.mkdir(parents=True, exist_ok=True)
    sti.write_bytes(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(bin_)) + struct.pack("<II", len(js), 0x4E4F534A) + js
                    + struct.pack("<II", len(bin_), 0x004E4942) + bytes(bin_))


# ---------- Geometri ----------

def del_opp(t: np.ndarray, maks: float) -> np.ndarray:
    """Deler trekanter (K, 3, 3) på midten av lengste kant til ingen kant er lengre enn maks.
    To trekanter som deler en diagonal, deles i samme punkt, så flaten forblir hel."""
    ferdig = []
    while len(t):
        kant = np.linalg.norm(t[:, [1, 2, 0]] - t, axis=2)             # kant i går fra hjørne i til i + 1
        i = kant.argmax(axis=1)
        lang = kant.max(axis=1) > maks
        ferdig.append(t[~lang])
        t, i = t[lang], i[lang]
        if not len(t):
            break
        r = np.arange(len(t))
        a, b, c = t[r, i], t[r, (i + 1) % 3], t[r, (i + 2) % 3]
        m = (a + b) / 2
        t = np.concatenate([np.stack([a, m, c], axis=1), np.stack([m, b, c], axis=1)])
    return np.concatenate(ferdig)


def flatenormaler(t: np.ndarray) -> np.ndarray:
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def sveis(p: np.ndarray, *ekstra: np.ndarray):
    """Slår sammen hjørner som har samme posisjon og samme verdier i ekstra."""
    nokkel = np.column_stack([np.round(p, 4), *[np.round(e, 4).reshape(len(p), -1) for e in ekstra]])
    _, forste, omvendt = np.unique(nokkel, axis=0, return_index=True, return_inverse=True)
    return forste, omvendt.reshape(-1)


def halvkule(n: int) -> np.ndarray:
    """n faste, cosinusvektede retninger rundt z-aksen."""
    i = np.arange(n) + 0.5
    r, v = np.sqrt(i / n), i * np.pi * (3 - np.sqrt(5))
    return np.column_stack([r * np.cos(v), r * np.sin(v), np.sqrt(1 - i / n)])


def retninger(n: np.ndarray, lokale: np.ndarray) -> np.ndarray:
    """Dreier de faste retningene fra z-aksen til normalen. Rammen velges likt for like normaler."""
    hjelp = np.array([1.0, 0, 0]) if abs(n[0]) < 0.9 else np.array([0, 1.0, 0])
    t = np.cross(hjelp, n)
    t /= np.linalg.norm(t)
    return lokale[:, :1] * t + lokale[:, 1:2] * np.cross(n, t) + lokale[:, 2:3] * n


class Tre:
    def __init__(self, trekanter: np.ndarray):
        self.tomt = len(trekanter) == 0
        if not self.tomt:
            v = trekanter.reshape(-1, 3)
            self.tre = BVHTree.FromPolygons(v.tolist(), np.arange(len(v)).reshape(-1, 3).tolist(), epsilon=0.0)

    def synlig(self, p: np.ndarray, n: np.ndarray, lokale: np.ndarray, rekkevidde: float) -> tuple[float, float]:
        """Lyset fra halvkula rundt n, og andelen av retningene som er helt frie.
        Et treff tett på tar alt lyset fra den retningen, et treff ved rekkevidden ingenting."""
        if self.tomt:
            return 1.0, 1.0
        start = Vector(p + n * LOFT_M)
        skygge, fri = 0.0, 0
        for d in retninger(n, lokale):
            avstand = self.tre.ray_cast(start, Vector(d), rekkevidde)[3]
            if avstand is None:
                fri += 1
            else:
                skygge += (1 - avstand / rekkevidde) ** 2
        return 1 - skygge / len(lokale), fri / len(lokale)


# ---------- Baking ----------

def ledd(navn: str) -> list[str]:
    l = navn.split("__")
    return l + [""] * (4 - len(l))


def forbered(deler: list[dict], maks_kant: float | None):
    """Gjør hvert nett klart: myke nett får delte hjørner, kantete nett deles opp per flate."""
    for d in deler:
        mat = ledd(d["navn"])[2]
        d["materiale"], d["objekt"], d["gruppe"] = mat, ledd(d["navn"])[0], ledd(d["navn"])[1]
        t = d["v"][d["f"]]
        t = t[np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) > 1e-10]
        d["skygger"] = t if mat not in GJENNOMSIKTIG else t[:0]
        if mat in GJENNOMSIKTIG:
            brukt, omv = np.unique(d["f"], return_inverse=True)
            d["v"], d["f"], d["n"] = d["v"][brukt], omv.reshape(-1, 3), None
        elif mat in MYKE:
            forste, omv = sveis(t.reshape(-1, 3))
            d["v"], d["f"] = t.reshape(-1, 3)[forste], omv.reshape(-1, 3)
            fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])       # lengden er to ganger arealet
            n = np.zeros_like(d["v"])
            for k in range(3):
                np.add.at(n, d["f"][:, k], fn)
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
            d["n"] = np.where(n[:, 1:2] < 0, -n, n)                   # opp er y i GLB
            d["tosidig"] = False
        else:
            if maks_kant and ledd(d["navn"])[3] not in UDELT:
                t = del_opp(t, maks_kant)
            d["v"], d["f"] = t.reshape(-1, 3), np.arange(len(t) * 3).reshape(-1, 3)
            d["n"] = np.repeat(flatenormaler(t), 3, axis=0)
            d["tosidig"] = True


def bak(filer: dict[str, list[dict]]):
    lokale = halvkule(STRALER)
    alle = [d for deler in filer.values() for d in deler]
    ute = Tre(np.concatenate([d["skygger"] for d in alle if not (d["fil"] == "inne")] or [np.zeros((0, 3, 3))]))
    # Inne: bare det som står i samme hus og samme etasje, pluss trappa.
    lokalt: dict[tuple, Tre] = {}

    def lokaltre(objekt: str, gruppe: str) -> Tre:
        g = "e1" if gruppe == "trapp" else gruppe
        if (objekt, g) not in lokalt:
            med = [d["skygger"] for d in alle if d["objekt"] == objekt and d["fil"] in ("hus", "inne")
                   and (d["gruppe"] == g or (d["fil"] == "inne" and d["gruppe"] == "trapp"))]
            lokalt[(objekt, g)] = Tre(np.concatenate(med or [np.zeros((0, 3, 3))]))
        return lokalt[(objekt, g)]

    for d in alle:
        if d["n"] is None:
            d["ao"] = None
            continue
        if d["materiale"] in UTEN_AO:
            d["ao"] = np.ones(len(d["v"]))
            continue
        # Like punkter med lik normal regnes én gang.
        forste, omv = sveis(d["v"], d["n"])
        verdi = np.empty(len(forste))
        hus = d["fil"] == "hus" and d["gruppe"] in ("e1", "e2", "tak")
        for k, i in enumerate(forste):
            p, n = d["v"][i], d["n"][i]
            if d["fil"] == "inne":
                tre, rekkevidde = lokaltre(d["objekt"], d["gruppe"]), INNE_M
            else:
                tre, rekkevidde = ute, UT_M
            a, fri = tre.synlig(p, n, lokale, rekkevidde)
            if d["tosidig"]:
                a, fri = max((a, fri), tre.synlig(p, -n, lokale, rekkevidde))
            if hus and fri < INNELUKKET and d["gruppe"] != "tak":
                # Innsiden av ytterveggene. Vises når taket tas av, og skal da lyses som rommene.
                t2 = lokaltre(d["objekt"], d["gruppe"])
                a = max(t2.synlig(p, n, lokale, INNE_M)[0], t2.synlig(p, -n, lokale, INNE_M)[0])
            verdi[k] = a
        d["ao"] = verdi[omv]
        print(f"  {d['navn']:<52} {len(forste):>6} punkter, lys {d['ao'].min():.2f} til {d['ao'].max():.2f}, snitt {d['ao'].mean():.2f}")


def rydd(d: dict):
    """Slår sammen like hjørner etter bakingen, så filen ikke blir større enn nødvendig."""
    if d["ao"] is None:
        return
    ao = np.round(d["ao"] * (TRINN - 1)) / (TRINN - 1)
    forste, omv = sveis(d["v"], ao)
    d["v"], d["ao"], d["f"] = d["v"][forste], ao[forste], omv[d["f"]]


def main() -> int:
    ap = argparse.ArgumentParser(description="Bak omgivelseslys inn i GLB-filene, per hjørne")
    for navn, hjelp in (("hus", "geitevikja.glb før komprimering"), ("inne", "interiøret"), ("omgivelser", "omgivelsene")):
        ap.add_argument("--" + navn, nargs=2, type=Path, metavar=("INN", "UT"), help=hjelp)
    a = ap.parse_args()
    valgt = {k: v for k, v in (("hus", a.hus), ("inne", a.inne), ("omgivelser", a.omgivelser)) if v}
    if not valgt:
        ap.error("oppgi minst én fil")
    filer = {}
    for fil, (inn, _) in valgt.items():
        filer[fil] = les_glb(inn)
        for d in filer[fil]:
            d["fil"] = fil
        forbered(filer[fil], MAKS_KANT_M[fil])
    bak(filer)
    for fil, (_, ut) in valgt.items():
        for d in filer[fil]:
            rydd(d)
        skriv_glb(filer[fil], ut)
        print(f"Skrev {ut} ({ut.stat().st_size / 1024:.0f} kB, {sum(len(d['f']) for d in filer[fil])} trekanter, "
              f"{sum(len(d['v']) for d in filer[fil])} hjørner)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
