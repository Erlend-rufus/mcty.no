#!/usr/bin/env python3
"""Setter testbildene side om side med stillbildet, til docs/3d-geitevikja/kontroll/faseB-*.jpg.

    python3 docs/3d-geitevikja/tools/bibliotek/sammenlign.py <mappe med Cycles-bilder> <mappe med webbilder>
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
KONTROLL = os.path.join(ROT, "docs/3d-geitevikja/kontroll")


def skrift(px):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, px)
    return ImageFont.load_default()


def rad(bilder, bredde=1000):
    """bilder: liste av (sti, tekst). Gir ett bilde med rutene ved siden av hverandre og tekst under."""
    ruter = []
    for sti, tekst in bilder:
        b = Image.open(sti).convert("RGB")
        b = b.resize((bredde, round(b.height * bredde / b.width)), Image.LANCZOS)
        ruter.append((b, tekst))
    h = max(b.height for b, _ in ruter)
    ut = Image.new("RGB", (bredde * len(ruter) + 8 * (len(ruter) - 1), h + 44), (11, 10, 9))
    d = ImageDraw.Draw(ut)
    for i, (b, tekst) in enumerate(ruter):
        ut.paste(b, (i * (bredde + 8), 0))
        d.text((i * (bredde + 8) + 10, h + 10), tekst, fill=(203, 197, 184), font=skrift(20))
    return ut


def main():
    cyc, web = sys.argv[1], sys.argv[2]
    still = os.path.join(ROT, "assets/3d/stills")
    for navn, fil in (("fra-sjosiden", "fra-sjosiden-ettermiddag.png"), ("fugleperspektiv", "fugleperspektiv-ettermiddag.png"),
                      ("fra-vika", "fra-vika-ettermiddag.png")):
        Image.open(os.path.join(cyc, fil)).convert("RGB").save(os.path.join(KONTROLL, f"faseB-cycles-{navn}.jpg"), quality=88)
    rad([(os.path.join(still, "fra-sjosiden.jpg"), "Dagens stillbilde (assets/3d/stills/fra-sjosiden.jpg)"),
         (os.path.join(cyc, "fra-sjosiden-ettermiddag.png"), "Fase B, Cycles: målt geometri, ressursbiblioteket. Illustrasjon"),
         ]).save(os.path.join(KONTROLL, "faseB-sammenligning-fra-sjosiden.jpg"), quality=86)
    rad([(os.path.join(cyc, "fra-sjosiden-ettermiddag.png"), "Cycles (2k-ressurser). Illustrasjon"),
         (os.path.join(web, "faseB-web-fra-sjosiden.jpg"), "three.js (web-ressurser, 2,26 MB). Illustrasjon"),
         ]).save(os.path.join(KONTROLL, "faseB-sammenligning-cycles-web.jpg"), quality=86)
    fugl = os.path.join(still, "fugleperspektiv.jpg")
    if os.path.exists(fugl):
        rad([(fugl, "Dagens stillbilde (assets/3d/stills/fugleperspektiv.jpg)"),
             (os.path.join(cyc, "fugleperspektiv-ettermiddag.png"), "Fase B, Cycles, viserens fugleperspektiv. Illustrasjon"),
             ]).save(os.path.join(KONTROLL, "faseB-sammenligning-fugleperspektiv.jpg"), quality=86)


if __name__ == "__main__":
    main()
