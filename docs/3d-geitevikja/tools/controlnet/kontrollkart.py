#!/usr/bin/env python3
"""Lager styrekartene til ControlNet av hjelpekartene fra hjelpekart.py.

    python3 kontrollkart.py --kart kart/fra-sjosiden-kart.npz --kamera kart/fra-sjosiden-kamera.json \
        --render kart/fra-sjosiden.png --ut styr/fra-sjosiden --px 1920x1080

Skriver, i størrelsen bildemodellen skal arbeide i:

  <ut>-cn-dybde.png      invers dybde (nært er lyst, himmel svart), slik dybdemodellene er trent
  <ut>-cn-dybde-log.png  logaritmisk dybde. Gir mer kontrast i mellomgrunnen og langt unna
  <ut>-cn-kant.png       geometriske kanter, hvite streker på svart (som Canny og strektegning)
  <ut>-cn-normal.png     flatenormaler i kameraets koordinater (blått mot kameraet, grønt opp)
  <ut>-cn-flis.png       renderingen, uskarp. Holder farger, lys og skygger på plass (tile)
  <ut>-cn-start.png      renderingen i arbeidsstørrelsen. Startbildet til bildemodellen
  <ut>-cn-fri.png        hvitt der bildemodellen får male, svart der renderingen er låst (hus, murer, nabobygg)
  <ut>-cn-fri-tre.png    det samme, men trærne er også låst
  <ut>-cn-ark.jpg        de fire styrekartene side om side, til gjennomsyn

Kantkartet er ikke Canny av renderingen. Det er laget av det scenen vet: grensene mellom klassene
(himmel, hus, mur, nabobygg, trær, terreng, plata, sjø), sprang i dybde (silhuetter, rygger, horisont),
grensene mellom enkelttrær og skarpe bretter i normalene på bygg og murer. Inne i bunnvegetasjonen
og på berget er det ingen streker. Slik låses alt som er målt, mens overflatene er frie.
På bygg og murer legges i tillegg Canny av renderingen på, så kledning og vinduer følger med.

Arbeidsstørrelsen (--px) kan være større enn renderingen, inntil størrelsen på hjelpekartet (som er
rendret i dobbel størrelse). Da regnes kartene i full oppløsning, og startbildet er renderingen
forstørret. Bildemodellen arbeider da i for eksempel 3840 x 2160, og resultatet forminskes til
renderingens størrelse etterpå. Feil i plasseringen av kanter halveres på den måten.

Bare numpy og OpenCV. Ingen bildemodell er i bruk her.
"""
import argparse
import json
import math
import os

import cv2
import numpy as np

HIMMEL, HUS, MUR, NABO, TRE, TUE, TERRENG, PLATA, SJO = range(9)
BYGG = (HUS, MUR, NABO)


def blokk(a, s, funksjon):
    """Samler s x s punkter til ett."""
    if s == 1:
        return a
    h, b = a.shape[0] // s, a.shape[1] // s
    a = a[:h * s, :b * s]
    form = (h, s, b, s) + a.shape[2:]
    return funksjon(a.reshape(form), axis=(1, 3))


def til_storrelse(a, px, metode):
    if (a.shape[1], a.shape[0]) == tuple(px):
        return a
    return cv2.resize(a, tuple(px), interpolation=metode)


def kamerarotasjon(euler):
    """Blender-kameraets rotasjon (XYZ-euler) som matrise fra kamera til verden."""
    x, y, z = euler
    rx = np.array([[1, 0, 0], [0, math.cos(x), -math.sin(x)], [0, math.sin(x), math.cos(x)]])
    ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    rz = np.array([[math.cos(z), -math.sin(z), 0], [math.sin(z), math.cos(z), 0], [0, 0, 1]])
    return rz @ ry @ rx


