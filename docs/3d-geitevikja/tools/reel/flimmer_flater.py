#!/usr/bin/env python3
"""Flimmermåling for opptak der kameraet beveger seg raskt (FASE-I).

    python3 flimmer_flater.py <mappe med 0000.jpg ...> [--steg 1] [--json fil]

`etterarbeid_e.py flimmer` sammenligner bilde n med snittet av n-1 og n+1 over hele bildet. Det virker
når kameraet nesten står stille. I Instagram-filmen flytter gress og stein seg mange bildepunkter per
bilde, og da måler tallet bevegelsen, ikke støyen. Her måles det samme bare i flater uten tegning
(vegger, himling, himmel, sjø, takflater): der gir bevegelse nesten ingen endring, mens flimmer fra
støyfjerningen blir stående. Tallet er i prosent av full lyshet.
"""
import argparse
import json
import os
import re

import numpy as np
from PIL import Image, ImageFilter


def les(sti, r=6):
    """Lyshet og «ujevnhet»: største forskjell i lyshet innen en rute på (2r+1) bildepunkter, målt på et
    utjevnet bilde i halv størrelse (det holder for å finne flatene, og går fire ganger så fort)."""
    im = Image.open(sti).convert("L")
    f = np.asarray(im, np.float32) / 255.0
    liten = im.resize((im.width // 2, im.height // 2), Image.BILINEAR).filter(ImageFilter.GaussianBlur(1.5))
    k = r + 1 - (r % 2)                                     # filterstørrelsen må være et oddetall
    hoy = liten.filter(ImageFilter.MaxFilter(k)).resize(im.size, Image.NEAREST)
    lav = liten.filter(ImageFilter.MinFilter(k)).resize(im.size, Image.NEAREST)
    ujevn = (np.asarray(hoy, np.float32) - np.asarray(lav, np.float32)) / 255.0
    mykt = np.asarray(liten.resize(im.size, Image.NEAREST), np.float32) / 255.0
    return f, mykt, ujevn


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mappe")
    ap.add_argument("--steg", type=int, default=1)
    ap.add_argument("--grense", type=float, default=0.02, help="største lyshetsforskjell i ruta for at den regnes som flate")
    ap.add_argument("--json")
    a = ap.parse_args()
    nr = sorted(int(f[:4]) for f in os.listdir(a.mappe) if re.fullmatch(r"\d{4}\.jpg", f))
    finnes = set(nr)
    ut = []
    lager = {}

    def hent(k):
        if k not in lager:
            lager[k] = les(os.path.join(a.mappe, "%04d.jpg" % k))
            for gammel in [g for g in lager if g < k - 3]:
                del lager[gammel]
        return lager[k]

    for n in nr[1:-1:a.steg]:
        if n - 1 not in finnes or n + 1 not in finnes:
            continue
        (f0, _, u0), (f1, m1, u1), (f2, _, u2) = hent(n - 1), hent(n), hent(n + 1)
        flate = (u0 < a.grense) & (u1 < a.grense) & (u2 < a.grense) & (m1 > 0.04) & (m1 < 0.97)
        if flate.mean() < 0.01:
            continue
        rest = np.abs(f1 - 0.5 * (f0 + f2))[flate]
        ut.append((n, float(rest.mean() * 100), float(np.percentile(rest, 99) * 100), float(flate.mean() * 100)))
    r = np.array([u[1] for u in ut])
    verst = ut[int(r.argmax())]
    print("%s: %d bilder målt. Rest i flatene: median %.3f %%, størst %.3f %% (bilde %d). 99-persentil: median %.2f %%. Flatene er %.0f %% av bildet (median)"
          % (a.mappe, len(ut), np.median(r), r.max(), verst[0], np.median([u[2] for u in ut]), np.median([u[3] for u in ut])))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump({"bilder": len(ut), "rest_median_pst": round(float(np.median(r)), 4), "rest_storst_pst": round(float(r.max()), 4),
                       "rest_storst_bilde": verst[0], "flater_median_pst": round(float(np.median([u[3] for u in ut])), 1),
                       "per_bilde": [(u[0], round(u[1], 4)) for u in ut]}, fh, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
