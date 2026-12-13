#!/usr/bin/env python3
"""Lager forespørselsfila til generate_image_batch fra en kort linjeliste. Kjøres i Higgsfield-sandkassen.

    python3 mk.py b1.txt b1.json

Hver linje:  indeks|modell|ledetekstfil|media-id-er (komma)|ekstra parametre som JSON
    20|nano_banana_3|p4.txt|<media-id for renderingen>|{"aspect_ratio":"16:9","resolution":"2k"}

Første media-id er renderingen. Flere id-er er flere referansebilder (bilde 2 i ledeteksten).
Sendes med generate_image_batch(requests={"ref": "sandbox:~/ki/b1.json#/requests"}).
"""
import json
import sys

ut = []
for linje in open(sys.argv[1]):
    linje = linje.strip()
    if not linje or linje.startswith("#"):
        continue
    i, modell, ledetekst, medier, ekstra = (linje.split("|") + ["", ""])[:5]
    p = {"model": modell, "use_unlim": False}
    if ledetekst:
        p["prompt"] = open(ledetekst).read().strip()
    if medier:
        p["medias"] = [{"value": m, "role": "image_references"} for m in medier.split(",")]
    if ekstra.strip():
        p.update(json.loads(ekstra))
    ut.append({"index": int(i), "params": p})
json.dump({"requests": ut}, open(sys.argv[2], "w"))
print(len(ut), "forespørsler")