def dybdekart(dyp, s):
    """Invers dybde og logaritmisk dybde, 0..1, himmel 0."""
    endelig = np.isfinite(dyp)
    d = np.where(endelig, dyp, np.nan)
    naer, fjern = np.nanpercentile(d, 0.2), np.nanpercentile(d, 99.8)
    dk = np.clip(d, naer, fjern)
    inv = (1.0 / dk - 1.0 / fjern) / (1.0 / naer - 1.0 / fjern)
    log = 1.0 - (np.log(dk) - math.log(naer)) / (math.log(fjern) - math.log(naer))
    # 0,06 i bunnen, så fjernt land skiller seg fra himmelen, slik det gjør i et anslått dybdekart
    inv = np.where(endelig, 0.06 + 0.94 * inv, 0.0).astype(np.float32)
    log = np.where(endelig, 0.06 + 0.94 * log, 0.0).astype(np.float32)
    return blokk(inv, s, np.mean), blokk(log, s, np.mean), (float(naer), float(fjern))


def kantkart(k, s, dybdesprang, terrengsprang, brett_grader):
    """Geometriske kanter. Klassegrenser og dybdesprang i kartets oppløsning, samlet ned med største verdi.
    Bretter i normalene på bygg regnes i bildets oppløsning, ellers gir kledningen moaré."""
    klasse = k["klasse"].astype(np.int16)
    gruppe = klasse.copy()
    gruppe[gruppe == TUE] = TERRENG            # bunnvegetasjonen er fri overflate
    inst = k["instans"].astype(np.int32)
    tredel = k["tredel"].astype(np.int16)
    dyp = k["dybde"].astype(np.float32)
    endelig = np.isfinite(dyp)
    dz = np.where(endelig, dyp, 1e9)
    # gjennom glass treffer strålen i kartet snart ruta, snart rommet bak. Medianen fjerner prikkene i vinduene
    dz_bygg = cv2.medianBlur(dz, 5)
    kant = np.zeros(klasse.shape, bool)
    for akse in (0, 1):
        def par(a):
            return (a[1:], a[:-1]) if akse == 0 else (a[:, 1:], a[:, :-1])
        ga, gb = par(gruppe)
        ia, ib = par(inst)
        ta, tb = par(tredel)
        za, zb = par(dz)
        ma, mb = par(dz_bygg)
        ea, eb = par(endelig)
        i_bygg = np.isin(ga, BYGG) & (ga == gb)
        za, zb = np.where(i_bygg, ma, za), np.where(i_bygg, mb, zb)
        ulik = ga != gb                                                 # klassegrenser
        ulik |= (ga == TRE) & (gb == TRE) & ((ia != ib) | (ta != tb))   # tre mot tre, stamme mot krone
        # inne i terrenget og bunnvegetasjonen skal bare rygger og store sprang gi strek, ikke hver tue
        terskel = np.where((ga == TERRENG) & (gb == TERRENG), terrengsprang, dybdesprang)
        sprang = ea & eb & (np.abs(za - zb) > terskel * np.minimum(za, zb))
        sprang &= ~((ga == TRE) & (gb == TRE))                          # ikke hvert blad i kronene
        ulik |= sprang
        if akse == 0:
            kant[1:] |= ulik
        else:
            kant[:, 1:] |= ulik
    kant = blokk(kant.astype(np.uint8), s, np.max).astype(bool)

    n1 = blokk(k["normal"].astype(np.float32), s, np.mean)
    n1 /= np.maximum(np.linalg.norm(n1, axis=-1, keepdims=True), 1e-6)
    k1 = blokk(klasse, s, np.max)
    rent = blokk(np.isin(klasse, BYGG).astype(np.float32), s, np.mean) > 0.99   # hele bildepunktet er bygg
    grense = math.cos(math.radians(brett_grader))
    for akse in (0, 1):
        def par1(a):
            return (a[1:], a[:-1]) if akse == 0 else (a[:, 1:], a[:, :-1])
        na, nb = par1(n1)
        ka, kb = par1(k1)
        ra, rb = par1(rent)
        brett = ra & rb & (ka == kb) & ((na * nb).sum(-1) < grense)
        if akse == 0:
            kant[1:] |= brett
        else:
            kant[:, 1:] |= brett
    return kant


