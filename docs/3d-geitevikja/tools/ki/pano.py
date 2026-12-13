#!/usr/bin/env python3
"""360-bilder (likesidet, 2:1) gjennom KI-bearbeidingen: rull, utsnitt, tilbakeføring, blanding og sømmål.

Et 360-bilde har to vanskelige steder for en bildemodell: sømmen ved 0/360 grader (venstre og
høyre kant må passe sammen) og polene (rett opp og rett ned, sterkt strukket). Verktøyet
her gjør det som trengs for å måle og omgå dem:

    pano.py rull     --inn e.jpg --grader 180 --ut e180.jpg         # flytt sømmen
    pano.py utsnitt  --inn e.jpg --retning 0 --helning -5 --synsfelt 100 --px 1600x900 --ut flate.jpg
    pano.py tilbake  --inn flate-ki.jpg --som e.jpg --retning 0 --helning -5 --synsfelt 100 --ut flate-i-pano.png
    pano.py bland    --a k1.jpg --b k2.jpg --midt 0 --bredde 180 --ut blandet.jpg
                     # a brukes rundt retningen --midt (i grader), b ellers, flerbåndsblanding i overgangen
    pano.py som      --inn k.jpg [--kart e-kart.npz] [--kolonne 1024]  # sømmål ved 0/360 eller ved en kolonne

Retning 0 er midt i bildet, positiv mot høyre. Helning er positiv oppover.
"""
import argparse
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kifelles as kf  # noqa: E402


def rull(equi, grader):
    """Drei panoramaet om loddrett akse. Positiv verdi flytter innholdet mot venstre (blikket dreies mot høyre)."""
    w = equi.shape[1]
    return np.roll(equi, -int(round(grader / 360.0 * w)), axis=1)


def _rot(retning, helning):
    y, p = np.radians(retning), np.radians(helning)
    ry = np.array([[np.cos(y), 0, np.sin(y)], [0, 1, 0], [-np.sin(y), 0, np.cos(y)]])
    rx = np.array([[1, 0, 0], [0, np.cos(p), np.sin(p)], [0, -np.sin(p), np.cos(p)]])
    return ry @ rx                                          # flatens akser uttrykt i panoramaets


def utsnitt(equi, retning, helning, synsfelt, px):
    """Vanlig perspektivbilde ut av panoramaet. synsfelt er vannrett, i grader."""
    w, h = px
    H, W = equi.shape[:2]
    f = (w / 2) / np.tan(np.radians(synsfelt) / 2)
    i, j = np.meshgrid(np.arange(w) + 0.5 - w / 2, np.arange(h) + 0.5 - h / 2)
    d = np.stack([i / f, -j / f, np.ones_like(i)], -1) @ _rot(retning, helning).T
    lon = np.arctan2(d[..., 0], d[..., 2])
    lat = np.arcsin(d[..., 1] / np.linalg.norm(d, axis=-1))
    mx = ((lon / (2 * np.pi) + 0.5) * W - 0.5).astype(np.float32)
    my = ((0.5 - lat / np.pi) * H - 0.5).astype(np.float32)
    return cv2.remap(equi, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_WRAP)


def tilbake(flate, storrelse, retning, helning, synsfelt, fjaer=0.12):
    """Legg et perspektivbilde tilbake i panoramaets projeksjon. Returnerer (bilde, vekt 0..1).

    Vekten faller mykt mot null ved kanten av flaten (fjaer er andelen av halve bredden),
    så flater som overlapper kan blandes.
    """
    W, H = storrelse
    h, w = flate.shape[:2]
    f = (w / 2) / np.tan(np.radians(synsfelt) / 2)
    u, v = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    lon, lat = (u / W - 0.5) * 2 * np.pi, (0.5 - v / H) * np.pi
    d = np.stack([np.cos(lat) * np.sin(lon), np.sin(lat), np.cos(lat) * np.cos(lon)], -1) @ _rot(retning, helning)
    z = d[..., 2]
    foran = z > 1e-6
    x = np.where(foran, d[..., 0] / np.maximum(z, 1e-6) * f, 1e9)
    y = np.where(foran, -d[..., 1] / np.maximum(z, 1e-6) * f, 1e9)
    mx, my = (x + w / 2 - 0.5).astype(np.float32), (y + h / 2 - 0.5).astype(np.float32)
    bilde = cv2.remap(flate, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT)
    kx = np.clip((w / 2 - np.abs(x)) / (fjaer * w / 2), 0, 1)
    ky = np.clip((h / 2 - np.abs(y)) / (fjaer * w / 2), 0, 1)
    vekt = (kx * ky * foran).astype(np.float32)
    return bilde, vekt * vekt * (3 - 2 * vekt)


