#!/usr/bin/env python3
"""
Lager det 3D-viseren i nettleseren trenger for å tegne trær og kratt (fase C).

Leser  docs/3d-geitevikja/data/traer.json        trær og kratt funnet i laserdataene (fase A)
       assets/3d/bibliotek/traer/*.glb, traer.json  tremodellene (fase B)
Skriver assets/3d/geitevikja-traer.json           ett tre per rad, med treslag, høyde og bredde
        assets/3d/geitevikja-traer-fjern.webp     kryssplanbildene til alle treslagene i ett bilde

       docs/3d-geitevikja/data/treslag-scene.json  treslag per tre fra Blender-scenen (fase C)

Hvorfor en egen fil: /docs/ er sperret på nettstedet (netlify.toml), og viseren skal ikke
gjette treslag selv. Treslaget står i fila. Det er en tolkning, ikke en måling:
laserdataene sier hvor trærne står og hvor høye og brede de er, ikke hvilket treslag det er.

Treslaget følger den kanoniske Blender-scenen, så nettleseren og rendringene viser samme
treslag på samme sted. Regelen er velg_art() i tools/scene/vegetasjon.py, med frøet i
tools/scene/felles.py. Den bruker scenens egne terrengkart, så resultatet hentes ut av den
ferdige scenen med tools/eksporter_treslag.py og leses herfra, i stedet for å regne det ut
en gang til. Fra tabellen brukes treslag, dreining og forholdet mellom bredde og høyde.
For kratt brukes også plassen i ruta og høyden. Trær og krattruter som scenen har utelatt
(sperret flate eller i sjøkanten), utelates også her. Finnes ikke tabellen, brukes
reserveregelen i treslag() og krattslag() under, og utfila merkes med det.

Bruk, fra repo-roten:  python3 docs/3d-geitevikja/tools/bygg_web_traer.py
Etter at scenen er bygget på nytt: kjør tools/eksporter_treslag.py først.
Krever Pillow og numpy.
"""
import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROT = Path(__file__).resolve().parents[3]
DATA = ROT / "docs/3d-geitevikja/data/traer.json"
BIB = ROT / "assets/3d/bibliotek/traer"
UT_JSON = ROT / "assets/3d/geitevikja-traer.json"
UT_ATLAS = ROT / "assets/3d/geitevikja-traer-fjern.webp"
SCENE = ROT / "docs/3d-geitevikja/data/treslag-scene.json"

ARTER = ["furu", "gran", "bjork", "einer", "kratt", "lyng"]
FJERN = ARTER[:5]  # lyngtuer tegnes bare nær kameraet og har ikke kryssplan i fellesbildet
FRO = 4          # frøet til reserveregelen (samme som testscenen i fase B brukte)
RUTE = 160       # piksler per kryssplanbilde i fellesbildet. Brukes bare langt unna


def u01(ost, nord, salt=0):
    """Tall i [0, 1) som bare avhenger av posisjonen (desimeter), frøet og saltet.

    Heltallsregning i 32 bit, så samme tall kan regnes ut i Python, JavaScript og Blender.
    """
    a = int(round(ost * 10)) & 0xFFFFFFFF
    b = int(round(nord * 10)) & 0xFFFFFFFF
    h = ((a * 73856093) ^ (b * 19349663) ^ ((FRO + salt * 101) * 83492791)) & 0xFFFFFFFF
    h = (h + 0x6D2B79F5) & 0xFFFFFFFF
    t = ((h ^ (h >> 15)) * (h | 1)) & 0xFFFFFFFF
    t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF)) & 0xFFFFFFFF
    return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296.0


