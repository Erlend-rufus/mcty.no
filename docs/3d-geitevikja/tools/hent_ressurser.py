#!/usr/bin/env python3
"""Henter Cycles-ressursene i full størrelse fra Poly Haven (CC0).

Filene er for store for git og ligger utenfor repoet, som standard i
/home/user/mcty-ressurser/. Skriptet er idempotent: filer som finnes med riktig
md5-sum, hentes ikke på nytt.

    python3 docs/3d-geitevikja/tools/hent_ressurser.py            # alt
    python3 docs/3d-geitevikja/tools/hent_ressurser.py --kun himmel
    python3 docs/3d-geitevikja/tools/hent_ressurser.py --mappe /annen/mappe

Kilde: https://polyhaven.com, API https://api.polyhaven.com/files/<id>.
Lisens: CC0 1.0 for alle ressurser hos Poly Haven. Listen under er den samme som
står i docs/3d-geitevikja/RESSURSER.md.
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import sys
import urllib.request

UA = {"User-Agent": "ressursbibliotek/1.0"}
API = "https://api.polyhaven.com/files/"

# gruppe -> liste av (ressurs-id hos Poly Haven, kart, oppløsning, format, brukes til)
RESSURSER = {
    "materialer": [
        # berg: grå gneis. Laven legges på prosedyrisk i lag_materialer.py
        *[("rock_boulder_dry", k, "2k", "jpg", "berg") for k in ("Diffuse", "nor_gl", "Rough", "Displacement")],
        *[("sparse_grass", k, "2k", "jpg", "lyng, grunnstruktur") for k in ("Diffuse", "nor_gl", "Rough", "Displacement")],
        *[("forrest_ground_01", k, "2k", "jpg", "gress") for k in ("Diffuse", "nor_gl", "Rough")],
        *[("aerial_grass_rock", k, "2k", "jpg", "mose") for k in ("Diffuse", "nor_gl", "Rough")],
        *[("gravel_floor_02", k, "2k", "jpg", "grus og pukk") for k in ("Diffuse", "nor_gl", "Rough")],
        *[("coast_land_rocks_01", k, "2k", "jpg", "tang og fjære") for k in ("Diffuse", "nor_gl", "Rough")],
        *[("concrete_wall_008", k, "2k", "jpg", "betong") for k in ("Diffuse", "nor_gl", "Rough")],
        *[("bitumen", k, "2k", "jpg", "tak") for k in ("Diffuse", "nor_gl", "Rough")],
        *[("brushed_concrete", k, "2k", "jpg", "dekke") for k in ("Diffuse", "nor_gl", "Rough")],
        *[("rough_concrete", k, "2k", "jpg", "mur og sokkel") for k in ("Diffuse", "nor_gl", "Rough")],
    ],
    "traer": [
        *[("pine_tree_01", k, "2k", f, "furu: kvist og bark")
          for k, f in (("twig_diff", "png"), ("twig_alpha", "png"), ("twig_nor_gl", "png"), ("twig_rough", "png"),
                       ("bark_diff", "jpg"), ("bark_nor_gl", "jpg"), ("bark_rough", "jpg"))],
        *[("fir_sapling_medium", k, "2k", "png", "gran, einer og lyng: kvist")
          for k in ("twigs_diff", "twigs_alpha", "twigs_nor_gl", "twigs_rough")],
        *[("fir_tree_01", k, "2k", "jpg", "gran, einer, kratt og lyng: bark") for k in ("bark_diff", "bark_nor_gl", "bark_rough")],
        *[("shrub_03", k, "2k", f, "bjørk og kratt: blad")
          for k, f in (("Diffuse", "jpg"), ("Alpha", "png"), ("nor_gl", "jpg"), ("Rough", "jpg"))],
    ],
    "himmel": [
        ("overcast_soil_puresky", "hdri", "4k", "hdr", "overskyet"),
        ("kloofendal_48d_partly_cloudy_puresky", "hdri", "4k", "hdr", "lett skyet, sol 48 grader"),
        ("qwantani_late_afternoon_puresky", "hdri", "4k", "hdr", "ettermiddag, sol 19 grader"),
    ],
}


def hent_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)


def md5(sti):
    h = hashlib.md5()
    with open(sti, "rb") as f:
        for blokk in iter(lambda: f.read(1 << 20), b""):
            h.update(blokk)
    return h.hexdigest()


def hent_fil(url, sti, sum_):
    if os.path.exists(sti) and md5(sti) == sum_:
        return "finnes"
    os.makedirs(os.path.dirname(sti), exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r, open(sti + ".del", "wb") as f:
        for blokk in iter(lambda: r.read(1 << 20), b""):
            f.write(blokk)
    if md5(sti + ".del") != sum_:
        os.remove(sti + ".del")
        raise IOError(f"md5 stemmer ikke for {url}")
    os.replace(sti + ".del", sti)
    return "hentet"


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--mappe", default="/home/user/mcty-ressurser")
    p.add_argument("--kun", choices=sorted(RESSURSER), help="hent bare én gruppe")
    a = p.parse_args()

    jobber, oversikt, filer = [], [], {}
    for gruppe, liste in RESSURSER.items():
        if a.kun and gruppe != a.kun:
            continue
        for rid, kart, opp, fmt, bruk in liste:
            if rid not in filer:
                filer[rid] = hent_json(API + rid)
            post = filer[rid][kart][opp][fmt]
            navn = os.path.basename(post["url"])
            sti = os.path.join(a.mappe, gruppe, rid, navn)
            jobber.append((post["url"], sti, post["md5"]))
            oversikt.append({"gruppe": gruppe, "id": rid, "kart": kart, "fil": os.path.relpath(sti, a.mappe),
                             "byte": post["size"], "md5": post["md5"], "url": post["url"], "bruk": bruk,
                             "lisens": "CC0 1.0", "kilde": f"https://polyhaven.com/a/{rid}"})

    feil = 0
    with cf.ThreadPoolExecutor(6) as ex:
        for (url, sti, _), res in zip(jobber, ex.map(lambda j: _trygg(j), jobber)):
            if res not in ("finnes", "hentet"):
                feil += 1
            print(f"{res:8s} {os.path.relpath(sti, a.mappe)}")
    os.makedirs(a.mappe, exist_ok=True)
    with open(os.path.join(a.mappe, "ressurser.json"), "w") as f:
        json.dump(oversikt, f, indent=1, ensure_ascii=False)
    print(f"{len(jobber)} filer, {sum(o['byte'] for o in oversikt) / 1e6:.0f} MB, {feil} feil")
    sys.exit(1 if feil else 0)


def _trygg(jobb):
    try:
        return hent_fil(*jobb)
    except Exception as e:  # nettverksfeil skal ikke stoppe resten
        return f"FEIL {e}"


if __name__ == "__main__":
    main()
