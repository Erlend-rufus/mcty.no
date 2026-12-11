#!/usr/bin/env python3
"""
Tolkning av tomtedata for Geitevikja.

Leser situasjonsplanen (A10-01) og terrengprofilene (A30-02) direkte fra PDF og skriver
seksjonen "tomt" i data/geitevikja.modell.json: georeferering, tomtegrense, husenes
fotavtrykk, murenes planlinjer og terrengprofilene som punkter i UTM 32N.

Alt i "tomt" er maskinlest og skal ikke redigeres for hånd. Resten av modellfilen
(typologi, materialer, murhøyder) er håndskrevet og røres ikke av dette skriptet.

Bruk:
    python3 tolk.py <mappe-med-pdf-er> <sti-til-modell.json>

Manuelt avleste verdier (kan ikke leses programmatisk, står som konstanter under):
  - Rutenettetikettene i rasterkartet: E 286100 til E 286250 og N 6696700 til N 6696600, i sprang på 50 m.
  - Hvilken ende av hver terrengprofil som peker hvor, og hvilken kote som er referanse.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pymupdf

K500 = 500 / 72 * 25.4  # mm per pt i 1:500
K100 = 100 / 72 * 25.4  # mm per pt i 1:100

# --- Manuelt avlest fra rasterkartet (se FUNN.md, georeferering) -------------------
RUTENETT_E = [286100.0, 286150.0, 286200.0, 286250.0]  # de fire loddrette blå linjene
RUTENETT_N = [6696700.0, 6696650.0, 6696600.0]          # de tre vannrette blå linjene
DPI = 400


def finn(mappe: Path, del_: str) -> Path:
    treff = sorted(mappe.glob(f"*{del_}*.pdf"))
    if not treff:
        sys.exit(f"Fant ikke tegning {del_} i {mappe}")
    return treff[0]


def topper(v: np.ndarray, terskel: int) -> list[float]:
    idx = np.where(v > terskel)[0]
    grupper: list[list[int]] = []
    for i in idx:
        if grupper and i - grupper[-1][-1] <= 2:
            grupper[-1].append(int(i))
        else:
            grupper.append([int(i)])
    return [sum(g) / len(g) for g in grupper]


def georeferer(side) -> dict:
    """Finn de blå rutenettlinjene i rasterkartet og bygg avbildningen pt -> UTM."""
    pm = side.get_pixmap(dpi=DPI, alpha=False)
    a = np.frombuffer(pm.samples, dtype=np.uint8).reshape(pm.height, pm.width, 3).astype(int)
    blaa = (a[:, :, 0] < 120) & (a[:, :, 1] < 120) & (a[:, :, 2] > 180)
    vx = topper(blaa.sum(0), 1500)
    hy = topper(blaa.sum(1), 2500)
    if len(vx) != len(RUTENETT_E) or len(hy) != len(RUTENETT_N):
        sys.exit(f"Fant {len(vx)} loddrette og {len(hy)} vannrette rutenettlinjer, ventet "
                 f"{len(RUTENETT_E)} og {len(RUTENETT_N)}. Er situasjonsplanen byttet ut?")
    pt = 72.0 / DPI
    # lineær tilpasning pt -> E og pt -> N
    ae, be = np.polyfit([x * pt for x in vx], RUTENETT_E, 1)
    an, bn = np.polyfit([y * pt for y in hy], RUTENETT_N, 1)
    # kontroll: 50 m i terrenget skal være 100 mm på arket i 1:500
    m_per_pt_ideell = K500 / 1000.0
    avvik = abs(ae / m_per_pt_ideell - 1.0)
    if avvik > 0.002 or abs(-an / m_per_pt_ideell - 1.0) > 0.002:
        sys.exit(f"Rutenettet stemmer ikke med målestokk 1:500 (avvik {avvik:.4f}).")
    return {
        "metode": "Blå rutenettlinjer i rasterkartet, funnet ved 400 dpi. Etikettene er lest manuelt.",
        "kontrollpunkt": [
            {"pdf_pt": [round(vx[i] * pt, 2), round(hy[j] * pt, 2)], "utm": [RUTENETT_E[i], RUTENETT_N[j]]}
            for i in range(len(vx)) for j in range(len(hy))
        ],
        "e_per_pt": ae, "e0": be, "n_per_pt": an, "n0": bn,
        "malestokkavvik": round(avvik, 5),
    }


def bezier(p0, p1, p2, p3, n=12):
    ut = []
    for i in range(1, n + 1):
        t = i / n
        ut.append(tuple(
            (1 - t) ** 3 * p0[k] + 3 * (1 - t) ** 2 * t * p1[k] + 3 * (1 - t) * t * t * p2[k] + t ** 3 * p3[k]
            for k in (0, 1)))
    return ut


def lengde(pl):
    return sum(math.dist(pl[i], pl[i + 1]) for i in range(len(pl) - 1))


def avstand_til_linje(p, pl) -> float:
    best = 1e9
    for i in range(len(pl) - 1):
        a, b = pl[i], pl[i + 1]
        dx, dy = b[0] - a[0], b[1] - a[1]
        l2 = dx * dx + dy * dy
        t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
        best = min(best, math.dist(p, (a[0] + t * dx, a[1] + t * dy)))
    return best


def kjed(biter: list[list[tuple]], tol=0.25) -> list[list[tuple]]:
    """Slå sammen polylinjebiter som møtes ende mot ende."""
    biter = [list(b) for b in biter]
    endret = True
    while endret:
        endret = False
        for i in range(len(biter)):
            for j in range(len(biter)):
                if i == j:
                    continue
                a, b = biter[i], biter[j]
                if math.dist(a[-1], b[0]) < tol:
                    biter[i] = a + b[1:]
                elif math.dist(a[-1], b[-1]) < tol:
                    biter[i] = a + b[::-1][1:]
                elif math.dist(a[0], b[-1]) < tol:
                    biter[i] = b + a[1:]
                elif math.dist(a[0], b[0]) < tol:
                    biter[i] = b[::-1] + a[1:]
                else:
                    continue
                del biter[j]
                endret = True
                break
            if endret:
                break
    return biter


def les_situasjonsplan(pdf: Path) -> dict:
    dok = pymupdf.open(pdf)
    side = dok[0]
    geo = georeferer(side)

    def utm(p):
        return (geo["e_per_pt"] * p.x + geo["e0"], geo["n_per_pt"] * p.y + geo["n0"])

    hus, grense_biter, mur_biter = [], [], []
    for bane in side.get_drawings():
        fyll, strek, bredde = bane.get("fill"), bane.get("color"), (bane.get("width") or 0) * K500
        # Husene er de oransje flatene
        if fyll and tuple(round(c, 2) for c in fyll) == (1.0, 0.5, 0.0):
            pkt = []
            for it in bane["items"]:
                if it[0] == "l":
                    pkt += [utm(it[1]), utm(it[2])]
                elif it[0] == "re":
                    r = it[1]
                    pkt += [utm(r.tl), utm(r.tr), utm(r.br), utm(r.bl)]
                elif it[0] == "qu":
                    q = it[1]
                    pkt += [utm(q.ul), utm(q.ur), utm(q.lr), utm(q.ll)]
            unike = []
            for p in pkt:
                if not any(math.dist(p, u) < 0.02 for u in unike):
                    unike.append(p)
            if len(unike) == 4:
                hus.append(unike)
        # Tomtegrensen er den røde linja
        if strek and tuple(round(c, 2) for c in strek) == (1.0, 0.0, 0.0):
            for it in bane["items"]:
                if it[0] == "l":
                    grense_biter.append([utm(it[1]), utm(it[2])])
        # Murene er tegnet med svart strek 65 mm (i 1:500), som dobbeltlinje
        if strek and tuple(strek) == (0, 0, 0) and abs(bredde - 65) < 2:
            for it in bane["items"]:
                if it[0] == "l":
                    a, b = utm(it[1]), utm(it[2])
                elif it[0] == "c":
                    p = [utm(q) for q in it[1:]]
                    a, b = p[0], p[3]
                else:
                    continue
                if not (286150 < a[0] < 286230 and 6696620 < a[1] < 6696690):
                    continue  # arkrammen
                if it[0] == "l":
                    if not 0.13 < math.dist(a, b) < 0.17:  # dropp endestykkene på 150 mm
                        mur_biter.append([a, b])
                else:
                    mur_biter.append([p[0]] + bezier(*p))

    if len(hus) != 2:
        sys.exit(f"Ventet to husflater på situasjonsplanen, fant {len(hus)}.")
    for h in hus:
        sider = sorted(math.dist(h[i], h[(i + 1) % 4]) for i in range(4))
        if abs(sider[0] - 8.4) > 0.02 or abs(sider[3] - 14.4) > 0.02:
            sys.exit(f"Husflaten måler {sider[0]:.2f} x {sider[3]:.2f} m, ventet 8,40 x 14,40.")

    grense = kjed(grense_biter, 0.05)
    grense = max(grense, key=len)
    if math.dist(grense[0], grense[-1]) < 0.05:
        grense = grense[:-1]

    # Murene er tegnet som to parallelle flater med 150 mm avstand. Behold én flate per mur.
    kjeder = sorted(kjed(mur_biter, 0.03), key=lambda k: -lengde(k))
    beholdt: list[list[tuple]] = []
    for k in kjeder:
        if lengde(k) < 1.0:
            continue
        if any(all(avstand_til_linje(p, b) < 0.3 for p in k) for b in beholdt):
            continue
        beholdt.append(k)
    return {"geo": geo, "hus": hus, "grense": grense, "mur_kjeder": beholdt}


# --- Terrengprofilene ---------------------------------------------------------------
# For hver profil: y-bånd på arket (mm), referanselinje for kote, og hvordan
# x-aksen på tegningen avbildes til terrenget. Avlest manuelt, se FUNN.md.
PROFILER = {
    1: {"y": (0, 15543), "kote_ref": (10017, 23.30)},
    2: {"y": (15543, 27963), "kote_ref": (24733, 24.30)},
    3: {"y": (27963, 43758), "kote_ref": (38703, 23.30)},
    4: {"y": (43758, 59400), "kote_ref": (53387, 24.30)},
}


def les_profiler(pdf: Path) -> dict:
    side = pymupdf.open(pdf)[0]
    ut = {}
    for nr, p in PROFILER.items():
        pkt = set()
        for bane in side.get_drawings():
            strek = bane.get("color")
            if not strek or tuple(round(c, 2) for c in strek) != (1.0, 0.0, 0.0):
                continue
            if round(bane.get("width") or 0, 2) != 0.99:
                continue  # rammestreker
            for it in bane["items"]:
                if it[0] != "l":
                    continue
                for q in (it[1], it[2]):
                    x, y = q.x * K100, q.y * K100
                    if p["y"][0] + 200 < y < p["y"][1] - 200 and x < 52000:
                        pkt.add((round(x), round(y)))
        y0, k0 = p["kote_ref"]
        ut[nr] = [(x, round(k0 - (y - y0) / 1000.0, 3)) for x, y in sorted(pkt)]
    return ut


def main() -> int:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    mappe, modellsti = Path(sys.argv[1]), Path(sys.argv[2])
    modell = json.loads(modellsti.read_text(encoding="utf-8"))

    sit = les_situasjonsplan(finn(mappe, "A10-01"))
    prof = les_profiler(finn(mappe, "A30-02"))

    # Husene: vest (nedre) og øst (øvre), skilt på østkoordinat
    hus = sorted(sit["hus"], key=lambda h: sum(p[0] for p in h))
    nedre, ovre = hus

    def r(p):
        return [round(p[0], 3), round(p[1], 3)]

    # Lokalt aksesystem for hvert hus: x langs terrassefasaden, y fra terrasse mot bakvegg.
    # Hjørnene er valgt slik at systemet er høyrehendt uten speiling.
    # Nedre hus: terrassen ligger mot vest (skravert felt på planen).
    e0 = min(p[0] for p in nedre); n1 = max(p[1] for p in nedre)
    nedre_akse = {"origo_utm": [round(e0, 3), round(n1, 3)], "x_retning": [0.0, -1.0], "y_retning": [1.0, 0.0]}
    # Øvre hus: terrassen ligger mot nordvest. Origo er det nordligste hjørnet.
    a = max(ovre, key=lambda p: p[1])
    naboer = sorted((p for p in ovre if p != a), key=lambda p: math.dist(p, a))
    b, d = naboer[0], naboer[1]  # b: 8,4 m unna (kortside), d: 14,4 m unna (langside)
    xr = [(d[0] - a[0]) / 14.4, (d[1] - a[1]) / 14.4]
    yr = [(b[0] - a[0]) / 8.4, (b[1] - a[1]) / 8.4]
    ovre_akse = {"origo_utm": r(a), "x_retning": [round(v, 5) for v in xr], "y_retning": [round(v, 5) for v in yr]}

    def lokal_til_utm(akse, x, y):
        o, xr_, yr_ = akse["origo_utm"], akse["x_retning"], akse["y_retning"]
        return (o[0] + x * xr_[0] + y * yr_[0], o[1] + x * xr_[1] + y * yr_[1])

    # Profilenes avbildning fra tegningens x (mm) til UTM.
    # 1: nord-sør gjennom terrassen på nedre hus, venstre på tegningen er nord.
    # 2: langs kortenden av øvre hus (lokal x = 0), venstre på tegningen er bakkant.
    # 3: vest-øst like sør for nedre hus, venstre er vest.
    # 4: øst-vest like nord for nedre hus, venstre er øst. Forankret i Mur 2.
    nc = sum(p[1] for p in nedre) / 4; ec = sum(p[0] for p in nedre) / 4
    mur2_e = 286186.70
    avb = {
        1: lambda x: (286171.4, nc - (x - 19031) / 1000.0),
        2: lambda x: lokal_til_utm(ovre_akse, 0.0, 4.2 + (16942 - x) / 1000.0),
        3: lambda x: (ec + (x - 17058) / 1000.0, 6696643.9),
        4: lambda x: (mur2_e - (x - 29717) / 1000.0, 6696658.63),
    }
    profiler = []
    for nr, pkt in prof.items():
        profiler.append({
            "nr": nr,
            "eksisterende": [[round(v, 2) for v in avb[nr](x)] + [k] for x, k in pkt],
        })

    # To kjeder: den vestre (Mur 4, 5, 6, 7) og den østre (Mur 3, 2, 1).
    # Begge ordnes slik at stasjon 0 ligger i nordenden, der kjeden møter veien.
    murer = []
    for kj in sit["mur_kjeder"]:
        if kj[0][1] < kj[-1][1]:
            kj = kj[::-1]
        navn = "vest" if sum(p[0] for p in kj) / len(kj) < 286180 else "ost"
        stasjon, s_ = [0.0], 0.0
        for i in range(1, len(kj)):
            s_ += math.dist(kj[i - 1], kj[i]); stasjon.append(round(s_, 3))
        murer.append({"kjede": navn, "lengde_m": round(s_, 3), "punkter": [r(p) for p in kj], "stasjon_m": stasjon})
    if sorted(m["kjede"] for m in murer) != ["ost", "vest"]:
        sys.exit(f"Ventet to murkjeder, fant {[m['kjede'] for m in murer]}.")

    modell["tomt"] = {
        "_merknad": "Maskinlest av tools/tolk.py. Ikke rediger for hånd, kjør skriptet på nytt.",
        "koordinatsystem": "EPSG:25832",
        "georeferanse": {k: v for k, v in sit["geo"].items() if k in ("metode", "kontrollpunkt", "malestokkavvik")},
        "grense": [r(p) for p in sit["grense"]],
        "bygg": [
            {"id": "hus-nedre", "fotavtrykk": [r(p) for p in nedre], **nedre_akse},
            {"id": "hus-ovre", "fotavtrykk": [r(p) for p in ovre], **ovre_akse},
        ],
        "murlinjer": murer,
        "profiler": profiler,
    }
    modellsti.write_text(json.dumps(modell, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print(f"Georeferering: målestokkavvik {sit['geo']['malestokkavvik']:.5f}")
    print(f"Tomtegrense: {len(sit['grense'])} punkter, omkrets {lengde(sit['grense'] + sit['grense'][:1]):.2f} m")
    for m in murer:
        print(f"  murkjede {m['kjede']}: {m['lengde_m']:.3f} m, {len(m['punkter'])} punkter")
    for p in profiler:
        ks = [q[2] for q in p["eksisterende"]]
        print(f"  profil {p['nr']}: {len(ks)} punkter, kote {min(ks):.2f} til {max(ks):.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