def treslag(type_, hoyde, ost, nord):
    """Reserveregel, brukes bare når tabellen fra Blender-scenen mangler.

    Treslag for ett tre. type_: 0 usikker, 1 bartre, 2 løvtre (fra kroneformen i fase A).

    Bartre og løvtre følger tolkningen fra fase A. Usikre trær fordeles etter høyde:
    lave trær blir mest bjørk og furu, middels høye mest furu og bjørk, og de høyeste
    mest gran, fordi furu og bjørk sjelden blir over 16 m ved kysten her. Einer og
    buskmodellen brukes bare på de laveste: modellene er busker og ser feil ut som trær.
    """
    u = u01(ost, nord, 1)
    if type_ == 2:
        return "bjork" if hoyde < 14 else "furu"
    if type_ == 1:
        if hoyde >= 16:
            return "gran" if u < 0.75 else "furu"
        return "gran" if u < 0.20 else "furu"
    if hoyde < 3.5:
        return "bjork" if u < 0.40 else "furu" if u < 0.75 else "einer" if u < 0.90 else "kratt"
    if hoyde < 5:
        return "bjork" if u < 0.50 else "furu"
    if hoyde < 12:
        return "furu" if u < 0.55 else "bjork" if u < 0.88 else "gran"
    if hoyde < 16:
        return "furu" if u < 0.55 else "gran" if u < 0.90 else "bjork"
    return "gran" if u < 0.70 else "furu"


def krattslag(hoyde, ost, nord):
    """Reserveregel, brukes bare når tabellen fra Blender-scenen mangler.

    Hva som tegnes i en krattrute (vegetasjon på 2 til 5 m som ikke er enkelttrær).

    Slik vegetasjon er her mest ungskog og kratt: bjørk, furu, einer og busker. De høyeste
    rutene tegnes som unge trær, de laveste også som einer og busker.
    """
    u = u01(ost, nord, 3)
    if hoyde >= 3:
        return "bjork" if u < 0.60 else "furu" if u < 0.90 else "gran"
    return "bjork" if u < 0.35 else "furu" if u < 0.55 else "kratt" if u < 0.85 else "einer"


def les_glb(sti):
    b = sti.read_bytes()
    lengde = struct.unpack_from("<I", b, 12)[0]
    j = json.loads(b[20:20 + lengde])
    bin_ = b[20 + lengde + 8:]
    return j, bin_


def atlasbilde(art):
    j, bin_ = les_glb(BIB / f"{art}.glb")
    v = j["bufferViews"][j["images"][0]["bufferView"]]
    start = v.get("byteOffset", 0)
    return Image.open(io.BytesIO(bin_[start:start + v["byteLength"]])).convert("RGBA")


def kryssplan(art):
    """Halv bredde og høyde på kryssplanet (LOD2) i modellfila, i meter ved 1 m trehøyde."""
    j, bin_ = les_glb(BIB / f"{art}.glb")
    node = next(n for n in j["nodes"] if n.get("name") == f"{art}_LOD2")
    acc = j["accessors"][j["meshes"][node["mesh"]]["primitives"][0]["attributes"]["POSITION"]]
    return round(acc["max"][0], 4), round(acc["max"][1], 4)


