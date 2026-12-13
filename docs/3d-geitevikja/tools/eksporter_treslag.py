#!/usr/bin/env python3
"""
Henter treslag, størrelse og dreining for hvert tre og hver krattplante ut av den kanoniske
Blender-scenen (fase C), så webviseren kan vise samme treslag på samme sted som rendringene.

Leser  <ressurser>/scene/geitevikja.blend     bygget av tools/scene/bygg_scene.py
Skriver docs/3d-geitevikja/data/treslag-scene.json

Hvorfor en tabell og ikke regelen på nytt: regelen i tools/scene/vegetasjon.py (velg_art)
bruker scenens egne terrengkart (krumning, sperrede flater, avstand til nabobygg) og en
tallrekke med fast frø. Å regne alt dette ut en gang til i et annet verktøy gir to steder
som må holdes like. Tabellen er fasiten: den leses rett fra objektene i scenen.

Objektene heter tre_<art>_<rad> og kratt_<art>_<rad>, der rad er radnummeret i
docs/3d-geitevikja/data/traer.json. Trær og krattruter som scenen har utelatt (sperret
flate eller i sjøkanten), står ikke i tabellen.

Bruk, fra repo-roten, etter at scenen er bygget på nytt:
    python3 docs/3d-geitevikja/tools/eksporter_treslag.py
    python3 docs/3d-geitevikja/tools/bygg_web_traer.py
Valg: --blend <fil> (standard /home/user/mcty-ressurser/scene/geitevikja.blend).
Krever Blender som Python-modul (bpy).
"""
import argparse
import datetime
import json
import math
import re
import sys
from pathlib import Path

ROT = Path(__file__).resolve().parents[3]
UT = ROT / "docs/3d-geitevikja/data/treslag-scene.json"
ARTER = ["furu", "gran", "bjork", "einer", "kratt", "lyng"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blend", default="/home/user/mcty-ressurser/scene/geitevikja.blend")
    a = ap.parse_args()
    blend = Path(a.blend)
    if not blend.exists():
        sys.exit(f"AVBRUTT: finner ikke {blend}. Bygg scenen med tools/scene/bygg_scene.py først.")
    import bpy
    bpy.ops.wm.open_mainfile(filepath=str(blend))
    saml = bpy.data.collections.get("traer")
    if saml is None:
        sys.exit("AVBRUTT: scenen har ingen samling som heter traer.")
    traer, kratt, antall = {}, {}, {}
    for o in saml.all_objects:
        m = re.fullmatch(r"(tre|kratt)_([a-z]+)_(\d+)", o.name)
        if not m or m.group(2) not in ARTER:
            continue
        slag, art, rad = m.group(1), m.group(2), int(m.group(3))
        x, y, _ = o.location
        bredde, _, hoyde = o.scale
        grader = int(round(math.degrees(o.rotation_euler[2]))) % 360
        # Blender: x øst, y nord. GLB og viseren: x øst, z sør.
        post = [rad, ARTER.index(art), round(x, 2), round(-y, 2), round(hoyde, 2), round(bredde, 2), grader]
        (traer if slag == "tre" else kratt)[rad] = post
        nokkel = art if slag == "tre" else "kratt:" + art
        antall[nokkel] = antall.get(nokkel, 0) + 1
    if not traer:
        sys.exit("AVBRUTT: fant ingen objekter som heter tre_<art>_<rad> i samlingen traer.")
    fro = None
    try:
        sys.path.insert(0, str(ROT / "docs/3d-geitevikja/tools/scene"))
        fro = int(re.search(r"^FRO\s*=\s*(\d+)", (ROT / "docs/3d-geitevikja/tools/scene/felles.py").read_text(), re.M).group(1))
    except Exception:
        pass
    ut = {
        "_merknad": "Skrevet av docs/3d-geitevikja/tools/eksporter_treslag.py fra den kanoniske Blender-scenen "
                    "(tools/scene/bygg_scene.py). Treslaget er valgt av velg_art() i tools/scene/vegetasjon.py og er en "
                    "tolkning, ikke en måling. rad er radnummeret i docs/3d-geitevikja/data/traer.json. x øst og z sør "
                    "i meter fra modellorigo, som i GLB-filene. hoyde er høyden i meter, bredde er vannrett skala på "
                    "tremodellen (1 m høy i biblioteket), rot er grader om loddrett akse. Rader som mangler, er utelatt "
                    "i scenen. Brukes av tools/bygg_web_traer.py.",
        "scene": {"fil": blend.name, "bygget": datetime.datetime.fromtimestamp(blend.stat().st_mtime).isoformat(timespec="seconds"), "fro": fro},
        "arter": ARTER,
        "kolonner": ["rad", "art", "x", "z", "hoyde", "bredde", "rot"],
        "traer": [v for rad in sorted(traer) for v in traer[rad]],
        "kratt": [v for rad in sorted(kratt) for v in kratt[rad]],
        "antall": dict(sorted(antall.items())),
    }
    UT.write_text(json.dumps(ut, ensure_ascii=False, separators=(",", ":")) + "\n")
    print("trær", len(traer), "kratt", len(kratt), ut["antall"])
    print(UT.name, UT.stat().st_size, "byte")


if __name__ == "__main__":
    main()
