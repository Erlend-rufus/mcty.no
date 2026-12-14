#!/usr/bin/env python3
"""Etterarbeid for fase E: fra renderingene på leid skjermkort til filene nettsiden bruker.

    python3 docs/3d-geitevikja/tools/scene/etterarbeid_e.py stills  --inn <mappe med png> [--bare id ...]
    python3 docs/3d-geitevikja/tools/scene/etterarbeid_e.py film    --inn <mappe med NNNN.png eller .jpg>
    python3 docs/3d-geitevikja/tools/scene/etterarbeid_e.py kontroll --inn <mappe med png> --for <mappe med gamle jpg>
    python3 docs/3d-geitevikja/tools/scene/etterarbeid_e.py flimmer --inn <filmbilder> [--fasit <mappe>]

stills    assets/3d/stills/<id>.jpg: 1600 piksler brede, merket «Illustrasjon», under vektgrensen.
          Kameraet viser-poster skrives til assets/3d/geitevikja-poster.jpg (førstebildet i 3D-visningen).
film      assets/3d/film/geitevikja.mp4 (H.264, uten lyd, merket «Illustrasjon» i hvert bilde) og
          assets/3d/film/geitevikja-poster.jpg. Med --kodek av1 --navn geitevikja-av1.mp4 skrives
          AV1-filen som står som første kilde i <video>.
kontroll  docs/3d-geitevikja/kontroll/faseE-for-etter-<id>.jpg: det gamle stillbildet og det nye side om side.
flimmer   Måler hvor mye bildet endrer seg fra bilde til bilde der kameraet nesten står stille i forhold til
          motivet, og sammenligner enkeltbilder med fasitbilder med mange stråler når de finnes.

Alt som skrives er illustrasjoner og merkes slik. Bruker merke() fra tools/etterarbeid.py.
"""
import argparse
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HER = os.path.dirname(os.path.abspath(__file__))
ROT = os.path.abspath(os.path.join(HER, "..", "..", "..", ".."))
sys.path.insert(0, os.path.abspath(os.path.join(HER, "..")))
from etterarbeid import merke          # noqa: E402

STILLS = os.path.join(ROT, "assets", "3d", "stills")
FILM = os.path.join(ROT, "assets", "3d", "film")
KONTROLL = os.path.join(ROT, "docs", "3d-geitevikja", "kontroll")
STILL_BREDDE = 1600
STILL_TAK = 330_000          # byte. Bildene har mer fin detalj (trær, lyng) enn de gamle, og får litt mer vekt
FILM_TAK = 3_000_000         # samme tak som tools/etterarbeid.py
KONTROLL_TAK = 395_000
POSTER_ID = "viser-poster"   # stillkameraet med samme utsnitt som startbildet i 3D-visningen
POSTER_TAK = 205_000


def skrift(px):
    for sti in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"):
        if os.path.exists(sti):
            return ImageFont.truetype(sti, px)
    return ImageFont.load_default()


def lagre_jpeg(im, sti, tak, start=88, slutt=50):
    for q in range(start, slutt - 1, -2):
        im.save(sti, "JPEG", quality=q, optimize=True, progressive=True)
        if os.path.getsize(sti) <= tak:
            return q
    raise SystemExit(f"{sti} kom ikke under {tak} byte")


def merket(im):
    im = im.convert("RGBA")
    im.alpha_composite(merke(*im.size))
    return im.convert("RGB")