def flerbaand(a, b, maske, nivaaer=6):
    """Bland a (der masken er 1) og b (der den er 0) med Laplace-pyramide, med omløp i vannrett retning.

    Grove strukturer (lys, farge) glir over i hverandre over en bred sone, fine detaljer byttes
    over en smal. To bearbeidinger av samme motiv kan da skjøtes uten dobbeltkonturer, så lenge
    begge har motivet på samme sted.
    """
    W = a.shape[1]
    kant = W // 4
    def pakk(x):
        return np.concatenate([x[:, -kant:], x, x[:, :kant]], 1).astype(np.float32)
    A, B, M = pakk(a), pakk(b), pakk(maske if maske.ndim == 3 else maske[..., None].repeat(3, 2))
    ga, gb, gm = [A], [B], [M]
    for _ in range(nivaaer):
        ga.append(cv2.pyrDown(ga[-1]))
        gb.append(cv2.pyrDown(gb[-1]))
        gm.append(cv2.pyrDown(gm[-1]))
    ut = ga[-1] * gm[-1] + gb[-1] * (1 - gm[-1])
    for n in range(nivaaer - 1, -1, -1):
        st = (ga[n].shape[1], ga[n].shape[0])
        la = ga[n] - cv2.pyrUp(ga[n + 1], dstsize=st)
        lb = gb[n] - cv2.pyrUp(gb[n + 1], dstsize=st)
        ut = cv2.pyrUp(ut, dstsize=st) + la * gm[n] + lb * (1 - gm[n])
    return np.clip(ut[:, kant:kant + W] + 0.5, 0, 255).astype(np.uint8)


def retningsmaske(storrelse, midt, bredde, overgang=20.0):
    """1 i en sektor på --bredde grader rundt retningen midt, 0 ellers, med lineær overgang."""
    W, H = storrelse
    lon = (np.arange(W) + 0.5) / W * 360.0 - 180.0
    avst = np.abs((lon - midt + 180.0) % 360.0 - 180.0)
    m = np.clip((bredde / 2 + overgang / 2 - avst) / overgang, 0, 1).astype(np.float32)
    return np.tile(m[None, :], (H, 1))


def som_maal(equi, kolonne=None, radvekt=None):
    """Hvor synlig er en loddrett søm? Fargesprang over sømmen delt på det vanlige spranget mellom nabokolonner.

    kolonne None er sømmen ved 0/360 (siste kolonne mot første). 1,0 betyr ingen søm.
    radvekt (H,) kan begrense målet til radene der det er landskap.
    Returnerer (forhold, sprang over sømmen i dE, vanlig sprang i dE).
    """
    kant = 8                                                    # bildet går rundt: glatt over sømmen som over alt annet
    L = kf.lab(equi)
    L = cv2.GaussianBlur(np.concatenate([L[:, -kant:], L, L[:, :kant]], 1), (0, 0), 0.8)[:, kant:-kant]
    d = np.linalg.norm(L - np.roll(L, 1, axis=1), axis=2)      # d[:, x] = sprang mellom kolonne x-1 og x
    if radvekt is None:
        radvekt = np.ones(equi.shape[0], np.float32)
    per_kol = (d * radvekt[:, None]).sum(0) / max(float(radvekt.sum()), 1e-6)
    k = 0 if kolonne is None else int(kolonne)
    vanlig = float(np.median(np.delete(per_kol, k)))
    return float(per_kol[k] / max(vanlig, 1e-6)), float(per_kol[k]), vanlig