def fyll_farge(rgba, runder=24):
    """Fyller fargen utover i de gjennomsiktige pikslene, så små trær langt unna ikke får mørk kant."""
    a = np.asarray(rgba).astype(np.float32)
    farge, alfa = a[..., :3].copy(), a[..., 3] / 255.0
    kjent = alfa > 0.5
    farge[~kjent] = 0
    for _ in range(runder):
        if kjent.all():
            break
        sum_f = np.zeros_like(farge)
        sum_k = np.zeros(kjent.shape, np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            sum_f += np.roll(np.roll(farge * kjent[..., None], dy, 0), dx, 1)
            sum_k += np.roll(np.roll(kjent.astype(np.float32), dy, 0), dx, 1)
        ny = (~kjent) & (sum_k > 0)
        farge[ny] = sum_f[ny] / sum_k[ny][:, None]
        kjent = kjent | ny
    if not kjent.all():
        farge[~kjent] = farge[kjent].mean(0)
    ut = np.dstack([farge, a[..., 3]])
    return Image.fromarray(np.clip(ut, 0, 255).astype(np.uint8), "RGBA")


def lag_atlas():
    """Kryssplanbildene (nedre halvdel av hvert atlas) samlet: én rad per treslag, to bilder per rad."""
    felles = Image.new("RGBA", (RUTE * 4, RUTE * 3), (0, 0, 0, 0))
    uv = {}
    for i, art in enumerate(FJERN):
        bilde = atlasbilde(art)
        b, h = bilde.size
        halv = bilde.crop((0, h // 2, b, h))                       # to kvadratiske bilder side om side
        halv = fyll_farge(halv).resize((RUTE * 2, RUTE), Image.LANCZOS)
        # Små trær mister tynne greiner når bildet forminskes. Dekningen økes litt for å holde på kronen.
        r_, g_, b_, a_ = halv.split()
        halv = Image.merge("RGBA", (r_, g_, b_, a_.point(lambda v: min(255, int(v * 1.5)))))
        x0, y0 = (i % 2) * RUTE * 2, (i // 2) * RUTE
        felles.paste(halv, (x0, y0))
        B, H = felles.size
        # [u0, v0, u1, v1] for hvert av de to bildene, med v = 0 øverst slik glTF og three.js har det
        uv[art] = [[round((x0 + k * RUTE + 0.5) / B, 5), round((y0 + 0.5) / H, 5),
                    round((x0 + (k + 1) * RUTE - 0.5) / B, 5), round((y0 + RUTE - 0.5) / H, 5)] for k in (0, 1)]
    felles.save(UT_ATLAS, "WEBP", quality=74, alpha_quality=80, method=6, exact=True)
    return uv


def main():
    d = json.loads(DATA.read_text())
    bib = json.loads((BIB / "traer.json").read_text())
    kol = {n: i for i, n in enumerate(d["traer"]["kolonner"])}
    kk = {n: i for i, n in enumerate(d["kratt"]["kolonner"])}

    def bredde(art, radius, hoyde):
        """Vannrett skala. Kronen skal få den målte radien, men treet skal ikke bli unaturlig bredt eller smalt."""
        maalt = radius / bib[art]["kroneradius_ved_1m"]
        return float(np.clip(maalt, 0.75 * hoyde, 1.45 * hoyde))

    # Tabellen fra Blender-scenen: {rad: (art, x, z, hoyde, bredde, rot)} for trær og for kratt
    scene = json.loads(SCENE.read_text()) if SCENE.exists() else None
    fra_scene = {"traer": {}, "kratt": {}}
    if scene:
        assert scene["arter"] == ARTER and scene["kolonner"] == ["rad", "art", "x", "z", "hoyde", "bredde", "rot"]
        for slag in fra_scene:
            flat = scene[slag]
            fra_scene[slag] = {int(flat[i]): flat[i + 1:i + 7] for i in range(0, len(flat), 7)}

    traer, antall, utelatt = [], {a: 0 for a in ARTER}, {"traer": 0, "kratt": 0}
    for nr, r in enumerate(d["traer"]["rader"]):
        ost, nord, h, typ = r[kol["ost"]], r[kol["nord"]], r[kol["hoyde"]], int(r[kol["type"]])
        if scene:
            if nr not in fra_scene["traer"]:
                utelatt["traer"] += 1
                continue
            a_nr, sx, sz, sh, sb, rot = fra_scene["traer"][nr]
            assert abs(sx - r[kol["x"]]) < 0.02 and abs(sz - r[kol["z"]]) < 0.02, f"rad {nr} står et annet sted i scenen"
            art = ARTER[int(a_nr)]
            # Høyden er den målte. Forholdet mellom bredde og høyde er scenens, så kronen får samme form.
            b = h * sb / sh
        else:
            art = treslag(typ, h, ost, nord)
            b, rot = bredde(art, r[kol["radius"]], h), int(u01(ost, nord, 2) * 360)
        antall[art] += 1
        traer += [round(r[kol["x"]], 2), round(r[kol["z"]], 2), round(r[kol["y_bakke"]], 2), round(h, 1),
                  round(b, 1), ARTER.index(art), int(rot), typ]
    kratt = []
    for nr, r in enumerate(d["kratt"]["rader"]):
        ost, nord, h, dekning = r[kk["ost"]], r[kk["nord"]], r[kk["hoyde"]], r[kk["dekning"]]
        if scene:
            if nr not in fra_scene["kratt"]:
                utelatt["kratt"] += 1
                continue
            a_nr, x, z, h, b, rot = fra_scene["kratt"][nr]
            assert abs(x - r[kk["x"]]) < 0.7 and abs(z - r[kk["z"]]) < 0.7, f"krattrute {nr} står et annet sted i scenen"
            art = ARTER[int(a_nr)]
        else:
            art = krattslag(h, ost, nord)
            # Punktene ligger i et rutenett på 2 m. De flyttes inntil 0,6 m, så rutenettet ikke synes.
            x, z = r[kk["x"]] + (u01(ost, nord, 4) - 0.5) * 1.2, r[kk["z"]] + (u01(ost, nord, 5) - 0.5) * 1.2
            radius = 1.35 * np.sqrt(dekning) * (0.85 + 0.3 * u01(ost, nord, 6))
            b, rot = bredde(art, radius, h), int(u01(ost, nord, 2) * 360)
        antall[art] += 1
        kratt += [round(x, 2), round(z, 2), round(r[kk["y_bakke"]], 2), round(h, 1), round(b, 1), ARTER.index(art), int(rot)]
    uv = lag_atlas()
    ut = {
        "_merknad": "Skrevet av docs/3d-geitevikja/tools/bygg_web_traer.py fra docs/3d-geitevikja/data/traer.json. "
                    "Plassering, høyde og kronebredde er fra Kartverkets laserdata. Treslaget (art) er en tolkning: "
                    "det følger den kanoniske Blender-scenen (velg_art i tools/scene/vegetasjon.py), se treslag_fra. "
                    "x øst, z sør, y kote for bakken, alt i meter som i GLB-filene. "
                    "hoyde er treets høyde, bredde er vannrett skala på tremodellen (1 m høy i fila), rot er grader. "
                    "type er tolkningen av kroneformen fra fase A: 0 usikker, 1 bartre, 2 løvtre.",
        "kilde": d.get("kilde"),
        "treslag_fra": ({"kilde": "Blender-scenen, docs/3d-geitevikja/data/treslag-scene.json", **scene["scene"], "utelatt": utelatt}
                        if scene else {"kilde": "reserveregelen i bygg_web_traer.py", "fro": FRO}),
        "arter": ARTER,
        "bibliotek": {a: {"fil": bib[a]["fil"], "navn": bib[a]["navn"],
                          "fjern": dict(zip(("halvbredde", "hoyde"), kryssplan(a))), "fjern_uv": uv.get(a)} for a in ARTER},
        "fjernatlas": UT_ATLAS.name,
        "traer": {"kolonner": ["x", "z", "y", "hoyde", "bredde", "art", "rot", "type"], "rader": traer},
        "kratt": {"kolonner": ["x", "z", "y", "hoyde", "bredde", "art", "rot"], "rader": kratt},
        "antall": antall,
    }
    UT_JSON.write_text(json.dumps(ut, ensure_ascii=False, separators=(",", ":")) + "\n")
    print("trær", len(traer) // 8, "kratt", len(kratt) // 7, antall, "utelatt", utelatt, "treslag fra", "scenen" if scene else "reserveregelen")
    print(UT_JSON.name, UT_JSON.stat().st_size, "byte;", UT_ATLAS.name, UT_ATLAS.stat().st_size, "byte")


if __name__ == "__main__":
    sys.exit(main())
