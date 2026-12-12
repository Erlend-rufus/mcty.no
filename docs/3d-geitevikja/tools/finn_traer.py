#!/usr/bin/env python3
"""
Finner enkelttrær og kratt i Kartverkets laserdata rundt tomta, og skriver dem som data
(data/traer.json). Lager ingen grafikk: tremodeller og plassering i 3D-visningen skjer i
senere faser (PLAN-REALISME.md, fase B og C).

Leser de samme rutenettene som bygg_omgivelser.py (DOM og DTM, 1 m) og bruker samme
skille mellom bygg, vegetasjon, sjø og tomt. Tallene kontrolleres mot
data/omgivelser-volumer.json, så de to skriptene ikke kan skli fra hverandre uten at det
merkes.

Bruk:
    pip install numpy scipy trimesh matplotlib mapbox_earcut shapely pillow
    python3 finn_traer.py ../../../data/geitevikja.modell.json --data ../data \
        --kart ../kontroll/faseA-traer.png

Metode, terskler og svakheter står i FASEA-traer.md. Kort:
  1. Kronehøyde = DOM minus DTM, bare der bygg_omgivelser.py viser vegetasjon.
  2. Kronehøyden glattes, mer for høye trær enn for lave.
  3. Toppunkt = lokalt maksimum i et vindu som vokser med høyden.
  4. Kroner = vannskille (watershed) fra toppunktene, avgrenset av høyde og avstand.
     Høy vegetasjon som blir til overs, får trær i en andre runde.
  5. Kroneform gir en grov klasse: bartre, lovtre eller usikker. De fleste blir usikre.
  6. Vegetasjon mellom 2 og 5 m som ikke er et tydelig enkelttre, skrives som kratt.

Kilde: Kartverket, Nasjonal høydemodell, 1 m, CC BY 4.0. Dataene viser området slik det
var da det ble laserskannet.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

try:
    from matplotlib.path import Path as Polygon
    from PIL import Image
    from scipy import ndimage as ndi
    from scipy.interpolate import RegularGridInterpolator
except ImportError as e:
    sys.exit(f"Mangler bibliotek ({e.name}). Installer med: pip install numpy scipy trimesh matplotlib mapbox_earcut shapely pillow")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bygg_modell  # noqa: E402
import bygg_omgivelser as omg  # noqa: E402

# Terskler. Alle er valg, ikke målinger på stedet. Se FASEA-traer.md.
MIN_TRE_M = 5.0            # toppunkt lavere enn dette er ikke et tre, men kratt (eller et lite tre, se under)
MIN_LITE_TRE_M = 3.0       # frittstående, samlet krone mellom dette og MIN_TRE_M regnes som lite tre
LITE_TRE_M2 = (3, 30)      # kroneareal for et lite tre. Større flater på 3 til 5 m er kratt
LITE_TRE_FYLLING = 0.45    # kroneareal delt på sirkelen rundt kronen. Under dette er flaten for ujevn til å være ett tre
GLATT_LAV = 0.6            # glatting (standardavvik, m) for kroner på 5 m
GLATT_HOY = 1.1            # glatting for kroner på 20 m og mer. Lineært imellom
VINDU_MIN_M = 1.5          # minste radius i søket etter toppunkt (3 x 3 ruter)
VINDU_MAKS_M = 3.5
KRONE_ANDEL = 0.50         # en rute hører til kronen hvis den er minst så høy, målt mot toppen
KRONE_MIN_M = 2.0          # og aldri lavere enn dette over terreng
KRONE_RADIUS_M = (1.0, 0.50, 8.0)   # største avstand fra topp til kronekant: a + b * høyde, høyst c
MIN_KRONE_M2 = 3           # mindre kroner slås sammen med kratt eller resten
MIN_REST_M2 = 6            # høy vegetasjon uten krone etter første runde får egne trær hvis flaten er minst så stor
PLAN_ANDEL_MULIG_BYGG = 0.5  # krone der minst så mye er plant, kan være et lite bygg (bod, naust)
KRATT_RUTE_M = 2           # kratt skrives som punkter i et rutenett med denne maskevidden
KRATT_MIN_RUTER = 2        # minst så mange ruter med kratt i en maske
KLASSE_MIN_M2 = 8          # mindre kroner har for få ruter til at formen kan måles
KLASSE_FALL = (1.0, 1.7)   # m fall per m ut fra toppen: høyst det første er bred og avrundet, minst det andre er spiss
KLASSE_SLANK = (1.3, 1.9)  # høyde delt på kronebredde: høyst det første er bred, minst det andre er slank
KLASSE_FALL_SPENN = 0.6    # så langt forbi terskelen gir full sikkerhet (som likevel aldri er over taket under)
KLASSE_SLANK_SPENN = 0.6
SIKKERHET_TAK = 0.6        # klassen er ikke kalibrert mot fasit, så sikkerheten settes aldri høyere


def vindu_radius(h):
    """Søkeradius for toppunkt som funksjon av høyde. Halvparten av kronebredden i
    Popescu og Wynne (2004), felles ligning for bar- og løvtrær: 2,515 + 0,00901 h^2."""
    return np.clip((2.51503 + 0.00901 * np.asarray(h, float) ** 2) / 2, VINDU_MIN_M, VINDU_MAKS_M)


def skive(r: float) -> np.ndarray:
    k = int(np.floor(r))
    y, x = np.mgrid[-k:k + 1, -k:k + 1]
    return (x * x + y * y) <= r * r + 1e-9


def rundt(topp) -> tuple:
    """3 x 3 ruter rundt et toppunkt. Glattingen kan flytte toppunktet én rute fra den høyeste målingen."""
    return slice(max(topp[0] - 1, 0), topp[0] + 2), slice(max(topp[1] - 1, 0), topp[1] + 2)


def klassifiser(modell: dict, meta: dict, dtm: np.ndarray, dom: np.ndarray):
    """Samme skille som i bygg_omgivelser.py: sjø, bygg, vegetasjon og tomt. Rad 0 er lengst sør."""
    vest, sor, side = meta["vest"], meta["sor"], meta["side_m"]
    N, E = np.meshgrid(sor + 0.5 + np.arange(side), vest + 0.5 + np.arange(side), indexing="ij")
    merke, antall = ndi.label(dtm < omg.SJO_UNDER_M)
    areal = ndi.sum(np.ones_like(dtm), merke, np.arange(1, antall + 1))
    sjo = np.isin(merke, 1 + np.flatnonzero(areal >= omg.MIN_SJO_M2))
    over = dom - dtm
    hoy = over >= omg.MIN_HOYDE_M
    rms, fall = omg.planavvik(dom)
    plan = hoy & (rms < omg.PLAN_RMS_M) & (fall < omg.MAX_TAKFALL)
    atte = np.ones((3, 3), bool)
    m, n_ = ndi.label(plan, structure=atte)
    stor = np.isin(m, 1 + np.flatnonzero(ndi.sum(plan, m, np.arange(1, n_ + 1)) >= 10))
    kjerne = ndi.binary_fill_holes(ndi.binary_closing(stor, structure=atte)) & hoy
    kandidat = ndi.binary_dilation(kjerne, structure=atte) & hoy
    m, n_ = ndi.label(kandidat, structure=atte)
    grense = np.array(modell["tomt"]["grense"])
    i_tomt = Polygon(grense).contains_points(np.column_stack([E.ravel(), N.ravel()])).reshape(E.shape)
    byggmaske = np.zeros_like(hoy)
    for i in range(1, n_ + 1):
        px = m == i
        if px.sum() >= omg.MIN_BYGG_M2 and plan[px].mean() >= omg.MIN_PLANANDEL:
            byggmaske |= px
    veg = hoy & ~ndi.binary_dilation(byggmaske, structure=atte, iterations=2)
    veg = ndi.binary_opening(veg, structure=np.ones((2, 2), bool))
    m, n_ = ndi.label(veg, structure=atte)
    veg = np.isin(m, 1 + np.flatnonzero(ndi.sum(veg, m, np.arange(1, n_ + 1)) >= omg.MIN_VEG_M2))
    return {"E": E, "N": N, "sjo": sjo, "over": over, "hoy": hoy, "plan": plan, "bygg": byggmaske, "veg": veg, "i_tomt": i_tomt}


def glatt_kronehoyde(chm: np.ndarray, veg: np.ndarray) -> np.ndarray:
    """Glatter kronehøyden innenfor vegetasjonen, mer der kronene er høye. Bakken utenfor trekkes ikke inn."""
    def innenfor(s):
        vekt = ndi.gaussian_filter(veg.astype(float), s)
        return np.where(veg, ndi.gaussian_filter(np.where(veg, chm, 0.0), s) / np.maximum(vekt, 1e-6), 0.0)
    lav, hoy = innenfor(GLATT_LAV), innenfor(GLATT_HOY)
    t = np.clip((ndi.maximum_filter(lav, 5) - 5.0) / 15.0, 0, 1)      # 0 ved 5 m, 1 ved 20 m
    return lav * (1 - t) + hoy * t


def toppunkter(g: np.ndarray, veg: np.ndarray) -> np.ndarray:
    """Lokale maksima i et vindu som vokser med høyden. Returnerer (rad, kolonne) sortert etter høyde, høyest først."""
    # Like høye naboer skilles med et ørlite, fast tillegg, så det alltid blir ett toppunkt på et platå.
    rr, cc = np.indices(g.shape)
    gj = g + 1e-7 * ((rr * 7919 + cc * 104729) % 1000)
    radier = np.arange(VINDU_MIN_M, VINDU_MAKS_M + 0.01, 0.5)
    maks = np.stack([ndi.maximum_filter(gj, footprint=skive(r), mode="constant", cval=0.0) for r in radier])
    valg = np.clip(np.rint((vindu_radius(g) - VINDU_MIN_M) / 0.5).astype(int), 0, len(radier) - 1)
    lokal = np.take_along_axis(maks, valg[None], axis=0)[0]
    topp = veg & (g >= omg.MIN_HOYDE_M) & (gj >= lokal)
    p = np.argwhere(topp)
    return p[np.argsort(-g[topp], kind="stable")]


def kroner(g: np.ndarray, chm: np.ndarray, veg: np.ndarray, p: np.ndarray) -> np.ndarray:
    """Vannskille fra toppunktene på den glattede flaten, med flom fra de høyeste rutene først (Meyer).
    En rute tas bare med i kronen hvis den er høy nok målt mot toppen og ikke ligger for langt fra den,
    så kronen henger alltid sammen med toppunktet. Returnerer rutenett med trenummer (1, 2, ...), 0 utenfor."""
    import heapq
    seg = np.zeros(g.shape, np.int32)
    topp_h = g[p[:, 0], p[:, 1]]
    a, b, c = KRONE_RADIUS_M
    maks_d2 = np.minimum(a + b * topp_h, c) ** 2
    min_h = np.maximum(KRONE_ANDEL * topp_h, KRONE_MIN_M)
    hoyde = np.maximum(chm, g)
    ko, teller = [], 0
    for i, (r, k) in enumerate(p):
        seg[r, k] = i + 1
        ko.append((-g[r, k], teller, int(r), int(k)))
        teller += 1
    heapq.heapify(ko)
    ny_, nx_ = g.shape
    while ko:
        _, _, r, k = heapq.heappop(ko)
        i = seg[r, k] - 1
        for dr, dk in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            rr, kk = r + dr, k + dk
            if not (0 <= rr < ny_ and 0 <= kk < nx_) or seg[rr, kk] or not veg[rr, kk]:
                continue
            if hoyde[rr, kk] < min_h[i] or (rr - p[i, 0]) ** 2 + (kk - p[i, 1]) ** 2 > maks_d2[i]:
                continue
            seg[rr, kk] = i + 1
            heapq.heappush(ko, (-g[rr, kk], teller, rr, kk))
            teller += 1
    return seg


def kroneform(chm: np.ndarray, seg: np.ndarray, nr: int, topp, sl) -> dict:
    """Mål på kroneformen, fra de rå høydene i overflatemodellen."""
    px = seg[sl] == nr
    rr, cc = np.nonzero(px)
    rr, cc = rr + sl[0].start, cc + sl[1].start
    h = chm[rr, cc]
    d = np.hypot(rr - topp[0], cc - topp[1])
    areal = int(px.sum())
    radius = float(np.sqrt(areal / np.pi))
    h_topp = float(chm[rundt(topp)].max())
    ut = {"areal": areal, "radius": radius, "h": h_topp, "fylling": areal / (np.pi * max(float(d.max()) + 0.5, 0.5) ** 2)}
    # Fall fra toppen og utover: høyden h(d) = h_topp - fall * d, minste kvadrater gjennom toppen.
    ute = d > 0.5
    if ute.sum() >= 4:
        ut["fall"] = float(np.sum((h_topp - h[ute]) * d[ute]) / np.sum(d[ute] ** 2))
    return ut


def klasse(f: dict) -> tuple[str, float]:
    """Grov klasse fra kroneformen. Ikke kalibrert mot fasit: tersklene er satt fra geometri, se FASEA-traer.md.
    To mål må være enige: hvor bratt kronen faller fra toppen, og høyden delt på kronebredden."""
    if "fall" not in f or f["areal"] < KLASSE_MIN_M2 or f["h"] < MIN_TRE_M:
        return "usikker", 0.0
    slank = f["h"] / max(2 * f["radius"], 1.0)
    (fall_lov, fall_bar), (slank_lov, slank_bar) = KLASSE_FALL, KLASSE_SLANK
    if f["fall"] >= fall_bar and slank >= slank_bar:
        utslag = min((f["fall"] - fall_bar) / KLASSE_FALL_SPENN, (slank - slank_bar) / KLASSE_SLANK_SPENN)
        return "bartre", round(float(np.clip(0.5 + 0.5 * utslag, 0, 1)) * SIKKERHET_TAK, 2)
    if f["fall"] <= fall_lov and slank <= slank_lov:
        utslag = min((fall_lov - f["fall"]) / KLASSE_FALL_SPENN, (slank_lov - slank) / KLASSE_SLANK_SPENN)
        return "lovtre", round(float(np.clip(0.5 + 0.5 * utslag, 0, 1)) * SIKKERHET_TAK, 2)
    return "usikker", 0.0


def main() -> int:
    ap = argparse.ArgumentParser(description="Finn enkelttrær og kratt i Kartverkets høydedata")
    ap.add_argument("modell", type=Path)
    ap.add_argument("--data", type=Path, required=True, help="mappen med omgivelser.json, PNG-filene og omgivelser-volumer.json")
    ap.add_argument("-o", "--ut", type=Path, help="JSON-fil. Standard: traer.json i datamappen")
    ap.add_argument("--kart", type=Path, help="skriv kontrollbilde (PNG) med toppunkter og kroner over kronehøyden")
    ap.add_argument("--folsomhet", action="store_true", help="skriv ut hvor mange toppunkt en får med mer og mindre glatting og søkevindu, og avslutt")
    a = ap.parse_args()
    modell = json.loads(a.modell.read_text(encoding="utf-8"))
    meta, dtm, dom = omg.les_raster(a.data)
    vest, sor, side = meta["vest"], meta["sor"], meta["side_m"]
    k = klassifiser(modell, meta, dtm, dom)
    E, N, sjo, over, byggmaske, i_tomt = k["E"], k["N"], k["sjo"], k["over"], k["bygg"], k["i_tomt"]

    # ----- Samme klassifisering som omgivelsene? -----
    vol = json.loads((a.data / "omgivelser-volumer.json").read_text(encoding="utf-8"))
    fasit = vol["kontroll"]["klassifisering"]
    veg_vist = k["veg"] & ~i_tomt                                      # det bygg_omgivelser.py viser som vegetasjon
    if int(byggmaske.sum()) != fasit["bygg_m2"] or int(veg_vist.sum()) != fasit["vegetasjon_m2"]:
        sys.exit(f"AVBRUTT: klassifiseringen avviker fra omgivelser-volumer.json: bygg {int(byggmaske.sum())} mot "
                 f"{fasit['bygg_m2']} m2, vegetasjon {int(veg_vist.sum())} mot {fasit['vegetasjon_m2']} m2")

    if a.folsomhet:
        return folsomhet(k)

    # ----- Kronehøyde, toppunkt og kroner. Tomta er med i segmenteringen, så kroner i grensen deles riktig -----
    veg = k["veg"]
    chm = np.where(veg, np.clip(over, 0, None), 0.0)
    g = glatt_kronehoyde(chm, veg)
    p1 = toppunkter(g, veg)
    seg = kroner(g, chm, veg, p1)
    # Andre runde: høy vegetasjon som ikke fikk krone, fordi den ligger for langt fra et toppunkt. Det er brede
    # kroner og tette grupper uten egen topp. De får trær i sitt eget høyeste punkt, og merkes.
    rest = veg & (seg == 0) & (chm >= MIN_TRE_M)
    m_, n_ = ndi.label(rest, structure=np.ones((3, 3), int))
    rest = np.isin(m_, 1 + np.flatnonzero(ndi.sum(rest, m_, np.arange(1, n_ + 1)) >= MIN_REST_M2))
    p2 = toppunkter(np.where(rest, g, 0.0), rest)
    seg2 = kroner(np.where(rest, g, 0.0), chm, rest, p2)
    seg = np.where(seg2 > 0, seg2 + len(p1), seg)
    p = np.vstack([p1, p2])
    andre_runde = np.arange(len(p)) >= len(p1)

    # ----- Terrenget slik det står i GLB-filene (tomtas eget terreng nær tomta, DTM ellers) -----
    tt = bygg_modell.terreng(modell)
    te, tn = np.unique(tt["p"][:, 0]), np.unique(tt["p"][:, 1])
    tomt_z = RegularGridInterpolator((tn, te), tt["ny"].reshape(len(tn), len(te)))
    rekt = (te[0], tn[0], te[-1], tn[-1])
    kant = tomt_z(np.column_stack([np.clip(N, rekt[1], rekt[3]).ravel(), np.clip(E, rekt[0], rekt[2]).ravel()])).reshape(N.shape)
    w = omg.glatt(omg.avstand_utenfor(E, N, rekt) / omg.OVERGANG_M)
    bakke = kant * (1 - w) + dtm * w

    # ----- Hvert toppunkt: tre, lite tre, kratt eller forkastet -----
    nybygg = [Polygon(np.array(b["fotavtrykk"])) for b in modell["tomt"]["bygg"]]
    nabobygg = [Polygon(np.array(b["fotavtrykk"])) for b in vol["bygg"]]
    o = modell["modellorigo"]
    traer, kratt_maske = [], veg & (seg == 0)
    tre_nr = np.zeros(len(p) + 1, np.int32)                            # segmentnummer -> indeks i traer + 1
    forkastet = {"pa_tomta": 0, "krone_under_3m2": 0, "lavt_og_ikke_enkelttre": 0, "bare_over_sjo": 0}
    for nr, sl in enumerate(ndi.find_objects(seg), start=1):
        topp = p[nr - 1]
        if sl is None:
            continue                                                   # toppunktet mistet kronen sin (for lavt); rutene er kratt
        f = kroneform(chm, seg, nr, topp, sl)
        px = seg == nr
        if f["areal"] < MIN_KRONE_M2:
            forkastet["krone_under_3m2"] += 1
            kratt_maske |= px
            continue
        lite = f["h"] < MIN_TRE_M
        if lite and not (f["h"] >= MIN_LITE_TRE_M and LITE_TRE_M2[0] <= f["areal"] <= LITE_TRE_M2[1] and f["fylling"] >= LITE_TRE_FYLLING):
            forkastet["lavt_og_ikke_enkelttre"] += 1
            kratt_maske |= px
            continue
        if i_tomt[topp[0], topp[1]]:
            forkastet["pa_tomta"] += 1                                 # tomta bygges ut. Som i bygg_omgivelser.py
            continue
        # Stammen settes mellom toppunktet og kronens tyngdepunkt. Trær fra andre runde har ikke eget toppunkt
        # og settes i tyngdepunktet. Stammen skal stå på land og under kronen.
        rr, cc = np.nonzero(px)
        vekt = chm[rr, cc] ** 2
        tyngde = np.array([np.average(rr, weights=vekt), np.average(cc, weights=vekt)])
        s = tyngde if andre_runde[nr - 1] else topp + np.clip((tyngde - topp) * 0.5, -1.5, 1.5)
        land = ~sjo[rr, cc]
        if not land.any():
            forkastet["bare_over_sjo"] += 1                            # mast, båt eller gren over vann. Ikke et tre med rot på land
            continue
        ri, ci = int(np.rint(s[0])), int(np.rint(s[1]))
        if not px[ri, ci] or sjo[ri, ci]:
            j = np.argmin(np.where(land, np.hypot(rr - s[0], cc - s[1]), np.inf))
            s = np.array([rr[j], cc[j]], float)
            ri, ci = int(rr[j]), int(cc[j])
        e_, n_ = vest + 0.5 + s[1], sor + 0.5 + s[0]
        typ, sikker = ("usikker", 0.0) if andre_runde[nr - 1] else klasse(f)
        plan_andel = float(k["plan"][px].mean())
        merknad = 0
        if plan_andel >= PLAN_ANDEL_MULIG_BYGG:
            typ, sikker, merknad = "usikker", 0.0, 1                   # kan være en bod eller et naust med flatt tak
        topp_kote = float(dom[rundt(topp)][veg[rundt(topp)]].max())
        traer.append({
            "e": e_, "n": n_, "topp": topp_kote, "h": f["h"], "r": f["radius"], "areal": f["areal"],
            "dtm": float(dtm[ri, ci]), "bakke": float(bakke[ri, ci]), "type": typ, "sikkerhet": sikker, "merknad": merknad,
            "lite": lite, "runde2": bool(andre_runde[nr - 1]), "fall": f.get("fall"), "plan": plan_andel, "_nr": nr,
            "kant": bool(min(topp[0], topp[1], side - 1 - topp[0], side - 1 - topp[1]) < 2),
        })
        tre_nr[nr] = len(traer)
    kratt_maske &= ~i_tomt

    # ----- Kratt: det som er igjen av vegetasjonen og er lavere enn et tre. Høyt som ikke ble en krone, står i kontrollen -----
    uten_krone = kratt_maske & (chm >= MIN_TRE_M)
    kratt_maske &= ~uten_krone
    kratt_h = np.where(kratt_maske, chm, 0.0)
    kratt = []
    for r0 in range(0, side, KRATT_RUTE_M):
        for c0 in range(0, side, KRATT_RUTE_M):
            m_ = kratt_maske[r0:r0 + KRATT_RUTE_M, c0:c0 + KRATT_RUTE_M]
            if m_.sum() < KRATT_MIN_RUTER:
                continue
            hh = kratt_h[r0:r0 + KRATT_RUTE_M, c0:c0 + KRATT_RUTE_M][m_]
            rr, cc = np.nonzero(m_)
            r_, c_ = r0 + rr.mean(), c0 + cc.mean()
            ri, ci = int(np.rint(r_)), int(np.rint(c_))
            kratt.append({"e": vest + 0.5 + c_, "n": sor + 0.5 + r_, "h": float(np.percentile(hh, 90)), "bakke": float(bakke[ri, ci]),
                          "dekning": float(m_.mean())})

    # ----- Kontroller -----
    T = traer
    hh = np.array([t["h"] for t in T])
    rad = np.array([t["r"] for t in T])
    te_ = np.array([[t["e"], t["n"]] for t in T])
    landareal = float((~sjo).sum())
    i_sjo = sum(bool(sjo[int(t["n"] - sor), int(t["e"] - vest)]) for t in T)
    i_nabobygg = sum(any(b.contains_point((t["e"], t["n"])) for b in nabobygg) for t in T)
    i_byggmaske = sum(bool(byggmaske[int(t["n"] - sor), int(t["e"] - vest)]) for t in T)
    i_nybygg = sum(any(b.contains_point((t["e"], t["n"])) for b in nybygg) for t in T)
    pa_tomta = sum(bool(i_tomt[int(t["n"] - sor), int(t["e"] - vest)]) for t in T)
    krone_over_tomt = sorted({int(tre_nr[x]) for x in np.unique(seg[i_tomt]) if x and tre_nr[x]})
    krone_over_nybygg = []
    for b in nybygg:
        inne = b.contains_points(np.column_stack([E.ravel(), N.ravel()])).reshape(E.shape)
        krone_over_nybygg += [int(tre_nr[x]) for x in np.unique(seg[inne]) if x and tre_nr[x]]
    tre_px = np.isin(seg, [t["_nr"] for t in T]) & ~i_tomt
    typer = {x: sum(t["type"] == x for t in T) for x in ("bartre", "lovtre", "usikker")}
    klasser_h = [(3, 5), (5, 8), (8, 12), (12, 16), (16, 20), (20, 99)]
    per_klasse = []
    for lo, hi in klasser_h:
        m_ = (hh >= lo) & (hh < hi)
        per_klasse.append({"hoyde_m": [lo, hi if hi < 99 else None], "antall": int(m_.sum()),
                           "kroneradius_median_m": round(float(np.median(rad[m_])), 1) if m_.any() else None,
                           "kronebredde_delt_pa_hoyde_median": round(float(np.median(2 * rad[m_] / hh[m_])), 2) if m_.any() else None})
    kan = [t for t in T if t["fall"] is not None and t["areal"] >= KLASSE_MIN_M2 and not t["lite"] and not t["runde2"]]
    pst = lambda v: [round(float(x), 2) for x in np.percentile(v, [5, 25, 50, 75, 95])]
    form = {"antall": len(kan), "persentiler": [5, 25, 50, 75, 95],
            "fall_m_per_m": pst([t["fall"] for t in kan]), "hoyde_delt_pa_kronebredde": pst([t["h"] / (2 * t["r"]) for t in kan]),
            "korrelasjon_hoyde_mot_slankhet": round(float(np.corrcoef([t["h"] for t in kan], [t["h"] / (2 * t["r"]) for t in kan])[0, 1]), 2)}
    kontroll = {
        "toppunkt_forste_runde": int(len(p1)), "toppunkt_andre_runde": int(len(p2)),
        "traer": len(T), "av_dem_under_5m": int(sum(t["lite"] for t in T)), "av_dem_uten_eget_toppunkt": int(sum(t["runde2"] for t in T)),
        "forkastet": forkastet,
        "typer": typer,
        "typer_etter_hoyde": {f"{lo}-{hi if hi < 99 else ''}": {x: int(sum(t["type"] == x and lo <= t["h"] < hi for t in T)) for x in typer} for lo, hi in klasser_h},
        "sikkerhet_median_for_klassifiserte": round(float(np.median([t["sikkerhet"] for t in T if t["type"] != "usikker"] or [0])), 2),
        "mulig_bygg": int(sum(t["merknad"] == 1 for t in T)),
        "landareal_ha": round(landareal / 1e4, 2),
        "traer_per_hektar_land": round(len(T) / (landareal / 1e4), 1),
        "vegetasjon_vist_m2": int(veg_vist.sum()),
        "kroner_m2": int(tre_px.sum()), "kratt_m2": int(kratt_maske.sum()),
        "over_5m_uten_krone_m2": int(uten_krone.sum()),
        "traer_per_hektar_vegetasjon": round(len(T) / (veg_vist.sum() / 1e4), 1),
        "hoyde_m": {"min": round(float(hh.min()), 1), "p10": round(float(np.percentile(hh, 10)), 1), "median": round(float(np.median(hh)), 1),
                    "p90": round(float(np.percentile(hh, 90)), 1), "maks": round(float(hh.max()), 1)},
        "kroneradius_m": {"min": round(float(rad.min()), 1), "median": round(float(np.median(rad)), 1), "p90": round(float(np.percentile(rad, 90)), 1),
                          "maks": round(float(rad.max()), 1)},
        "per_hoydeklasse": per_klasse,
        "kroneform_for_traer_som_kan_klassifiseres": form,
        "stamme_i_sjo": i_sjo, "stamme_i_nabobygg_fotavtrykk": i_nabobygg, "stamme_i_byggrute": i_byggmaske,
        "stamme_pa_tomta": pa_tomta, "stamme_i_nye_hus": i_nybygg,
        "kroner_som_henger_inn_over_tomta": len(krone_over_tomt), "kroner_over_nye_hus": len(set(krone_over_nybygg)),
        "tomta_i_dag": {"toppunkt_fjernet": forkastet["pa_tomta"], "vegetasjon_m2_fjernet": int((veg & i_tomt).sum())},
        "kratt_punkter": len(kratt),
        "y_bakke_avviker_fra_dtm": {
            "merknad": "Nær tomta er terrenget i 3D-modellen tomtas eget, ikke terrengmodellen. Der stemmer ikke y_topp minus y_bakke med hoyde.",
            "traer_med_over_0_5m_avvik": int(sum(abs(t["bakke"] - t["dtm"]) > 0.5 for t in T)),
            "storste_avvik_m": round(float(max(abs(t["bakke"] - t["dtm"]) for t in T)), 1)},
    }
    naermeste = np.sort(np.hypot(*(te_[:, None] - te_[None]).transpose(2, 0, 1)) + np.eye(len(T)) * 1e9, axis=1)[:, 0]
    kontroll["avstand_til_naermeste_tre_m"] = {"min": round(float(naermeste.min()), 1), "median": round(float(np.median(naermeste)), 1)}

    # ----- Skriv -----
    kode = {"usikker": 0, "bartre": 1, "lovtre": 2}
    r1, r2 = (lambda v: round(float(v), 1)), (lambda v: round(float(v), 2))
    tm = lambda e_, n_: (r1(e_ - o["utm"][0]), r1(-(n_ - o["utm"][1])))
    for i, t in enumerate(T):
        t["over_tomt"] = (i + 1) in krone_over_tomt
    rader_t = [[r1(t["e"]), r1(t["n"]), *tm(t["e"], t["n"]), r2(t["topp"] - o["kote"]), r2(t["bakke"] - o["kote"]), r2(t["dtm"]),
                r1(t["h"]), r1(t["r"]), t["areal"], kode[t["type"]], r2(t["sikkerhet"]),
                t["merknad"] | (2 if t["over_tomt"] else 0) | (4 if t["kant"] else 0) | (8 if t["runde2"] else 0)] for t in T]
    rader_k = [[r1(q["e"]), r1(q["n"]), *tm(q["e"], q["n"]), r2(q["bakke"] - o["kote"]), r1(q["h"]), r2(q["dekning"])] for q in kratt]
    ut = {
        "_merknad": (
            "Skrevet av tools/finn_traer.py. Enkelttrær og kratt funnet i Kartverkets overflatemodell minus terrengmodell (1 m ruter). "
            "Trær er rader i traer.rader, kratt er rader i kratt.rader, med kolonnene i samme rekkefølge som i 'kolonner'. "
            "Alle lengder i meter. ost, nord: " + meta["koordinatsystem"] + " (UTM sone 32). x, z: modellens koordinater, samme som i "
            "geitevikja-omgivelser.glb (x = øst, y = opp og lik kote, z = sør; x = ost - origo_ost, z = -(nord - origo_nord)). "
            "y_topp er kote for toppen av treet (NN2000), målt. y_bakke er terrenget der treet skal stå i 3D-modellen: tomtas eget terreng "
            "nær tomta, terrengmodellen ellers. kote_dtm er Kartverkets terrengmodell samme sted. hoyde er topp over terrengmodellen. "
            "radius er radien i en sirkel med samme areal som kronen, areal er kronens areal i m2. "
            "type er en tolkning av kroneformen og er ikke kontrollert mot fasit: 0 = usikker, 1 = bartre, 2 = løvtre. "
            "sikkerhet går fra 0 til 1 og er aldri over " + str(SIKKERHET_TAK) + ". "
            "merke er en sum: 1 = kan være et lite bygg med flatt tak, 2 = kronen henger inn over tomta, 4 = står i kanten av utsnittet, 8 = uten eget toppunkt (del av bred krone eller tett gruppe). "
            "Kratt er vegetasjon mellom 2 og " + str(int(MIN_TRE_M)) + " m som ikke ble et enkelttre: ett punkt per " + str(KRATT_RUTE_M) + " x " + str(KRATT_RUTE_M) + " m, "
            "hoyde er 90-prosentilen over terreng, dekning er andelen av ruta som er kratt. "
            "Vegetasjon under 2 m finnes ikke i dataene. Trær og kratt på selve tomta er utelatt, fordi tomta bygges ut. "
            "Skannetidspunktet er ukjent. Se docs/3d-geitevikja/FASEA-traer.md."),
        "kilde": meta["kilde"], "hentet": meta["hentet"], "koordinatsystem": meta["koordinatsystem"],
        "origo": {"ost": o["utm"][0], "nord": o["utm"][1], "kote": o["kote"]},
        "utsnitt": {"vest": vest, "sor": sor, "side_m": side, "rute_m": meta["rute_m"]},
        "terskler": {
            "min_tre_m": MIN_TRE_M, "min_lite_tre_m": MIN_LITE_TRE_M, "lite_tre_m2": list(LITE_TRE_M2), "lite_tre_fylling": LITE_TRE_FYLLING,
            "glatting_m": [GLATT_LAV, GLATT_HOY], "vindu_radius_m": [VINDU_MIN_M, VINDU_MAKS_M],
            "krone_andel_av_topp": KRONE_ANDEL, "krone_min_m": KRONE_MIN_M, "krone_radius_m": list(KRONE_RADIUS_M), "min_krone_m2": MIN_KRONE_M2,
            "min_rest_m2": MIN_REST_M2, "plan_andel_mulig_bygg": PLAN_ANDEL_MULIG_BYGG,
            "klasse_min_m2": KLASSE_MIN_M2, "klasse_fall": list(KLASSE_FALL), "klasse_slank": list(KLASSE_SLANK),
            "kratt_rute_m": KRATT_RUTE_M, "sikkerhet_tak": SIKKERHET_TAK},
        "kontroll": kontroll,
        "typer": ["usikker", "bartre", "lovtre"],
        "traer": {"kolonner": ["ost", "nord", "x", "z", "y_topp", "y_bakke", "kote_dtm", "hoyde", "radius", "areal", "type", "sikkerhet", "merke"],
                  "rader": rader_t},
        "kratt": {"kolonner": ["ost", "nord", "x", "z", "y_bakke", "hoyde", "dekning"], "rader": rader_k},
    }
    fil = a.ut or (a.data / "traer.json")
    tekst = json.dumps(ut, ensure_ascii=False, separators=(",", ":"))
    # Én rad per linje, så filen kan leses og sammenlignes i git.
    tekst = tekst.replace('"rader":[[', '"rader":[\n[').replace("],[", "],\n[").replace(']]}', ']\n]}')
    for nokkel in ('"kilde"', '"terskler"', '"kontroll"', '"typer"', '"traer"', '"kratt"', '"origo"', '"utsnitt"'):
        tekst = tekst.replace("," + nokkel, ",\n" + nokkel)
    fil.write_text(tekst + "\n", encoding="utf-8")
    print(json.dumps(kontroll, ensure_ascii=False, indent=1))
    print(f"Skrev {fil} ({fil.stat().st_size / 1024:.0f} kB)")

    if a.kart:
        kontrollbilde(a.kart, chm, seg, T, kratt_maske, k, vest, sor, side, modell, tre_nr)
    return 0


def folsomhet(k: dict) -> int:
    """Hvor mye antallet toppunkt avhenger av valgene. Sier noe om usikkerheten i antall trær, ikke om hva som er riktig."""
    global GLATT_LAV, GLATT_HOY, VINDU_MIN_M, VINDU_MAKS_M
    veg = k["veg"]
    chm = np.where(veg, np.clip(k["over"], 0, None), 0.0)
    utgangspunkt = (GLATT_LAV, GLATT_HOY, VINDU_MIN_M, VINDU_MAKS_M)
    print("glatting lav/høy (m), søkeradius min/maks (m): toppunkt i alt, av dem 5 m eller høyere (hele utsnittet, tomta medregnet)")
    for navn, (gl, gh, vmin, vmaks) in {
            "som valgt": utgangspunkt, "uten glatting": (0.01, 0.01, 1.5, 3.5), "mindre glatting": (0.4, 0.8, 1.5, 3.5),
            "mer glatting": (0.8, 1.5, 1.5, 3.5), "større vindu": (0.6, 1.1, 2.0, 4.5), "mer glatting og større vindu": (0.8, 1.5, 2.0, 4.5)}.items():
        GLATT_LAV, GLATT_HOY, VINDU_MIN_M, VINDU_MAKS_M = gl, gh, vmin, vmaks
        g = glatt_kronehoyde(chm, veg)
        p = toppunkter(g, veg)
        print(f"  {navn}: {gl}/{gh}, {vmin}/{vmaks}: {len(p)}, {int((g[p[:, 0], p[:, 1]] >= MIN_TRE_M).sum())}")
    GLATT_LAV, GLATT_HOY, VINDU_MIN_M, VINDU_MAKS_M = utgangspunkt
    return 0


def kontrollbilde(sti: Path, chm, seg, T, kratt_maske, k, vest, sor, side, modell, tre_nr):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap
    fig, akser = plt.subplots(1, 2, figsize=(22, 11.6), dpi=130, gridspec_kw={"width_ratios": [1, 1]})
    utstrekning = (vest, vest + side, sor, sor + side)
    farger = {"bartre": "#ff8c1a", "lovtre": "#4fd0ff", "usikker": "#ffffff"}
    grense = np.array(modell["tomt"]["grense"] + modell["tomt"]["grense"][:1])
    te_ = np.array([[t["e"], t["n"]] for t in T])
    for i, ax in enumerate(akser):
        bak = np.zeros((side, side, 4))
        bak[..., 3] = 1
        bak[..., :3] = 0.12
        bak[k["sjo"]] = (0.10, 0.18, 0.30, 1)
        bak[k["bygg"]] = (0.55, 0.50, 0.40, 1)
        bak[k["hoy"] & ~k["bygg"] & ~k["veg"]] = (0.30, 0.16, 0.16, 1)
        ax.imshow(bak, origin="lower", extent=utstrekning, interpolation="nearest")
        vis = np.ma.masked_where(~k["veg"], chm)
        ax.imshow(vis, origin="lower", extent=utstrekning, cmap="viridis", vmin=2, vmax=22, interpolation="nearest")
        ax.imshow(np.ma.masked_where(~kratt_maske, np.ones_like(chm)), origin="lower", extent=utstrekning,
                  cmap=ListedColormap(["#c2569b"]), alpha=0.55, interpolation="nearest")
        # Kronegrenser: ruter der naboen har et annet trenummer.
        s = np.where(tre_nr[seg] > 0, seg, 0)
        kant = ((s != np.roll(s, 1, 0)) | (s != np.roll(s, 1, 1))) & (s > 0)
        ax.imshow(np.ma.masked_where(~kant, np.ones_like(chm)), origin="lower", extent=utstrekning,
                  cmap=ListedColormap(["#000000"]), alpha=0.8, interpolation="nearest")
        ax.plot(grense[:, 0], grense[:, 1], color="#ff3b3b", lw=1.6)
        for b in modell["tomt"]["bygg"]:
            f = np.array(b["fotavtrykk"] + b["fotavtrykk"][:1])
            ax.plot(f[:, 0], f[:, 1], color="#ff3b3b", lw=1.0, ls="--")
        for typ, farge in farger.items():
            m_ = np.array([t["type"] == typ for t in T])
            if m_.any():
                ax.scatter(te_[m_, 0], te_[m_, 1], s=(60 if i else 14), c=farge, marker="^" if typ == "bartre" else ("o" if typ == "lovtre" else "x"),
                           linewidths=0.4 if typ != "usikker" else 1.0, **({} if typ == "usikker" else {"edgecolors": "black"}), label=f"{typ} ({int(m_.sum())})", zorder=5)
        m2 = np.array([t["runde2"] for t in T])
        if m2.any():
            ax.scatter(te_[m2, 0], te_[m2, 1], s=(110 if i else 30), facecolors="none", edgecolors="#ffe14d", marker="s", linewidths=0.9, zorder=6,
                       label=f"uten eget toppunkt ({int(m2.sum())})")
        mb = np.array([t["merknad"] == 1 for t in T])
        if mb.any():
            ax.scatter(te_[mb, 0], te_[mb, 1], s=(160 if i else 50), facecolors="none", edgecolors="#ff3b3b", linewidths=1.2, zorder=6, label=f"mulig bygg ({int(mb.sum())})")
        if i:
            ax.set_xlim(grense[:, 0].mean() - 70, grense[:, 0].mean() + 70)
            ax.set_ylim(grense[:, 1].mean() - 70, grense[:, 1].mean() + 70)
            ax.set_title("Utsnitt 140 x 140 m rundt tomta")
        else:
            ax.set_title("Hele utsnittet, 400 x 400 m. Farge: høyde over terreng 2 til 22 m. Rosa: kratt. Svart: kronegrenser.\n"
                         "Rødt: tomta og de nye husene. Beige: bygg. Blått: sjø. Mørk rød: over 2 m, men utelatt", fontsize=10)
            ax.legend(loc="upper left", fontsize=9, framealpha=0.9)
        ax.set_aspect("equal")
        ax.set_xlabel("øst (UTM 32)")
        ax.set_ylabel("nord")
        ax.ticklabel_format(useOffset=False, style="plain")
    fig.tight_layout()
    sti.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(sti)
    plt.close(fig)
    print(f"Skrev {sti} ({sti.stat().st_size / 1024:.0f} kB)")


if __name__ == "__main__":
    raise SystemExit(main())
