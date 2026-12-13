#!/usr/bin/env python3
"""Gjør en Blender-scene selvstendig, så den kan rendres på en annen maskin.

Alt som er lenket inn fra andre .blend-filer gjøres lokalt, alle teksturer og himler pakkes
inn i filen, og resultatet kontrolleres: det skal ikke være igjen noen sti til en fil utenfor.
Geometri, materialer og kameraer endres ikke.

    python3 docs/3d-geitevikja/tools/gpu/pakk_scene.py --inn /sti/scene.blend --ut /tmp/gpu/scene.blend

Testscenen fra fase B kan bygges og pakkes i ett, sammen med en jobbliste for prøvekjøringen:

    python3 docs/3d-geitevikja/tools/gpu/pakk_scene.py --testscene --glb /tmp/mcty-glb \\
        --ut /tmp/gpu/scene.blend --testjobber /tmp/gpu/jobber.json

Kjøres fra repo-roten. Trenger bpy (Blender som modul) i samme versjon som maskinen skal bruke.
"""
import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile

import bpy
from mathutils import Vector

HER = os.path.dirname(os.path.abspath(__file__))
ROT = os.path.abspath(os.path.join(HER, "..", "..", "..", ".."))


def gjor_lokalt():
    """Alt som er lenket fra bibliotekfiler blir en del av denne filen."""
    antall = 0
    for _ in range(4):                       # lenkede data kan peke videre på lenkede data
        funnet = False
        for navn in dir(bpy.data):
            samling = getattr(bpy.data, navn, None)
            if not isinstance(samling, bpy.types.bpy_prop_collection) or navn == "libraries":
                continue
            for blokk in list(samling):
                if getattr(blokk, "library", None) is not None:
                    blokk.make_local()
                    antall += 1
                    funnet = True
        if not funnet:
            break
    bpy.data.orphans_purge(do_local_ids=False, do_linked_ids=True, do_recursive=True)
    for bib in list(bpy.data.libraries):
        if not bib.users_id:
            bpy.data.libraries.remove(bib)
    return antall


def pakk_bilder():
    pakket = byte = 0
    feil = []
    for b in bpy.data.images:
        if b.source not in ("FILE", "SEQUENCE", "TILED", "MOVIE") or b.packed_file is not None:
            continue
        sti = bpy.path.abspath(b.filepath, library=b.library)
        if not sti or not os.path.exists(sti):
            if b.users:
                feil.append(f"{b.name}: finner ikke {sti or '(tom sti)'}")
            continue
        try:
            b.pack()
            pakket += 1
            byte += os.path.getsize(sti)
        except RuntimeError as e:
            feil.append(f"{b.name}: {e}")
    try:
        bpy.ops.file.pack_all()             # lyd, skrifttyper og annet som ikke er bilder
    except RuntimeError as e:
        feil.append(f"pack_all: {e}")
    return pakket, byte, feil


def utenfor():
    """Stier scenen fortsatt leser fra disk. Skal være tom."""
    return sorted(set(p for p in bpy.utils.blend_paths(absolute=True, packed=False, local=False) if p))


def md5(sti):
    h = hashlib.md5()
    with open(sti, "rb") as f:
        for blokk in iter(lambda: f.read(1 << 20), b""):
            h.update(blokk)
    return h.hexdigest()


