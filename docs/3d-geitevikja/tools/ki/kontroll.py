#!/usr/bin/env python3
"""Kontroll av et KI-bearbeidet bilde mot Cycles-renderingen og hjelpekartene.

Spørsmålet kontrollen svarer på: står alt på samme sted som i renderingen? KI-en får endre
overflate, farge og lys, men ikke hva som står hvor. Kontrollen måler, setter terskler og
forkaster bilder som flytter noe.

    python3 kontroll.py --render r.jpg --ki ki.jpg --kart r-kart.npz --ut ut/navn

Skriver <ut>.json (alle tall og dommen) og <ut>-kontroll.jpg (overlegg). Avslutter med
kode 0 når bildet er godkjent og 2 når det er forkastet.

Slik måles det (alle mål i renderingens piksler):

1. Registrering. KI-bildet legges oppå renderingen med forskyvning og målestokk per akse
   (bildemodellene leverer ofte et litt annet sideforhold). Det rettes, og rapporteres.
2. Grenser. Hjelpekartet sier hvor grensene mellom himmel, hus, nabobygg, trær, terreng og
   sjø går. I hvert grensepunkt leses fargeprofilen tvers over grensen i begge bildene, og
   kantens plass sammenlignes. Tallene er median forskyvning, andel punkter som er flyttet
   mer enn 2 piksler og andel der kanten er borte.
3. Objekter. For hvert tre, hvert nabobygg og husene regnes én forskyvning (dx, dy) ut fra
   normalforskyvningene langs omrisset. Et objekt som er flyttet over terskelen, eller der
   omrisset er borte, teller som avvik.
4. Flater. Grovstrukturen (lys og mørk i 4 pikslers skala) sammenlignes per klasse, og
   bergkartet (berg mot vegetasjon, skilt på fargemetning) sammenlignes i terrenget. Andelen
   blå piksler på land viser om KI-en har lagt inn sjø eller himmel der renderingen har land.
5. Nytt mot himmelen. Mørke gjenstander i himmelflaten som ikke står i renderingen (pipe,
   stolpe, nytt tre i horisonten). Grensemålingene ser ikke dette, fordi kanten under står stille.
6. Hva KI-en endret (ønsket virkning): fargeforskjell og økning i findetalj per klasse.
"""
import argparse
import json
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kifelles as kf  # noqa: E402

# Terskler. Begrunnelse og kalibrering står i FASE-C-ki.md.
TERSKLER = {
    "registrering_maks_forskyvning_px": 20.0,   # rettes, men større enn dette er bildet beskåret
    "registrering_maks_malestokk": 0.03,        # 3 prosent
    "registrering_maks_rest_px": 1.0,
    "grense_min_punkter": 150,
    "grense_maks_median_px": 1.0,
    "flyttet_px": 2.0,                          # et punkt eller objekt teller som flyttet over dette
    "grense_maks_andel_flyttet": {
        # harde kanter: terrengets silhuett, bygg og strandlinje
        "himmel-terreng": 0.15, "himmel-nabobygg": 0.10, "nabobygg-terreng": 0.20,
        "strandlinje": 0.20, "himmel-sjo": 0.20,
        # trekroner er frynsete. Her er objektmålet (plass og størrelse per tre) det strenge
        "himmel-tre": 0.25, "tre-bakgrunn": 0.35, "stamme": 0.35,
        # husene låses uansett fra renderingen, tallene er til opplysning
        "himmel-hus": 0.15, "hus-omgivelser": 0.20,
    },
    "objekt_maks_andel_flyttet": {"tre": 0.10, "nabobygg": 0.0, "hus": 0.0},
    "objekt_maks_andel_borte": {"tre": 0.10, "nabobygg": 0.0, "hus": 0.0},
    "objekt_borte_andel_tapt": 0.5,             # over halve omrisset uten kant: objektet regnes som borte
    "blaa_maks_okning": 0.02,                   # andel av landflaten
    "struktur_min_korrelasjon": {"terreng": 0.35, "nabobygg": 0.30, "tre": 0.30},
    "berg_min_iou": 0.35,
    # nye mørke gjenstander mot himmelen (pipe, stolpe, nytt tre i horisonten)
    "himmel_ny_morkere_L": 14.0,                # så mye mørkere enn himmelen rundt (L i Lab, 0..100)
    "himmel_ny_min_px": 20,                     # minste flate, ved 1600 px bildebredde
    "himmel_tre_marg": 0.02,                    # sone rundt trekroner som ikke telles, andel av bildebredden
    "himmel_maks_nye": 0,
    "nabobygg_merk_dE": 6.0,                    # over dette gis en merknad om å låse nabobygg (farge er ikke brudd)
}

