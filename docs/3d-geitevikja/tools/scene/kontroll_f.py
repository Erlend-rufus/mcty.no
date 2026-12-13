#!/usr/bin/env python3
"""Kontrollbilder for fase F, interiører: før og etter side om side, under 400 kB hver.

    python3 docs/3d-geitevikja/tools/scene/kontroll_f.py stills --ny <mappe med png> --for <mappe med gamle jpg>
    python3 docs/3d-geitevikja/tools/scene/kontroll_f.py 360 --for <mappe med gamle -2048.webp> [--punkt id ...]

stills  docs/3d-geitevikja/kontroll/faseF-inne-<id uten «inne-»>.jpg: det gamle stillbildet til venstre, det nye til høyre.
        Finnes det ikke noe gammelt bilde, vises bare det nye.
360     docs/3d-geitevikja/kontroll/faseF-inne-360-<punkt>.jpg: det gamle 360-bildet øverst og det nye
        (assets/3d/360/<punkt>-2048.webp) nederst, begge i full bredde som de ligger i filen.

Alt er illustrasjoner og merkes slik.
"""
import argparse
import os

from PIL import Image, ImageDraw

import etterarbeid_e as e

TAK = 395_000
BAKGRUNN = (14, 13, 12)
TEKST = (242, 240, 234)


def stills(a):
    B, H, S, G = 960, 540, 40, 6
    f = e.skrift(17)
    for fil in sorted(os.listdir(a.ny)):
        if not fil.endswith(".png"):
            continue
        id_ = fil[:-4]
        if a.bare and id_ not in a.bare:
            continue
        ny = e.merket(Image.open(os.path.join(a.ny, fil)).convert("RGB").resize((B, H), Image.LANCZOS))
        gammel = os.path.join(a.for_, id_ + ".jpg")
        if os.path.exists(gammel):
            ark = Image.new("RGB", (2 * B + G, H + S), BAKGRUNN)
            ark.paste(Image.open(gammel).convert("RGB").resize((B, H), Image.LANCZOS), (0, 0))
            ark.paste(ny, (B + G, 0))
            d = ImageDraw.Draw(ark)
            d.text((10, H + 10), f"Før: assets/3d/stills/{id_}.jpg fra fase E, møbler som klosser. Illustrasjon", fill=TEKST, font=f)
            d.text((B + G + 10, H + 10), "Etter: møbler, materialer og lamper fra fase F. Illustrasjon", fill=TEKST, font=f)
        else:
            ark = Image.new("RGB", (B, H + S), BAKGRUNN)
            ark.paste(ny, (0, 0))
            ImageDraw.Draw(ark).text((10, H + 10), "Nytt bilde i fase F. Det fantes ikke noe tilsvarende før. Illustrasjon", fill=TEKST, font=f)
        ut = os.path.join(e.KONTROLL, f"faseF-inne-{id_.removeprefix('inne-')}.jpg")
        q = e.lagre_jpeg(ark, ut, TAK, start=86, slutt=40)
        print(f"{os.path.relpath(ut, e.ROT)}: {os.path.getsize(ut) / 1024:.0f} kB, kvalitet {q}")


def pano(a):
    B, H, S = 1600, 800, 34
    f = e.skrift(16)
    ny_mappe = os.path.join(e.ROT, "assets", "3d", "360")
    punkter = a.punkt or sorted(n[:-10] for n in os.listdir(a.for_) if n.endswith("-2048.webp"))
    for p in punkter:
        gammel, ny = os.path.join(a.for_, p + "-2048.webp"), os.path.join(ny_mappe, p + "-2048.webp")
        ark = Image.new("RGB", (B, 2 * (H + S)), BAKGRUNN)
        d = ImageDraw.Draw(ark)
        for i, (sti, tekst) in enumerate(((gammel, f"Før: {p} fra fase E. Illustrasjon"),
                                          (ny, f"Etter: {p} rendret på nytt i fase F. Illustrasjon"))):
            ark.paste(Image.open(sti).convert("RGB").resize((B, H), Image.LANCZOS), (0, i * (H + S)))
            d.text((10, i * (H + S) + H + 8), tekst, fill=TEKST, font=f)
        ut = os.path.join(e.KONTROLL, f"faseF-inne-360-{p}.jpg")
        q = e.lagre_jpeg(ark, ut, TAK, start=84, slutt=36)
        print(f"{os.path.relpath(ut, e.ROT)}: {os.path.getsize(ut) / 1024:.0f} kB, kvalitet {q}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="kommando", required=True)
    s = sub.add_parser("stills")
    s.add_argument("--ny", required=True)
    s.add_argument("--for", dest="for_", required=True)
    s.add_argument("--bare", nargs="*")
    s.set_defaults(f=stills)
    p = sub.add_parser("360")
    p.add_argument("--for", dest="for_", required=True)
    p.add_argument("--punkt", nargs="*")
    p.set_defaults(f=pano)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