def testjobber():
    """Jobbliste for prøvekjøringen: de tre bildene fra fase B, ett 360-bilde og tre filmbilder.

    Kameraene regnes ut som i bibliotek/testscene.py og render_film.py: retning i grader fra nord,
    avstand og kote fra midten av bebyggelsen. Koordinatene er Blenders: x øst, y nord, z opp, meter.
    """
    from scipy.interpolate import CubicSpline
    with open(os.path.join(ROT, "data/geitevikja.modell.json"), encoding="utf-8") as f:
        modell = json.load(f)
    kote0 = modell["modellorigo"]["kote"]
    film = modell["film"]
    hjorner = [o.matrix_world @ Vector(c) for o in bpy.context.scene.objects
               if o.type == "MESH" and o.name.startswith("hus-") for c in o.bound_box]
    midt = [(min(h[i] for h in hjorner) + max(h[i] for h in hjorner)) / 2 for i in range(3)]

    def bane(u, vinkel=None):
        v = math.radians(u["retning_grader"])
        pos = [midt[0] + u["avstand_m"] * math.sin(v), midt[1] + u["avstand_m"] * math.cos(v), u["kote"] - kote0]
        maal = [midt[0], midt[1], (u["ser_mot_kote"] - kote0) if "ser_mot_kote" in u else midt[2]]
        return {"pos": [round(x, 3) for x in pos], "ser_mot": [round(x, 3) for x in maal],
                "bildevinkel_grader": vinkel or u.get("bildevinkel_grader", film["bildevinkel_grader"])}

    stills = {s["id"]: s for s in film["stills"]}
    viser = {u["id"]: u for u in modell["viser"]["utsiktspunkt"]}
    n = round(film["varighet_s"] * film["bilder_per_s"])
    felt = ("retning_grader", "avstand_m", "kote", "ser_mot_kote")
    kurve = CubicSpline(range(len(film["bane"])), [[k[f] for f in felt] for k in film["bane"]], bc_type="natural")
    per_bilde = []
    for i in range(1, n + 1):
        t = (i - 1) / (n - 1)
        t = t * t * (3 - 2 * t)
        per_bilde.append(bane(dict(zip(felt, (float(x) for x in kurve(t * (len(film["bane"]) - 1)))))))
    pano = bane(viser["parkering"])
    return {
        "_merknad": "Prøvekjøring på leid GPU. Laget av pakk_scene.py --testjobber. Koordinater i Blender: x øst, y nord, z opp, meter.",
        "felles": {"px": [1600, 900], "straler": 128, "terskel": 0.02, "stoyfjerning": True, "format": "PNG"},
        "jobber": [
            {"navn": "fra-sjosiden", "type": "still", "kamera": bane(stills["fra-sjosiden"])},
            {"navn": "fugleperspektiv", "type": "still", "kamera": bane(viser["fugl"])},
            {"navn": "fra-vika", "type": "still", "kamera": bane(stills["fra-vika"])},
            {"navn": "pano-parkering", "type": "360", "px": [4096, 2048],
             "kamera": {"pos": pano["pos"], "retning_grader": 225}},
            {"navn": "filmtest", "type": "film", "px": [1920, 1080], "bilder": [288, 290],
             "kamera": {"forste_bilde": 1, "per_bilde": per_bilde}},
        ],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--inn", help="scenen som skal pakkes")
    p.add_argument("--testscene", action="store_true", help="bygg testscenen fra fase B og pakk den")
    p.add_argument("--glb", default="/tmp/mcty-glb", help="til --testscene: mappe med hus.glb og omg.glb uten Draco")
    p.add_argument("--ressurser", default="/home/user/mcty-ressurser", help="til --testscene")
    p.add_argument("--ut", required=True, help="den pakkede scenen")
    p.add_argument("--testjobber", help="til --testscene: skriv jobblisten for prøvekjøringen hit")
    a = p.parse_args()
    if bool(a.inn) == a.testscene:
        p.error("oppgi enten --inn eller --testscene")
    ut = os.path.abspath(a.ut)
    os.makedirs(os.path.dirname(ut), exist_ok=True)
    inn = a.inn
    if a.testscene:
        inn = os.path.join(tempfile.mkdtemp(prefix="mcty-gpu-"), "testscene.blend")
        subprocess.run([sys.executable, os.path.join(HER, "..", "bibliotek", "testscene.py"), "--glb", a.glb,
                        "--ressurser", a.ressurser, "--ut", os.path.dirname(inn), "--uten-render", "--lagre", inn],
                       check=True, cwd=ROT)
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(inn))
    lokalt = gjor_lokalt()
    pakket, byte, feil = pakk_bilder()
    rest = utenfor()
    bib = [b.filepath for b in bpy.data.libraries]
    bpy.ops.wm.save_as_mainfile(filepath=ut, compress=True, copy=True, relative_remap=False)
    if a.testjobber:
        with open(a.testjobber, "w", encoding="utf-8") as f:
            json.dump(testjobber(), f, ensure_ascii=False, separators=(",", ":"))
    sc = bpy.context.scene
    rapport = {
        "fil": os.path.basename(ut), "byte": os.path.getsize(ut), "md5": md5(ut),
        "blender": bpy.app.version_string, "gjort_lokalt": lokalt, "bilder_pakket": pakket,
        "bildebyte_for_pakking": byte, "objekter": len(sc.objects),
        "kameraer": [o.name for o in sc.objects if o.type == "CAMERA"],
        "bilder_fra_til": [sc.frame_start, sc.frame_end],
        "biblioteker_igjen": bib, "stier_utenfor": rest, "feil": feil,
    }
    with open(os.path.splitext(ut)[0] + ".pakket.json", "w", encoding="utf-8") as f:
        json.dump(rapport, f, indent=1, ensure_ascii=False)
    print(json.dumps(rapport, indent=1, ensure_ascii=False))
    if bib or rest or feil:
        print("FEIL: scenen er ikke selvstendig, se biblioteker_igjen, stier_utenfor og feil over.", file=sys.stderr)
        return 1
    print(f"Scenen er selvstendig: {os.path.getsize(ut) / 1e6:.1f} MB i {ut}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