GRENSER = [
    # navn, A (objektet foran), B, del
    ("himmel-terreng", ["terreng", "tue", "plata"], ["himmel"], None),
    ("himmel-nabobygg", ["nabobygg"], ["himmel"], None),
    ("nabobygg-terreng", ["nabobygg"], ["terreng", "tue", "plata", "sjo"], None),
    ("himmel-tre", ["tre"], ["himmel"], None),
    ("tre-bakgrunn", ["tre"], ["terreng", "tue", "plata", "nabobygg", "hus", "mur", "sjo"], None),
    ("stamme", ["tre"], ["himmel", "terreng", "tue", "plata", "nabobygg", "hus", "mur", "sjo"], "stamme"),
    ("strandlinje", ["sjo"], ["terreng", "tue", "plata"], None),
    ("himmel-sjo", ["sjo"], ["himmel"], None),
    ("himmel-hus", ["hus", "mur"], ["himmel"], None),
    ("hus-omgivelser", ["hus", "mur"], ["terreng", "tue", "plata", "tre", "nabobygg", "sjo"], None),
]
LAND = ["terreng", "tue", "plata", "tre"]      # nabobygg er ikke med: grå flater i skygge er ofte blålige


def runde(v, n=3):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return None
    return round(float(v), n)


def nytt_mot_himmel(render, ki, kart, T):
    """Mørke gjenstander som står mot himmelen i KI-bildet, men ikke i renderingen.

    Grensemålingene ser om en kant er flyttet, ikke om noe nytt er satt oppå den. En pipe på et
    nabotak er 10 til 20 piksler og endrer under 5 prosent av grensepunktene. Her letes det
    derfor i selve himmelflaten: det som er mye mørkere enn himmelen rundt i KI-bildet, og
    ikke i renderingen, er nytt. Sonen rundt trekronene holdes utenfor, der måler grensen
    himmel-tre. Skyer er lyse mot mørkere himmel og slår ikke ut.
    """
    h, w = render.shape[:2]
    s = w / 1600.0
    him = (kart.dekning(["himmel"]) > 0.98).astype(np.uint8)
    if him.mean() < 0.01:
        return None
    k = 2 * max(1, int(round(2 * s))) + 1
    him = cv2.erode(him, np.ones((k, k), np.uint8))
    k = 2 * int(round(T["himmel_tre_marg"] * w)) + 1
    tre = cv2.dilate((kart.dekning(["tre"]) > 0.02).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    sone = (him > 0) & (tre == 0)
    k = 2 * int(round(15 * s)) + 1
    se = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))

    def mork(b):
        L = kf.lab(b)[..., 0].astype(np.float32)
        return cv2.morphologyEx(L, cv2.MORPH_CLOSE, se) - L

    t = T["himmel_ny_morkere_L"]
    ny = ((mork(ki) > t) & (mork(render) < t / 2) & sone).astype(np.uint8)
    n, _, stat, sent = cv2.connectedComponentsWithStats(ny, 8)
    minst = T["himmel_ny_min_px"] * s * s
    funn = sorted(([int(stat[i, cv2.CC_STAT_AREA]), int(sent[i][0]), int(sent[i][1])] for i in range(1, n)
                   if stat[i, cv2.CC_STAT_AREA] >= minst), reverse=True)
    return {"antall": len(funn), "areal_px": int(sum(f[0] for f in funn)), "storste": funn[:8],
            "andel_av_bildet_sjekket": runde(float(sone.mean()))}


