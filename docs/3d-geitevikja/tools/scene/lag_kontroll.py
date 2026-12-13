#!/usr/bin/env python3
"""Kontrollbilder for Fase C: renderingene fra den kanoniske scenen ved siden av dagens stillbilder.

    python3 docs/3d-geitevikja/tools/scene/lag_kontroll.py <mappe med renderinger> [--tekst "..."]

Leser <mappe>/<id>.png for hvert stillbilde som finnes (fra-sjosiden, fugleperspektiv, fra-vika og andre id-er
i film.stills), og skriver til docs/3d-geitevikja/kontroll/:
    faseC-cycles-<id>.jpg           renderingen alene, 1600 bred, merket «Illustrasjon»
    faseC-sammenligning-<id>.jpg    stillbildet og renderingen side om side
Alle filene holdes under 1 MB.
"""
import argparse
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HER = os.path.dirname(os.path.abspath(__file__))
ROT = os.path.abspath(os.path.join(HER, "..", "..", "..", ".."))
sys.path.insert(0, os.path.abspath(os.path.join(HER, "..")))
from etterarbeid import merke          # noqa: E402

KONTROLL = os.path.join(ROT, "docs", "3d-geitevikja", "kontroll")
STILLS = os.path.join(ROT, "assets", "3d", "stills")
B, H, STRIPE, SKILLE = 1000, 562, 44, 8


def skrift(px):
    for sti in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"):
        if os.path.exists(sti):
            return ImageFont.truetype(sti, px)
    return ImageFont.load_default()


def lagre(im, sti, grense=1_000_000):
    for q in (90, 86, 82, 78, 72, 66):
        im.save(sti, quality=q, optimize=True, progressive=True)
        if os.path.getsize(sti) < grense:
            return q
    raise SystemExit(f"{sti} ble over {grense} byte")


def tekst_fra_sidefil(png):
    """Bildetekst med kvalitet og solas klokkeslett, lest fra <bilde>.json som render_scene.py skriver."""
    try:
        with open(png[:-4] + ".json", encoding="utf-8") as fh:
            j = json.load(fh)
        klokke = j["soltid"][11:16].replace(":", ".")
        return f"Fase C, Cycles ({j['kvalitet']}): den målte scenen, sol kl. {klokke}. Illustrasjon"
    except (OSError, KeyError, ValueError):
        return "Fase C, Cycles: den målte scenen. Illustrasjon"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mappe")
    ap.add_argument("--tekst", help="bildetekst under renderingen. Standard lages fra sidefilen (kvalitet og soltid)")
    a = ap.parse_args()
    os.makedirs(KONTROLL, exist_ok=True)
    f = skrift(19)
    for fil in sorted(os.listdir(a.mappe)):
        if not fil.endswith(".png") or "-maske-" in fil:
            continue
        id_ = fil[:-4].replace("film.", "")
        r = Image.open(os.path.join(a.mappe, fil)).convert("RGB")
        alene = r.resize((1600, round(1600 * r.height / r.width)), Image.LANCZOS).convert("RGBA")
        alene.alpha_composite(merke(*alene.size))
        q = lagre(alene.convert("RGB"), os.path.join(KONTROLL, f"faseC-cycles-{id_}.jpg"))
        print(f"faseC-cycles-{id_}.jpg (kvalitet {q})")
        still = os.path.join(STILLS, id_ + ".jpg")
        if not os.path.exists(still):
            continue
        ark = Image.new("RGB", (2 * B + SKILLE, H + STRIPE), (14, 13, 12))
        ark.paste(Image.open(still).convert("RGB").resize((B, H), Image.LANCZOS), (0, 0))
        hoyre = r.resize((B, H), Image.LANCZOS).convert("RGBA")
        hoyre.alpha_composite(merke(B, H))
        ark.paste(hoyre.convert("RGB"), (B + SKILLE, 0))
        d = ImageDraw.Draw(ark)
        d.text((10, H + 10), f"Dagens stillbilde (assets/3d/stills/{id_}.jpg)", fill=(242, 240, 234), font=f)
        d.text((B + SKILLE + 10, H + 10), a.tekst or tekst_fra_sidefil(os.path.join(a.mappe, fil)), fill=(242, 240, 234), font=f)
        q = lagre(ark, os.path.join(KONTROLL, f"faseC-sammenligning-{id_}.jpg"))
        print(f"faseC-sammenligning-{id_}.jpg (kvalitet {q})")


if __name__ == "__main__":
    main()
