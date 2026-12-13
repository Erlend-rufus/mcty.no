#!/usr/bin/env python3
"""Henter møbler og materialer til interiørene i Fase F.

Alt er fra Poly Haven (polyhaven.com), lisens CC0 1.0 (fri bruk, også kommersielt, uten krav om
navngiving). Filene legges i ressursmappa utenfor git:
    <ressurser>/materialer/<id>/   teksturer (farge, normal, ruhet), 2k jpg
    <ressurser>/modeller/<id>/     møbler og pynt som glTF med teksturer

Bruk:
    python3 docs/3d-geitevikja/tools/scene/hent_interior.py [--ressurser /home/user/mcty-ressurser]

Skriptet henter bare det som mangler, og skriver <ressurser>/scene/interior.json med adresse,
størrelse, md5, opphav og lisens for hver fil.
"""
import argparse
import hashlib
import json
import os
import urllib.request

TEKSTURER = {
    "laminate_floor_03": "gulv i oppholdsrom og soverom: eikemønster",
    "oak_veneer_01": "spisebord, kjøkkenøy, sengegavl, benkeplate i bad",
    "rough_linen": "sengetøy og puter (fargen tones om)",
    "cotton_jersey": "dyner og putevar",
    "knitted_fleece": "pledd",
    "poly_wool_herringbone": "tepper",
    "waffle_pique_cotton": "håndklær (fargen tones om)",
    "marble_01": "fliser på vegg og gulv i bad",
    "white_plaster_02": "malte vegger: fin struktur",
}
KART = {"Diffuse": "diff", "nor_gl": "nor_gl", "Rough": "rough"}
# id: (oppløsning, bruk)
MODELLER = {
    "modern_arm_chair_01": ("2k", "lenestoler i stua"),
    "modern_coffee_table_01": ("2k", "sofabord"),
    "dining_chair_02": ("2k", "spisestoler"),
    "modern_ceiling_lamp_01": ("1k", "pendler over spisebord og kjøkkenøy"),
    "side_table_01": ("1k", "sidebord i stua og nattbord"),
    "potted_plant_01": ("1k", "stor plante i stua"),
    "potted_plant_02": ("1k", "plante"),
    "potted_plant_04": ("1k", "liten plante på bord og benk"),
    "ceramic_vase_01": ("1k", "vase"),
    "ceramic_vase_02": ("1k", "vase"),
    "ceramic_vase_03": ("1k", "vase"),
    "wooden_bowl_01": ("1k", "bolle på spisebord og kjøkkenøy"),
    "hanging_picture_frame_01": ("1k", "bilde på vegg"),
    "standing_picture_frame_01": ("1k", "liten ramme"),
}
API = "https://api.polyhaven.com/"
AGENT = {"User-Agent": "blender-pipeline/1.0"}


def hent(url, sti):
    os.makedirs(os.path.dirname(sti), exist_ok=True)
    if not os.path.exists(sti):
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=300) as svar, open(sti + ".del", "wb") as f:
            f.write(svar.read())
        os.replace(sti + ".del", sti)
    data = open(sti, "rb").read()
    return {"fil": sti, "url": url, "byte": len(data), "md5": hashlib.md5(data).hexdigest()}


def api(sti):
    with urllib.request.urlopen(urllib.request.Request(API + sti, headers=AGENT), timeout=60) as svar:
        return json.load(svar)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ressurser", default="/home/user/mcty-ressurser")
    a = p.parse_args()
    logg = []

    def felles(id_, bruk):
        info = api("info/" + id_)
        return {"id": id_, "bruk": bruk, "lisens": "CC0 1.0", "kilde": f"https://polyhaven.com/a/{id_}",
                "opphav": ", ".join(info.get("authors", {}).keys()), "mal_mm": [round(x) for x in info.get("dimensions", [])]}

    for id_, bruk in TEKSTURER.items():
        f = api("files/" + id_)
        m = felles(id_, bruk)
        for kart, kort in KART.items():
            if kart not in f or "2k" not in f[kart] or "jpg" not in f[kart]["2k"]:
                continue
            r = hent(f[kart]["2k"]["jpg"]["url"], os.path.join(a.ressurser, "materialer", id_, f"{id_}_{kort}_2k.jpg"))
            logg.append({**r, **m, "kart": kart})
        print("tekstur", id_, flush=True)
    for id_, (opp, bruk) in MODELLER.items():
        g = api("files/" + id_)["gltf"][opp]["gltf"]
        m = felles(id_, bruk)
        mappe = os.path.join(a.ressurser, "modeller", id_)
        logg.append({**hent(g["url"], os.path.join(mappe, f"{id_}.gltf")), **m})
        for rel, inc in g.get("include", {}).items():
            logg.append({**hent(inc["url"], os.path.join(mappe, rel)), **m})
        print("modell", id_, flush=True)
    for r in logg:
        r["fil"] = os.path.relpath(r["fil"], a.ressurser)
    os.makedirs(os.path.join(a.ressurser, "scene"), exist_ok=True)
    json.dump(logg, open(os.path.join(a.ressurser, "scene", "interior.json"), "w"), indent=1, ensure_ascii=False)
    print(len(logg), "filer,", sum(r["byte"] for r in logg) // 1000000, "MB")


if __name__ == "__main__":
    main()
