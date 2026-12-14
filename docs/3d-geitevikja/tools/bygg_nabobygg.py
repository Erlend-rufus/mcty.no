#!/usr/bin/env python3
"""
Bygger nabobyggene rundt tomta fra Kartverkets laserdata: målt fotavtrykk, målt
gesims- og mønehøyde og målt takform (flatt, pulttak, saltak, valmtak).

Leser de samme rutenettene som bygg_omgivelser.py (DOM og DTM, 1 m) og starter fra samme
skille mellom bygg og vegetasjon. Tallene kontrolleres mot data/omgivelser-volumer.json,
så skriptene ikke kan skli fra hverandre uten at det merkes.

Bruk:
    pip install numpy scipy shapely mapbox_earcut matplotlib pillow pymupdf
    python3 bygg_nabobygg.py ../../../data/geitevikja.modell.json --data ../data \
        -o /tmp/nabobygg.glb --full /home/user/mcty-ressurser/nabobygg/nabobygg.glb \
        --kart ../kontroll/faseC-nabobygg-ovenfra.jpg --detaljer ../kontroll/faseC-nabobygg-restavvik.jpg \
        --perspektiv ../kontroll/faseC-nabobygg-perspektiv.jpg --adresser
    npx @gltf-transform/cli@4.5.1 draco --quantize-position 16 /tmp/nabobygg.glb ../../../assets/3d/geitevikja-nabobygg.glb

    --hent      henter bygningspunktene fra Matrikkelen på nytt (krever nett), ellers leses
                data/nabobygg-bygningspunkt.json
    --adresser  kontrollerer byggene mot adressepunktene, som i fase 7 (krever nett)

Metode, terskler og svakheter står i FASE-C-nabobygg.md. Kort:
  1. Samme byggkandidater som i fase 7 (plane flater over 2 m i overflatemodellen).
  2. Takflatene deles i plan med regionvekst og minste kvadraters tilpasning.
  3. Plan som møtes i en møne eller et valmgrat, hører til samme takkropp. Flater på ulike
     nivåer blir egne takkropper, så sammenvokste bygg deles der dataene viser et sprang.
  4. Hver takkropp får et rettvinklet fotavtrykk i takets egen retning, og kantene flyttes
     dit overflatemodellen går fra tak til bakke.
  5. Flatt tak, pulttak, saltak og valmtak tilpasses rutene innenfor fotavtrykket. Den
     enkleste formen som forklarer dataene, velges. Restavviket skrives ut for hvert bygg.
  6. Geometri: vegger, takflater med utstikk, takkant. Veggfarger og vinduer er ikke målt.

Kilde: Kartverket, Nasjonal høydemodell, 1 m, CC BY 4.0. Dataene viser området slik det
var da det ble laserskannet.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

try:
    import mapbox_earcut
    from PIL import Image
    from scipy import ndimage as ndi
    from scipy.interpolate import RegularGridInterpolator
    from scipy.optimize import least_squares
    from shapely import affinity, box, unary_union
    from shapely.geometry import LineString, MultiPolygon, Point, Polygon as Flate
    from shapely.geometry.polygon import orient
except ImportError as e:
    sys.exit(f"Mangler bibliotek ({e.name}). Installer med: pip install numpy scipy shapely mapbox_earcut matplotlib pillow")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bygg_modell  # noqa: E402
import bygg_omgivelser as omg  # noqa: E402
import finn_traer as ft  # noqa: E402

# Terskler. Alle er valg, ikke målinger på stedet. Se FASE-C-nabobygg.md.
PLAN_TOL_M = 0.20          # en rute hører til et takplan hvis den ligger så nær planet
FRO_RMS_M = 0.12           # regionveksten starter der 3 x 3 ruter er minst så plane
MIN_PLAN_RUTER = 8         # mindre plan brukes ikke
MAKS_TAKFALL = 1.2         # stigning (50 grader). Brattere plan er vegger, trær eller berg
MIN_TAK_OVER_M = 1.8       # et takplan må ligge minst så høyt over terrenget
SAMME_PLAN_M = 0.15        # to naboplan som forklarer hverandres ruter så godt, er ett plan
MONE_SPRANG_M = 0.15       # to plan møtes i en møne eller et grat hvis de krysser hverandre i skjøten, eller ligger så nær
MIN_FALL_MONE = 0.07       # stigning (4 grader). Slakere plan regnes som flate i grupperingen
MIN_KROPP_RUTER = 12       # mindre takkropper vises ikke
RUTE_FIN_M = 0.5           # maskevidde når fotavtrykket legges i takets egen retning
TOM_VEKT = 2.0             # en tom rute i rektangelet teller så mye mot som en takrute teller for
MIN_FLOY_M2 = 8.0          # en fløy må legge til minst så mye areal
MIN_FLOY_ANDEL = 0.08      # og minst så stor andel av takkroppen
MIN_FLOY_BREDDE_M = 2.5
MIN_HAKK_M2 = 4.0          # et innhukk i fotavtrykket må være minst så stort
MIN_HAKK_BREDDE_M = 1.5
ETT_PLAN_ANDEL = 0.75       # så stor andel av takkroppen må ligge innen 0,3 m fra ett plan for at fløyene slås sammen til ett fotavtrykk
KANT_SOK_M = 1.5           # så langt kan en kant flyttes fra rutenettet til overflatemodellens sprang
KANT_MAKS_UNDER_M = 1.5    # en rute ved kanten regnes som tak hvis den ligger nærmere taket enn bakken, og høyst så langt under taket
KANT_MIN_OVER_M = 1.2      # og minst så høyt over terrenget
KANT_INN_M = 0.7           # ruter nærmere kanten enn dette brukes ikke i tilpasningen (kanten er uskarp i 1 m ruter)
TRIM_ANDEL = 0.9           # restavviket regnes også uten de 10 prosent dårligste rutene (piper, arker, takvinduer)
VELG_FAKTOR = 1.3          # enkleste form velges hvis restavviket er høyst faktor x beste + tillegg
VELG_TILLEGG_M = 0.03
VELG_MAKS_M = 0.06          # men aldri mer enn så mye dårligere enn den beste
MIN_SALTAK_BREDDE_M = 4.0  # smalere deler får bare flatt tak eller pulttak
MIN_PULTFALL = 0.035       # stigning (2 grader). Slakere regnes som flatt
UAVKLART_RMS_M = 0.40      # dårligere tilpasning enn dette: takformen er uavklart, vises flatt på medianhøyde
MIN_GESIMS_M = 1.8         # lavere bygg vises ikke
MIN_BYGG_M2 = 10.0         # fotavtrykk innenfor veggene
MIN_FLOY_RUTER = 16        # en fløy må ha minst så mange ruter i tilpasningen for å vises
MAKS_TERRENGSPRANG_M = 5.0  # kandidater uten bygningspunkt på brattere grunn enn dette regnes som berg
PUNKT_NAER_M = 6.0         # et bygningspunkt i Matrikkelen støtter en takkropp innen denne avstanden
UBEKREFTET_RMS_M = 0.15    # kandidater uten bygningspunkt vises bare hvis taket er så plant
UBEKREFTET_ANDEL = 0.80    # og så stor andel av rutene ligger innen 0,3 m fra takflaten
KANT_UTSNITT_M = 1.0       # tak som ligger nærmere kanten av rutenettet enn dette, er kuttet og vises ikke
TAKUTSTIKK_M = 0.30        # antatt. Laseren måler takkanten, veggen står innenfor
TAKTYKKELSE_M = 0.25       # antatt. Gir en synlig takkant mellom vegg og tak
VEGG_NED_M = 0.5           # veggene føres så langt under laveste terrengpunkt, som i fase 7
# Vinduer. Ikke målt: laserdataene viser tak og terreng, ikke fasader. Flatene er satt inn for at veggene
# skal ligne bebodde hus, og er med vilje få, små og ujevnt fordelt, så de ikke tegner et rutenett.
# Hvilke plasser som får vindu, bredden og forskyvningen langs veggen følger en fast regel per bygningsdel,
# vegg og plass (crc32 av navnet), ikke et tilfeldig tall per kjøring. To kjøringer gir like filer.
VINDU = {"bredde": 1.0, "bredder": (0.8, 1.0, 1.3), "hoyde": 1.15, "brystning": 0.9, "etasje": 2.7, "avstand": 3.4,
         "min_vegg": 4.5, "andel": 0.62, "etasje_andel": 0.85, "flytt": 0.35, "ut": 0.05, "karm": 0.07}

# Veggfarger. Ikke målt: laserdata har ingen farge. Fase G: fargene er lagt i retningen eieren har observert i
# Google Street View (mai 2026): hvite rekkehus med enkelte mørkegrå fasader, et rødt hus med mørkt saltak og et
# hvitt hus med mørkt tak. Bildene er bare brukt som faktareferanse. Ingen farge er målt i dem, og hvilket bygg
# som har hvilken farge, er bare delvis avklart. Regelen under er fast (ikke tilfeldig per kjøring). Illustrasjon.
PALETT = [("hvit", "#E2E0D8"), ("brukket hvit", "#D5D1C5"), ("lys grå", "#B5B4AD"), ("brun beis", "#5C4838"), ("grå", "#8E8F8B"),
          ("hvit", "#E2E0D8"), ("mørk grå", "#4F5256"), ("rød", "#8C302B")]
# Rekkehus og andre sammenbygde boliger (Matrikkelens bygningstyper under) og bygg med flatt tak: hvite, og hver
# tredje gruppe mørk grå.
REKKEHUSTYPER = (121, 122, 123, 124, 131, 133, 135, 136, 141, 142, 143, 144, 145, 146)
# Faste valg. N21 og N22 er bygget rett nord for tomta (Matrikkelen: bygningstype 131, rekkehus, pulttak).
# Den største delen er hvit og endedelen mørk grå. N18 er valgt som det røde huset med saltak: hvilket hus
# som er rødt i virkeligheten, er ikke avklart.
FAST_FARGE = {"N21": "mørk grå", "N22": "hvit", "N18": "rød", "N19": "hvit", "N19b": "hvit"}
# Enebolig- og uthusgruppene veksler mellom disse (rød er holdt til ett hus)
ANDRE = ("hvit", "brukket hvit", "lys grå", "brun beis", "grå", "hvit", "mørk grå")
VEGG_NEDE = 0.86            # antatt. Veggfargen er litt mørkere nederst (sprut og mindre himmellys) enn øverst
TAKFARGE = "#3A3E43"        # mørk grå, antrasitt. Fase G: litt mørkere, takene på stedet er mørke
VINDUFARGE = "#39434A"      # grått glass som speiler himmelen. Lysere enn før, så vinduene ikke står som mørke ruter
KARMFARGE = "#BDBAB2"       # lyse, grå karmer, bare i filen til Blender
BOLIGTYPER = range(100, 200)   # Matrikkelens bygningstyper 1xx er boliger (og garasjer, uthus og naust: 18x)
UTEN_VINDU = range(180, 190)

ATTE = np.ones((3, 3), bool)
FIRE = ndi.generate_binary_structure(2, 1)
WFS_BYGNINGSPUNKT = "https://wcs.geonorge.no/skwms1/wfs.matrikkelen-bygningspunkt"


# ------------------------------------------------------------------ små hjelpere

def lin(hex_: str) -> list[float]:
    """sRGB-heks til lineære verdier, slik glTF vil ha dem."""
    c = np.array([int(hex_[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return [round(float(x), 4) for x in np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)]


def trimmet_rms(res: np.ndarray, andel: float = TRIM_ANDEL) -> float:
    a = np.sort(np.abs(res))
    return float(np.sqrt(np.mean(a[:max(int(np.ceil(len(a) * andel)), 1)] ** 2)))


def plan_lsq(x, y, z):
    k, *_ = np.linalg.lstsq(np.column_stack([x, y, np.ones_like(x)]), z, rcond=None)
    return k


def flate(planer, u, v):
    """Takflaten: det laveste av planene i hvert punkt. z = a u + b v + c."""
    return np.min([a * u + b * v + c for a, b, c in planer], axis=0)


class Ramme:
    """Takets eget koordinatsystem: u langs den ene veggretningen, v langs den andre."""

    def __init__(self, e0, n0, theta):
        self.e0, self.n0, self.theta, self.c, self.s = float(e0), float(n0), float(theta), np.cos(theta), np.sin(theta)

    def til(self, e, n):
        de, dn = np.asarray(e) - self.e0, np.asarray(n) - self.n0
        return de * self.c + dn * self.s, -de * self.s + dn * self.c

    def fra(self, u, v):
        u, v = np.asarray(u), np.asarray(v)
        return self.e0 + u * self.c - v * self.s, self.n0 + u * self.s + v * self.c

    def flate_utm(self, f):
        return affinity.translate(affinity.rotate(f, self.theta, origin=(0, 0), use_radians=True), self.e0, self.n0)


# ------------------------------------------------------------------ 1. takplan

def segmenter(z: np.ndarray, kand: np.ndarray, rms: np.ndarray):
    """Regionvekst av plan i et utsnitt. Starter der flaten er jevnest, vokser én rute om gangen og
    tilpasser planet på nytt for hver runde. Fast rekkefølge, så resultatet er likt fra gang til gang."""
    yy, xx = np.mgrid[0:z.shape[0], 0:z.shape[1]].astype(float)
    merke, plan = np.zeros(z.shape, np.int32), []
    fro = np.argwhere(kand & (rms < FRO_RMS_M))
    fro = fro[np.argsort(rms[fro[:, 0], fro[:, 1]], kind="stable")]
    for r, c in fro:
        if merke[r, c]:
            continue
        ledig = kand & (merke == 0)
        reg = np.zeros_like(kand)
        reg[max(r - 1, 0):r + 2, max(c - 1, 0):c + 2] = True
        reg &= ledig
        if reg.sum() < 5:
            continue
        m = None
        for _ in range(60):
            k = plan_lsq(xx[reg], yy[reg], z[reg])
            ok = (reg | ndi.binary_dilation(reg, FIRE)) & ledig & (np.abs(z - (k[0] * xx + k[1] * yy + k[2])) < PLAN_TOL_M)
            m, _n = ndi.label(ok, FIRE)
            if m[r, c] == 0:
                break
            ny = m == m[r, c]
            if (ny == reg).all():
                break
            reg = ny
        if m is not None and m[r, c] != 0 and reg.sum() >= MIN_PLAN_RUTER:
            plan.append(plan_lsq(xx[reg], yy[reg], z[reg]))
            merke[reg] = len(plan)
    return merke, plan


def del_etter_mone(medl: list, seg: list, rel: dict, skjot_n: dict) -> list:
    """Deler en gruppe takplan som har møner i to retninger (vinkel- og T-formede tak) i én del per
    møne. Valmflater og andre enkeltplan følger den delen de grenser mest til."""
    skra = [a for a in medl if seg[a]["fall"] >= MIN_FALL_MONE]
    if len(skra) < 4:
        return [medl]
    fi = {a: np.arctan2(seg[a]["p"][1], seg[a]["p"][0]) for a in skra}
    theta = np.angle(sum(seg[a]["m"].sum() * seg[a]["fall"] * np.exp(4j * fi[a]) for a in skra)) / 4
    klasse = {a: int(abs(np.sin(fi[a] - theta)) > abs(np.cos(fi[a] - theta))) for a in skra}
    rot = {a: a for a in medl}

    def finn(a):
        while rot[a] != a:
            a = rot[a]
        return a

    for a in skra:
        for b in skra:
            if a < b and (a, b) in rel and klasse[a] == klasse[b]:
                rot[finn(a)] = finn(b)
    under = {}
    for a in medl:
        under.setdefault(finn(a), []).append(a)
    under = list(under.values())
    har_mone = [any(rel.get((a, b)) == "mone" and np.cos(fi[a] - fi[b]) < -0.7 for a in g for b in g if a in fi and b in fi)
                and sum(seg[a]["m"].sum() for a in g) >= 20 for g in under]
    if sum(har_mone) < 2:
        return [medl]
    hoved = [g for g, ok in zip(under, har_mone) if ok]
    for g, ok in zip(under, har_mone):
        if not ok:
            grense = [sum(skjot_n.get((a, b), 0) for a in g for b in h) for h in hoved]
            hoved[int(np.argmax(grense))].extend(g)
    return hoved


def finn_kropper(k: dict, dom: np.ndarray, dtm: np.ndarray):
    """Deler byggkandidatene fra fase 7 i takkropper. Returnerer listen og et rutenett med nummeret
    til takkroppen i hver rute (0 = ingen)."""
    over = dom - dtm
    rms, _ = omg.planavvik(dom)
    komp, n = ndi.label(k["bygg"], ATTE)
    side = dom.shape[0]
    kropp, kropper = np.zeros(dom.shape, np.int32), []
    for i in range(1, n + 1):
        px = komp == i
        rr, cc = np.where(px)
        sl = (slice(max(rr.min() - 4, 0), min(rr.max() + 5, side)), slice(max(cc.min() - 4, 0), min(cc.max() + 5, side)))
        z, ov = dom[sl], over[sl]
        kand = ndi.binary_dilation(px, ATTE, iterations=2)[sl] & (ov >= 1.5)
        merke, plan = segmenter(z, kand, rms[sl])
        yy, xx = np.mgrid[0:z.shape[0], 0:z.shape[1]].astype(float)
        seg = []
        for j, p in enumerate(plan, 1):
            m = merke == j
            if np.hypot(p[0], p[1]) <= MAKS_TAKFALL and np.median(ov[m]) >= MIN_TAK_OVER_M:
                seg.append({"m": m, "p": p, "fall": float(np.hypot(p[0], p[1])), "z": p[0] * xx + p[1] * yy + p[2],
                            "naer": ndi.binary_dilation(m, ATTE, iterations=2)})
        # Hvilke plan hører sammen: samme plan delt i to, eller to plan som møtes i en møne eller et grat.
        rot = list(range(len(seg)))

        def finn(a):
            while rot[a] != a:
                rot[a] = rot[rot[a]]
                a = rot[a]
            return a

        rel, skjot_n = {}, {}
        for a in range(len(seg)):
            for b in range(a + 1, len(seg)):
                A, B = seg[a], seg[b]
                skjot = A["naer"] & B["naer"]
                if not skjot.any():
                    continue
                skjot_n[(a, b)] = skjot_n[(b, a)] = int(skjot.sum())
                likt = max(np.sqrt(np.mean((z - A["z"])[B["m"]] ** 2)), np.sqrt(np.mean((z - B["z"])[A["m"]] ** 2))) < SAMME_PLAN_M
                d = (A["z"] - B["z"])[skjot]
                mone = (min(A["fall"], B["fall"]) >= MIN_FALL_MONE and (d.min() < 0 < d.max() or np.abs(d).min() < MONE_SPRANG_M)
                        and (B["z"] - A["z"])[A["m"]].mean() > 0.15 and (A["z"] - B["z"])[B["m"]].mean() > 0.15)
                if likt or mone:
                    rot[finn(a)] = finn(b)
                    rel[(a, b)] = rel[(b, a)] = "likt" if likt else "mone"
        lab, segnr = np.zeros(z.shape, np.int32), np.full(z.shape, -1)
        grupper = {}
        for a in range(len(seg)):
            grupper.setdefault(finn(a), []).append(a)
        lokale = []
        for medlemmer in [u for g in grupper.values() for u in del_etter_mone(g, seg, rel, skjot_n)]:
            m = np.any([seg[a]["m"] for a in medlemmer], axis=0)
            if m.sum() < MIN_KROPP_RUTER:
                continue
            lokale.append(medlemmer)
            lab[m] = len(lokale)
            for a in medlemmer:
                segnr[seg[a]["m"]] = a
        if not lokale:
            continue
        # Ruter uten plan (takkant, møne, piper) legges til nærmeste takkropp, høyst to ruter unna, hvis de
        # ligger nær planet der: litt over (pipe, møne) eller et stykke under (uskarp kant). Ikke et høyere nabotak.
        avst, (ir, ic) = ndi.distance_transform_edt(lab == 0, return_indices=True)
        ta = (px[sl] | kand) & (ov >= omg.MIN_HOYDE_M) & (lab == 0) & (avst <= 2.0)
        for r_, c_ in np.argwhere(ta):
            d = z[r_, c_] - seg[segnr[ir[r_, c_], ic[r_, c_]]]["z"][r_, c_]
            if -1.5 <= d <= 0.7:
                lab[r_, c_] = lab[ir[r_, c_], ic[r_, c_]]
        for nr, medlemmer in enumerate(lokale, 1):
            m = (lab == nr) & (kropp[sl] == 0)
            gid = len(kropper) + 1
            kropp[sl][m] = gid
            r_, c_ = np.where(m)
            kropper.append({"nr": gid, "komp": i, "rc": (r_ + sl[0].start, c_ + sl[1].start),
                            "plan": [(int(seg[a]["m"].sum()), float(seg[a]["p"][0]), float(seg[a]["p"][1])) for a in medlemmer]})
    return kropper, kropp, komp


# ------------------------------------------------------------------ 2. retning og fotavtrykk

def minste_ramme(e, n):
    """Retningen der rektangelet rundt punktene er minst. Søker 0,5 grader om gangen i en kvart omdreining."""
    best = (np.inf, 0.0)
    for grad in np.arange(-45, 45, 0.5):
        t = np.radians(grad)
        u, v = e * np.cos(t) + n * np.sin(t), -e * np.sin(t) + n * np.cos(t)
        a = (np.ptp(u) + 1) * (np.ptp(v) + 1)
        if a < best[0] - 1e-9:
            best = (a, t)
    return best


def retning(b: dict, vest, sor):
    """Takets retning: fra takplanenes fall når taket har fall, ellers fra fotavtrykket."""
    r, c = b["rc"]
    e, n = vest + c + 0.5, sor + r + 0.5
    w = sum(ant * np.hypot(ga, gb) * np.exp(4j * np.arctan2(gb, ga)) for ant, ga, gb in b["plan"] if np.hypot(ga, gb) >= MIN_FALL_MONE)
    areal, t_min = minste_ramme(e, n)
    if abs(w) > 1.0:
        return float(np.angle(w) / 4), "takfall", areal
    return float(t_min), "fotavtrykk", areal


def storste_sum(w: np.ndarray):
    """Rektangelet med størst sum i et rutenett av vekter (i0, i1, j0, j1, sum), halvåpne grenser."""
    ny, nx = w.shape
    c = np.vstack([np.zeros((1, nx)), np.cumsum(w, axis=0)])
    best = (-np.inf, 0, 0, 0, 0)
    kol = np.arange(nx + 1)
    for i0 in range(ny):
        s = c[i0 + 1:] - c[i0]
        p = np.concatenate([np.zeros((s.shape[0], 1)), np.cumsum(s, axis=1)], axis=1)
        mn = np.minimum.accumulate(p, axis=1)
        hvor = np.maximum.accumulate(np.where(p == mn, kol, 0), axis=1)
        d = p[:, 1:] - mn[:, :-1]
        a = np.unravel_index(np.argmax(d), d.shape)
        if d[a] > best[0] + 1e-9:
            best = (float(d[a]), i0, i0 + a[0] + 1, int(hvor[a[0], a[1]]), a[1] + 1)
    return best[1], best[2], best[3], best[4], best[0]


def dekk(b: dict, ram: Ramme, kropp: np.ndarray, vest, sor):
    """Legger takkroppen i sin egen retning og dekker den med ett eller flere rektangler. Det første er
    rektangelet som avviker minst fra rutene, de neste er fløyer som legger til nok areal."""
    r, c = b["rc"]
    u, v = ram.til(vest + c + 0.5, sor + r + 0.5)
    d = RUTE_FIN_M
    u0, v0 = np.floor(u.min() - 2), np.floor(v.min() - 2)
    nu, nv = int((np.ceil(u.max() + 2) - u0) / d), int((np.ceil(v.max() + 2) - v0) / d)
    gu, gv = np.meshgrid(u0 + (np.arange(nu) + 0.5) * d, v0 + (np.arange(nv) + 0.5) * d)
    ge, gn = ram.fra(gu, gv)
    rr, cc = np.floor(gn - sor).astype(int), np.floor(ge - vest).astype(int)
    inne = (rr >= 0) & (rr < kropp.shape[0]) & (cc >= 0) & (cc < kropp.shape[1])
    g = np.zeros(gu.shape, bool)
    g[inne] = kropp[rr[inne], cc[inne]] == b["nr"]
    vekt = np.where(g, 1.0, -TOM_VEKT)
    dekket, ut = np.zeros_like(g), []
    for _ in range(5):
        i0, i1, j0, j1, s = storste_sum(np.where(dekket, -TOM_VEKT, vekt))
        if ut:                                                        # fløy: bare så langt den legger til nytt areal
            ny = g[i0:i1, j0:j1] & ~dekket[i0:i1, j0:j1]
            if not ny.any():
                break
            ri, ci = np.flatnonzero(ny.any(axis=1)), np.flatnonzero(ny.any(axis=0))
            i0, i1, j0, j1 = i0 + ri[0], i0 + ri[-1] + 1, j0 + ci[0], j0 + ci[-1] + 1
            nytt = (g[i0:i1, j0:j1] & ~dekket[i0:i1, j0:j1]).sum() * d * d
            if nytt < max(MIN_FLOY_M2, MIN_FLOY_ANDEL * g.sum() * d * d) or min(i1 - i0, j1 - j0) * d < MIN_FLOY_BREDDE_M:
                break
        ut.append((u0 + j0 * d, u0 + j1 * d, v0 + i0 * d, v0 + i1 * d))
        dekket[i0:i1, j0:j1] = True
    # Hakk: tomme hjørner og innhukk i det som er dekket. Brukes bare for tak med ett plan.
    hakk, igjen = [], dekket.copy()
    for _ in range(4):
        i0, i1, j0, j1, s = storste_sum(np.where(igjen & ~g, 1.0, np.where(igjen & g, -TOM_VEKT, 0.0)))
        tomt = igjen[i0:i1, j0:j1] & ~g[i0:i1, j0:j1]
        if not tomt.any():
            break
        ri, ci = np.flatnonzero(tomt.any(axis=1)), np.flatnonzero(tomt.any(axis=0))
        i0, i1, j0, j1 = i0 + ri[0], i0 + ri[-1] + 1, j0 + ci[0], j0 + ci[-1] + 1
        if s * d * d < MIN_HAKK_M2 or min(i1 - i0, j1 - j0) * d < MIN_HAKK_BREDDE_M:
            break
        hakk.append((u0 + j0 * d, u0 + j1 * d, v0 + i0 * d, v0 + i1 * d))
        igjen[i0:i1, j0:j1] = False
    return ut, hakk


# ------------------------------------------------------------------ 3. takform

def tilpass(u, v, z, r, bare_ett_plan=False):
    """Tilpasser flatt tak, pulttak, saltak og valmtak til rutene (u, v, z) innenfor rektangelet r.
    Returnerer alle formene som lot seg tilpasse, med restavvik."""
    u0, u1, v0, v1 = r
    ut = []
    kw = dict(loss="soft_l1", f_scale=0.15)

    def legg(form, npar, planer, **mer):
        res = z - flate(planer, u, v)
        ut.append({"form": form, "npar": npar, "planer": [tuple(float(x) for x in p) for p in planer],
                   "rms": float(np.sqrt(np.mean(res ** 2))), "rms_t": trimmet_rms(res), **mer})

    med = float(np.median(z))
    legg("flatt", 1, [(0, 0, med)])
    for akse, t in (("v", v), ("u", u)):
        x = least_squares(lambda x: x[0] * t + x[1] - z, [0, med], **kw).x
        if abs(x[0]) >= MIN_PULTFALL:
            legg("pulttak", 2, [(0, x[0], x[1])] if akse == "v" else [(x[0], 0, x[1])], fall_langs=akse)
    x = least_squares(lambda x: x[0] * u + x[1] * v + x[2] - z, [0, 0, med], **kw).x
    if np.hypot(x[0], x[1]) >= MIN_PULTFALL:
        legg("pulttak", 3, [tuple(x)], fall_langs="skrått")
    if bare_ett_plan:
        return ut
    for akse in ("u", "v"):                                           # mønet langs u eller langs v
        a, b = (u, v) if akse == "u" else (v, u)
        (a0, a1), (b0, b1) = ((u0, u1), (v0, v1)) if akse == "u" else ((v0, v1), (u0, u1))
        if b1 - b0 < 3.0 or a1 - a0 < 2.0:
            continue
        sal = lambda x: x[0] - np.maximum(x[2] * (x[1] - b), x[3] * (b - x[1]))
        best = None
        for f in (0.5, 0.3, 0.7):
            try:
                s = least_squares(lambda x: sal(x) - z, [np.percentile(z, 95), b0 + f * (b1 - b0), 0.5, 0.5],
                                  bounds=([-np.inf, b0 + 0.8, 0.03, 0.03], [np.inf, b1 - 0.8, MAKS_TAKFALL, MAKS_TAKFALL]), **kw)
            except ValueError:
                continue
            if best is None or s.cost < best.cost - 1e-9:
                best = s
        if best is None:
            continue
        h, m, s1, s2 = best.x
        andel = float((b < m).mean())
        if min(andel, 1 - andel) < 0.12 or min((b < m).sum(), (b >= m).sum()) < 6 or min(s1, s2) < MIN_FALL_MONE:
            continue                                                  # nesten alt ligger på én side, eller den ene siden er flat
        to = [(0, s1, h - s1 * m), (0, -s2, h + s2 * m)] if akse == "u" else [(s1, 0, h - s1 * m), (-s2, 0, h + s2 * m)]
        legg("saltak", 4, to, mone_langs=akse, mone_kote=float(h), mone_pos=float(m))
        # Valm: et skrått plan i hver ende. Hvert plan har egen høyde ved enden (c) og eget fall (s).
        gesims = h - max(s1 * (m - b0), s2 * (b1 - m))
        valm = lambda x: np.minimum(sal(x), np.minimum(x[4] + x[5] * (a - a0), x[6] + x[7] * (a1 - a)))
        try:
            s = least_squares(lambda x: valm(x) - z, [h, m, s1, s2, gesims, max(s1, 0.3), gesims, max(s2, 0.3)],
                              bounds=([-np.inf, b0 + 0.8, 0.03, 0.03, gesims - 2, 0.1, gesims - 2, 0.1],
                                      [np.inf, b1 - 0.8, MAKS_TAKFALL, MAKS_TAKFALL, h + 0.01, MAKS_TAKFALL, h + 0.01, MAKS_TAKFALL]), **kw)
        except ValueError:
            continue
        x = s.x
        base = sal(x)
        ender = [(x[4], x[5], a0, +1), (x[6], x[7], a1, -1)]
        snitt = (x[2] + x[3]) / 2                                     # valmen skal ha et fall som ligner hovedtakets
        gyldig = [c_ < x[0] - 0.5 and 0.5 * snitt <= s_ <= 2.0 * snitt and int((c_ + s_ * fortegn * (a - pos) < base - 0.03).sum()) >= 6
                  for c_, s_, pos, fortegn in ender]
        if not any(gyldig) or min(x[2], x[3]) < MIN_FALL_MONE:
            continue
        h, m, s1, s2 = x[:4]
        planer = [(0, s1, h - s1 * m), (0, -s2, h + s2 * m)] if akse == "u" else [(s1, 0, h - s1 * m), (-s2, 0, h + s2 * m)]
        for (c_, s_, pos, fortegn), ok in zip(ender, gyldig):
            if ok:
                planer.append((fortegn * s_, 0, c_ - fortegn * s_ * pos) if akse == "u" else (0, fortegn * s_, c_ - fortegn * s_ * pos))
        legg("valmtak", 4 + 2 * sum(gyldig), planer, mone_langs=akse, mone_kote=float(h), mone_pos=float(m), valm_ender=int(sum(gyldig)))
    return ut


def velg(modeller: list[dict]) -> dict:
    """Den enkleste formen som forklarer dataene nesten like godt som den beste."""
    best = min(m["rms_t"] for m in modeller)
    for m in sorted(modeller, key=lambda m: (m["npar"], m["rms_t"])):
        if m["rms_t"] <= min(VELG_FAKTOR * best + VELG_TILLEGG_M, best + VELG_MAKS_M):
            return m
    raise AssertionError


# ------------------------------------------------------------------ 4. kanter

def flytt_kanter(r, q, planer, nr, sok=KANT_SOK_M):
    """Flytter hver kant av rektangelet dit rutene går fra tak til ikke tak. Kanten settes der
    færrest ruter havner på feil side."""
    r, r0 = list(r), tuple(r)
    u, v = q["u"], q["v"]
    for _ in range(2):
        for i in range(4):
            tak = pa_taket(q, planer, nr, r)
            langs, tvers = (v, u) if i < 2 else (u, v)                # kant 0 og 1 er u-grensene, 2 og 3 v-grensene
            l0, l1 = (r[2], r[3]) if i < 2 else (r[0], r[1])
            ta = (langs > l0 + 0.7) & (langs < l1 - 0.7) & (np.abs(tvers - r0[i]) <= sok + 1.0)
            if ta.sum() < 4:
                continue
            x, t = tvers[ta], tak[ta]
            inn = (i % 2 == 0)                                        # nedre grense: taket ligger over kanten
            kand = np.arange(r0[i] - sok, r0[i] + sok + 1e-9, 0.05)      # aldri lenger enn sok fra utgangspunktet
            feil = np.array([((t & (x < k)) | (~t & (x > k))).sum() if inn else ((t & (x > k)) | (~t & (x < k))).sum() for k in kand])
            best = np.flatnonzero(feil == feil.min())
            if best[0] == 0 or best[-1] == len(kand) - 1:
                continue                                              # ingen tydelig kant innenfor søket: behold
            r[i] = float(kand[best].mean())
    return tuple(r)


# ------------------------------------------------------------------ 5. fra takkropp til bygningsdel

class Felt:
    """Rutenettene og det som trengs for å hente rutene i og rundt et rektangel."""

    def __init__(self, meta, dtm, dom, kropp, bakke):
        self.vest, self.sor, self.side = meta["vest"], meta["sor"], meta["side_m"]
        self.dtm, self.dom, self.kropp, self.bakke = dtm, dom, kropp, bakke
        akse = (self.sor + 0.5 + np.arange(self.side), self.vest + 0.5 + np.arange(self.side))
        self.dtm_i = RegularGridInterpolator(akse, dtm, bounds_error=False, fill_value=None)
        self.bakke_i = RegularGridInterpolator(akse, bakke, bounds_error=False, fill_value=None)

    def ruter(self, ram: Ramme, r, margin=3.0):
        hj = [(r[0] - margin, r[2] - margin), (r[1] + margin, r[2] - margin), (r[1] + margin, r[3] + margin), (r[0] - margin, r[3] + margin)]
        e, n = ram.fra(*np.array(hj).T)
        c0, c1 = max(int(np.floor(e.min() - self.vest)), 0), min(int(np.ceil(e.max() - self.vest)), self.side)
        r0, r1 = max(int(np.floor(n.min() - self.sor)), 0), min(int(np.ceil(n.max() - self.sor)), self.side)
        rr, cc = [x.ravel() for x in np.mgrid[r0:r1, c0:c1]]
        u, v = ram.til(self.vest + cc + 0.5, self.sor + rr + 0.5)
        return {"u": u, "v": v, "z": self.dom[rr, cc], "t": self.dtm[rr, cc], "k": self.kropp[rr, cc]}


def pa_taket(q, planer, nr, r=None):
    """Ruter som ligger på takflaten: nær modellen, og nærmere taket enn bakken der kanten er uskarp.
    Utenfor rektangelet r regnes taket som minst like høyt som ved kanten, så et bratt tak ikke
    følger den uskarpe kanten nedover mot bakken."""
    f = flate(planer, q["u"], q["v"])
    if r is not None:
        f = np.maximum(f, flate(planer, np.clip(q["u"], r[0], r[1]), np.clip(q["v"], r[2], r[3])))
    return ((q["z"] - f <= 0.7) & (f - q["z"] <= np.clip(0.5 * (f - q["t"]), 0.5, KANT_MAKS_UNDER_M)) & (f - q["t"] >= 1.5) & (q["z"] - q["t"] >= KANT_MIN_OVER_M)
            & ((q["k"] == 0) | (q["k"] == nr)))


def inni(q, r, nr, inn=KANT_INN_M):
    ta = (q["u"] > r[0] + inn) & (q["u"] < r[1] - inn) & (q["v"] > r[2] + inn) & (q["v"] < r[3] - inn) & ((q["k"] == 0) | (q["k"] == nr))
    if ta.sum() < 8 and inn > 0.3:
        return inni(q, r, nr, 0.3)
    return ta


def lag_deler(b: dict, felt: Felt, retninger: dict) -> list[dict]:
    """Fra takkropp til én eller flere bygningsdeler med fotavtrykk (i rammen), takplan og restavvik."""
    r_, c_ = b["rc"]
    e, n = felt.vest + c_ + 0.5, felt.sor + r_ + 0.5
    theta, kilde, areal_min = retning(b, felt.vest, felt.sor)
    if kilde == "fotavtrykk" and b["komp"] in retninger:
        # Flatt tak inntil et tak med fall: bruk naboens retning hvis fotavtrykket passer nesten like godt i den.
        t2 = retninger[b["komp"]]
        u, v = e * np.cos(t2) + n * np.sin(t2), -e * np.sin(t2) + n * np.cos(t2)
        if (np.ptp(u) + 1) * (np.ptp(v) + 1) <= 1.08 * areal_min:
            theta, kilde = t2, "nabotak"
    ram = Ramme(e.mean(), n.mean(), theta)
    rekt, hakk = dekk(b, ram, felt.kropp, felt.vest, felt.sor)
    alle = (min(r[0] for r in rekt), max(r[1] for r in rekt), min(r[2] for r in rekt), max(r[3] for r in rekt))
    q = felt.ruter(ram, alle)
    egne = q["k"] == b["nr"]
    deler = []
    ett = velg(tilpass(q["u"][egne], q["v"][egne], q["z"][egne], alle, bare_ett_plan=True))
    if (len(rekt) > 1 or hakk) and (np.abs(q["z"][egne] - flate(ett["planer"], q["u"][egne], q["v"][egne])) <= 0.3).mean() >= ETT_PLAN_ANDEL:
        # Ett plan over flere rektangler: flatt tak eller pulttak med vinkler i fotavtrykket.
        omriss = unary_union([box(r[0], r[2], r[1], r[3]) for r in (flytt_kanter(r, q, ett["planer"], b["nr"]) for r in rekt)])
        omriss = omriss.difference(unary_union([box(h[0], h[2], h[1], h[3]).buffer(0.01, join_style=2) for h in hakk])) if hakk else omriss
        omriss = omriss.buffer(0.4, join_style=2).buffer(-0.8, join_style=2).buffer(0.4, join_style=2)
        if omriss.geom_type == "MultiPolygon":
            omriss = max(omriss.geoms, key=lambda g: g.area)
        omriss = orient(Flate(omriss.exterior).simplify(0.05))
        from shapely import contains_xy
        ta = contains_xy(omriss.buffer(-KANT_INN_M), q["u"], q["v"]) & ((q["k"] == 0) | (q["k"] == b["nr"]))
        deler.append({"omriss": omriss, "ruter": ta, "bare_ett_plan": True})
    else:
        for i, r in enumerate(rekt):
            ta = inni(q, r, b["nr"])
            if i:                                                     # fløy: bare rutene utenfor hovedrektanglene
                for r0 in rekt[:i]:
                    ta &= ~((q["u"] > r0[0]) & (q["u"] < r0[1]) & (q["v"] > r0[2]) & (q["v"] < r0[3]))
            if ta.sum() < 6:
                continue
            m = velg(tilpass(q["u"][ta], q["v"][ta], q["z"][ta], r, bare_ett_plan=min(r[1] - r[0], r[3] - r[2]) < MIN_SALTAK_BREDDE_M))
            r2 = flytt_kanter(r, q, m["planer"], b["nr"])
            if min(r2[1] - r2[0], r2[3] - r2[2]) < 2.0:
                continue
            ta = inni(q, r2, b["nr"])
            if i:
                for d in deler:
                    ta &= ~d["ruter_alle"]
            if ta.sum() < 6:
                continue
            deler.append({"omriss": orient(box(r2[0], r2[2], r2[1], r2[3])), "rekt": r2, "ruter": ta, "floy": bool(i),
                          "bare_ett_plan": min(r2[1] - r2[0], r2[3] - r2[2]) < MIN_SALTAK_BREDDE_M,
                          "ruter_alle": (q["u"] > r2[0]) & (q["u"] < r2[1]) & (q["v"] > r2[2]) & (q["v"] < r2[3])})
    ut = []
    for d in deler:
        ta = d["ruter"]
        u, v, z = q["u"][ta], q["v"][ta], q["z"][ta]
        gr = d["omriss"].bounds
        m = velg(tilpass(u, v, z, (gr[0], gr[2], gr[1], gr[3]), bare_ett_plan=d.get("bare_ett_plan", False)))
        if m["rms_t"] > UAVKLART_RMS_M:
            if d.get("floy"):
                continue                                              # en fløy uten avklart takform vises ikke
            m = {"form": "uavklart", "npar": 1, "planer": [(0.0, 0.0, float(np.median(z)))], "tilpasset": m["form"]}
        res = z - flate(m["planer"], u, v)
        m.update({"rms": float(np.sqrt(np.mean(res ** 2))), "rms_t": trimmet_rms(res), "andel_03": float((np.abs(res) <= 0.3).mean()),
                  "ruter": int(ta.sum()), "storste_avvik": float(np.abs(res).max())})
        ut.append({"kropp": b["nr"], "komp": b["komp"], "ram": ram, "retning_fra": kilde, "omriss": d["omriss"], "rekt": d.get("rekt"),
                   "floy": d.get("floy", False), "modell": m})
    return ut


def blandet_bakke(modell: dict, felt_meta: dict, dtm: np.ndarray, E, N):
    """Terrenget slik det står i 3D-modellen: tomtas eget nær tomta, høydemodellen ellers. Som i bygg_omgivelser.py."""
    tt = bygg_modell.terreng(modell)
    te, tn = np.unique(tt["p"][:, 0]), np.unique(tt["p"][:, 1])
    tomt_z = RegularGridInterpolator((tn, te), tt["ny"].reshape(len(tn), len(te)))
    rekt = (te[0], tn[0], te[-1], tn[-1])
    kant = tomt_z(np.column_stack([np.clip(N, rekt[1], rekt[3]).ravel(), np.clip(E, rekt[0], rekt[2]).ravel()])).reshape(N.shape)
    w = omg.glatt(omg.avstand_utenfor(E, N, rekt) / omg.OVERGANG_M)
    return kant * (1 - w) + dtm * w


def hent_bygningspunkt(utsnitt, margin=20) -> list:
    """Bygningspunktene i Matrikkelen innenfor utsnittet: posisjon, bygningstype og status. Ingen andre felt lagres."""
    import re
    import urllib.request
    v, s, o, n = utsnitt[0] - margin, utsnitt[1] - margin, utsnitt[2] + margin, utsnitt[3] + margin
    url = (f"{WFS_BYGNINGSPUNKT}?service=WFS&version=2.0.0&request=GetFeature&typeNames=app:Bygning"
           f"&srsName=urn:ogc:def:crs:EPSG::25832&bbox={v},{s},{o},{n},urn:ogc:def:crs:EPSG::25832&count=2000")
    with urllib.request.urlopen(url, timeout=120) as svar:
        x = svar.read().decode("utf-8")
    ut = []
    for blokk in x.split("<app:Bygning ")[1:]:
        pos = re.search(r"<gml:pos>([\d.]+) ([\d.]+)</gml:pos>", blokk)
        typ = re.search(r"<app:bygningstype>(\d+)</app:bygningstype>", blokk)
        status = re.search(r"<app:bygningsstatus>(\w+)</app:bygningsstatus>", blokk)
        if pos:
            ut.append([round(float(pos.group(1)), 1), round(float(pos.group(2)), 1), int(typ.group(1)) if typ else None, status.group(1) if status else None])
    return sorted(ut)


# ------------------------------------------------------------------ 6. geometri

def halvplan(n, c, stor=1e4):
    """Flaten der n . x + c <= 0, som et stort polygon. None betyr hele planet, False ingenting."""
    lengde = float(np.hypot(*n))
    if lengde < 1e-9:
        return None if c <= 0 else False
    nh = np.array(n) / lengde
    p0, t = -c * nh / lengde, np.array([-nh[1], nh[0]])
    return Flate([p0 + stor * t, p0 - stor * t, p0 - stor * t - stor * nh, p0 + stor * t - stor * nh])


def takflater(omriss, planer) -> list:
    """Deler takets omriss i ett polygon per takplan: der planet er det laveste."""
    ut = []
    for k, (a, b, c) in enumerate(planer):
        f = omriss
        for j, (a2, b2, c2) in enumerate(planer):
            if j == k:
                continue
            h = halvplan((a - a2, b - b2), c - c2)
            if h is False:
                f = None
                break
            if h is not None:
                f = f.intersection(h)
        if f is None or f.is_empty:
            continue
        for g in (f.geoms if hasattr(f, "geoms") else [f]):
            if g.geom_type == "Polygon" and g.area > 0.05:
                ut.append((orient(g), k))
    return ut


class Nett:
    """Samler trekanter med posisjon, normal og UV for ett materiale. Koordinater i modellen (x øst, y opp, z sør)."""

    def __init__(self):
        self.p, self.n, self.uv, self.f, self.c = [], [], [], [], []

    def legg(self, pkt, uv, tri, onsket, farge=None):
        pkt, uv = np.asarray(pkt, float), np.asarray(uv, float)
        n0 = len(self.p)
        for a, b, c in tri:
            nrm = np.cross(pkt[b] - pkt[a], pkt[c] - pkt[a])
            lengde = np.linalg.norm(nrm)
            if lengde < 1e-10:
                continue
            if np.dot(nrm, onsket) < 0:
                b, c, nrm = c, b, -nrm
            for i in (a, b, c):                                       # egne hjørner per trekant: skarpe kanter
                self.p.append(pkt[i]); self.n.append(nrm / lengde); self.uv.append(uv[i])
                if farge is not None:                                 # én farge for flaten, eller én per hjørne
                    self.c.append(farge[i] if np.ndim(farge) == 2 else farge)
            k = len(self.p)
            self.f.append((k - 3, k - 2, k - 1))
        return len(self.p) - n0

    def data(self):
        if not self.p:
            return None
        # Slå sammen like hjørner (samme posisjon, normal, UV og farge), så filen ikke blir større enn nødvendig.
        alle = np.hstack([np.array(self.p), np.array(self.n), np.array(self.uv)] + ([np.array(self.c)] if self.c else []))
        _, forste, tilbake = np.unique(np.round(alle, 4), axis=0, return_index=True, return_inverse=True)
        rekke = np.argsort(forste)                                    # behold rekkefølgen hjørnene kom i
        ny = np.empty(len(rekke), int)
        ny[rekke] = np.arange(len(rekke))
        alle = alle[forste[rekke]]
        return {"p": alle[:, :3].astype(np.float32), "n": alle[:, 3:6].astype(np.float32), "uv": alle[:, 6:8].astype(np.float32),
                "c": alle[:, 8:11].astype(np.float32) if self.c else None, "f": ny[tilbake.reshape(-1)[np.array(self.f)]].astype(np.uint32)}


def bygg_geometri(d: dict, felt: Felt, origo: dict, farge, vinduer: bool) -> dict:
    """Vegger, tak med utstikk og takkant, og vindusflater, for én bygningsdel.
    d["tak_geo"] er takets omriss og d["vegg_geo"] veggenes omriss, begge i delens egen ramme."""
    ram, planer, omriss, veggflate = d["ram"], d["modell"]["planer"], d["tak_geo"], d["vegg_geo"]
    t = TAKTYKKELSE_M

    def mod(u, v, z):                                                 # fra rammen til modellkoordinater
        e, n = ram.fra(u, v)
        return np.column_stack([np.asarray(e) - origo["utm"][0], np.asarray(z, float) - origo["kote"], -(np.asarray(n) - origo["utm"][1])])

    def retn(du, dv):                                                 # vannrett retning i rammen til modellkoordinater
        return np.array([du * ram.c - dv * ram.s, 0.0, -(du * ram.s + dv * ram.c)])

    vegg, tak, vindu, karm = Nett(), Nett(), Nett(), Nett()
    z_tak = lambda u, v: flate(planer, np.asarray(u, float), np.asarray(v, float))
    # ----- tak: overside, underside og takkant
    for f, k in takflater(omriss, planer):
        a, b, c = planer[k]
        ring = np.array(f.exterior.coords)[:-1]
        tri = mapbox_earcut.triangulate_float64(ring, np.array([len(ring)], dtype=np.uint32)).reshape(-1, 3)
        z = a * ring[:, 0] + b * ring[:, 1] + c
        g = float(np.hypot(a, b))
        if g > 1e-6:                                                  # UV i meter: på tvers av fallet, og langs fallet målt på takflaten
            du, dv = a / g, b / g
            uv = np.column_stack([-ring[:, 0] * dv + ring[:, 1] * du, (ring[:, 0] * du + ring[:, 1] * dv) * np.sqrt(1 + g * g)])
        else:
            uv = ring.copy()
        tak.legg(mod(ring[:, 0], ring[:, 1], z), uv, tri, (0, 1, 0))
        tak.legg(mod(ring[:, 0], ring[:, 1], z - t), ring, tri, (0, -1, 0))
        for i in range(len(ring)):                                    # takkanten der flaten ligger i omrisset
            p, q = ring[i], ring[(i + 1) % len(ring)]
            midt = (p + q) / 2
            lengde = float(np.hypot(*(q - p)))
            if lengde < 1e-4 or omriss.exterior.distance(Point(midt)) > 1e-6:
                continue
            ut = np.array([q[1] - p[1], p[0] - q[0]]) / lengde
            if omriss.contains(Point(midt + 0.01 * ut)):
                ut = -ut
            s0 = omriss.exterior.project(Point(p))
            zp, zq = a * p[0] + b * p[1] + c, a * q[0] + b * q[1] + c
            tak.legg(mod([p[0], q[0], q[0], p[0]], [p[1], q[1], q[1], p[1]], [zp - t, zq - t, zq, zp]),
                     [(s0, 0), (s0 + lengde, 0), (s0 + lengde, t), (s0, t)], [(0, 1, 2), (0, 2, 3)], retn(*ut))
    # ----- vegger: innenfor takkanten, fra under terrenget og opp til undersiden av taket
    vring = np.array(veggflate.exterior.coords)[:-1]
    te, tn = ram.fra(*np.array(veggflate.exterior.segmentize(0.5).coords).T)
    grunn = felt.bakke_i(np.column_stack([tn, te]))
    bunn = float(grunn.min()) - VEGG_NED_M
    omkrets = veggflate.exterior.length
    for f, k in takflater(veggflate.buffer(0.5, join_style=2), planer):
        a, b, c = planer[k]
        linje = veggflate.exterior.intersection(f)
        for l in (linje.geoms if hasattr(linje, "geoms") else [linje]):
            if l.geom_type != "LineString":
                continue
            ko = np.array(l.coords)
            for p, q in zip(ko[:-1], ko[1:]):
                lengde = float(np.hypot(*(q - p)))
                if lengde < 1e-4:
                    continue
                ut = np.array([q[1] - p[1], p[0] - q[0]]) / lengde
                if veggflate.contains(Point((p + q) / 2 + 0.01 * ut)):
                    ut = -ut
                s0, s1 = veggflate.exterior.project(Point(p)), veggflate.exterior.project(Point(q))
                if abs(s1 - s0) > omkrets / 2:                        # stykket krysser startpunktet på ringen
                    s1 += omkrets if s1 < s0 else -omkrets
                zp, zq = a * p[0] + b * p[1] + c - t, a * q[0] + b * q[1] + c - t
                if max(zp, zq) <= bunn + 0.05:
                    continue
                # Bare fargen i hjørnene endres: hjørnene i bunnen er mørkere enn de i toppen. Posisjonene er de samme.
                nede = [c_ * VEGG_NEDE for c_ in farge]
                vegg.legg(mod([p[0], q[0], q[0], p[0]], [p[1], q[1], q[1], p[1]], [bunn, bunn, zq, zp]),
                          [(s0, 0), (s1, 0), (s1, zq - bunn), (s0, zp - bunn)], [(0, 1, 2), (0, 2, 3)], retn(*ut),
                          np.array([nede, nede, farge, farge]))
    # ----- vinduer: bare flater, ikke målt. Få og ujevnt fordelt på vegger som er lange og høye nok.
    antall = 0
    if vinduer:
        gulv = float(grunn.max()) + 0.15
        andre = d.get("andre_vegger")

        def andel(*ledd):                                             # fast tall fra 0 til 1 for denne delen, veggen og plassen
            return zlib.crc32(":".join(str(x) for x in (d["id"],) + ledd).encode()) / 2 ** 32

        for i in range(len(vring)):
            p, q = vring[i], vring[(i + 1) % len(vring)]
            lengde = float(np.hypot(*(q - p)))
            n = int((lengde - 2.0) // VINDU["avstand"]) + 1 if lengde >= VINDU["min_vegg"] else 0
            if n <= 0:
                continue
            langs = (q - p) / lengde
            ut = np.array([langs[1], -langs[0]])
            if veggflate.contains(Point((p + q) / 2 + 0.01 * ut)):
                ut = -ut
            for j in range(n):
                if andel(i, j, "plass") >= VINDU["andel"]:
                    continue                                          # denne plassen står uten vindu
                bredde = VINDU["bredder"][int(andel(i, j, "bredde") * len(VINDU["bredder"])) % len(VINDU["bredder"])]
                s_ = (lengde - (n - 1) * VINDU["avstand"]) / 2 + j * VINDU["avstand"] + (andel(i, j, "flytt") - 0.5) * 2 * VINDU["flytt"]
                s_ = min(max(s_, bredde / 2 + 0.6), lengde - bredde / 2 - 0.6)
                midt = p + langs * s_
                if andre is not None and andre.distance(Point(midt + 0.2 * ut)) < 0.05:
                    continue                                          # veggen står inne i en annen bygningsdel
                a_, b_ = midt - langs * bredde / 2, midt + langs * bredde / 2
                under = float(min(z_tak(*a_), z_tak(*b_))) - t
                me, mn = ram.fra(*midt)
                bakke_her = float(felt.bakke_i([[float(mn), float(me)]])[0])
                for etasje in range(3):
                    z0 = gulv + etasje * VINDU["etasje"] + VINDU["brystning"]
                    z1 = z0 + VINDU["hoyde"]
                    if z1 + 0.3 > under or z0 < bakke_her + 0.5:
                        continue
                    if andel(i, j, etasje, "etasje") >= VINDU["etasje_andel"]:
                        continue
                    a2, b2 = a_ + ut * VINDU["ut"], b_ + ut * VINDU["ut"]
                    vindu.legg(mod([a2[0], b2[0], b2[0], a2[0]], [a2[1], b2[1], b2[1], a2[1]], [z0, z0, z1, z1]),
                               [(0, 0), (1, 0), (1, 1), (0, 1)], [(0, 1, 2), (0, 2, 3)], retn(*ut))
                    # Karm rundt glasset, bare i filen til Blender: fire smale flater like utenfor glasset.
                    k_ = VINDU["karm"]
                    a3, b3 = a_ - langs * k_ + ut * (VINDU["ut"] + 0.01), b_ + langs * k_ + ut * (VINDU["ut"] + 0.01)
                    a4, b4 = a_ + ut * (VINDU["ut"] + 0.01), b_ + ut * (VINDU["ut"] + 0.01)
                    for (p0, p1, y0, y1) in ((a3, b3, z0 - k_, z0), (a3, b3, z1, z1 + k_), (a3, a4, z0, z1), (b4, b3, z0, z1)):
                        karm.legg(mod([p0[0], p1[0], p1[0], p0[0]], [p0[1], p1[1], p1[1], p0[1]], [y0, y0, y1, y1]),
                                  [(0, 0), (1, 0), (1, 1), (0, 1)], [(0, 1, 2), (0, 2, 3)], retn(*ut))
                    antall += 1
    return {"vegg": vegg.data(), "tak": tak.data(), "vindu": vindu.data(), "karm": karm.data(), "vinduer": antall, "bunn": bunn}


def skriv_glb(noder: list, sti: Path, merknad: str):
    """Skriver GLB med posisjon, normal, UV og eventuelt hjørnefarge. Én node per innslag, ett primitiv per materiale."""
    bin_, visninger, aksessorer, nett, ut_noder, materialer, mat_nr = bytearray(), [], [], [], [], [], {}
    MATR = {"vegg": {"farge": [1.0, 1.0, 1.0], "ruhet": 0.8}, "tak": {"farge": lin(TAKFARGE), "ruhet": 0.85},
            "vindu": {"farge": lin(VINDUFARGE), "ruhet": 0.3}, "karm": {"farge": lin(KARMFARGE), "ruhet": 0.5}}

    def legg(data: np.ndarray, mal, typ, komponent, minmaks=False):
        while len(bin_) % 4:
            bin_.append(0)
        visninger.append({"buffer": 0, "byteOffset": len(bin_), "byteLength": data.nbytes, "target": mal})
        bin_.extend(data.tobytes())
        a = {"bufferView": len(visninger) - 1, "componentType": komponent, "count": len(data), "type": typ}
        if minmaks:
            a["min"], a["max"] = data.min(axis=0).tolist(), data.max(axis=0).tolist()
        aksessorer.append(a)
        return len(aksessorer) - 1

    for nd in noder:
        prims = []
        for navn, g in nd["deler"]:
            if g is None:
                continue
            if navn not in mat_nr:
                mat_nr[navn] = len(materialer)
                materialer.append({"name": navn, "doubleSided": False,
                                   "pbrMetallicRoughness": {"baseColorFactor": [*MATR[navn]["farge"], 1.0], "metallicFactor": 0.0,
                                                            "roughnessFactor": MATR[navn]["ruhet"]}})
            attr = {"POSITION": legg(g["p"], 34962, "VEC3", 5126, True), "NORMAL": legg(g["n"], 34962, "VEC3", 5126),
                    "TEXCOORD_0": legg(g["uv"], 34962, "VEC2", 5126)}
            if g["c"] is not None:
                attr["COLOR_0"] = legg(g["c"], 34962, "VEC3", 5126)
            prims.append({"attributes": attr, "indices": legg(g["f"].reshape(-1), 34963, "SCALAR", 5125), "material": mat_nr[navn]})
        if not prims:
            continue
        nett.append({"name": nd["navn"], "primitives": prims})
        n = {"name": nd["navn"], "mesh": len(nett) - 1}
        if nd.get("extras"):
            n["extras"] = nd["extras"]
        ut_noder.append(n)
    while len(bin_) % 4:
        bin_.append(0)
    gltf = {"asset": {"version": "2.0", "generator": "bygg_nabobygg.py", "extras": {"merknad": merknad}}, "scene": 0,
            "scenes": [{"nodes": list(range(len(ut_noder)))}], "nodes": ut_noder, "meshes": nett, "materials": materialer,
            "accessors": aksessorer, "bufferViews": visninger, "buffers": [{"byteLength": len(bin_)}]}
    js = json.dumps(gltf, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    js += b" " * (-len(js) % 4)
    sti.parent.mkdir(parents=True, exist_ok=True)
    sti.write_bytes(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(bin_)) + struct.pack("<II", len(js), 0x4E4F534A) + js
                    + struct.pack("<II", len(bin_), 0x004E4942) + bytes(bin_))


def sla_sammen(deler: list):
    """Slår sammen flere nett til ett (for nettleseren: ett nett per materiale)."""
    deler = [g for g in deler if g is not None]
    if not deler:
        return None
    n0, f = 0, []
    for g in deler:
        f.append(g["f"] + n0)
        n0 += len(g["p"])
    har_farge = all(g["c"] is not None for g in deler)
    return {"p": np.vstack([g["p"] for g in deler]), "n": np.vstack([g["n"] for g in deler]), "uv": np.vstack([g["uv"] for g in deler]),
            "c": np.vstack([g["c"] for g in deler]) if har_farge else None, "f": np.vstack(f)}


# ------------------------------------------------------------------ 7. høyder, skjøter, kontroll og utvalg

def storste(f):
    """Største sammenhengende flate, uten hull. None hvis det ikke er noen."""
    if f is None or f.is_empty:
        return None
    if f.geom_type != "Polygon":
        fl = [g for g in getattr(f, "geoms", []) if g.geom_type == "Polygon" and g.area > 0]
        if not fl:
            return None
        f = max(fl, key=lambda g: g.area)
    return orient(Flate(f.exterior))


def i_ramme(ram: Ramme, f_utm):
    return affinity.rotate(affinity.translate(f_utm, -ram.e0, -ram.n0), -ram.theta, origin=(0, 0), use_radians=True)


def ring_utm(ram: Ramme, f) -> list:
    e, n = ram.fra(*np.array(f.exterior.coords)[:-1].T)
    return [[round(float(a), 2), round(float(b), 2)] for a, b in zip(e, n)]


def beskriv(d: dict, felt: Felt, origo: dict) -> dict:
    """Høyder, takplan og møne for én bygningsdel, regnet fra de tilpassede planene og det målte takomrisset."""
    ram, m, omriss = d["ram"], d["modell"], d["omriss"]
    planer = m["planer"]
    flater = takflater(omriss, planer)
    hj = np.vstack([np.array(f.exterior.coords) for f, _ in flater])
    z_alle = flate(planer, hj[:, 0], hj[:, 1])
    ytre = np.array(omriss.exterior.coords)
    z_kant = flate(planer, ytre[:, 0], ytre[:, 1])
    vegg = storste(omriss.buffer(-TAKUTSTIKK_M, join_style=2)) or omriss
    te, tn = ram.fra(*np.array(vegg.exterior.segmentize(0.5).coords).T)
    grunn = felt.bakke_i(np.column_stack([tn, te]))
    oe, on = origo["utm"]
    plan = []
    for k, (a, b, c) in enumerate(planer):
        fall = float(np.hypot(a, b))
        ae, an = a * ram.c - b * ram.s, a * ram.s + b * ram.c           # stigning mot øst og mot nord
        plan.append({"fall_grader": round(float(np.degrees(np.arctan(fall))), 1),
                     "fallretning_grader": int(round(float(np.degrees(np.arctan2(-ae, -an))) % 360)) % 360 if fall > 1e-4 else None,
                     "areal_m2": round(float(sum(f.area for f, kk in flater if kk == k) * np.sqrt(1 + fall * fall)), 1),
                     "ligning": [round(float(ae), 5), round(float(an), 5), round(float(c + ae * (oe - ram.e0) + an * (on - ram.n0)), 3)]})
    mone = None
    if m["form"] in ("saltak", "valmtak"):
        gr = omriss.bounds
        linje = (LineString([(gr[0] - 1, m["mone_pos"]), (gr[2] + 1, m["mone_pos"])]) if m["mone_langs"] == "u"
                 else LineString([(m["mone_pos"], gr[1] - 1), (m["mone_pos"], gr[3] + 1)])).intersection(omriss)
        a0, b0, c0 = planer[0]
        for aj, bj, cj in planer[2:]:                                 # valmene korter mønet
            h = halvplan((a0 - aj, b0 - bj), c0 - cj)
            if h is not None and h is not False:
                linje = linje.intersection(h)
        if linje.geom_type == "MultiLineString":
            linje = max(linje.geoms, key=lambda g: g.length)
        if linje.geom_type == "LineString" and linje.length > 0.1:
            ko = np.array(linje.coords)
            e, n = ram.fra(ko[:, 0], ko[:, 1])
            mone = {"fra": [round(float(e[0]), 2), round(float(n[0]), 2)], "til": [round(float(e[-1]), 2), round(float(n[-1]), 2)],
                    "lengde_m": round(float(linje.length), 1), "kote": round(float(m["mone_kote"]), 2),
                    "retning_grader": int(round(float(np.degrees(np.arctan2(e[-1] - e[0], n[-1] - n[0]))) % 180)) % 180}
    snitt = float(grunn.mean())
    return {"takflater": flater, "vegg": vegg, "takplan": plan, "mone": mone, "grunn": grunn,
            "hoyder": {"terreng_min": round(float(grunn.min()), 2), "terreng_snitt": round(snitt, 2), "terreng_maks": round(float(grunn.max()), 2),
                       "gesims_kote": round(float(z_kant.min()), 2), "mone_kote": round(float(z_alle.max()), 2),
                       "gesimshoyde_m": round(float(z_kant.min()) - snitt, 2), "monehoyde_m": round(float(z_alle.max()) - snitt, 2)}}


def skjoter(A: dict, B: dict) -> list:
    """Kantene i del A som står inntil del B. For hver kant: hvor langt A må føres inn i B før taket til A
    ligger under taket til B (D), eller None hvis A er den høyeste. Alt i rammen til A."""
    ut = []
    Bt = i_ramme(A["ram"], B["ram"].flate_utm(B["omriss"]))
    Bv = storste(Bt.buffer(-TAKUTSTIKK_M + 0.01, join_style=2))
    if Bv is None:
        return ut
    ko = np.array(A["omriss"].exterior.coords)
    for p, q in zip(ko[:-1], ko[1:]):
        lengde = float(np.hypot(*(q - p)))
        if lengde < 1.0:
            continue
        t = (q - p) / lengde
        n = np.array([t[1], -t[0]])                                   # utover, ringen går mot klokka
        bit = Flate([p, q, q + n, p + n]).intersection(Bt)
        if bit.is_empty or bit.area < 0.3:
            continue
        pk = np.vstack([np.array(g.exterior.coords) for g in getattr(bit, "geoms", [bit]) if g.geom_type == "Polygon"]) - p
        a, b, gap = float((pk @ t).min()), float((pk @ t).max()), max(float((pk @ n).min()), 0.0)
        if b - a < 1.0 or gap > 0.6:
            continue
        x = np.linspace(a + 0.35, b - 0.35, 7)
        D, dz = None, None
        for y in np.arange(gap + 0.3, 8.01, 0.3):
            pt = p + np.outer(x, t) + y * n
            if not all(Bt.contains(Point(float(r[0]), float(r[1]))) for r in pt):
                break
            e_, n_ = A["ram"].fra(pt[:, 0], pt[:, 1])
            ub, vb = B["ram"].til(e_, n_)
            forskjell = flate(A["modell"]["planer"], pt[:, 0], pt[:, 1]) - flate(B["modell"]["planer"], ub, vb)
            if dz is None:
                dz = float(forskjell.mean())
            if np.all(forskjell <= -0.05):
                D = float(y) + 0.35
                break
        ut.append({"p": p, "t": t, "n": n, "a": a, "b": b, "gap": gap, "D": D, "dz": dz, "Bv": Bv})
    return ut


def sett_geometriflater(deler: list):
    """Takflate og veggflate for geometrien. Der to deler står inntil hverandre, føres den laveste inn under
    den høyeste, så det ikke står en åpen spalte mellom veggene. Det målte omrisset (d["omriss"]) endres ikke."""
    tillegg = {id(d): [] for d in deler}
    for i, A in enumerate(deler):
        for B in deler[i + 1:]:
            if A["komp"] != B["komp"]:
                continue
            ab, ba = skjoter(A, B), skjoter(B, A)
            if not ab and not ba:
                continue
            if not any(s["D"] for s in ab + ba):                       # like høye: den som ligger lavest i snitt, føres litt inn
                kand = [(s["dz"], X, s) for X, liste in ((A, ab), (B, ba)) for s in liste if s["dz"] is not None]
                if kand:
                    _, X, s = min(kand, key=lambda x: x[0])
                    s["D"] = s["gap"] + 0.35
            for X, liste in ((A, ab), (B, ba)):
                tillegg[id(X)] += [s for s in liste if s["D"]]
    for d in deler:
        tak, vegg = [d["omriss"]], [d["omriss"]]
        for s in tillegg[id(d)]:
            p0, p1 = s["p"] + s["a"] * s["t"], s["p"] + s["b"] * s["t"]
            hele = Flate([p0 - 0.01 * s["n"], p1 - 0.01 * s["n"], p1 + s["D"] * s["n"], p0 + s["D"] * s["n"]])
            spalte = Flate([p0 - 0.01 * s["n"], p1 - 0.01 * s["n"], p1 + (s["gap"] + 0.01) * s["n"], p0 + (s["gap"] + 0.01) * s["n"]])
            vegg.append(hele)
            tak.append(hele.intersection(s["Bv"]).union(spalte))       # taket vises bare innenfor veggene til den andre delen
        d["tak_geo"] = storste(unary_union(tak).buffer(0.005, join_style=2).buffer(-0.005, join_style=2)) or d["omriss"]
        v = storste(unary_union(vegg).buffer(-TAKUTSTIKK_M, join_style=2))
        d["vegg_geo"] = v if v is not None and v.area >= 2.0 else orient(affinity.scale(d["omriss"], 0.8, 0.8))
        d["skjoter"] = len(tillegg[id(d)])


def etterbehandle(deler: list, felt: Felt, k: dict, modell: dict, punkter: list, traer: dict | None, origo: dict):
    """Høyder og kontroll for hver del, utvalg av dem som vises, navn, farger og vinduer.
    Returnerer (vist, utelatt)."""
    from shapely import contains_xy
    tomt = Flate(modell["tomt"]["grense"])
    for d in deler:
        d.update(beskriv(d, felt, origo))
        d["tak_utm"] = d["ram"].flate_utm(d["omriss"])
        d["vegg_utm"] = d["ram"].flate_utm(d["vegg"])
        v, s, o, n = d["tak_utm"].bounds
        c0, c1, r0, r1 = max(int(v - felt.vest), 0), min(int(o - felt.vest) + 1, felt.side), max(int(s - felt.sor), 0), min(int(n - felt.sor) + 1, felt.side)
        rr, cc = np.mgrid[r0:r1, c0:c1]
        inne = contains_xy(d["tak_utm"], felt.vest + cc + 0.5, felt.sor + rr + 0.5)
        d["sjo_andel"] = float(k["sjo"][rr[inne], cc[inne]].mean()) if inne.any() else 0.0
        d["veg_andel"] = float(k["veg"][rr[inne], cc[inne]].mean()) if inne.any() else 0.0
        d["tomt_andel"] = float(d["tak_utm"].intersection(tomt).area / d["tak_utm"].area)
        d["areal"] = float(d["vegg_utm"].area)
        d["punkt"], d["utelatt"] = [], None
    # Bygningspunktene i Matrikkelen: hvert punkt knyttes til nærmeste del innen PUNKT_NAER_M.
    for e, n, typ, status in punkter:
        avst = [dd["tak_utm"].distance(Point(e, n)) for dd in deler]
        i = int(np.argmin(avst))
        if avst[i] <= PUNKT_NAER_M:
            deler[i]["punkt"].append({"bygningstype": typ, "status": status, "avstand_m": round(float(avst[i]), 1)})
    med_punkt = {dd["komp"] for dd in deler if dd["punkt"]}
    # Utvalg. Rekkefølgen er den grunnene prøves i.
    for d in deler:
        m, h = d["modell"], d["hoyder"]
        brattest = max(p["fall_grader"] for p in d["takplan"])
        v, s_, o, n = d["tak_utm"].bounds
        if d["tomt_andel"] > 0.2:
            d["utelatt"] = "ligger på tomta"
        elif min(v - felt.vest, s_ - felt.sor, felt.vest + felt.side - o, felt.sor + felt.side - n) < KANT_UTSNITT_M:
            d["utelatt"] = "kuttet av kanten på utsnittet"
        elif d["sjo_andel"] > 0.5:
            d["utelatt"] = "ligger i sjøen"
        elif h["gesimshoyde_m"] < MIN_GESIMS_M and h["monehoyde_m"] < MIN_GESIMS_M + 0.7:
            d["utelatt"] = "lavere enn 1,8 m"
        elif d["areal"] < MIN_BYGG_M2 and not d["floy"]:
            d["utelatt"] = "mindre enn 10 m2"
        elif d["floy"] and (m["ruter"] < MIN_FLOY_RUTER or m["rms_t"] > 0.25):
            d["utelatt"] = "usikker fløy"
        elif d["komp"] not in med_punkt and (h["terreng_maks"] - h["terreng_min"] > MAKS_TERRENGSPRANG_M or m["form"] == "uavklart"
                                              or m["rms_t"] > UBEKREFTET_RMS_M or m["andel_03"] < UBEKREFTET_ANDEL or brattest > 45):
            d["utelatt"] = "ikke bekreftet: uten bygningspunkt og med bratt grunn, bratt tak eller dårlig tilpasning"
    # To deler som dekker hverandre: den med færrest ruter utgår.
    for i, A in enumerate(deler):
        for B in deler[i + 1:]:
            if A["komp"] != B["komp"] or A["utelatt"] or B["utelatt"]:
                continue
            felles = A["tak_utm"].intersection(B["tak_utm"]).area
            if felles > 0.7 * min(A["tak_utm"].area, B["tak_utm"].area):
                (A if A["modell"]["ruter"] < B["modell"]["ruter"] else B)["utelatt"] = "dekkes av en annen del"
    hoved = {d["kropp"]: d for d in deler if not d["floy"]}
    for d in deler:
        if d["floy"] and not d["utelatt"] and (d["kropp"] not in hoved or hoved[d["kropp"]]["utelatt"]):
            d["utelatt"] = "hoveddelen er utelatt"
    vist = [d for d in deler if not d["utelatt"]]
    # Navn: N01, N02 ... for hver takkropp, fløyer får bokstav.
    nr = {}
    for d in sorted(vist, key=lambda d: (d["komp"], d["kropp"], d["floy"], -d["areal"])):
        if not d["floy"]:
            nr[d["kropp"]] = [len(nr) + 1, 0]
            d["id"] = d["bygg"] = f"N{nr[d['kropp']][0]:02d}"
        else:
            nr[d["kropp"]][1] += 1
            d["bygg"] = f"N{nr[d['kropp']][0]:02d}"
            d["id"] = d["bygg"] + "abcdefgh"[nr[d["kropp"]][1]]
    vist.sort(key=lambda d: d["id"])
    typer = {}
    for d in vist:
        typer.setdefault(d["kropp"], []).extend(p["bygningstype"] for p in d["punkt"] if p["bygningstype"])
    alle_traer = np.array([[r[0], r[1]] for r in traer["traer"]["rader"]]) if traer else np.zeros((0, 2))
    navn_til_farge = dict(PALETT)
    rekke = {}
    for d in vist:
        rekke[d["komp"]] = rekke.get(d["komp"], False) or d["modell"]["form"] == "flatt" or any(t in REKKEHUSTYPER for t in typer[d["kropp"]])
    for d in vist:
        m = d["modell"]
        if d["id"] in FAST_FARGE:
            navn = FAST_FARGE[d["id"]]
        elif rekke[d["komp"]]:
            navn = "mørk grå" if d["komp"] % 3 == 0 else "hvit"
        else:
            navn = ANDRE[(d["komp"] * 3 + 1) % len(ANDRE)]
        d["farge"] = (navn, navn_til_farge[navn])
        d["vinduer_mulig"] = any(t in BOLIGTYPER and t not in UTEN_VINDU for t in typer[d["kropp"]])
        d["har_punkt"] = d["komp"] in med_punkt
        d["traer"] = [int(i) for i in np.flatnonzero(contains_xy(d["vegg_utm"], alle_traer[:, 0], alle_traer[:, 1]))] if len(alle_traer) else []
        if m["form"] == "uavklart" or m["rms_t"] > 0.25 or m["ruter"] < 20 or m["andel_03"] < 0.6:
            d["sikkerhet"] = "lav"
        elif m["rms_t"] <= 0.12 and m["andel_03"] >= 0.85 and m["ruter"] >= 40 and d["har_punkt"]:
            d["sikkerhet"] = "høy"
        else:
            d["sikkerhet"] = "middels"
    sett_geometriflater(vist)
    for d in vist:                                                    # veggene til de andre delene i samme gruppe, i denne delens ramme
        andre = [i_ramme(d["ram"], x["ram"].flate_utm(x["vegg_geo"])) for x in vist if x is not d and x["komp"] == d["komp"]]
        d["andre_vegger"] = unary_union(andre) if andre else None
    return vist, [d for d in deler if d["utelatt"]]


# ------------------------------------------------------------------ 8. kontrollbilder

FORMFARGE = {"flatt": "#35b7c9", "pulttak": "#e3c21b", "saltak": "#e2483d", "valmtak": "#c44ad1", "uavklart": "#ffffff"}


def tegn_kart(sti: Path, meta: dict, dtm, dom, modell: dict, vist: list, utelatt: list, punkter: list, traer: dict | None, adresser: list | None):
    """Fotavtrykk og møner over overflatemodellen (høyde over terreng), sett ovenfra."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    vest, sor, side = meta["vest"], meta["sor"], meta["side_m"]
    fig, ax = plt.subplots(figsize=(15, 15), dpi=110)
    ax.imshow(np.clip(dom - dtm, 0, 14), origin="lower", extent=(vest, vest + side, sor, sor + side), cmap="gray", interpolation="nearest", vmin=-2, vmax=14)
    if traer:
        t = np.array([[r[0], r[1]] for r in traer["traer"]["rader"]])
        ax.plot(t[:, 0], t[:, 1], ".", ms=2.5, color="#3fa34d", alpha=0.7)
    for d in utelatt:
        ax.plot(*d["tak_utm"].exterior.xy, color="#9aa0a6", lw=0.9, ls=(0, (3, 2)))
    for d in vist:
        ax.plot(*d["tak_utm"].exterior.xy, color=FORMFARGE[d["modell"]["form"]], lw=1.5)
        ax.plot(*d["vegg_utm"].exterior.xy, color=FORMFARGE[d["modell"]["form"]], lw=0.5, alpha=0.8)
        if d["mone"]:
            ax.plot([d["mone"]["fra"][0], d["mone"]["til"][0]], [d["mone"]["fra"][1], d["mone"]["til"][1]], color="white", lw=0.9, ls="--")
        c = d["tak_utm"].representative_point()
        ax.text(c.x, c.y, d["id"], color="#b6ff5c", fontsize=6.5, ha="center", va="center", weight="bold")
    for e, n, typ, status in punkter:
        ax.plot(e, n, "o", ms=4, mfc="none", mec="#ff9f1c", mew=1.0)
    if adresser:
        a = np.array(adresser)
        ax.plot(a[:, 0], a[:, 1], "+", ms=6, color="#6ecbff", mew=1.0)
    g = np.array(modell["tomt"]["grense"])
    ax.plot(*np.vstack([g, g[:1]]).T, color="#7CFC00", lw=1.2)
    tegn = [Line2D([], [], color=f, lw=2, label=navn) for navn, f in FORMFARGE.items() if any(d["modell"]["form"] == navn for d in vist)]
    tegn += [Line2D([], [], color="white", lw=1, ls="--", label="møne"), Line2D([], [], color="#9aa0a6", lw=1, ls="--", label="kandidat som ikke vises"),
             Line2D([], [], marker="o", mfc="none", mec="#ff9f1c", ls="", label="bygningspunkt (Matrikkelen)"),
             Line2D([], [], marker=".", color="#3fa34d", ls="", label="tre (data/traer.json)"), Line2D([], [], color="#7CFC00", lw=1.2, label="tomtegrense")]
    if adresser:
        tegn.append(Line2D([], [], marker="+", color="#6ecbff", ls="", label="adressepunkt"))
    ax.legend(handles=tegn, loc="lower left", fontsize=8, framealpha=0.85)
    ax.set_xlim(vest, vest + side)
    ax.set_ylim(sor, sor + side)
    ax.set_title("Nabobygg: målt takomriss (tykk strek) og antatt veggliv (tynn) over Kartverkets overflatemodell, høyde over terreng. Nord er opp.", fontsize=10)
    ax.set_xlabel("øst (EPSG:25832)")
    ax.set_ylabel("nord")
    fig.tight_layout()
    sti.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(sti, **({"pil_kwargs": {"quality": 86}} if sti.suffix.lower() in (".jpg", ".jpeg") else {}))
    plt.close(fig)


