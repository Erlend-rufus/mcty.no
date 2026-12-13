#!/usr/bin/env python3
"""
Bygger omgivelsene til webviseren: terrenget rundt tomta, sjøflaten på kote 0, og
bygg og vegetasjon som enkle volumer der de står i Kartverkets overflatemodell.

Leser rutenettene fra hent_omgivelser.py (DOM og DTM, 1 m) og hent_hoyde.py (terreng
og sjøbunn ut til 3 km), og tomtas eget terreng fra bygg_modell.py. Skriver en GLB i
samme koordinatsystem som geitevikja.glb, og en JSON med volumene og målte kontroller.

Bruk:
    pip install numpy scipy trimesh matplotlib mapbox_earcut shapely pillow
    python3 bygg_omgivelser.py ../../../data/geitevikja.modell.json --data ../data -o /tmp/omg.glb
    npx @gltf-transform/cli@4.5.1 draco /tmp/omg.glb ../../../assets/3d/geitevikja-omgivelser.glb

Ingenting her er tegnet for hånd. Det som vises er høyder fra laserskanning. Kronetaket
er glattet og byggene har flatt tak på målt høyde, se FASE8-lys-materialer.md. Skillet
mellom bygg og vegetasjon er regnet ut fra hvor plan overflaten er, og er ikke hentet
fra et bygningsregister. Se FASE7-omgivelser.md for metode og svakheter.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

import numpy as np

try:
    import mapbox_earcut
    import trimesh
    from matplotlib.path import Path as Polygon
    from PIL import Image
    from scipy import ndimage as ndi
    from scipy.interpolate import RegularGridInterpolator
    from scipy.spatial import Delaunay
    from shapely import box, unary_union
    from shapely.geometry import LineString, Polygon as Flate
except ImportError as e:
    sys.exit(f"Mangler bibliotek ({e.name}). Installer med: pip install numpy scipy trimesh matplotlib mapbox_earcut shapely pillow")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bygg_modell  # noqa: E402

# Terskler. Alle er valg, ikke målinger, og står forklart i FASE7-omgivelser.md.
MIN_HOYDE_M = 2.0          # lavere enn dette over terreng vises ikke (biler, gjerder, hekker)
PLAN_RMS_M = 0.20          # avvik fra et plan over 3 x 3 m. Tak ligger under, trekroner over
MAX_TAKFALL = 1.3          # stigning. Brattere flater regnes ikke som tak
MIN_BYGG_M2 = 20           # mindre plane flater vises som vegetasjon
MIN_PLANANDEL = 0.35       # andel av fotavtrykket som må være plant for å kalles bygg
MIN_VEG_M2 = 6
SJO_UNDER_M = 0.3          # terrengmodellen ligger på 0,0 til 0,1 over sjø
MIN_SJO_M2 = 500
SJOBUNN_MAKS = -0.5        # sjøbunnen legges minst så dypt, så havflaten ikke flimrer mot den
OVERGANG_M = 12.0          # overgang fra tomtas eget terreng til høydemodellen, som i render_film.py
TETT_UT_TIL_M = 90         # 2 m mellom terrengpunktene så langt fra tomteutsnittet, 4 m utenfor
VEG_GLATT_M = 2.5          # kronetaket glattes over denne avstanden, så enkelttopper ikke står som spisser
VEG_KANT_M = 3.0           # kanten av kronetaket rundes av over denne avstanden
FARGER = {                 # arbeidsfarger for filen alene. Viseren setter sine egne, se assets/3d/viser-lys.js
    "sjo": [0.16, 0.27, 0.33],
    "vegetasjon": [0.33, 0.40, 0.29],
    "nabobygg": [0.66, 0.65, 0.62],
}
# Fjerde ledd i nodenavnet er delen i kildelaget, se "kilder.deler" i modelldataene.
KILDEDEL = {"terreng": "omland", "fjernterreng": "omland", "sjo": "sjo", "vegetasjon": "vegetasjon", "nabobygg": "nabobygg"}


def les_raster(mappe: Path):
    meta = json.loads((mappe / "omgivelser.json").read_text(encoding="utf-8"))
    les = lambda fil: (np.array(Image.open(mappe / fil)).astype(np.float64) - meta["null_cm"])[::-1] / 100   # rad 0 lengst sør
    return meta, les(meta["dtm"]), les(meta["dom"])


def planavvik(z: np.ndarray):
    """RMS-avvik fra beste plan i hvert 3 x 3-vindu, og planets stigning."""
    k = np.ones((3, 3)) / 9
    kx = np.array([[-1, 0, 1]] * 3) / 6.0
    snitt = ndi.correlate(z, k, mode="nearest")
    bx = ndi.correlate(z, kx, mode="nearest")
    by = ndi.correlate(z, kx.T, mode="nearest")
    var = ndi.correlate(z * z, k, mode="nearest") - snitt ** 2 - (bx ** 2 + by ** 2) * (2 / 3)
    return np.sqrt(np.clip(var, 0, None)), np.hypot(bx, by)


def hjorner(ruter: np.ndarray) -> np.ndarray:
    """Verdi i rutehjørnene: snittet av rutene som møtes der."""
    p = np.pad(ruter, 1, mode="edge")
    return (p[:-1, :-1] + p[:-1, 1:] + p[1:, :-1] + p[1:, 1:]) / 4


def avstand_utenfor(e, n, r):
    """Avstand fra punkt til rektangelet r = (e0, n0, e1, n1). Null innenfor."""
    return np.hypot(np.maximum(np.maximum(r[0] - e, e - r[2]), 0), np.maximum(np.maximum(r[1] - n, n - r[3]), 0))


def glatt(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def skriv_glb(deler: list[dict], sti: Path):
    """Skriver en enkel GLB: posisjoner, indekser og eventuelt hjørnefarger. Uten normaler, viseren regner dem ut."""
    bin_, visninger, aksessorer, nett, noder, materialer = bytearray(), [], [], [], [], []

    def legg(data: np.ndarray, mal: int | None, typ: str, komponent: int, minmaks: bool = False):
        while len(bin_) % 4:
            bin_.append(0)
        v = {"buffer": 0, "byteOffset": len(bin_), "byteLength": data.nbytes}
        if mal:
            v["target"] = mal
        bin_.extend(data.tobytes())
        visninger.append(v)
        a = {"bufferView": len(visninger) - 1, "componentType": komponent, "count": len(data), "type": typ}
        if minmaks:
            a["min"], a["max"] = data.min(axis=0).tolist(), data.max(axis=0).tolist()
        aksessorer.append(a)
        return len(aksessorer) - 1

    for d in deler:
        v, f = d["v"].astype(np.float32), d["f"].astype(np.uint32)
        prim = {"attributes": {"POSITION": legg(v, 34962, "VEC3", 5126, True)}, "indices": legg(f.reshape(-1), 34963, "SCALAR", 5125),
                "material": len(materialer)}
        if d.get("farger") is not None:
            prim["attributes"]["COLOR_0"] = legg(d["farger"].astype(np.float32), 34962, "VEC3", 5126)
        materialer.append({"name": d["materiale"], "doubleSided": True,
                           "pbrMetallicRoughness": {"baseColorFactor": [*d["farge"], 1.0], "metallicFactor": 0.0,
                                                    "roughnessFactor": d.get("ruhet", 0.95)}})
        nett.append({"name": d["navn"], "primitives": [prim]})
        noder.append({"name": d["navn"], "mesh": len(nett) - 1})
    while len(bin_) % 4:
        bin_.append(0)
    gltf = {"asset": {"version": "2.0", "generator": "bygg_omgivelser.py"}, "scene": 0,
            "scenes": [{"nodes": list(range(len(noder)))}], "nodes": noder, "meshes": nett, "materials": materialer,
            "accessors": aksessorer, "bufferViews": visninger, "buffers": [{"byteLength": len(bin_)}]}
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    sti.parent.mkdir(parents=True, exist_ok=True)
    sti.write_bytes(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(bin_)) + struct.pack("<II", len(js), 0x4E4F534A) + js
                    + struct.pack("<II", len(bin_), 0x004E4942) + bytes(bin_))


def rydd(v: np.ndarray, f: np.ndarray, *ekstra):
    """Fjerner hjørner som ingen flate bruker."""
    brukt = np.unique(f)
    ny = np.full(len(v), -1)
    ny[brukt] = np.arange(len(brukt))
    return (v[brukt], ny[f], *[x[brukt] for x in ekstra])


def nullkryss(v: np.ndarray, f: np.ndarray) -> list:
    """Linjestykkene der et trekantnett krysser kote 0. v er (øst, nord, kote)."""
    ut = []
    for t in v[f]:
        under = t[:, 2] < 0
        if under.all() or not under.any():
            continue
        p = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            if under[a] != under[b]:
                s = t[a, 2] / (t[a, 2] - t[b, 2])
                p.append(t[a, :2] + s * (t[b, :2] - t[a, :2]))
        if len(p) == 2 and np.hypot(*(p[0] - p[1])) > 1e-6:
            ut.append(LineString(p))
    return ut


def adressekontroll(modell: dict, bygg: list, utsnitt: tuple) -> dict:
    """Uavhengig kontroll: offisielle adressepunkter ligger som regel på eller ved et bygg."""
    import urllib.parse
    import urllib.request
    from shapely.geometry import Point
    ce, cn = (utsnitt[0] + utsnitt[2]) / 2, (utsnitt[1] + utsnitt[3]) / 2
    epsg = modell["tomt"]["koordinatsystem"].split(":")[1]
    q = urllib.parse.urlencode({"lat": cn, "lon": ce, "koordsys": epsg, "utkoordsys": epsg,
                                "radius": int((utsnitt[2] - utsnitt[0]) * 0.71) + 1, "treffPerSide": 500, "side": 0})
    with urllib.request.urlopen(f"https://ws.geonorge.no/adresser/v1/punktsok?{q}", timeout=60) as svar:
        d = json.load(svar)
    pkt = {(round(x["representasjonspunkt"]["lon"], 1), round(x["representasjonspunkt"]["lat"], 1)) for x in d["adresser"]}
    # Hold en rand på 15 m fri, så bygg som er kuttet av utsnittet ikke teller.
    pkt = [Point(p) for p in pkt if utsnitt[0] + 15 < p[0] < utsnitt[2] - 15 and utsnitt[1] + 15 < p[1] < utsnitt[3] - 15]
    flater = [Flate(b["fotavtrykk"]) for b in bygg]
    avst = sorted(min(f.distance(p) for f in flater) for p in pkt)
    store = [f for b, f in zip(bygg, flater) if b["areal_m2"] >= 60 and all(utsnitt[0] + 15 < x < utsnitt[2] - 15 and utsnitt[1] + 15 < y < utsnitt[3] - 15 for x, y in b["fotavtrykk"])]
    return {"adressepunkter_i_utsnittet": len(pkt),
            "pa_eller_innen_3m_fra_et_bygg": sum(x <= 3 for x in avst), "innen_10m": sum(x <= 10 for x in avst),
            "lengste_avstand_m": round(avst[-1], 1) if avst else None,
            "bygg_over_60m2": len(store), "av_dem_med_adressepunkt_innen_5m": sum(any(f.distance(p) <= 5 for p in pkt) for f in store)}


def main() -> int:
    ap = argparse.ArgumentParser(description="Bygg omgivelsene til webviseren fra Kartverkets høydedata")
    ap.add_argument("modell", type=Path)
    ap.add_argument("--data", type=Path, required=True, help="mappen med omgivelser.json, PNG-filene og hoyde.json")
    ap.add_argument("-o", "--ut", type=Path, required=True, help="GLB-fil, før Draco-komprimering")
    ap.add_argument("--adresser", action="store_true", help="kontroller byggene mot adressepunktene i Kartverkets adresse-API (krever nett)")
    ap.add_argument("--kart", type=Path, help="skriv et kontrollkart (PNG) over klassifiseringen")
    a = ap.parse_args()
    modell = json.loads(a.modell.read_text(encoding="utf-8"))
    meta, dtm, dom = les_raster(a.data)
    hd = json.loads((a.data / "hoyde.json").read_text(encoding="utf-8"))
    vest, sor, side = meta["vest"], meta["sor"], meta["side_m"]
    ost, nord = vest + side, sor + side
    N, E = np.meshgrid(sor + 0.5 + np.arange(side), vest + 0.5 + np.arange(side), indexing="ij")   # rutesentre
    kontroll: dict = {}

    # ----- Tomtas eget terreng, slik det står i geitevikja.glb -----
    tt = bygg_modell.terreng(modell)
    te, tn = np.unique(tt["p"][:, 0]), np.unique(tt["p"][:, 1])
    tz = tt["ny"].reshape(len(tn), len(te))
    tomt_z = RegularGridInterpolator((tn, te), tz)
    rekt = (te[0], tn[0], te[-1], tn[-1])                              # utsnittet i geitevikja.glb
    grense = np.array(modell["tomt"]["grense"])
    tomteflate = Flate(grense)

    # ----- Sjø -----
    merke, antall = ndi.label(dtm < SJO_UNDER_M)
    areal = ndi.sum(np.ones_like(dtm), merke, np.arange(1, antall + 1))
    sjo = np.isin(merke, 1 + np.flatnonzero(areal >= MIN_SJO_M2))
    fin = next(g for g in hd["rutenett"] if g["steg_m"] == 5)
    akse = lambda g, c: c - g["halv_m"] + g["steg_m"] * np.arange(len(g["z_dm"]))
    dyp = RegularGridInterpolator((akse(fin, hd["senter_utm"][1]), akse(fin, hd["senter_utm"][0])), np.array(fin["z_dm"]) / 10)
    bakke = np.where(sjo, np.minimum(dyp(np.column_stack([N.ravel(), E.ravel()])).reshape(N.shape), SJOBUNN_MAKS), dtm)

    # ----- Overgang mot tomtas terreng, og tomtas terreng innenfor utsnittet -----
    d_ut = avstand_utenfor(E, N, rekt)
    kant = tomt_z(np.column_stack([np.clip(N, rekt[1], rekt[3]).ravel(), np.clip(E, rekt[0], rekt[2]).ravel()])).reshape(N.shape)
    w = glatt(d_ut / OVERGANG_M)
    bakke = kant * (1 - w) + bakke * w                                # innenfor utsnittet er w = 0, altså tomtas terreng

    # ----- Høyde over terreng, og skillet mellom bygg og vegetasjon -----
    over = dom - dtm
    hoy = over >= MIN_HOYDE_M
    rms, fall = planavvik(dom)
    plan = hoy & (rms < PLAN_RMS_M) & (fall < MAX_TAKFALL)
    atte = np.ones((3, 3), bool)
    m, n_ = ndi.label(plan, structure=atte)
    stor = np.isin(m, 1 + np.flatnonzero(ndi.sum(plan, m, np.arange(1, n_ + 1)) >= 10))
    kjerne = ndi.binary_fill_holes(ndi.binary_closing(stor, structure=atte)) & hoy
    kandidat = ndi.binary_dilation(kjerne, structure=atte) & hoy       # takkanten er sjelden plan i 1 m ruter
    m, n_ = ndi.label(kandidat, structure=atte)
    i_tomt = Polygon(grense).contains_points(np.column_stack([E.ravel(), N.ravel()])).reshape(E.shape)
    bygg, byggmaske, forkastet = [], np.zeros_like(hoy), []
    for i in range(1, n_ + 1):
        px = m == i
        andel = float(plan[px].mean())
        if px.sum() < MIN_BYGG_M2 or andel < MIN_PLANANDEL:
            if px.sum() >= MIN_BYGG_M2:
                forkastet.append({"ost": round(float(E[px].mean())), "nord": round(float(N[px].mean())), "areal_m2": int(px.sum()), "planandel": round(andel, 2)})
            continue
        flate = unary_union([box(e - 0.5, n - 0.5, e + 0.5, n + 0.5) for e, n in zip(E[px], N[px])])
        if flate.geom_type == "MultiPolygon":
            flate = max(flate.geoms, key=lambda g: g.area)
        flate = Flate(flate.exterior)
        boks = flate.minimum_rotated_rectangle
        if flate.area / boks.area > 0.85:                             # rektangulært: bruk rektangelet, med samme areal
            from shapely import affinity
            s = (flate.area / boks.area) ** 0.5
            form, omriss = "rektangel", affinity.scale(boks, s, s, origin=boks.centroid)
        else:
            form, omriss = "omriss", flate.simplify(1.0)
        tak = dom[px & plan]
        b = {"form": form, "areal_m2": round(float(px.sum())), "planandel": round(andel, 2),
             "topp_kote": round(float(np.median(tak)), 2), "hoyeste_kote": round(float(dom[px].max()), 2),
             "terreng_kote": [round(float(dtm[px].min()), 2), round(float(dtm[px].max()), 2)],
             "hoyde_over_terreng_m": round(float(np.median(over[px & plan])), 1),
             "fotavtrykk": [[round(x, 2), round(y, 2)] for x, y in list(omriss.exterior.coords)[:-1]],
             "pa_tomta": bool(tomteflate.intersection(omriss).area > 0.2 * omriss.area)}
        b["_omriss"], b["_bunn"], b["_tak"] = omriss, float(bakke[px].min()) - 0.5, px & kjerne
        bygg.append(b)
        byggmaske |= px
    veg = hoy & ~ndi.binary_dilation(byggmaske, structure=atte, iterations=2)
    veg = ndi.binary_opening(veg, structure=np.ones((2, 2), bool))     # fjerner striper på én rute, som luftledninger
    m, n_ = ndi.label(veg, structure=atte)
    veg = np.isin(m, 1 + np.flatnonzero(ndi.sum(veg, m, np.arange(1, n_ + 1)) >= MIN_VEG_M2))

    kontroll["tomta_i_dag"] = {
        "areal_m2": round(tomteflate.area), "over_2m_m2": int((hoy & i_tomt).sum()),
        "vegetasjon_m2": int((veg & i_tomt).sum()), "bygg_ruter_m2": int((byggmaske & i_tomt).sum()),
        "bygg_pa_tomta": sum(b["pa_tomta"] for b in bygg)}
    # Tomta bygges ut. Det som står der i dag vises ikke, så det ikke stikker gjennom de nye husene.
    veg &= ~i_tomt
    bygg = [b for b in bygg if not b["pa_tomta"]]
    kontroll["klassifisering"] = {
        "ruter_over_2m": int(hoy.sum()), "bygg": len(bygg), "bygg_m2": int(byggmaske.sum()), "vegetasjon_m2": int(veg.sum()),
        "utelatt_m2": int((hoy & ~byggmaske & ~veg & ~i_tomt).sum()), "plane_flater_vist_som_vegetasjon": forkastet}

    # ----- Nært terreng: trekantnett med 2 m mellom punktene nær tomta og 4 m lenger ut -----
    bh = hjorner(bakke)                                                # (side + 1) x (side + 1), i rutehjørnene
    bh4 = ndi.uniform_filter(bh, 3, mode="nearest")
    jn, je = np.meshgrid(np.arange(side + 1), np.arange(side + 1), indexing="ij")
    he, hn = vest + je, sor + jn
    hd_ut = avstand_utenfor(he, hn, rekt)
    tett = (je % 2 == 0) & (jn % 2 == 0) & (hd_ut <= TETT_UT_TIL_M) & (hd_ut >= 1.0)
    grov = (je % 4 == 0) & (jn % 4 == 0) & (hd_ut > TETT_UT_TIL_M)
    pkt = [np.column_stack([he[tett], hn[tett], bh[tett]]), np.column_stack([he[grov], hn[grov], bh4[grov]])]
    # Kanten av tomteutsnittet: de samme punktene som i geitevikja.glb, så flatene møtes uten søm.
    ke = np.concatenate([te, np.full(len(tn), te[-1]), te[::-1], np.full(len(tn), te[0])])
    kn = np.concatenate([np.full(len(te), tn[0]), tn, np.full(len(te), tn[-1]), tn[::-1]])
    kantpkt = np.unique(np.column_stack([ke, kn]), axis=0)
    pkt.append(np.column_stack([kantpkt, tomt_z(kantpkt[:, ::-1])]))
    # En stripe en halv meter inn under tomtas terreng, litt lavere, så en hårfin glipe aldri viser bakgrunnen.
    inn = 0.5
    ie = np.clip(kantpkt[:, 0], rekt[0] + inn, rekt[2] - inn)
    in_ = np.clip(kantpkt[:, 1], rekt[1] + inn, rekt[3] - inn)
    innpkt = np.unique(np.column_stack([ie, in_]), axis=0)
    pkt.append(np.column_stack([innpkt, tomt_z(innpkt[:, ::-1]) - 0.08]))
    nv = np.vstack(pkt)
    nf = Delaunay(nv[:, :2]).simplices
    midt = nv[nf][:, :, :2].mean(axis=1)
    nf = nf[~((midt[:, 0] > rekt[0] + inn) & (midt[:, 0] < rekt[2] - inn) & (midt[:, 1] > rekt[1] + inn) & (midt[:, 1] < rekt[3] - inn))]
    # Samme farge som tomtas terreng i geitevikja.glb, uten demping, så flatene møtes uten skille.
    tf = list(modell["materialer"]["terreng"]["farge"])

    # ----- Fjernt terreng: 10 m ut til 350 m, 50 m ut til 3 km. Ligger litt under det nære i skjøten -----
    pa_kant = (nv[:, 0] == vest) | (nv[:, 0] == ost) | (nv[:, 1] == sor) | (nv[:, 1] == nord)
    fp = [nv[pa_kant] - [0, 0, 0.4]]
    rs = np.arange(8, side - 7, 8)
    ring = np.array([(vest + x, sor + y) for x in rs for y in rs if x in (rs[0], rs[-1]) or y in (rs[0], rs[-1])], dtype=float)
    fp.append(np.column_stack([ring, bh4[(ring[:, 1] - sor).astype(int), (ring[:, 0] - vest).astype(int)] - 2.0]))
    for g, steg, innenfor in ((fin, 10, None), (next(g for g in hd["rutenett"] if g["steg_m"] == 50), 50, fin["halv_m"])):
        ge, gn = akse(g, hd["senter_utm"][0]), akse(g, hd["senter_utm"][1])
        GE, GN = np.meshgrid(ge, gn)
        z = np.array(g["z_dm"]) / 10
        ta = (GE % steg == 0) & (GN % steg == 0) & ((GE < vest - 3) | (GE > ost + 3) | (GN < sor - 3) | (GN > nord + 3))
        if innenfor:
            ta &= np.maximum(abs(GE - hd["senter_utm"][0]), abs(GN - hd["senter_utm"][1])) > innenfor
        fp.append(np.column_stack([GE[ta], GN[ta], z[ta]]))
    fv = np.vstack(fp)
    fv[:, 2] = np.maximum(fv[:, 2], -6.0)
    ff = Delaunay(fv[:, :2]).simplices
    midt = fv[ff][:, :, :2].mean(axis=1)
    inni = (midt[:, 0] > vest + rs[0]) & (midt[:, 0] < vest + rs[-1]) & (midt[:, 1] > sor + rs[0]) & (midt[:, 1] < sor + rs[-1])
    ff = ff[~inni & ~(fv[ff][:, :, 2] < -0.5).all(axis=1)]             # under det nære nettet, eller helt under havflaten
    fv, ff = rydd(fv, ff)
    ytre = [fv[:, 0].min(), fv[:, 1].min(), fv[:, 0].max(), fv[:, 1].max()]

    # ----- Vegetasjon: kronetaket som en myk flate, 2 m mellom punktene -----
    # Høyden glattes, og kanten rundes av, så volumene leses som rolige kroner og ikke som spisser.
    vh = np.where(veg, over, 0.0)
    vekt = ndi.gaussian_filter(veg.astype(float), VEG_GLATT_M)
    vh = np.where(veg, ndi.gaussian_filter(vh, VEG_GLATT_M) / np.maximum(vekt, 1e-6), 0.0)
    vh *= 1 - np.clip(1 - ndi.distance_transform_edt(veg) / VEG_KANT_M, 0, 1) ** 2
    antall_h = hjorner(veg.astype(float)) * 4
    hoyde_h = np.where(antall_h > 0, hjorner(vh) * 4 / np.maximum(antall_h, 1), 0.0)
    s2 = slice(0, side + 1, 2)
    gh, ga = hoyde_h[s2, s2], antall_h[s2, s2] > 0
    gz = np.where(ga, bh[s2, s2] + gh, bh[s2, s2] - 0.3)
    ny, nx = gz.shape
    idx = np.arange(ny * nx).reshape(ny, nx)
    med = ga[:-1, :-1] | ga[:-1, 1:] | ga[1:, :-1] | ga[1:, 1:]
    q = [idx[:-1, :-1][med], idx[:-1, 1:][med], idx[1:, 1:][med], idx[1:, :-1][med]]
    vf = np.vstack([np.column_stack([q[0], q[1], q[2]]), np.column_stack([q[0], q[2], q[3]])])
    vv = np.column_stack([(vest + je[s2, s2]).ravel(), (sor + jn[s2, s2]).ravel(), gz.ravel()])
    vv, vf = rydd(vv, vf)

    # ----- Nabobygg: forenklet fotavtrykk med flatt tak -----
    # Taket ligger på medianen av de plane rutene i overflatemodellen (topp_kote). Takform,
    # møner og nivåsprang vises ikke: 1 m ruter gir ikke grunnlag for å tegne dem.
    bv, bf, n0 = [], [], 0
    for b in bygg:
        omriss, bunn, tak = b.pop("_omriss"), b.pop("_bunn"), b.pop("_tak")
        kantlinje = omriss.exterior.segmentize(4.0)
        kp = np.array(kantlinje.coords)[:-1]
        tp = kp
        tri = mapbox_earcut.triangulate_float64(kp, np.array([len(kp)], dtype=np.uint32)).reshape(-1, 3)
        tz_ = np.full(len(tp), b["topp_kote"])
        topp = np.column_stack([tp, tz_])
        fot = np.column_stack([kp, np.full(len(kp), bunn)])
        k = len(kp)
        i0 = np.arange(k)
        i1 = (i0 + 1) % k
        vegger = np.vstack([np.column_stack([i0, i1, len(tp) + i1]), np.column_stack([i0, len(tp) + i1, len(tp) + i0])])
        bv.append(np.vstack([topp, fot]))
        bf.append(np.vstack([tri, vegger]) + n0)
        n0 += len(tp) + k
        b["tak_i_modellen_kote"] = [round(float(tz_.min()), 2), round(float(tz_.max()), 2)]
    bv, bf = rydd(np.vstack(bv), np.vstack(bf))

    # ----- Målte kontroller -----
    kyst = unary_union(nullkryss(nv, nf))
    sjoflater = unary_union([box(e - 0.5, n - 0.5, e + 0.5, n + 0.5) for e, n in zip(E[sjo], N[sjo])])
    kontroll["sjo"] = {}
    for tb in modell["tomt"]["bygg"]:
        fot = Flate(tb["fotavtrykk"])
        fra_nett, fra_ruter = fot.distance(kyst), fot.distance(sjoflater)
        from shapely.ops import nearest_points
        ph, pk = nearest_points(fot, kyst)
        retning = (np.degrees(np.arctan2(pk.x - ph.x, pk.y - ph.y)) + 360) % 360
        hj = np.array(tb["fotavtrykk"])
        hz = RegularGridInterpolator((sor + 0.5 + np.arange(side), vest + 0.5 + np.arange(side)), dtm)(hj[:, ::-1])
        kontroll["sjo"][tb["id"]] = {"til_sjo_i_glb_m": round(fra_nett, 1), "til_sjo_i_dtm_ruter_m": round(fra_ruter, 1),
                                     "retning_grader": round(float(retning)), "dtm_ved_hushjorner": [round(float(x), 1) for x in hz]}
    tetthet = np.linspace(0, 1, 9)[:-1]
    gp = np.vstack([grense[i] + t * (grense[(i + 1) % len(grense)] - grense[i]) for i in range(len(grense)) for t in tetthet])
    gz_ = RegularGridInterpolator((sor + 0.5 + np.arange(side), vest + 0.5 + np.arange(side)), dtm)(gp[:, ::-1])
    kontroll["dtm_langs_tomtegrensen"] = [round(float(gz_.min()), 1), round(float(gz_.max()), 1)]
    raa = RegularGridInterpolator((sor + 0.5 + np.arange(side), vest + 0.5 + np.arange(side)), dtm)(kantpkt[:, ::-1])
    avvik = tomt_z(kantpkt[:, ::-1]) - raa
    # Skjøten: høyden i det nære nettet langs kanten av tomteutsnittet, mot tomtas terreng samme sted.
    kant_i_nett = {(round(x, 3), round(y, 3)): z for x, y, z in nv}
    skjot = max(abs(kant_i_nett[(round(x, 3), round(y, 3))] - z) for (x, y), z in zip(kantpkt, tomt_z(kantpkt[:, ::-1])))
    ytterst = d_ut >= OVERGANG_M
    kontroll["skjot_mot_tomta"] = {
        "storste_sprang_i_skjoten_m": round(float(skjot), 3),
        "tomteterreng_minus_dtm_langs_kanten_m": [round(float(avvik.min()), 2), round(float(np.median(avvik)), 2), round(float(avvik.max()), 2)],
        "overgang_m": OVERGANG_M,
        "storste_avvik_fra_dtm_utenfor_overgangen_m": round(float(abs(bakke - dtm)[ytterst & ~sjo].max()), 3)}
    nabo = min(bygg, key=lambda b: tomteflate.distance(Flate(b["fotavtrykk"])))
    kontroll["naermeste_nabobygg"] = {"avstand_til_tomtegrensen_m": round(tomteflate.distance(Flate(nabo["fotavtrykk"])), 1),
                                      "topp_kote": nabo["topp_kote"], "areal_m2": nabo["areal_m2"]}

    if a.adresser:
        kontroll["adressepunkter"] = adressekontroll(modell, bygg, (vest, sor, ost, nord))

    # ----- Skriv -----
    o = modell["modellorigo"]
    tm = lambda v: np.column_stack([v[:, 0] - o["utm"][0], v[:, 2] - o["kote"], -(v[:, 1] - o["utm"][1])])
    hav = np.array([[ytre[0], ytre[1], 0], [ytre[2], ytre[1], 0], [ytre[2], ytre[3], 0], [ytre[0], ytre[3], 0]], dtype=float)
    deler = [
        {"navn": "omgivelser__ute__terreng", "materiale": "omland-naer", "farge": tf, "v": tm(nv), "f": nf},
        {"navn": "omgivelser__ute__fjernterreng", "materiale": "omland", "farge": tf, "v": tm(fv), "f": ff},
        {"navn": "omgivelser__ute__sjo", "materiale": "sjo", "farge": FARGER["sjo"], "ruhet": 0.35, "v": tm(hav), "f": np.array([[0, 1, 2], [0, 2, 3]])},
        {"navn": "omgivelser__ute__vegetasjon", "materiale": "vegetasjon", "farge": FARGER["vegetasjon"], "v": tm(vv), "f": vf},
        {"navn": "omgivelser__ute__nabobygg", "materiale": "nabobygg", "farge": FARGER["nabobygg"], "v": tm(bv), "f": bf},
    ]
    for d in deler:
        d["navn"] += "__" + KILDEDEL[d["navn"].split("__")[-1]]
    mangler = sorted(set(KILDEDEL.values()) - set(modell.get("kilder", {}).get("deler", {})))
    if mangler:
        sys.exit('AVBRUTT: delene mangler i "kilder.deler" i modelldataene: ' + ", ".join(mangler))
    skriv_glb(deler, a.ut)
    kontroll["trekanter"] = {d["navn"].split("__")[2]: int(len(d["f"])) for d in deler}
    (a.data / "omgivelser-volumer.json").write_text(json.dumps({
        "_merknad": "Skrevet av tools/bygg_omgivelser.py. Bygg er flater som er plane i overflatemodellen, ikke oppslag i et bygningsregister. Koordinater i UTM, høyder som kote.",
        "kilde": meta["kilde"], "hentet": meta["hentet"], "koordinatsystem": meta["koordinatsystem"],
        "utsnitt": {"vest": vest, "sor": sor, "side_m": side, "fjernterreng_ut_til": ytre},
        "terskler": {"min_hoyde_m": MIN_HOYDE_M, "plan_rms_m": PLAN_RMS_M, "maks_takfall": MAX_TAKFALL, "min_bygg_m2": MIN_BYGG_M2,
                     "min_planandel": MIN_PLANANDEL, "min_vegetasjon_m2": MIN_VEG_M2, "overgang_m": OVERGANG_M,
                     "vegetasjon_glattet_over_m": VEG_GLATT_M, "vegetasjon_kant_avrundet_over_m": VEG_KANT_M},
        "kontroll": kontroll, "bygg": bygg,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(kontroll, ensure_ascii=False, indent=1))
    print(f"Skrev {a.ut} ({a.ut.stat().st_size / 1024:.0f} kB før komprimering)")

    if a.kart:
        bilde = np.full((side, side, 3), 46, np.uint8)
        bilde[sjo] = (38, 64, 96)
        bilde[hoy] = (110, 60, 60)                                     # over 2 m, men utelatt
        bilde[veg] = (52, 110, 58)
        bilde[byggmaske] = (214, 196, 150)
        bilde[i_tomt & ~hoy] = (80, 80, 80)
        Image.fromarray(bilde[::-1]).resize((side * 3, side * 3), Image.NEAREST).save(a.kart)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