def normalkart(k, s, rot, rodt_venstre=True):
    """Normaler i kameraets koordinater som farger. Blått mot kameraet, grønt opp, rødt mot venstre."""
    nrm = blokk(k["normal"].astype(np.float32), s, np.mean)
    endelig = blokk(np.isfinite(k["dybde"]).astype(np.float32), s, np.mean) > 0.5
    kam = nrm @ rot                     # rot.T @ n for hver normal: verden til kamera
    lengde = np.linalg.norm(kam, axis=-1, keepdims=True)
    kam = kam / np.maximum(lengde, 1e-6)
    kam[..., 2] = np.abs(kam[..., 2])   # flater som vender bort (blader sett bakfra) regnes som vendt mot
    if rodt_venstre:
        kam[..., 0] = -kam[..., 0]
    farge = kam * 0.5 + 0.5
    farge[~endelig] = (0.5, 0.5, 1.0)   # himmelen: rett mot kameraet
    return farge


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--kart", required=True, help="<navn>-kart.npz fra hjelpekart.py")
    p.add_argument("--kamera", required=True, help="<navn>-kamera.json fra hjelpekart.py")
    p.add_argument("--render", required=True, help="renderingen fra samme kjøring")
    p.add_argument("--ut", required=True, help="utprefiks")
    p.add_argument("--px", help="arbeidsstørrelse BxH, delelig med 8. Standard: renderingens størrelse")
    p.add_argument("--dybdesprang", type=float, default=0.04, help="relativt sprang i dybde som gir en kant")
    p.add_argument("--terrengsprang", type=float, default=0.12, help="det samme inne i terreng og bunnvegetasjon")
    p.add_argument("--brett", type=float, default=35.0, help="vinkel mellom nabonormaler på bygg som gir en kant, grader")
    p.add_argument("--canny", type=int, nargs=2, default=(90, 180), help="Canny-terskler for kledning og vinduer på bygg")
    p.add_argument("--flis-uskarp", type=float, default=3.0, help="uskarphet i flisbildet, bildepunkter (sigma)")
    p.add_argument("--las", default="hus,mur,nabobygg", help="klasser som er låst i -cn-fri.png")
    p.add_argument("--rodt-hoyre", action="store_true", help="snu x i normalkartet (rødt mot høyre)")
    a = p.parse_args()

    k = np.load(a.kart)
    info = json.load(open(a.kamera))
    render = cv2.imread(a.render, cv2.IMREAD_COLOR)
    if render is None:
        raise SystemExit(f"Kan ikke lese {a.render}")
    px = tuple(int(v) for v in a.px.split("x")) if a.px else (render.shape[1], render.shape[0])
    if px[0] % 8 or px[1] % 8:
        raise SystemExit("Arbeidsstørrelsen må være delelig med 8")
    kh, kb = k["klasse"].shape
    if abs(kb / kh - px[0] / px[1]) > 0.01:
        raise SystemExit("Kartene og arbeidsstørrelsen har ulikt sideforhold")
    os.makedirs(os.path.dirname(os.path.abspath(a.ut)), exist_ok=True)
    # s: hvor mange kartpunkter som samles til ett før kartene regnes. Arbeider bildemodellen i kartets
    # egen størrelse, er s 1. forhold: arbeidsstørrelsen mot renderingen
    s = max(1, int(round(kb / px[0])))
    forhold = px[0] / render.shape[1]

    start = til_storrelse(render, px, cv2.INTER_AREA if forhold <= 1 else cv2.INTER_CUBIC)
    cv2.imwrite(a.ut + "-cn-start.png", start)

    inv, log, (naer, fjern) = dybdekart(k["dybde"], s)
    inv8 = (til_storrelse(inv, px, cv2.INTER_AREA) * 255).round().astype(np.uint8)
    log8 = (til_storrelse(log, px, cv2.INTER_AREA) * 255).round().astype(np.uint8)
    cv2.imwrite(a.ut + "-cn-dybde.png", inv8)
    cv2.imwrite(a.ut + "-cn-dybde-log.png", log8)

    kant = kantkart(k, s, a.dybdesprang, a.terrengsprang, a.brett)
    kant = til_storrelse(kant.astype(np.uint8) * 255, px, cv2.INTER_AREA) > 96
    # kledning, vinduer og rekkverk på bygg: Canny av renderingen, bare innenfor byggene
    klasse1 = til_storrelse(blokk(k["klasse"], s, np.max), px, cv2.INTER_NEAREST)
    byggmaske = np.isin(klasse1, BYGG)
    gra = cv2.GaussianBlur(cv2.cvtColor(start, cv2.COLOR_BGR2GRAY), (0, 0), 1.4 * max(1.0, forhold))
    canny = cv2.Canny(gra, a.canny[0], a.canny[1]) > 0
    kant |= canny & byggmaske
    kant8 = kant.astype(np.uint8) * 255
    cv2.imwrite(a.ut + "-cn-kant.png", kant8)

    rot = kamerarotasjon(info["rotasjon"])
    nf = normalkart(k, s, rot, rodt_venstre=not a.rodt_hoyre)
    nf = til_storrelse(nf.astype(np.float32), px, cv2.INTER_AREA)
    n8 = (np.clip(nf, 0, 1) * 255).round().astype(np.uint8)
    cv2.imwrite(a.ut + "-cn-normal.png", n8[..., ::-1])       # RGB til BGR for OpenCV

    flis = cv2.GaussianBlur(start, (0, 0), a.flis_uskarp * forhold) if a.flis_uskarp > 0 else start
    cv2.imwrite(a.ut + "-cn-flis.png", flis)

    navn_til_id = {"himmel": HIMMEL, "hus": HUS, "mur": MUR, "nabobygg": NABO, "tre": TRE, "tue": TUE,
                   "terreng": TERRENG, "plata": PLATA, "sjo": SJO}
    last = np.isin(k["klasse"], [navn_til_id[n] for n in a.las.split(",") if n])
    dekning = til_storrelse(blokk(last.astype(np.float32), s, np.mean), px, cv2.INTER_AREA)
    # et bildepunkt er låst når bygget dekker det meste av det. Kantene tar sett_sammen.py seg av etterpå
    fri = ((dekning < 0.5).astype(np.uint8)) * 255
    cv2.imwrite(a.ut + "-cn-fri.png", fri)
    # med trærne låst: alt et tre dekker, og en smal rand rundt, så omrisset mot bakgrunnen står urørt
    tre = til_storrelse(blokk((k["klasse"] == TRE).astype(np.float32), s, np.mean), px, cv2.INTER_AREA)
    rand = max(1, int(round(1.5 * forhold)))
    tre_last = cv2.dilate((tre >= 0.25).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * rand + 1, 2 * rand + 1)))
    fri_tre = np.where(tre_last > 0, 0, fri).astype(np.uint8)
    cv2.imwrite(a.ut + "-cn-fri-tre.png", fri_tre)

    liten = (px[0] // 2, px[1] // 2)
    felt = [cv2.cvtColor(cv2.resize(inv8, liten, interpolation=cv2.INTER_AREA), cv2.COLOR_GRAY2BGR),
            cv2.cvtColor(cv2.resize(kant8, liten, interpolation=cv2.INTER_AREA), cv2.COLOR_GRAY2BGR),
            cv2.resize(n8[..., ::-1], liten, interpolation=cv2.INTER_AREA),
            cv2.resize(flis, liten, interpolation=cv2.INTER_AREA)]
    ark = np.vstack([np.hstack(felt[:2]), np.hstack(felt[2:])])
    cv2.imwrite(a.ut + "-cn-ark.jpg", ark, [cv2.IMWRITE_JPEG_QUALITY, 85])

    rapport = {"navn": info.get("navn"), "px": list(px), "kart_px": [int(kb), int(kh)], "skala": int(k["skala"]),
               "dybde_m": [round(naer, 1), round(fjern, 1)], "kant_andel": round(float(kant.mean()), 4),
               "last_andel": round(float((fri == 0).mean()), 4), "las": a.las,
               "last_andel_med_traer": round(float((fri_tre == 0).mean()), 4), "kartpunkter_per_punkt": s,
               "normal": "rødt mot høyre" if a.rodt_hoyre else "rødt mot venstre, grønt opp, blått mot kameraet",
               "dybdesprang": a.dybdesprang, "terrengsprang": a.terrengsprang, "brett_grader": a.brett, "flis_uskarp": a.flis_uskarp}
    json.dump(rapport, open(a.ut + "-cn.json", "w"), indent=1, ensure_ascii=False)
    print("styrekart", json.dumps(rapport, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