def sprik(a, b, maske):
    """Hvor mye to bearbeidinger av samme motiv spriker der masken er sann.

    Returnerer (fargeavvik i dE etter grov glatting, korrelasjon i findetaljene). To utsnitt av
    samme bearbeidede bilde gir (0, 1). To uavhengige bearbeidinger har samme motiv på samme
    sted, men hver sin lyngtue og hvert sitt gresstrå, og får lav detaljkorrelasjon.
    """
    La, Lb = kf.lab(a), kf.lab(b)
    ga, gb = cv2.GaussianBlur(La, (0, 0), 8), cv2.GaussianBlur(Lb, (0, 0), 8)
    de = float(np.linalg.norm(ga - gb, axis=2)[maske].mean())
    ha, hb = (La[..., 0] - ga[..., 0])[maske], (Lb[..., 0] - gb[..., 0])[maske]
    return de, float(np.corrcoef(ha, hb)[0, 1])


def polsprik(equi, andel=0.02):
    """Fargespredning langs øverste og nederste rader (dE). En pol er ett punkt, så spredningen skal være nær null."""
    L = kf.lab(equi)
    n = max(1, int(round(equi.shape[0] * andel)))
    def spredning(rader):
        return float(np.linalg.norm(rader.std(axis=1), axis=1).mean())
    return spredning(L[:n]), spredning(L[-n:])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    u = p.add_subparsers(dest="kommando", required=True)
    a = u.add_parser("rull"); a.add_argument("--inn", required=True); a.add_argument("--grader", type=float, required=True); a.add_argument("--ut", required=True)
    for navn in ("utsnitt", "tilbake"):
        a = u.add_parser(navn)
        a.add_argument("--inn", required=True); a.add_argument("--ut", required=True)
        a.add_argument("--retning", type=float, default=0.0); a.add_argument("--helning", type=float, default=0.0)
        a.add_argument("--synsfelt", type=float, default=90.0)
        if navn == "utsnitt":
            a.add_argument("--px", default="1600x900")
        else:
            a.add_argument("--som", required=True, help="panoramaet flaten skal tilbake i (gir størrelsen)")
    a = u.add_parser("bland")
    a.add_argument("--a", required=True); a.add_argument("--b", required=True); a.add_argument("--ut", required=True)
    a.add_argument("--midt", type=float, default=0.0); a.add_argument("--bredde", type=float, default=180.0)
    a = u.add_parser("som"); a.add_argument("--inn", required=True); a.add_argument("--kolonne", type=int); a.add_argument("--kart")
    v = p.parse_args()

    if v.kommando == "rull":
        kf.skriv_jpg(v.ut, rull(kf.les_bilde(v.inn), v.grader), 95)
    elif v.kommando == "utsnitt":
        w, h = (int(x) for x in v.px.split("x"))
        kf.skriv_jpg(v.ut, utsnitt(kf.les_bilde(v.inn), v.retning, v.helning, v.synsfelt, (w, h)), 95)
    elif v.kommando == "tilbake":
        e = kf.les_bilde(v.som)
        bilde, vekt = tilbake(kf.les_bilde(v.inn), (e.shape[1], e.shape[0]), v.retning, v.helning, v.synsfelt)
        cv2.imwrite(v.ut, np.dstack([bilde, (vekt * 255).astype(np.uint8)]))        # PNG med vekten som alfa
    elif v.kommando == "bland":
        a_, b_ = kf.les_bilde(v.a), kf.les_bilde(v.b)
        kf.skriv_jpg(v.ut, flerbaand(a_, b_, retningsmaske((a_.shape[1], a_.shape[0]), v.midt, v.bredde)), 93)
    elif v.kommando == "som":
        e = kf.les_bilde(v.inn)
        radvekt = None
        if v.kart:
            kart = kf.Kart(v.kart, (e.shape[1], e.shape[0]))
            k = 0 if v.kolonne is None else v.kolonne
            land = kart.dekning(["terreng", "tue", "plata", "tre", "nabobygg", "sjo", "himmel"])
            radvekt = np.minimum(land[:, k], land[:, k - 1])
        f, s, n = som_maal(e, v.kolonne, radvekt)
        print(f"sømforhold {f:.2f} (sprang over sømmen {s:.2f} dE, vanlig sprang mellom nabokolonner {n:.2f} dE)")


if __name__ == "__main__":
    main()
