#!/usr/bin/env python3
"""Henter de ekstra ressursene scenen i Fase C bruker, utover biblioteket fra Fase B.

Alt er fra Poly Haven (polyhaven.com), lisens CC0 1.0. Filene legges i ressursmappa utenfor git:
    <ressurser>/materialer/<id>/   teksturer (farge, normal, ruhet, forskyvning), 2k
    <ressurser>/modeller/<id>/     skannede steiner og gresstuer som glTF med teksturer

Bruk:
    python3 docs/3d-geitevikja/tools/scene/hent_ekstra.py [--ressurser /home/user/mcty-ressurser]

Skriptet henter bare det som mangler, og skriver <ressurser>/scene/ekstra.json med adresse,
størrelse og md5 for hver fil.
"""
import argparse
import hashlib
import json
import os
import urllib.request

TEKSTURER = {
    # id: hva den brukes til i scenen
    "lichen_rock": "berg på nært hold: lav og sprekker",
    "mossy_rock": "berg på nært hold: sprekker og striper",
    "rock_3": "berg ved sjøen: grått, værbitt",
    "aerial_rocks_02": "berg i stor målestokk: sva og sprekkesoner",
    "rocky_terrain_02": "fjernterreng: berg og gress sett ovenfra",
    "coast_sand_rocks_02": "overgang berg og gress ved kysten",
}
KART = {"Diffuse": "diff", "nor_gl": "nor_gl", "Rough": "rough", "Displacement": "disp"}
MODELLER = {
    "boulder_01": "stor stein med lav",
    "rock_07": "stein",
    "rock_09": "flat stein",
    "stone_01": "småstein",
    "rock_moss_set_01": "steiner med mose",
    "grass_medium_01": "gresstuer",
}
API = "https://api.polyhaven.com/files/"
AGENT = {"User-Agent": "scene-builder/1.0"}


def hent(url, sti):
    os.makedirs(os.path.dirname(sti), exist_ok=True)
    if not os.path.exists(sti):
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=300) as svar, open(sti + ".del", "wb") as f:
            f.write(svar.read())
        os.replace(sti + ".del", sti)
    data = open(sti, "rb").read()
    return {"fil": sti, "url": url, "byte": len(data), "md5": hashlib.md5(data).hexdigest()}


def filer(id_):
    with urllib.request.urlopen(urllib.request.Request(API + id_, headers=AGENT), timeout=60) as svar:
        return json.load(svar)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ressurser", default="/home/user/mcty-ressurser")
    a = p.parse_args()
    logg = []
    for id_, bruk in TEKSTURER.items():
        f = filer(id_)
        for kart, kort in KART.items():
            if kart not in f or "2k" not in f[kart] or "jpg" not in f[kart]["2k"]:
                continue
            url = f[kart]["2k"]["jpg"]["url"]
            r = hent(url, os.path.join(a.ressurser, "materialer", id_, f"{id_}_{kort}_2k.jpg"))
            logg.append({**r, "id": id_, "kart": kart, "bruk": bruk, "lisens": "CC0 1.0", "kilde": f"https://polyhaven.com/a/{id_}"})
        print("tekstur", id_, flush=True)
    for id_, bruk in MODELLER.items():
        g = filer(id_)["gltf"]["2k"]["gltf"]
        mappe = os.path.join(a.ressurser, "modeller", id_)
        r = hent(g["url"], os.path.join(mappe, f"{id_}.gltf"))
        logg.append({**r, "id": id_, "bruk": bruk, "lisens": "CC0 1.0", "kilde": f"https://polyhaven.com/a/{id_}"})
        for rel, inc in g.get("include", {}).items():
            r = hent(inc["url"], os.path.join(mappe, rel))
            logg.append({**r, "id": id_, "bruk": bruk, "lisens": "CC0 1.0", "kilde": f"https://polyhaven.com/a/{id_}"})
        print("modell", id_, flush=True)
    for r in logg:
        r["fil"] = os.path.relpath(r["fil"], a.ressurser)
    os.makedirs(os.path.join(a.ressurser, "scene"), exist_ok=True)
    json.dump(logg, open(os.path.join(a.ressurser, "scene", "ekstra.json"), "w"), indent=1, ensure_ascii=False)
    print(len(logg), "filer,", sum(r["byte"] for r in logg) // 1000000, "MB")


if __name__ == "__main__":
    main()