def mal(render, ki_original, kart, terskler=None, juster=True, rng_fro=1):
    """Kjør alle målingene. Returnerer (rapport, justert KI-bilde, punktliste til overlegget)."""
    T = dict(TERSKLER)
    if terskler:
        T.update(terskler)
    rng = np.random.default_rng(rng_fro)
    h, w = render.shape[:2]
    rap = {"storrelse": [w, h], "ki_storrelse": [ki_original.shape[1], ki_original.shape[0]], "terskler": T}

    # 1. registrering
    ki0 = kf.til_storrelse(ki_original, (w, h))
    reg = kf.registrer(render, ki0)
    hjorne = max(abs(reg["ax"]) + abs(reg["bx"]) * w / 2, abs(reg["ay"]) + abs(reg["by"]) * h / 2)
    rap["registrering"] = {
        "forskyvning_px": [runde(reg["ax"], 2), runde(reg["ay"], 2)],
        "malestokk": [runde(1 + reg["bx"], 5), runde(1 + reg["by"], 5)],
        "storste_forskyvning_i_bildet_px": runde(hjorne, 2),
        "rest_px": runde(reg["rest_px"], 2), "andel_blokker_inne": runde(reg["andel_inne"], 2),
        "blokker": reg["blokker"], "rettet": bool(juster and reg["ok"]),
    }
    ki = kf.juster(ki_original, reg, (w, h)) if (juster and reg["ok"]) else ki0

    lab_r, lab_k = kf.lab(render), kf.lab(ki)
    glatt_r = cv2.GaussianBlur(lab_r, (0, 0), 1.5)
    glatt_k = cv2.GaussianBlur(lab_k, (0, 0), 1.5)

    # 2. grenser
    grenser, punkter, obj_data = {}, [], {"tre": [], "nabobygg": [], "hus": []}
    _, nabo_merke = cv2.connectedComponents(kart.maske2(["nabobygg"]).astype(np.uint8), connectivity=8)
    _, hus_merke = cv2.connectedComponents(kart.maske2(["hus", "mur"]).astype(np.uint8), connectivity=8)
    for navn, a, b, del_ in GRENSER:
        a2, b2 = kart.maske2(a), kart.maske2(b)
        if del_ == "stamme":
            a2 = a2 & (kart.tredel2 == kf.STAMME)
        if a2.sum() < 50 or b2.sum() < 50:
            continue
        x, y, nx, ny, (ys, xs) = kf.grensepunkter(kart, a2, b2, rng, maks=40000 if "tre" in navn else 20000)
        if len(x) == 0:
            continue
        m = kf.mal_grense(glatt_r, glatt_k, x, y, nx, ny)
        g = m["gyldig"]
        ok = g & ~m["tapt"]
        flyttet = g & (m["tapt"] | (np.abs(m["flytt"]) > T["flyttet_px"]))
        grenser[navn] = {
            "punkter": int(len(x)), "gyldige": int(g.sum()),
            "median_px": runde(np.median(np.abs(m["flytt"][ok])), 2) if ok.sum() else None,
            "p90_px": runde(np.percentile(np.abs(m["flytt"][ok]), 90), 2) if ok.sum() else None,
            "median_med_fortegn_px": runde(np.median(m["flytt"][ok]), 2) if ok.sum() else None,
            "andel_flyttet": runde(flyttet.sum() / max(g.sum(), 1)),
            "andel_tapt": runde(m["tapt"].sum() / max(g.sum(), 1)),
        }
        punkter.append((x, y, g, flyttet, m["tapt"]))
        if navn in ("himmel-tre", "tre-bakgrunn"):
            obj_data["tre"].append((kart.instans2[ys, xs], nx, ny, m))
        elif navn in ("himmel-nabobygg", "nabobygg-terreng"):
            obj_data["nabobygg"].append((nabo_merke[ys, xs], nx, ny, m))
        elif navn in ("himmel-hus", "hus-omgivelser"):
            obj_data["hus"].append((hus_merke[ys, xs], nx, ny, m))
    rap["grenser"] = grenser

    # 3. objekter
    objekter = {}
    for slag, deler in obj_data.items():
        if not deler:
            continue
        idn = np.concatenate([d[0] for d in deler])
        nx = np.concatenate([d[1] for d in deler])
        ny = np.concatenate([d[2] for d in deler])
        gyl = np.concatenate([d[3]["gyldig"] for d in deler])
        tapt = np.concatenate([d[3]["tapt"] for d in deler])
        fl = np.concatenate([d[3]["flytt"] for d in deler])
        malt, flyttet, borte, lengder, verste = 0, 0, 0, [], []
        for i in np.unique(idn):
            v = (idn == i) & gyl
            if v.sum() < 40:
                continue
            malt += 1
            andel_tapt = float(tapt[v].mean())
            if andel_tapt > T["objekt_borte_andel_tapt"]:
                borte += 1
                verste.append({"id": int(i), "borte": True, "andel_tapt": runde(andel_tapt, 2)})
                continue
            vv = v & ~tapt
            t = kf.objektflytt(nx[vv], ny[vv], fl[vv])
            if t is None:
                # omrisset peker én vei: bruk medianen langs normalen
                lengde = float(abs(np.median(fl[vv]))) if vv.sum() else 0.0
                t = (0.0, lengde)
            lengde = float(np.hypot(*t))
            lengder.append(lengde)
            if lengde > T["flyttet_px"]:
                flyttet += 1
                verste.append({"id": int(i), "dx": runde(t[0], 1), "dy": runde(t[1], 1), "punkter": int(vv.sum())})
        objekter[slag] = {
            "malt": malt, "flyttet": flyttet, "borte": borte,
            "median_px": runde(np.median(lengder), 2) if lengder else None,
            "p90_px": runde(np.percentile(lengder, 90), 2) if lengder else None,
            "maks_px": runde(max(lengder), 2) if lengder else None,
            "andel_flyttet": runde(flyttet / malt) if malt else None,
            "andel_borte": runde(borte / malt) if malt else None,
            "avvik": sorted(verste, key=lambda d: -(d.get("dx", 0) ** 2 + d.get("dy", 0) ** 2) - (99 if d.get("borte") else 0))[:12],
        }
    rap["objekter"] = objekter

    # 4 og 5. flater
    LR, LK = lab_r[..., 0], lab_k[..., 0]
    korr, var_r = kf.lokal_korrelasjon(LR, LK)
    lap_r = cv2.Laplacian(LR, cv2.CV_32F, ksize=3)
    lap_k = cv2.Laplacian(LK, cv2.CV_32F, ksize=3)
    blaa_r = (lab_r[..., 2] < -12) & (LR > 25)
    blaa_k = (lab_k[..., 2] < -12) & (LK > 25)
    flater = {}
    for navn, kl in (("himmel", ["himmel"]), ("hus", ["hus", "mur"]), ("nabobygg", ["nabobygg"]), ("tre", ["tre"]),
                     ("terreng", ["terreng", "tue", "plata"]), ("sjo", ["sjo"])):
        d = kart.dekning(kl)
        inni = cv2.erode((d > 0.99).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
        if inni.sum() < 400:
            continue
        v = inni & (var_r > 1.0)
        flater[navn] = {
            "andel_av_bildet": runde(float((d > 0.5).mean())),
            "struktur_korrelasjon": runde(float(korr[v].mean())) if v.sum() > 400 else None,
            "fargeforskjell_dE": runde(float(np.linalg.norm(lab_k[inni].mean(0) - lab_r[inni].mean(0))), 1),
            "detalj_forhold": runde(float(lap_k[inni].std() / max(lap_r[inni].std(), 1e-3)), 2),
            "blaa_andel_render": runde(float(blaa_r[inni].mean())),
            "blaa_andel_ki": runde(float(blaa_k[inni].mean())),
        }
    land = kart.dekning(LAND) > 0.99
    rap["flater"] = flater
    rap["blaa_paa_land"] = {"render": runde(float(blaa_r[land].mean())) if land.sum() else None,
                            "ki": runde(float(blaa_k[land].mean())) if land.sum() else None}

    # bergkart: berg mot vegetasjon i terrenget, skilt på fargemetning
    terr = cv2.erode((kart.dekning(["terreng", "plata"]) > 0.99).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    if terr.sum() > 5000:
        def metning(L):
            return cv2.GaussianBlur(np.hypot(L[..., 1], L[..., 2]), (0, 0), 3.0)
        cr, ck = metning(lab_r), metning(lab_k)
        br = (cr < kf.otsu(cr[terr])) & terr
        # samme andel berg i KI-bildet som i renderingen: da tåler målet en ren fargegradering
        bk = (ck < np.quantile(ck[terr], float(br[terr].mean()))) & terr
        snitt, union = float((br & bk).sum()), float((br | bk).sum())
        a, b = br[terr].astype(np.float64), bk[terr].astype(np.float64)
        phi = float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else 0.0
        rap["berg"] = {"andel_render": runde(a.mean()), "iou": runde(snitt / max(union, 1)), "phi": runde(phi)}

    # lokal forskyvning i blokker, etter justering
    blokker = kf.blokkflytt(kf.trekk(render), kf.trekk(ki), 64, 32, 10)
    if len(blokker):
        lengde = np.hypot(blokker[:, 2], blokker[:, 3])
        sikker = blokker[:, 4] > 0.35
        flyttet = sikker & (lengde >= T["flyttet_px"]) & (blokker[:, 4] - blokker[:, 5] > 0.08)
        rap["blokker"] = {"antall": int(len(blokker)), "andel_gjenkjent": runde(float(sikker.mean())),
                          "andel_flyttet": runde(float(flyttet.sum() / max(sikker.sum(), 1))),
                          "median_px": runde(float(np.median(lengde[sikker])), 2) if sikker.sum() else None}

    nm = nytt_mot_himmel(render, ki, kart, T)
    if nm is not None:
        rap["nytt_mot_himmel"] = nm

    rap["dom"] = dom(rap, T)
    return rap, ki, punkter


def dom(rap, T):
    """Sammenlign tallene med tersklene. Hus er med i rapporten, men låses uansett fra renderingen."""
    brudd, merknad = [], []
    r = rap["registrering"]
    if not r["rettet"] and r["blokker"] < 12:
        brudd.append("registrering: for lite felles struktur til å legge bildene oppå hverandre")
    if r["storste_forskyvning_i_bildet_px"] is not None and r["storste_forskyvning_i_bildet_px"] > T["registrering_maks_forskyvning_px"]:
        brudd.append(f"registrering: forskjøvet {r['storste_forskyvning_i_bildet_px']} px")
    if any(abs(m - 1) > T["registrering_maks_malestokk"] for m in r["malestokk"]):
        brudd.append(f"registrering: målestokk {r['malestokk']}")
    if r["rest_px"] is not None and r["rest_px"] > T["registrering_maks_rest_px"]:
        brudd.append(f"registrering: rest {r['rest_px']} px")
    for navn, g in rap["grenser"].items():
        if g["gyldige"] < T["grense_min_punkter"]:
            continue
        laast = navn in ("himmel-hus", "hus-omgivelser")
        feil = []
        if g["median_px"] is not None and g["median_px"] > T["grense_maks_median_px"]:
            feil.append(f"median {g['median_px']} px")
        grense = T["grense_maks_andel_flyttet"].get(navn, 0.25)
        if g["andel_flyttet"] > grense:
            feil.append(f"{round(100 * g['andel_flyttet'])} % av punktene flyttet eller borte (grense {round(100 * grense)} %)")
        if feil:
            (merknad if laast else brudd).append(f"grense {navn}: " + ", ".join(feil) + (" (låses fra renderingen)" if laast else ""))
    for slag, o in rap["objekter"].items():
        if not o["malt"]:
            continue
        feil = []
        if o["andel_flyttet"] > T["objekt_maks_andel_flyttet"][slag]:
            feil.append(f"{o['flyttet']} av {o['malt']} flyttet over {T['flyttet_px']} px (største {o['maks_px']} px)")
        if o["andel_borte"] > T["objekt_maks_andel_borte"][slag]:
            feil.append(f"{o['borte']} av {o['malt']} uten omriss")
        if feil:
            (merknad if slag == "hus" else brudd).append(f"objekter {slag}: " + ", ".join(feil) + (" (låses fra renderingen)" if slag == "hus" else ""))
    b = rap.get("blaa_paa_land")
    if b and b["ki"] is not None and b["ki"] - b["render"] > T["blaa_maks_okning"]:
        brudd.append(f"blått på land: {round(100 * b['render'], 1)} % i renderingen, {round(100 * b['ki'], 1)} % i KI-bildet (sjø eller himmel lagt inn)")
    for navn, minst in T["struktur_min_korrelasjon"].items():
        f = rap["flater"].get(navn)
        if f and f["struktur_korrelasjon"] is not None and f["struktur_korrelasjon"] < minst:
            brudd.append(f"grovstruktur {navn}: korrelasjon {f['struktur_korrelasjon']} (minst {minst})")
    if "berg" in rap and rap["berg"]["iou"] < T["berg_min_iou"]:
        brudd.append(f"bergkart: overlapp {rap['berg']['iou']} (minst {T['berg_min_iou']})")
    nb = rap["flater"].get("nabobygg")
    if nb and nb.get("fargeforskjell_dE") is not None and nb["fargeforskjell_dE"] > T["nabobygg_merk_dE"]:
        merknad.append(f"nabobygg har skiftet farge (dE {nb['fargeforskjell_dE']}). Har de målte farger i scenen, lås dem fra renderingen (--las hus,nabobygg)")
    nm = rap.get("nytt_mot_himmel")
    if nm and nm["antall"] > T["himmel_maks_nye"]:
        a, x, y = nm["storste"][0]
        brudd.append(f"nytt mot himmelen: antall mørke gjenstander som ikke står i renderingen: {nm['antall']} (største {a} px ved x={x}, y={y})")
    return {"godkjent": not brudd, "brudd": brudd, "merknader": merknad}


def overlegg(ki, punkter, rap, tittel=""):
    """KI-bildet med grensepunktene: grønt holder, rødt er flyttet, magenta er borte, grått kan ikke måles.

    Gule ringer er nye gjenstander mot himmelen.
    """
    b = (ki.astype(np.float32) * 0.7).astype(np.uint8)
    for x, y, g, flyttet, tapt in punkter:
        xi, yi = np.round(x).astype(int), np.round(y).astype(int)
        for velg, farge in ((~g, (150, 150, 150)), (g & ~flyttet, (60, 220, 60)), (flyttet & ~tapt, (40, 40, 255)), (tapt, (255, 60, 255))):
            b[yi[velg], xi[velg]] = farge
    for a, x, y in (rap.get("nytt_mot_himmel") or {}).get("storste", []):
        cv2.circle(b, (x, y), int(8 + np.sqrt(a)), (0, 220, 255), 2, cv2.LINE_AA)
    d = rap["dom"]
    linjer = [(tittel + "  " if tittel else "") + ("GODKJENT" if d["godkjent"] else "FORKASTET")] + d["brudd"][:6]
    for i, t in enumerate(linjer):
        cv2.putText(b, t, (12, 26 + 22 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(b, t, (12, 26 + 22 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255) if i else ((120, 255, 120) if d["godkjent"] else (120, 120, 255)), 1, cv2.LINE_AA)
    return b


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--render", required=True, help="Cycles-renderingen (fasit)")
    p.add_argument("--ki", required=True, help="KI-bearbeidet bilde, i hvilken som helst størrelse")
    p.add_argument("--kart", required=True, help="<navn>-kart.npz fra hjelpekart.py")
    p.add_argument("--ut", required=True, help="utprefiks: <ut>.json og <ut>-kontroll.jpg")
    p.add_argument("--terskler", help="JSON-fil som overstyrer TERSKLER")
    p.add_argument("--uten-justering", action="store_true", help="ikke rett global forskyvning og målestokk først")
    p.add_argument("--lagre-justert", help="skriv det justerte KI-bildet hit")
    a = p.parse_args()

    render = kf.les_bilde(a.render)
    ki = kf.les_bilde(a.ki)
    kart = kf.Kart(a.kart, (render.shape[1], render.shape[0]))
    terskler = json.load(open(a.terskler)) if a.terskler else None
    rap, justert, punkter = mal(render, ki, kart, terskler, juster=not a.uten_justering)
    rap["render"], rap["ki"], rap["kart"] = a.render, a.ki, a.kart
    os.makedirs(os.path.dirname(os.path.abspath(a.ut)), exist_ok=True)
    json.dump(rap, open(a.ut + ".json", "w"), indent=1, ensure_ascii=False)
    kf.skriv_jpg(a.ut + "-kontroll.jpg", overlegg(justert, punkter, rap, os.path.basename(a.ut)), 85)
    if a.lagre_justert:
        kf.skriv_jpg(a.lagre_justert, justert, 94)
    d = rap["dom"]
    print(("GODKJENT " if d["godkjent"] else "FORKASTET ") + a.ki)
    for b in d["brudd"]:
        print("  brudd: " + b)
    for b in d["merknader"]:
        print("  merknad: " + b)
    sys.exit(0 if d["godkjent"] else 2)


if __name__ == "__main__":
    main()
