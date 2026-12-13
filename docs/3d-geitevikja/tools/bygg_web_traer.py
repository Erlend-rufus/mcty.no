#!/usr/bin/env python3
"""
Lager det 3D-viseren i nettleseren trenger for å tegne trær og kratt (fase C).

Leser  docs/3d-geitevikja/data/traer.json        trær og kratt funnet i laserdataene (fase A)
       assets/3d/bibliotek/traer/*.glb, traer.json  tremodellene (fase B)
Skriver assets/3d/geitevikja-traer.json           ett tre per rad, med treslag, høyde og bredde
        assets/3d/geitevikja-traer-fjern.webp     kryssplanbildene til alle treslagene i ett bilde
        assets/3d/geitevikja-lavvekst.webp        lyngtuer og gresstuer til bakken nær kameraet (fase D)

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
import math
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROT = Path(__file__).resolve().parents[3]
DATA = ROT / "docs/3d-geitevikja/data/traer.json"
BIB = ROT / "assets/3d/bibliotek/traer"
UT_JSON = ROT / "assets/3d/geitevikja-traer.json"
UT_ATLAS = ROT / "assets/3d/geitevikja-traer-fjern.webp"
SCENE = ROT / "docs/3d-geitevikja/data/treslag-scene.json"
UT_LAV = ROT / "assets/3d/geitevikja-lavvekst.webp"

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


# Lav vegetasjon nær kameraet (fase D): små kort med lyng og gress, se assets/3d/viser-lavvekst.js.
# Illustrasjon: plasseringen regnes i viseren fra terrengkartet, ikke fra målte planter.
LAV_RUTE = 128            # piksler per bilde. Fire bilder side om side
LAV_FRO = 20261213
LAV_LYNG_TOPP = 0.82      # så mye av lyngbildet som brukes, regnet fra toppen. Resten er bare stilker
# Gresstuene tegnes med samme strå som i Blender-scenen (lag_gress i tools/scene/vegetasjon.py):
# antall strå, radius, lengde fra og til, bøy og bredde, alt ved 1 m høy tue. Fargene er de samme.
LAV_GRESS = ((54, 0.22, (0.55, 1.0), 0.55, 0.020), (70, 0.34, (0.35, 0.8), 0.9, 0.024))
LAV_GRESS_BREDDE = 1.5    # bildets bredde i meter ved 1 m høy tue
LAV_GRONN = ((0.0, (96, 106, 52)), (0.4, (128, 120, 62)), (0.75, (152, 130, 74)), (1.0, (166, 140, 84)))
LAV_TIPP, LAV_ROT = (178, 152, 98), (58, 52, 30)


def gresstue(variant, rng, px):
    """En gresstue sett fra siden, som RGBA. Stråene tegnes bakfra og fram i fire ganger oppløsningen."""
    n_blad, radius, lengde, boy, bredde = LAV_GRESS[variant]
    S = 4
    skala = 2          # tegneflaten er dobbelt så stor som det ferdige bildet, og beskjæres til tua etterpå
    B, H = px * S * skala, px * S * skala
    bilde = Image.new("RGBA", (B, H), (0, 0, 0, 0))
    tegn = ImageDraw.Draw(bilde)
    m_per_px = LAV_GRESS_BREDDE / B

    def rampe(u):
        for (t0, c0), (t1, c1) in zip(LAV_GRONN, LAV_GRONN[1:]):
            if u <= t1:
                k = (u - t0) / (t1 - t0)
                return np.array(c0) * (1 - k) + np.array(c1) * k
        return np.array(LAV_GRONN[-1][1], float)

    blad = []
    for _ in range(n_blad):
        vink, r0 = rng.uniform(0, 2 * math.pi), radius * math.sqrt(rng.random())
        fot = np.array([r0 * math.cos(vink), r0 * math.sin(vink), 0.0])
        ret = vink + rng.normal(0, 0.9)
        ut = np.array([math.cos(ret), math.sin(ret), 0.0])
        L, b, br = rng.uniform(*lengde), boy * rng.uniform(0.4, 1.3), bredde * rng.uniform(0.7, 1.3)
        blad.append((fot[1], fot, ut, L, b, br, rampe(rng.random())))
    for _, fot, ut, L, b, br, gronn in sorted(blad, key=lambda r: -r[0]):          # bakerste først
        seg = 6
        pkt = []
        for k in range(seg + 1):
            t = k / seg
            a = b * t * 1.2
            p = fot + ut * (L * (1 - math.cos(a)) / max(b * 1.2, 1e-3)) + np.array([0, 0, L * math.sin(a) / max(b * 1.2, 1e-3)])
            pkt.append((B / 2 + p[0] / m_per_px, H - p[2] / m_per_px, t))
        dybde = 0.82 + 0.18 * (0.5 - fot[1] / (2 * radius))                      # strå bak i tua er litt mørkere
        for (x0, y0, t0), (x1, y1, t1) in zip(pkt, pkt[1:]):
            t = (t0 + t1) / 2
            c = gronn * (1 - 0.5 * max(0.0, (t - 0.25) / 0.75)) + np.array(LAV_TIPP) * 0.5 * max(0.0, (t - 0.25) / 0.75)
            c = c * min(1.0, t / 0.3) + np.array(LAV_ROT) * (1 - min(1.0, t / 0.3))
            # Strået er minst 1,3 bildepunkt bredt i ferdig størrelse. Tynnere strå forsvinner når bildet forminskes.
            w0, w1 = (max(br * (1 - 0.85 * tt) / m_per_px, 1.3 * S * skala * (1 - 0.5 * tt)) / 2 for tt in (t0, t1))
            tegn.polygon([(x0 - w0, y0), (x0 + w0, y0), (x1 + w1, y1), (x1 - w1, y1)], fill=tuple(int(v) for v in np.clip(c * dybde, 0, 255)) + (255,))
    # Bildet beskjæres til tua, så bildepunktene brukes på stråene. Bredde og høyde i meter følger med.
    v, o, h_, n = bilde.getbbox()
    v, h_ = max(v - S, 0), min(h_ + S, B)
    o = max(o - S, 0)
    return bilde.crop((v, o, h_, H)).resize((px, px), Image.LANCZOS), (h_ - v) * m_per_px, (H - o) * m_per_px


def lag_lavvekst():
    """Fire bilder side om side: to gresstuer og to lyngtuer. Returnerer det viseren trenger for å bruke dem."""
    rng = np.random.default_rng(LAV_FRO)
    lyng = atlasbilde("lyng")
    b, h = lyng.size
    halv = lyng.crop((0, h // 2, b, h))
    lb, lh = kryssplan("lyng")
    ruter, bilder = [], []
    for variant in (0, 1):
        bilde, bredde, hoyde = gresstue(variant, rng, LAV_RUTE)
        bilder.append(bilde)
        ruter.append({"navn": "gress", "bredde_per_hoyde": round(bredde / hoyde, 3)})
    # Lyngbildene er skåret rett av i sidene. Sidene tones ut, mest øverst, så tua får en rund form og ingen rett kant.
    x = (np.arange(LAV_RUTE) + 0.5) / LAV_RUTE
    opp = 1 - (np.arange(LAV_RUTE) + 0.5) / LAV_RUTE
    kant = np.minimum(x, 1 - x)[None, :] / (0.03 + 0.2 * opp[:, None])
    ujevn = 0.75 + 0.5 * rng.random((LAV_RUTE // 8, LAV_RUTE // 8)).repeat(8, 0).repeat(8, 1)
    form = np.clip(kant * ujevn, 0, 1)
    for k in (0, 1):
        bit = halv.crop((k * b // 2, 0, (k + 1) * b // 2, int(round(h // 2 * LAV_LYNG_TOPP)))).resize((LAV_RUTE, LAV_RUTE), Image.LANCZOS)
        r_, g_, b_, a_ = bit.split()
        a_ = Image.fromarray(np.clip(np.asarray(a_) * form, 0, 255).astype(np.uint8))
        bilder.append(Image.merge("RGBA", (r_, g_, b_, a_)))
        ruter.append({"navn": "lyng", "bredde_per_hoyde": round(2 * lb / (lh * LAV_LYNG_TOPP), 3)})
    felles = Image.new("RGBA", (LAV_RUTE * len(bilder), LAV_RUTE), (0, 0, 0, 0))
    for i, bilde in enumerate(bilder):
        # Snittfargen der bildet dekker, i lineært lys. Viseren deler på den og ganger med bakkens farge.
        a = np.asarray(bilde).astype(np.float64) / 255
        dekker = a[..., 3] > 0.5
        srgb = a[..., :3][dekker]
        lin = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)
        ruter[i]["snitt_lin"] = [round(float(v), 4) for v in lin.mean(0)]
        ruter[i]["dekning"] = round(float(dekker.mean()), 3)
        r_, g_, b_, a_ = fyll_farge(bilde).split()
        felles.paste(Image.merge("RGBA", (r_, g_, b_, a_.point(lambda v: min(255, int(v * 1.3))))), (i * LAV_RUTE, 0))
    felles.save(UT_LAV, "WEBP", quality=80, alpha_quality=85, method=6, exact=True)
    return {"_merknad": "Lyngtuer og gresstuer til bakken nær kameraet. Illustrasjon: plasseringen regnes i viseren fra "
                        "terrengkartet, ikke fra målte planter. Bildene ligger side om side i fila.",
            "fil": UT_LAV.name, "ruter": ruter}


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
        "lavvekst": lag_lavvekst(),
    }
    UT_JSON.write_text(json.dumps(ut, ensure_ascii=False, separators=(",", ":")) + "\n")
    print("trær", len(traer) // 8, "kratt", len(kratt) // 7, antall, "utelatt", utelatt, "treslag fra", "scenen" if scene else "reserveregelen")
    print(UT_JSON.name, UT_JSON.stat().st_size, "byte;", UT_ATLAS.name, UT_ATLAS.stat().st_size, "byte;", UT_LAV.name, UT_LAV.stat().st_size, "byte")


if __name__ == "__main__":
    sys.exit(main())
