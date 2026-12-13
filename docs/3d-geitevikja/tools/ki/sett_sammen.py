#!/usr/bin/env python3
"""Lås og sett sammen: KI-bearbeidet bilde + husene og murene fra Cycles-renderingen.

    python3 sett_sammen.py --render r.jpg --ki ki.jpg --kart r-kart.npz --ut ferdig.jpg

Rekkefølge:
1. KI-bildet legges oppå renderingen (forskyvning og målestokk rettes).
2. Kontrollen kjøres (kontroll.py). Er bildet forkastet, skrives ingen ferdig fil, med
   mindre --ogsa-forkastet er gitt (til feilsøking).
3. Det som er låst limes inn fra renderingen med myk maske fra hjelpekartet. Husene og
   murene er alltid låst. Med --las kan også nabobygg og trestammer låses.
4. Det innlimte får samme fargegradering som KI-en har lagt på resten av bildet
   (--fargetilpass 0..1, standard 0,5). Det er én tonekurve for hele bildet, ikke nytt innhold.

Skriver <ut> og <ut uten endelse>.json (kontrollrapporten og hva som ble låst).
"""
import argparse
import json
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kifelles as kf  # noqa: E402
import kontroll  # noqa: E402

LAS = {"hus": ["hus", "mur"], "nabobygg": ["nabobygg"], "tre": ["tre"], "sjo": ["sjo"]}


def lasemaske(kart, hva, utvid_px=1.0, fjaer_px=0.8):
    """Myk maske 0..1 for det som skal hentes fra renderingen."""
    m = np.zeros((kart.wh[1], kart.wh[0]), np.float32)
    for navn in hva:
        m = np.maximum(m, kart.stamme_dekning() if navn == "stamme" else kart.dekning(LAS[navn]))
    if utvid_px > 0:
        k = int(2 * round(utvid_px) + 1)
        m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    if fjaer_px > 0:
        m = cv2.GaussianBlur(m, (0, 0), fjaer_px)
    return np.clip(m, 0, 1)


def sett_sammen(render, ki_justert, kart, las=("hus",), fargetilpass=0.5):
    maske = lasemaske(kart, las)
    lab_r, lab_k = kf.lab(render), kf.lab(ki_justert)
    innlimt, kurve = lab_r, None
    if fargetilpass > 0:
        kurve = kf.fargeoverforing(lab_r, lab_k, 1.0 - maske)
        innlimt = kf.bruk_fargekurve(lab_r, kurve, fargetilpass)
    innlimt_bgr = np.clip(cv2.cvtColor(innlimt, cv2.COLOR_Lab2BGR) * 255, 0, 255)
    ut = ki_justert.astype(np.float32) * (1 - maske[..., None]) + innlimt_bgr * maske[..., None]
    return np.clip(ut + 0.5, 0, 255).astype(np.uint8), maske, kurve


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--render", required=True)
    p.add_argument("--ki", required=True)
    p.add_argument("--kart", required=True)
    p.add_argument("--ut", required=True)
    p.add_argument("--las", default="hus", help="kommaliste: hus (alltid med), nabobygg, stamme, tre, sjo")
    p.add_argument("--fargetilpass", type=float, default=0.5)
    p.add_argument("--terskler")
    p.add_argument("--ogsa-forkastet", action="store_true", help="skriv ferdig bilde selv om kontrollen forkaster")
    p.add_argument("--kvalitet", type=int, default=92)
    a = p.parse_args()

    render, ki = kf.les_bilde(a.render), kf.les_bilde(a.ki)
    kart = kf.Kart(a.kart, (render.shape[1], render.shape[0]))
    las = sorted(set(["hus"] + [x for x in a.las.split(",") if x]))
    terskler = json.load(open(a.terskler)) if a.terskler else None
    rap, justert, punkter = kontroll.mal(render, ki, kart, terskler)
    rot = os.path.splitext(a.ut)[0]
    os.makedirs(os.path.dirname(os.path.abspath(a.ut)), exist_ok=True)
    kf.skriv_jpg(rot + "-kontroll.jpg", kontroll.overlegg(justert, punkter, rap, os.path.basename(rot)), 82)
    d = rap["dom"]
    rap.update({"render": a.render, "ki": a.ki, "kart": a.kart, "laast": las, "fargetilpass": a.fargetilpass})
    print(("GODKJENT " if d["godkjent"] else "FORKASTET ") + a.ki)
    for b in d["brudd"]:
        print("  brudd: " + b)
    for b in d["merknader"]:
        if "nabobygg" not in las or "skiftet farge" not in b:
            print("  merknad: " + b)
    if d["godkjent"] or a.ogsa_forkastet:
        ferdig, maske, kurve = sett_sammen(render, justert, kart, las, a.fargetilpass)
        rap["fargekurve"] = kurve and {k: ([round(x, 1) for x in v] if isinstance(v, list) else round(v, 2)) for k, v in kurve.items()}
        rap["laast_andel_av_bildet"] = round(float(maske.mean()), 4)
        kf.skriv_jpg(a.ut, ferdig, a.kvalitet)
        print("skrev " + a.ut)
    json.dump(rap, open(rot + ".json", "w"), indent=1, ensure_ascii=False)
    sys.exit(0 if d["godkjent"] else 2)


if __name__ == "__main__":
    main()