def stills(a):
    os.makedirs(a.ut, exist_ok=True)
    for fil in sorted(os.listdir(a.inn)):
        if not fil.endswith(".png") or "-maske-" in fil:
            continue
        id_ = fil[:-4]
        if a.bare and id_ not in a.bare:
            continue
        im = Image.open(os.path.join(a.inn, fil)).convert("RGB")
        if im.width * 9 != im.height * 16:
            raise SystemExit(f"{fil} er ikke 16:9")
        liten = im.resize((STILL_BREDDE, STILL_BREDDE * 9 // 16), Image.LANCZOS)
        if id_ == POSTER_ID:
            # Førstebildet i 3D-visningen. Siden legger selv merket «Illustrasjon» oppå (.viser-merke),
            # så bildet får ikke et innbrent merke i tillegg. Det lastes først på siden og holdes lett.
            ut = os.path.join(os.path.dirname(os.path.abspath(a.ut)), "geitevikja-poster.jpg")
            q = lagre_jpeg(liten, ut, POSTER_TAK, start=80, slutt=40)
            print(f"{os.path.relpath(ut, ROT)}: {os.path.getsize(ut) / 1024:.0f} kB, kvalitet {q}, fra {im.width} x {im.height}")
            continue
        ut = os.path.join(a.ut, id_ + ".jpg")
        q = lagre_jpeg(merket(liten), ut, STILL_TAK)
        print(f"{os.path.relpath(ut, ROT)}: {os.path.getsize(ut) / 1024:.0f} kB, kvalitet {q}, fra {im.width} x {im.height}")


def filmbilder(mappe):
    filer = sorted(f for f in os.listdir(mappe) if f[:4].isdigit() and f[4:] in (".png", ".jpg"))
    if not filer:
        raise SystemExit("ingen filmbilder i " + mappe)
    nr = [int(f[:4]) for f in filer]
    if nr != list(range(nr[0], nr[0] + len(nr))):
        mangler = sorted(set(range(nr[0], nr[-1] + 1)) - set(nr))
        raise SystemExit(f"filmbildene er ikke sammenhengende. Mangler: {mangler[:20]}")
    return filer, nr[0], filer[0][4:]


def film(a):
    filer, forste, ende = filmbilder(a.inn)
    os.makedirs(a.ut, exist_ok=True)
    b = Image.open(os.path.join(a.inn, filer[0]))
    # Nettfilen kan være mindre enn bildene som er rendret: merket lages i nettfilens størrelse og legges
    # på etter nedskaleringen, så det er like skarpt og like stort som på stillbildene.
    bredde = a.bredde or b.width
    hoyde = bredde * b.height // b.width // 2 * 2
    lag = os.path.join(a.merkemappe or a.ut, f".merke-lag-{bredde}.png")
    merke(bredde, hoyde).save(lag)
    mp4 = os.path.join(a.ut, a.navn)
    crf = None
    inn = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(a.bilder_per_s), "-start_number", str(forste),
           "-i", os.path.join(a.inn, "%04d" + ende), "-i", lag,
           "-filter_complex", f"[0]scale={bredde}:{hoyde}:flags=lanczos[s];[s][1]overlay=0:0,format=yuv420p"]
    if a.kodek == "av1":
        # AV1 gir merkbart mer detalj enn H.264 ved samme filstørrelse. Nettleserne som ikke spiller AV1,
        # tar H.264-filen, som står som andre kilde i <video>.
        if not a.kbit:
            raise SystemExit("--kodek av1 krever --kbit")
        inn += ["-c:v", "libaom-av1", "-cpu-used", str(a.cpu_used), "-row-mt", "1", "-tiles", "2x1", "-g", "240",
                "-lag-in-frames", "35"]
    else:
        inn += ["-c:v", "libx264", "-profile:v", "high", "-preset", "veryslow"]
    if a.kbit:
        # To gjennomganger mot en fast bitrate: best kvalitet for en gitt filstørrelse. Brukes for nettfilen,
        # som skal holde seg under vektgrensen i git.
        logg = os.path.join(a.merkemappe or a.ut, ".to-pass")
        for kbit in a.kbit:
            subprocess.run(inn + ["-b:v", f"{kbit}k", "-pass", "1", "-passlogfile", logg, "-an", "-f", "null", os.devnull], check=True)
            subprocess.run(inn + ["-b:v", f"{kbit}k", "-pass", "2", "-passlogfile", logg, "-movflags", "+faststart", "-an", mp4], check=True)
            print(f"{kbit} kbit/s: {os.path.getsize(mp4) / 1024:.0f} kB")
            crf = f"{kbit} kbit/s i to gjennomganger"
            if os.path.getsize(mp4) <= a.tak:
                break
        else:
            raise SystemExit(f"filmen kom ikke under {a.tak} byte")
        for f in os.listdir(os.path.dirname(logg)):
            if f.startswith(".to-pass"):
                os.remove(os.path.join(os.path.dirname(logg), f))
    else:
        for crf in a.crf:
            subprocess.run(inn + ["-crf", str(crf), "-movflags", "+faststart", "-an", mp4], check=True)
            print(f"crf {crf}: {os.path.getsize(mp4) / 1024:.0f} kB")
            if os.path.getsize(mp4) <= a.tak:
                break
        else:
            raise SystemExit(f"filmen kom ikke under {a.tak} byte")
    os.remove(lag)
    if a.uten_plakat:
        print(f"{mp4}: {os.path.getsize(mp4) / 1024:.0f} kB, crf {crf}, {len(filer)} bilder, {bredde} x {hoyde}")
        return
    plakat = Image.open(os.path.join(a.inn, filer[min(len(filer) - 1, a.plakat - forste)])).convert("RGB")
    p = os.path.join(a.ut, "geitevikja-poster.jpg")
    q = lagre_jpeg(merket(plakat.resize((1600, 900), Image.LANCZOS)), p, 200_000)
    print(f"{os.path.relpath(mp4, ROT)}: {os.path.getsize(mp4) / 1024:.0f} kB, crf {crf}, {len(filer)} bilder, {bredde} x {hoyde} (rendret {b.width} x {b.height})")
    print(f"{os.path.relpath(p, ROT)}: {os.path.getsize(p) / 1024:.0f} kB, kvalitet {q}, bilde {a.plakat}")


def kontroll(a):
    """Det gamle stillbildet og det nye side om side, under 400 kB."""
    os.makedirs(KONTROLL, exist_ok=True)
    B, H, STRIPE, SKILLE = 960, 540, 40, 6
    f = skrift(17)
    tekster = json.load(open(a.tekster, encoding="utf-8")) if a.tekster else {}
    for fil in sorted(os.listdir(a.inn)):
        if not fil.endswith(".png") or "-maske-" in fil:
            continue
        id_ = fil[:-4]
        gammel = os.path.join(a.for_, id_ + ".jpg")
        ny = Image.open(os.path.join(a.inn, fil)).convert("RGB").resize((B, H), Image.LANCZOS)
        ark = Image.new("RGB", (2 * B + SKILLE, H + STRIPE), (14, 13, 12))
        if os.path.exists(gammel):
            ark.paste(Image.open(gammel).convert("RGB").resize((B, H), Image.LANCZOS), (0, 0))
        ark.paste(merket(ny), (B + SKILLE, 0))
        d = ImageDraw.Draw(ark)
        if id_ == POSTER_ID and not a.for_tekst:
            venstre = "Før: assets/3d/geitevikja-poster.jpg, skjermbilde av 3D-visningen. Illustrasjon"
        elif os.path.exists(gammel):
            venstre = a.for_tekst.replace("{id}", id_) if a.for_tekst else f"Før: assets/3d/stills/{id_}.jpg fra grenen claude/realisme-samlet. Illustrasjon"
        else:
            venstre = "Nytt bilde i fase E. Det fantes ikke noe tilsvarende før."
        d.text((10, H + 10), venstre, fill=(242, 240, 234), font=f)
        d.text((B + SKILLE + 10, H + 10), tekster.get(id_, "Etter: rendret fra den målte scenen. Illustrasjon"), fill=(242, 240, 234), font=f)
        ut = os.path.join(KONTROLL, f"fase{a.fase}-for-etter-{id_}.jpg")
        q = lagre_jpeg(ark, ut, KONTROLL_TAK, start=86, slutt=40)
        print(f"{os.path.relpath(ut, ROT)}: {os.path.getsize(ut) / 1024:.0f} kB, kvalitet {q}")


def _luma(sti, bredde=960):
    im = Image.open(sti).convert("RGB")
    im = im.resize((bredde, round(bredde * im.height / im.width)), Image.BILINEAR)
    x = np.asarray(im, dtype=np.float32) / 255.0
    return x @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def flimmer(a):
    """Flimmer i støyfjerningen viser seg som endringer som ikke følger bevegelsen. Måles som det som står
    igjen når bilde n sammenlignes med snittet av n-1 og n+1: jevn bevegelse går nesten ut, flimmer blir stående.
    Tallet er i prosent av full lyshet, snitt over bildet (og 99-persentilen over bildepunktene)."""
    filer, forste, ende = filmbilder(a.inn)
    ut = []
    for i in range(1, len(filer) - 1, a.steg):
        f0, f1, f2 = (_luma(os.path.join(a.inn, filer[i + k])) for k in (-1, 0, 1))
        rest = np.abs(f1 - 0.5 * (f0 + f2))
        beveg = np.abs(f2 - f0)
        ut.append((forste + i, float(rest.mean() * 100), float(np.percentile(rest, 99) * 100), float(beveg.mean() * 100)))
    r = np.array([u[1] for u in ut])
    print(f"bilder målt: {len(ut)}. Rest mot naboene, snitt: median {np.median(r):.3f} %, størst {r.max():.3f} % (bilde {ut[int(r.argmax())][0]})")
    print(f"99-persentil per bilde: median {np.median([u[2] for u in ut]):.2f} %, størst {max(u[2] for u in ut):.2f} %")
    print(f"endring fra bilde n-1 til n+1 (bevegelsen selv), snitt: median {np.median([u[3] for u in ut]):.3f} %")
    res = {"bilder": len(ut), "rest_median_pst": round(float(np.median(r)), 4), "rest_storst_pst": round(float(r.max()), 4),
           "rest_storst_bilde": ut[int(r.argmax())][0], "bevegelse_median_pst": round(float(np.median([u[3] for u in ut])), 4)}
    if a.fasit and os.path.isdir(a.fasit):
        avvik = []
        for fil in sorted(os.listdir(a.fasit)):
            if fil in filer:
                d = np.abs(_luma(os.path.join(a.inn, fil)) - _luma(os.path.join(a.fasit, fil)))
                avvik.append((fil, float(d.mean() * 100), float(np.percentile(d, 99) * 100)))
                print(f"mot fasit {fil}: snitt {avvik[-1][1]:.3f} %, 99-persentil {avvik[-1][2]:.2f} %")
        res["mot_fasit"] = avvik
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="kommando", required=True)
    s = sub.add_parser("stills")
    s.add_argument("--inn", required=True)
    s.add_argument("--ut", default=STILLS)
    s.add_argument("--bare", nargs="*")
    s.set_defaults(f=stills)
    s = sub.add_parser("film")
    s.add_argument("--inn", required=True)
    s.add_argument("--ut", default=FILM)
    s.add_argument("--bilder-per-s", type=int, default=24)
    s.add_argument("--crf", type=int, nargs="*", default=[24, 26, 28, 30, 32])
    s.add_argument("--tak", type=int, default=FILM_TAK)
    s.add_argument("--plakat", type=int, default=1, help="nummeret på bildet som blir plakat")
    s.add_argument("--kbit", type=int, nargs="*", help="fast bitrate i to gjennomganger i stedet for crf. Flere verdier prøves i rekkefølge til filen er under --tak")
    s.add_argument("--bredde", type=int, help="bredden på filmfilen i piksler. Standard er bildenes egen bredde")
    s.add_argument("--navn", default="geitevikja.mp4")
    s.add_argument("--kodek", choices=["h264", "av1"], default="h264", help="av1 bruker libaom i to gjennomganger og krever --kbit")
    s.add_argument("--cpu-used", type=int, default=2, help="libaom: lavere er tregere og bedre (0 til 8)")
    s.add_argument("--merkemappe", help="hvor det midlertidige merkelaget skrives. Standard er --ut")
    s.add_argument("--uten-plakat", action="store_true", help="skriv bare filmfilen (til prøver og til originalen utenfor git)")
    s.set_defaults(f=film)
    s = sub.add_parser("kontroll")
    s.add_argument("--inn", required=True)
    s.add_argument("--for", dest="for_", required=True, help="mappe med stillbildene slik de var før")
    s.add_argument("--tekster", help="json med bildetekst per id")
    s.add_argument("--fase", default="E", help="bokstaven i filnavnet, f.eks. G gir faseG-for-etter-<id>.jpg")
    s.add_argument("--for-tekst", dest="for_tekst", help="teksten under det gamle bildet, {id} byttes med bilde-id")
    s.set_defaults(f=kontroll)
    s = sub.add_parser("flimmer")
    s.add_argument("--inn", required=True)
    s.add_argument("--fasit")
    s.add_argument("--steg", type=int, default=1)
    s.add_argument("--json")
    s.set_defaults(f=flimmer)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
