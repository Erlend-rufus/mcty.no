#!/usr/bin/env python3
"""Sammenligning side om side, til kontrollmappa.

    python3 sammenlign.py --ut faseC-ki-fra-sjosiden.jpg \
        "KI-stillbildet i dag=assets/3d/stills/fra-sjosiden.jpg" \
        "Cycles, målt scene=render.jpg" "Cycles + KI-bearbeiding, hus låst=ferdig.jpg"

Hvert felt er tittel=bildefil. Bildene skaleres til samme høyde og settes ved siden av
hverandre (eller under hverandre med --kolonner 1). Fila holdes under --maks-kb.
"""
import argparse
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kifelles as kf  # noqa: E402


def felt(tittel, sti, bredde, hoyde):
    b = kf.les_bilde(sti)
    h0, w0 = b.shape[:2]
    f = max(bredde / w0, hoyde / h0)                       # fyll feltet, beskjær midt på
    b = cv2.resize(b, (int(round(w0 * f)), int(round(h0 * f))), interpolation=cv2.INTER_AREA if f < 1 else cv2.INTER_CUBIC)
    y0, x0 = (b.shape[0] - hoyde) // 2, (b.shape[1] - bredde) // 2
    b = b[y0:y0 + hoyde, x0:x0 + bredde].copy()
    stripe = np.full((34, bredde, 3), 18, np.uint8)
    skriv(stripe, tittel, (10, 7), 19, (242, 240, 235))
    return np.vstack([stripe, b])


SKRIFTER = ("/usr/share/fonts/opentype/inter/Inter-Regular.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf")


def skriv(bgr, tekst, pos, px, farge, hoyre=False, skygge=False):
    """Tekst med æ, ø og å. pos er øvre venstre hjørne, eller øvre høyre med hoyre=True. Endrer bildet på stedet."""
    from PIL import Image, ImageDraw, ImageFont
    skrift = next((ImageFont.truetype(f, px) for f in SKRIFTER if os.path.exists(f)), None)
    if skrift is None:                                     # ingen skrift funnet: OpenCV, som ikke har æ, ø og å
        for a, b in (("æ", "ae"), ("ø", "o"), ("å", "a"), ("Æ", "Ae"), ("Ø", "O"), ("Å", "A")):
            tekst = tekst.replace(a, b)
        (tw, _), _ = cv2.getTextSize(tekst, cv2.FONT_HERSHEY_SIMPLEX, px / 30, 1)
        x = pos[0] - tw if hoyre else pos[0]
        cv2.putText(bgr, tekst, (x, pos[1] + px - 3), cv2.FONT_HERSHEY_SIMPLEX, px / 30, farge[::-1], 1, cv2.LINE_AA)
        return
    im = Image.fromarray(bgr[:, :, ::-1].copy())
    d = ImageDraw.Draw(im)
    x = pos[0] - d.textlength(tekst, font=skrift) if hoyre else pos[0]
    if skygge:
        d.text((x, pos[1]), tekst, font=skrift, fill=farge, stroke_width=2, stroke_fill=(0, 0, 0))
    else:
        d.text((x, pos[1]), tekst, font=skrift, fill=farge)
    bgr[:] = np.asarray(im)[:, :, ::-1]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--ut", required=True)
    p.add_argument("--bredde", type=int, default=1000, help="bredde per felt")
    p.add_argument("--forhold", default="16:9")
    p.add_argument("--kolonner", type=int, default=0, help="0 = alle på én rad")
    p.add_argument("--maks-kb", type=int, default=950)
    p.add_argument("--merk", default="Illustrasjon", help="tekst nederst til høyre i hvert felt")
    p.add_argument("felt", nargs="+", help="tittel=bildefil")
    a = p.parse_args()
    fw, fh = (int(x) for x in a.forhold.split(":"))
    hoyde = a.bredde * fh // fw
    felter = []
    for f in a.felt:
        tittel, sti = f.split("=", 1)
        b = felt(tittel, sti, a.bredde, hoyde)
        if a.merk:
            skriv(b, a.merk, (b.shape[1] - 10, b.shape[0] - 28), 16, (255, 255, 255), hoyre=True, skygge=True)
        felter.append(b)
    kol = a.kolonner or len(felter)
    rader = []
    for i in range(0, len(felter), kol):
        rad = felter[i:i + kol]
        while len(rad) < kol:
            rad.append(np.full_like(felter[0], 18))
        rader.append(np.hstack([np.hstack([r, np.full((r.shape[0], 4, 3), 18, np.uint8)]) for r in rad])[:, :-4])
    ark = np.vstack(rader)
    for kvalitet in (88, 84, 80, 76, 72, 66, 60):
        kf.skriv_jpg(a.ut, ark, kvalitet)
        if os.path.getsize(a.ut) <= a.maks_kb * 1024:
            break
    print(f"skrev {a.ut} {ark.shape[1]}x{ark.shape[0]} {os.path.getsize(a.ut) // 1024} kB, kvalitet {kvalitet}")


if __name__ == "__main__":
    main()
