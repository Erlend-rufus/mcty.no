#!/usr/bin/env python3
"""Lager små utgaver av bildene på sidene, til srcset.

Stillbildene og posteren til 3D-visningen er 1600 px brede. På mobil vises de i rundt
400 px bredde, så sidene tilbyr også en utgave på 800 px (filnavn med -800), og
nettleseren velger selv. Portrettene får en utgave på 320 px. Originalene endres ikke.

Kjør fra repo-roten etter at et stillbilde, posteren eller et portrett er byttet:

    python3 docs/3d-geitevikja/tools/lag_bildevarianter.py
"""
import pathlib
from PIL import Image

ROT = pathlib.Path(__file__).resolve().parents[3]


def lag(kilde, bredde, kvalitet):
    bilde = Image.open(kilde).convert('RGB')
    hoyde = round(bilde.height * bredde / bilde.width)
    ut = kilde.with_name('%s-%d.jpg' % (kilde.stem, bredde))
    bilde.resize((bredde, hoyde), Image.LANCZOS).save(ut, quality=kvalitet, optimize=True, progressive=True)
    print('%s: %d kB (original %d kB)' % (ut.relative_to(ROT), ut.stat().st_size // 1024, kilde.stat().st_size // 1024))


def main():
    stills = [p for p in sorted((ROT / 'assets/3d/stills').glob('*.jpg')) if not p.stem.endswith('-800')]
    for p in stills + [ROT / 'assets/3d/geitevikja-poster.jpg']:
        lag(p, 800, 80)
    for navn in ('anders', 'marie'):
        lag(ROT / 'assets' / (navn + '.jpg'), 320, 82)


if __name__ == '__main__':
    main()
