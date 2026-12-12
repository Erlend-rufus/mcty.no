#!/usr/bin/env python3
"""
Etterarbeid på rendrene fra render_film.py: brenner «Illustrasjon» inn i hvert bilde
og i filmen, og komprimerer til vekten nettsiden tåler.

Bruk:
    pip install pillow
    python3 etterarbeid.py <ut-mappe fra render_film.py> <repo-rot> [--bilder-per-s 24]

Skriver assets/3d/stills/<id>.jpg, assets/3d/film/geitevikja.mp4 og
assets/3d/film/geitevikja-poster.jpg. Krever ffmpeg med libx264.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
FILM_TAK = 3_000_000
STILL_TAK = 200_000


def merke(bredde: int, høyde: int) -> Image.Image:
    """Gjennomsiktig lag med «ILLUSTRASJON» øverst til høyre, som merket i webviseren."""
    lag = Image.new("RGBA", (bredde, høyde), (0, 0, 0, 0))
    d = ImageDraw.Draw(lag)
    pt = max(11, round(bredde * 0.0125))
    try:
        font = ImageFont.truetype(FONT, pt)
    except OSError:
        sys.exit(f"Fant ikke skriften {FONT}")
    tekst = "I L L U S T R A S J O N"
    b = d.textbbox((0, 0), tekst, font=font)
    tb, th = b[2] - b[0], b[3] - b[1]
    luft, kant = round(pt * 0.7), round(bredde * 0.0125)
    x1, y0 = bredde - kant, kant
    x0, y1 = x1 - tb - 2 * luft, y0 + th + 2 * luft
    d.rectangle([x0, y0, x1, y1], fill=(11, 10, 9, 165))
    d.text((x0 + luft - b[0], y0 + luft - b[1]), tekst, font=font, fill=(242, 240, 234, 235))
    return lag


def lagre_jpeg(bilde: Image.Image, sti: Path, tak: int):
    for kvalitet in range(86, 34, -4):
        bilde.save(sti, "JPEG", quality=kvalitet, optimize=True, progressive=True)
        if sti.stat().st_size <= tak:
            return
    sys.exit(f"{sti.name} kom ikke under {tak} byte")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("inn", type=Path)
    ap.add_argument("rot", type=Path)
    ap.add_argument("--bilder-per-s", type=int, default=24)
    a = ap.parse_args()
    stills, film = a.rot / "assets/3d/stills", a.rot / "assets/3d/film"
    stills.mkdir(parents=True, exist_ok=True)
    film.mkdir(parents=True, exist_ok=True)

    for png in sorted((a.inn / "stills").glob("*.png")):
        b = Image.open(png).convert("RGBA")
        b.alpha_composite(merke(*b.size))
        ut = stills / (png.stem + ".jpg")
        lagre_jpeg(b.convert("RGB"), ut, STILL_TAK)
        print(f"{ut.relative_to(a.rot)}: {ut.stat().st_size / 1024:.0f} kB")

    bilder = sorted((a.inn / "film").glob("*.png"))
    if bilder:
        forste = Image.open(bilder[0]).convert("RGBA")
        lag = a.inn / "merke.png"
        merke(*forste.size).save(lag)
        forste.alpha_composite(merke(*forste.size))
        lagre_jpeg(forste.convert("RGB"), film / "geitevikja-poster.jpg", 150_000)
        mp4 = film / "geitevikja.mp4"
        for crf in (23, 25, 27, 29, 31):
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(a.bilder_per_s),
                            "-i", str(a.inn / "film" / "%04d.png"), "-i", str(lag),
                            "-filter_complex", "[0][1]overlay=0:0,format=yuv420p", "-c:v", "libx264",
                            "-preset", "veryslow", "-crf", str(crf), "-movflags", "+faststart", "-an", str(mp4)],
                           check=True)
            if mp4.stat().st_size <= FILM_TAK:
                break
        else:
            sys.exit("Filmen kom ikke under 3 MB")
        print(f"{mp4.relative_to(a.rot)}: {mp4.stat().st_size / 1024:.0f} kB, crf {crf}, {len(bilder)} bilder")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