def tegn_detaljer(sti: Path, felt: Felt, vist: list):
    """Én rute per bygningsdel: overflatemodellen minus den tilpassede takflaten, innenfor takomrisset."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from shapely import contains_xy
    kol = 9
    rader = int(np.ceil(len(vist) / kol))
    fig, axs = plt.subplots(rader, kol, figsize=(kol * 2.1, rader * 2.25), dpi=100)
    bilde = None
    for ax in axs.ravel():
        ax.set_axis_off()
    for ax, d in zip(axs.ravel(), vist):
        v, s, o, n = d["tak_utm"].bounds
        c0, c1, r0, r1 = max(int(v - felt.vest) - 3, 0), min(int(o - felt.vest) + 4, felt.side), max(int(s - felt.sor) - 3, 0), min(int(n - felt.sor) + 4, felt.side)
        rr, cc = np.mgrid[r0:r1, c0:c1]
        e, nn = felt.vest + cc + 0.5, felt.sor + rr + 0.5
        u, w = d["ram"].til(e, nn)
        res = np.where(contains_xy(d["tak_utm"], e, nn), felt.dom[r0:r1, c0:c1] - flate(d["modell"]["planer"], u, w), np.nan)
        ext = (felt.vest + c0, felt.vest + c1, felt.sor + r0, felt.sor + r1)
        ax.imshow(felt.dom[r0:r1, c0:c1], origin="lower", extent=ext, cmap="gray", interpolation="nearest")
        bilde = ax.imshow(res, origin="lower", extent=ext, cmap="RdBu_r", vmin=-0.6, vmax=0.6, interpolation="nearest")
        ax.plot(*d["tak_utm"].exterior.xy, color="black", lw=1.0)
        if d["mone"]:
            ax.plot([d["mone"]["fra"][0], d["mone"]["til"][0]], [d["mone"]["fra"][1], d["mone"]["til"][1]], color="black", lw=0.9, ls="--")
        m = d["modell"]
        ax.set_title(f"{d['id']} {m['form']} {m['rms_t']:.2f} m", fontsize=7, pad=2)
        ax.set_xlim(ext[0], ext[1])
        ax.set_ylim(ext[2], ext[3])
    fig.suptitle("Restavvik per bygningsdel: overflatemodell minus tilpasset takflate. Rødt: målingen ligger over modellen (piper, arker). Blått: under. "
                 "Tallet er restavviket uten de 10 prosent dårligste rutene.", fontsize=9)
    fig.tight_layout(rect=(0, 0.03, 1, 0.975))
    cax = fig.add_axes([0.35, 0.012, 0.3, 0.008])
    fig.colorbar(bilde, cax=cax, orientation="horizontal").set_label("m", fontsize=7)
    cax.tick_params(labelsize=7)
    sti.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(sti, **({"pil_kwargs": {"quality": 86}} if sti.suffix.lower() in (".jpg", ".jpeg") else {}))
    plt.close(fig)


PERSPEKTIV = [  # (tekst, kamera, mål, synsvinkel) i modellkoordinater: x øst, y nord, z kote
    ("Oversikt fra sørøst", (70, -80, 110), (-25, 45, 25), 45),
    ("Naboene nordvest for tomta", (0, -5, 60), (-35, 35, 30), 40),
    ("Naboene øst for tomta", (45, -35, 45), (75, -5, 22), 35),
    ("Bebyggelsen i nord", (-20, 120, 50), (-45, 95, 30), 35),
]


def tegn_perspektiv(sti: Path, vist: list, meta: dict, dtm, origo: dict):
    """Fire enkle perspektiver med flat skyggelegging: byggene over terrengmodellen, uten vegetasjon.
    Bruker rasteriseren i render.py, så bildet kan lages uten Blender. Illustrasjon."""
    from PIL import ImageDraw, ImageFont
    import render as rn

    def srgb(c):
        c = np.asarray(c, float)
        return list(np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055))

    vest, sor = meta["vest"], meta["sor"]
    trinn = 3
    g = dtm[::trinn, ::trinn]
    rr, cc = np.mgrid[0:g.shape[0], 0:g.shape[1]]
    v = np.column_stack([(vest + cc * trinn + 0.5 - origo["utm"][0]).ravel(), g.ravel() - origo["kote"], -(sor + rr * trinn + 0.5 - origo["utm"][1]).ravel()])
    i = (rr[:-1, :-1] * g.shape[1] + cc[:-1, :-1]).ravel()
    f = np.vstack([np.column_stack([i, i + 1, i + g.shape[1]]), np.column_stack([i + 1, i + g.shape[1] + 1, i + g.shape[1]])])
    hav = g.ravel()[f].max(axis=1) < 0.25
    mat = {"terreng": {"farge": [0.42, 0.47, 0.36]}, "sjo": {"farge": [0.35, 0.47, 0.55]}, "tak": {"farge": srgb(np.array(lin(TAKFARGE)) * 2.2)},
           "vindu": {"farge": srgb(np.array(lin(VINDUFARGE)) * 1.5)}}
    deler = {"terreng": (v, f[~hav], "terreng"), "sjo": (v, f[hav], "sjo")}
    for d in vist:
        mat["vegg_" + d["id"]] = {"farge": srgb(lin(d["farge"][1]))}
        for navn in ("vegg", "tak", "vindu"):
            if d["geo"][navn] is not None:
                deler[d["id"] + navn] = (d["geo"][navn]["p"].astype(float), d["geo"][navn]["f"].astype(int), "vegg_" + d["id"] if navn == "vegg" else navn)
    b, h = 900, 520
    ark = Image.new("RGB", (2 * b, 2 * h), "white")
    try:
        skrift = ImageFont.truetype("DejaVuSans.ttf", 17)
    except OSError:
        skrift = ImageFont.load_default()
    for nr, (tekst, fra, til, vinkel) in enumerate(PERSPEKTIV):
        im = rn.rasteriser(deler, mat, (fra[0], fra[2], -fra[1]), (til[0], til[2], -til[1]), bredde=b, hoyde=h, fov=vinkel, ss=2)
        t = ImageDraw.Draw(im)
        t.rectangle((0, h - 30, b, h), fill=(20, 20, 20))
        t.text((10, h - 26), f"Illustrasjon. {tekst}. Veggfarger og vinduer er ikke målt. Uten vegetasjon.", fill=(240, 240, 235), font=skrift)
        ark.paste(im, ((nr % 2) * b, (nr // 2) * h))
    sti.parent.mkdir(parents=True, exist_ok=True)
    ark.save(sti, quality=86)


# ------------------------------------------------------------------ 9. hovedprogram

def analyser(modell: dict, meta: dict, dtm, dom):
    """Fra rutenett til bygningsdeler med fotavtrykk og takform."""
    k = ft.klassifiser(modell, meta, dtm, dom)
    kropper, kropp, komp = finn_kropper(k, dom, dtm)
    felt = Felt(meta, dtm, dom, kropp, blandet_bakke(modell, meta, dtm, k["E"], k["N"]))
    retninger = {}
    for b in kropper:                                                 # retningen til det største taket med fall i hver gruppe
        theta, kilde, _ = retning(b, felt.vest, felt.sor)
        vekt = sum(p[0] for p in b["plan"])
        if kilde == "takfall" and vekt > retninger.get(b["komp"], (0, 0))[1]:
            retninger[b["komp"]] = (theta, vekt)
    retninger = {a: b[0] for a, b in retninger.items()}
    deler = []
    for b in kropper:
        deler += lag_deler(b, felt, retninger)
    return k, kropper, komp, felt, deler


def main() -> int:
    ap = argparse.ArgumentParser(description="Bygg nabobyggene med målt fotavtrykk og takform fra Kartverkets høydedata")
    ap.add_argument("modell", type=Path)
    ap.add_argument("--data", type=Path, required=True, help="mappen med omgivelser.json, PNG-filene, traer.json og nabobygg-bygningspunkt.json")
    ap.add_argument("-o", "--ut", type=Path, help="GLB til nettleseren, før Draco-komprimering: ett nett per materiale")
    ap.add_argument("--full", type=Path, help="GLB til Blender: én node per bygningsdel")
    ap.add_argument("--json", type=Path, help="datafil (standard: <data>/nabobygg.json)")
    ap.add_argument("--kart", type=Path, help="kontrollbilde ovenfra")
    ap.add_argument("--detaljer", type=Path, help="kontrollbilde med restavvik per bygningsdel")
    ap.add_argument("--perspektiv", type=Path, help="kontrollbilde i perspektiv, enkel skyggelegging uten Blender (krever pymupdf, som render.py)")
    ap.add_argument("--hent", action="store_true", help="hent bygningspunktene fra Matrikkelen på nytt (krever nett)")
    ap.add_argument("--adresser", action="store_true", help="kontroller mot adressepunktene i Kartverkets adresse-API (krever nett)")
    a = ap.parse_args()
    modell = json.loads(a.modell.read_text(encoding="utf-8"))
    meta, dtm, dom = omg.les_raster(a.data)
    vest, sor, side = meta["vest"], meta["sor"], meta["side_m"]
    utsnitt = (vest, sor, vest + side, sor + side)
    origo = modell["modellorigo"]

    k, kropper, komp, felt, deler = analyser(modell, meta, dtm, dom)
    # Samme utgangspunkt som fase 7: tallene skal stemme med omgivelser-volumer.json.
    fase7 = json.loads((a.data / "omgivelser-volumer.json").read_text(encoding="utf-8"))["kontroll"]["klassifisering"]
    her = {"bygg": int(komp.max()), "bygg_m2": int((komp > 0).sum())}
    if (her["bygg"], her["bygg_m2"]) != (fase7["bygg"], fase7["bygg_m2"]):
        sys.exit(f"Byggkandidatene avviker fra fase 7: {her} mot {fase7['bygg']} bygg og {fase7['bygg_m2']} m2. Kjør bygg_omgivelser.py på nytt, eller rett skillet.")

    pkt_fil = a.data / "nabobygg-bygningspunkt.json"
    if a.hent:
        import datetime
        rader = hent_bygningspunkt(utsnitt)
        pkt_fil.write_text(json.dumps({
            "_merknad": "Skrevet av tools/bygg_nabobygg.py --hent. Bygningspunkter fra Matrikkelen i og like utenfor utsnittet. Bare posisjon, "
                        "bygningstype og bygningsstatus er lagret. Brukes som uavhengig kontroll og til å avgjøre hvilke bygg som er boliger.",
            "kilde": "Kartverket, Matrikkelen - Bygningspunkt (WFS), via wcs.geonorge.no/skwms1/wfs.matrikkelen-bygningspunkt",
            "hentet": datetime.date.today().isoformat(), "koordinatsystem": meta.get("koordinatsystem", "EPSG:25832"),
            "utsnitt": {"vest": utsnitt[0] - 20, "sor": utsnitt[1] - 20, "ost": utsnitt[2] + 20, "nord": utsnitt[3] + 20},
            "kolonner": ["ost", "nord", "bygningstype", "bygningsstatus"], "rader": rader}, ensure_ascii=False, indent=1).replace("\n   ", " ").replace("\n  ]", "]") + "\n", encoding="utf-8")
    if not pkt_fil.exists():
        sys.exit(f"Mangler {pkt_fil}. Kjør med --hent (krever nett).")
    pkt_data = json.loads(pkt_fil.read_text(encoding="utf-8"))
    punkter = [tuple(r) for r in pkt_data["rader"]]
    traer_fil = a.data / "traer.json"
    traer = json.loads(traer_fil.read_text(encoding="utf-8")) if traer_fil.exists() else None

    vist, utelatt = etterbehandle(deler, felt, k, modell, punkter, traer, origo)

    # ----- geometri -----
    for d in vist:
        d["geo"] = bygg_geometri(d, felt, origo, lin(d["farge"][1]), d["vinduer_mulig"])
    merknad = ("Nabobygg fra Kartverkets laserdata (Nasjonal høydemodell, 1 m, CC BY 4.0): målt takomriss, målt gesims- og mønehøyde og målt takform. "
               "Veggfarger, vinduer, takutstikk og taktykkelse er ikke målt. Illustrasjon.")
    if a.ut:
        skriv_glb([{"navn": f"nabobygg__ute__{mat}__nabobygg", "deler": [(mat, sla_sammen([d["geo"][mat] for d in vist]))]} for mat in ("vegg", "tak", "vindu")],
                  a.ut, merknad)
    if a.full:
        skriv_glb([{"navn": f"nabobygg_{d['id']}", "deler": [(mat, d["geo"][mat]) for mat in ("vegg", "tak", "vindu", "karm")],
                    "extras": {"id": d["id"], "bygg": d["bygg"], "takform": d["modell"]["form"], "sikkerhet": d["sikkerhet"],
                               "veggfarge": d["farge"][1], "veggfarge_navn": d["farge"][0], "illustrasjon": "veggfarge og vinduer er ikke målt"}}
                   for d in vist], a.full, merknad)

    # ----- kontroll -----
    from collections import Counter
    rms = np.array([d["modell"]["rms_t"] for d in vist])
    rms_alle = np.array([d["modell"]["rms"] for d in vist])
    inne = [r for r in punkter if utsnitt[0] + 15 < r[0] < utsnitt[2] - 15 and utsnitt[1] + 15 < r[1] < utsnitt[3] - 15]
    naer = [min((dd["tak_utm"].distance(Point(e, n)) for dd in vist), default=1e9) for e, n, *_ in inne]
    grupper = sorted({d["komp"] for d in vist})
    kontroll = {
        "fase7": {"byggkandidater": her["bygg"], "ruter_m2": her["bygg_m2"], "stemmer_med_omgivelser_volumer": True},
        "takkropper": len(kropper), "deler_tilpasset": len(deler), "deler_vist": len(vist), "bygg_vist": len({d["bygg"] for d in vist}),
        "grupper_vist": len(grupper),
        "utelatt": dict(Counter(d["utelatt"] for d in utelatt)),
        "takform_bygg": dict(Counter(d["modell"]["form"] for d in vist if not d["floy"])),
        "takform_floyer": dict(Counter(d["modell"]["form"] for d in vist if d["floy"])),
        "sikkerhet": dict(Counter(d["sikkerhet"] for d in vist)),
        "restavvik_m": {"forklaring": "kvadratisk middel av overflatemodell minus takflate, per del. Trimmet: uten de 10 prosent dårligste rutene",
                        "trimmet_median": round(float(np.median(rms)), 3), "trimmet_90_prosentil": round(float(np.percentile(rms, 90)), 3),
                        "trimmet_storst": round(float(rms.max()), 3), "alle_ruter_median": round(float(np.median(rms_alle)), 3),
                        "alle_ruter_storst": round(float(rms_alle.max()), 3),
                        "deler_innen_0_10": int((rms <= 0.10).sum()), "deler_over_0_25": int((rms > 0.25).sum())},
        "pa_tomta": {"storste_andel_av_et_takomriss": round(max(d["tomt_andel"] for d in vist), 3), "deler_som_berorer_tomta": int(sum(d["tomt_andel"] > 0 for d in vist))},
        "i_sjoen": {"storste_andel_av_et_takomriss": round(max(d["sjo_andel"] for d in vist), 3), "deler_med_sjoruter": int(sum(d["sjo_andel"] > 0 for d in vist))},
        "traer": {"traer_i_et_veggliv": int(sum(len(d["traer"]) for d in vist)), "deler_med_tre": [d["id"] for d in vist if d["traer"]]},
        "bygningspunkt": {"punkter_i_utsnittet_uten_rand_15m": len(naer), "innen_3m_fra_et_tak": int(sum(x <= 3 for x in naer)),
                          "innen_6m": int(sum(x <= PUNKT_NAER_M for x in naer)),
                          "uten_tak_innen_6m": [{"ost": r[0], "nord": r[1], "bygningstype": r[2], "status": r[3], "naermeste_tak_m": round(float(x), 1),
                                                 "hoyde_over_terreng_i_overflatemodellen_m": round(float(felt.dom[int(r[1] - sor), int(r[0] - vest)] - felt.dtm[int(r[1] - sor), int(r[0] - vest)]), 1)}
                                                for r, x in zip(inne, naer) if x > PUNKT_NAER_M],
                          "grupper_vist_uten_punkt": int(sum(not any(d["har_punkt"] for d in vist if d["komp"] == g) for g in grupper))},
        "vinduer": {"flater": int(sum(d["geo"]["vinduer"] for d in vist)), "deler_med_vinduer": int(sum(d["geo"]["vinduer"] > 0 for d in vist))},
    }
    adresser = None
    if a.adresser:
        byggflater = []
        for b in sorted({d["bygg"] for d in vist}):
            f = storste(unary_union([d["vegg_utm"].buffer(0.3) for d in vist if d["bygg"] == b]))
            byggflater.append({"fotavtrykk": [list(x) for x in f.exterior.coords[:-1]], "areal_m2": f.area})
        kontroll["adressepunkter"] = omg.adressekontroll(modell, byggflater, utsnitt)
        kontroll["adressepunkter"]["fase7_til_sammenligning"] = json.loads((a.data / "omgivelser-volumer.json").read_text(encoding="utf-8"))["kontroll"].get("adressepunkter")

    # ----- datafil -----
    def post(d, vis=True):
        m = d["modell"]
        ut = {"id": d.get("id"), "bygg": d.get("bygg"), "gruppe_fase7": int(d["komp"]), "floy": bool(d["floy"]), "takform": m["form"]}
        if not vis:
            ut = {"gruppe_fase7": int(d["komp"]), "grunn": d["utelatt"], "floy": bool(d["floy"]), "takform_tilpasset": m["form"]}
        ut.update({"areal_m2": round(d["areal"], 1), "takareal_i_plan_m2": round(float(d["tak_utm"].area), 1),
                   "retning_grader": int(round(float(np.degrees(np.arctan2(d["ram"].c, d["ram"].s))) % 90)), "retning_fra": d["retning_fra"],
                   "fotavtrykk": ring_utm(d["ram"], d["vegg"]), "takomriss": ring_utm(d["ram"], d["omriss"]),
                   "hoyder": d["hoyder"], "takplan": d["takplan"], "mone": d["mone"],
                   "restavvik": {"rms_m": round(m["rms"], 3), "rms_trimmet_m": round(m["rms_t"], 3), "andel_innen_0_3_m": round(m["andel_03"], 2),
                                 "storste_m": round(m["storste_avvik"], 2), "ruter": m["ruter"]},
                   "bygningspunkt": d["punkt"]})
        if "tilpasset" in m:
            ut["takform_forsokt"] = m["tilpasset"]
        if vis:
            ut.update({"sikkerhet": d["sikkerhet"], "gruppen_har_bygningspunkt": bool(d["har_punkt"]), "veggfarge": {"navn": d["farge"][0], "hex": d["farge"][1], "malt": False},
                       "vinduer": {"flater": d["geo"]["vinduer"], "malt": False}, "skjoter_mot_nabodel": d["skjoter"],
                       "sokkel_kote": round(d["geo"]["bunn"], 2), "traer_i_vegglivet": d["traer"],
                       "andel_av_takomrisset_over_sjoruter": round(d["sjo_andel"], 2)})
        return ut

    ut = {
        "_merknad": "Skrevet av tools/bygg_nabobygg.py. Nabobygg fra Kartverkets laserdata: takomriss, høyder og takform er målt i overflatemodellen (1 m ruter). "
                    "Fotavtrykket er takomrisset flyttet inn med et antatt takutstikk. Veggfarge og vinduer er ikke målt og er illustrasjon. "
                    "Koordinater i UTM, høyder som kote. Bygg kan være kommet til eller revet siden skanningen.",
        "kilde": json.loads((a.data / "omgivelser.json").read_text(encoding="utf-8")).get("kilde"),
        "hentet": json.loads((a.data / "omgivelser.json").read_text(encoding="utf-8")).get("hentet"),
        "bygningspunkt": {"kilde": pkt_data.get("kilde"), "hentet": pkt_data.get("hentet"), "antall": len(punkter)},
        "koordinatsystem": meta.get("koordinatsystem", "EPSG:25832"),
        "origo": {"ost": origo["utm"][0], "nord": origo["utm"][1], "kote": origo["kote"]},
        "felt": {"takplan.ligning": "kote = a * (øst - origo.ost) + b * (nord - origo.nord) + c, som [a, b, c]. Takflaten er det laveste av planene.",
                 "takplan.fallretning_grader": "retningen vannet renner, i grader fra nord med klokka",
                 "mone.retning_grader": "mønets retning, 0 til 180 grader fra nord", "retning_grader": "veggenes retning, 0 til 90 grader fra nord",
                 "hoyder": "gesims er takflaten ved laveste takkant, møne er høyeste punkt på takflaten. Høydene i meter er regnet fra snittet av terrenget langs veggene.",
                 "restavvik": "overflatemodell minus tilpasset takflate, i rutene som ligger minst 0,7 m innenfor takkanten"},
        "antakelser": {"takutstikk_m": TAKUTSTIKK_M, "taktykkelse_m": TAKTYKKELSE_M, "vegg_under_laveste_terreng_m": VEGG_NED_M,
                       "veggfarger": "ikke målt. Fargene er lagt i retningen som er observert i Google Street View (mai 2026): hvite rekkehus "
                                     "med enkelte mørkegrå fasader, ett rødt hus og mørke tak. Hvilket bygg som har hvilken farge, er bare delvis avklart. "
                                     "Fargen er litt mørkere nederst på veggen enn øverst",
                       "vegg_nede": VEGG_NEDE, "faste_farger": FAST_FARGE, "rekkehustyper": list(REKKEHUSTYPER), "takfarge": TAKFARGE,
                       "vinduer": "ikke målt, antatt. Få flater, ujevnt fordelt etter en fast regel, på deler der Matrikkelen har et boligpunkt "
                                  "(bygningstype 111 til 179). Antall, størrelse og plassering sier ingenting om de virkelige vinduene",
                       "vindu": VINDU, "vindufarge": VINDUFARGE},
        "palett": [{"navn": n, "hex": h} for n, h in dict.fromkeys(PALETT)],
        "terskler": {"plan_toleranse_m": PLAN_TOL_M, "min_plan_ruter": MIN_PLAN_RUTER, "maks_takfall": MAKS_TAKFALL, "min_tak_over_terreng_m": MIN_TAK_OVER_M,
                     "samme_plan_m": SAMME_PLAN_M, "mone_sprang_m": MONE_SPRANG_M, "min_kropp_ruter": MIN_KROPP_RUTER, "rute_fin_m": RUTE_FIN_M,
                     "kant_sok_m": KANT_SOK_M, "kant_inn_m": KANT_INN_M, "trim_andel": TRIM_ANDEL, "velg_faktor": VELG_FAKTOR, "velg_tillegg_m": VELG_TILLEGG_M,
                     "velg_maks_m": VELG_MAKS_M, "min_saltak_bredde_m": MIN_SALTAK_BREDDE_M, "min_pultfall": MIN_PULTFALL, "uavklart_rms_m": UAVKLART_RMS_M,
                     "min_gesims_m": MIN_GESIMS_M, "min_bygg_m2": MIN_BYGG_M2, "min_floy_ruter": MIN_FLOY_RUTER, "maks_terrengsprang_m": MAKS_TERRENGSPRANG_M, "punkt_naer_m": PUNKT_NAER_M,
                     "ubekreftet_rms_m": UBEKREFTET_RMS_M, "ubekreftet_andel": UBEKREFTET_ANDEL, "kant_utsnitt_m": KANT_UTSNITT_M},
        "kontroll": kontroll,
        "bygg": [post(d) for d in vist],
        "utelatt": [post(d, False) for d in utelatt],
    }
    json_fil = a.json or (a.data / "nabobygg.json")
    tekst = json.dumps(ut, ensure_ascii=False, indent=1)
    import re
    tekst = re.sub(r"\[\s+(-?[\d.]+),\s+(-?[\d.]+)\s+\]", r"[\1, \2]", tekst)             # koordinatpar på én linje
    tekst = re.sub(r"\[\s+(-?[\d.e-]+),\s+(-?[\d.e-]+),\s+(-?[\d.e-]+)\s+\]", r"[\1, \2, \3]", tekst)
    json_fil.write_text(tekst + "\n", encoding="utf-8")

    if a.kart or a.detaljer:
        if a.adresser:
            import urllib.parse
            import urllib.request
            epsg = modell["tomt"]["koordinatsystem"].split(":")[1]
            q = urllib.parse.urlencode({"lat": (utsnitt[1] + utsnitt[3]) / 2, "lon": (utsnitt[0] + utsnitt[2]) / 2, "koordsys": epsg, "utkoordsys": epsg,
                                        "radius": int(side * 0.71) + 1, "treffPerSide": 500, "side": 0})
            with urllib.request.urlopen(f"https://ws.geonorge.no/adresser/v1/punktsok?{q}", timeout=60) as svar:
                adresser = sorted({(round(x["representasjonspunkt"]["lon"], 1), round(x["representasjonspunkt"]["lat"], 1)) for x in json.load(svar)["adresser"]})
        if a.kart:
            tegn_kart(a.kart, meta, dtm, dom, modell, vist, utelatt, punkter, traer, adresser)
        if a.detaljer:
            tegn_detaljer(a.detaljer, felt, vist)
    if a.perspektiv:
        tegn_perspektiv(a.perspektiv, vist, meta, dtm, origo)

    # ----- utskrift -----
    print(f"Fase 7: {her['bygg']} byggkandidater, {her['bygg_m2']} m2. Takkropper: {len(kropper)}. Deler tilpasset: {len(deler)}. Vist: {len(vist)} deler i {kontroll['bygg_vist']} bygg.")
    print("Takform, bygg:", kontroll["takform_bygg"], " fløyer:", kontroll["takform_floyer"])
    print("Utelatt:", kontroll["utelatt"])
    print("Sikkerhet:", kontroll["sikkerhet"])
    print("Restavvik (trimmet): median", kontroll["restavvik_m"]["trimmet_median"], "90 %", kontroll["restavvik_m"]["trimmet_90_prosentil"], "størst", kontroll["restavvik_m"]["trimmet_storst"])
    print("På tomta:", kontroll["pa_tomta"], " I sjøen:", kontroll["i_sjoen"], " Trær:", kontroll["traer"])
    print("Bygningspunkt:", kontroll["bygningspunkt"])
    if "adressepunkter" in kontroll:
        print("Adressepunkter:", kontroll["adressepunkter"])
    print("Bygningspunkt uten tak innen 6 m:", kontroll["bygningspunkt"]["uten_tak_innen_6m"])
    print("Deler med sjøruter:", [(d["id"], round(d["sjo_andel"], 2)) for d in vist if d["sjo_andel"] > 0])
    for d in vist:
        m, h = d["modell"], d["hoyder"]
        print(f"  {d['id']:5s} gr {d['komp']:2d} {m['form']:8s} {d['areal']:6.1f} m2  gesims {h['gesimshoyde_m']:5.2f} møne {h['monehoyde_m']:5.2f}  "
              f"fall {[p['fall_grader'] for p in d['takplan']]}  rms {m['rms']:.2f} trimmet {m['rms_t']:.2f} innen 0,3 m {m['andel_03']:.2f} ruter {m['ruter']:3d}  "
              f"{d['sikkerhet']:7s} punkt {[p['bygningstype'] for p in d['punkt']]} vinduer {d['geo']['vinduer']} skjøter {d['skjoter']} {d['farge'][0]}")
    for d in utelatt:
        m = d["modell"]
        print(f"  utelatt gr {d['komp']:2d} {m['form']:8s} {d['areal']:6.1f} m2 rms_t {m['rms_t']:.2f} ruter {m['ruter']:3d}: {d['utelatt']}")
    for sti in (a.ut, a.full):
        if sti:
            print(f"{sti}: {sti.stat().st_size / 1024:.0f} kB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
