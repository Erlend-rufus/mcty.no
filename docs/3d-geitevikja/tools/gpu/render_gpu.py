#!/usr/bin/env python3
"""Rendrer en liste med bilder fra en ferdig pakket Blender-scene, på GPU når den finnes.

Kjøres på den leide maskinen (eller lokalt på CPU, for å prøve oppsettet):

    blender -b scene.blend --python render_gpu.py -- --jobber jobber.json --ut ut --tidsgrense-min 50
    python3 render_gpu.py --scene scene.blend --jobber jobber.json --ut ut      # med bpy som modul

Skriptet bygger ingenting. Scenen skal være pakket med pakk_scene.py, så alle teksturer og
trær ligger i filen. Jobbene står i en JSON-fil, se jobber-eksempel.json:

    still  ett bilde fra ett kamera
    360    likesidet panorama (equirektangulært), hele kula
    film   en rekke bilder med ett kamera per bilde, eller et animert kamera i scenen

Bilder som allerede finnes, hoppes over. En avbrutt kjøring kan derfor startes på nytt, også
på en ny leie, uten å rendre noe to ganger. Tidsgrensen stopper kjøringen før et nytt bilde
påbegynnes når det ikke er tid igjen. Avslutningskoder: 0 alt ferdig, 3 stoppet av tidsgrensen
med bilder igjen, 1 feil.
"""
import argparse
import json
import math
import os
import sys
import time

import bpy
from mathutils import Vector

START = time.time()


def argumenter():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--scene", help="åpne denne .blend-filen (trengs ikke når Blender startes med filen)")
    p.add_argument("--jobber", required=True)
    p.add_argument("--ut", required=True)
    p.add_argument("--enhet", default="AUTO", choices=("AUTO", "OPTIX", "CUDA", "CPU"))
    p.add_argument("--kun", help="bare jobber som begynner med dette navnet (flere skilles med komma)")
    p.add_argument("--tidsgrense-min", type=float, default=0.0, help="0 er ingen grense")
    p.add_argument("--tving", action="store_true", help="rendre også bilder som finnes fra før")
    p.add_argument("--prove", action="store_true", help="kvart oppløsning og 16 stråler, for å prøve oppsettet")
    return p.parse_args(argv)


def les_json(sti):
    with open(sti, encoding="utf-8") as f:
        return json.load(f)


def skriv_json(sti, data):
    """Skriver til en midlertidig fil og bytter navn, så en avbrutt kjøring ikke etterlater en halv fil."""
    with open(sti + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    os.replace(sti + ".tmp", sti)


def velg_enhet(sc, onske):
    """Slår på alle GPU-er av første type som finnes. Returnerer (type, navn på enhetene)."""
    rekke = {"AUTO": ("OPTIX", "CUDA"), "OPTIX": ("OPTIX",), "CUDA": ("CUDA",), "CPU": ()}[onske]
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
    except KeyError:
        prefs = None
    for typ in rekke if prefs else ():
        try:
            prefs.compute_device_type = typ
        except TypeError:
            continue
        if hasattr(prefs, "refresh_devices"):
            prefs.refresh_devices()
        else:
            prefs.get_devices()
        gpuer = [d for d in prefs.devices if d.type == typ]
        if gpuer:
            for d in prefs.devices:
                d.use = d.type == typ
            sc.cycles.device = "GPU"
            return typ, [d.name for d in gpuer]
    if prefs:
        try:
            prefs.compute_device_type = "NONE"
        except TypeError:
            pass
    sc.cycles.device = "CPU"
    return "CPU", [f"{os.cpu_count()} kjerner"]


def lag_kamera(sc):
    kam = bpy.data.objects.new("mcty_gpu_kamera", bpy.data.cameras.new("mcty_gpu_kamera"))
    kam.data.sensor_fit = "VERTICAL"
    kam.data.clip_start, kam.data.clip_end = 0.3, 30000
    sc.collection.objects.link(kam)
    return kam


def still_kamera(kam, k, pano):
    """k: {'pos': [x, y, z], 'ser_mot': [x, y, z] eller 'retning_grader', 'bildevinkel_grader'}. Meter, x øst, y nord, z opp."""
    pos = Vector(k["pos"])
    kam.location = pos
    if "ser_mot" in k:
        kam.rotation_euler = (Vector(k["ser_mot"]) - pos).to_track_quat("-Z", "Y").to_euler()
    else:
        # vannrett blikk i en himmelretning. For 360-bilder havner denne retningen midt i bildet.
        v = math.radians(k.get("retning_grader", 0.0))
        kam.rotation_euler = Vector((math.sin(v), math.cos(v), 0.0)).to_track_quat("-Z", "Y").to_euler()
    if pano:
        kam.data.type = "PANO"
        if hasattr(kam.data, "panorama_type"):
            kam.data.panorama_type = "EQUIRECTANGULAR"
        else:
            kam.data.cycles.panorama_type = "EQUIRECTANGULAR"
    else:
        kam.data.type = "PERSP"
        kam.data.angle_y = math.radians(k.get("bildevinkel_grader", 38.0))


def sett_innstillinger(sc, j, felles, prove):
    def v(navn, standard=None):
        return j.get(navn, felles.get(navn, standard))

    r, c = sc.render, sc.cycles
    px = v("px", [1600, 900])
    r.resolution_x, r.resolution_y, r.resolution_percentage = int(px[0]), int(px[1]), 25 if prove else 100
    c.samples = 16 if prove else int(v("straler", 128))
    terskel = v("terskel", 0.02)
    c.use_adaptive_sampling = bool(terskel)
    if terskel:
        c.adaptive_threshold = float(terskel)
    c.use_denoising = bool(v("stoyfjerning", True))
    if c.use_denoising:
        try:
            c.denoiser = v("stoyfjerner", "OPENIMAGEDENOISE")
        except TypeError:
            pass
        if hasattr(c, "denoising_use_gpu"):
            c.denoising_use_gpu = c.device == "GPU"
    if v("maks_sprett") is not None:
        c.max_bounces = int(v("maks_sprett"))
    if v("gjennomsiktige_sprett") is not None:
        c.transparent_max_bounces = int(v("gjennomsiktige_sprett"))
    if v("eksponering") is not None:
        sc.view_settings.exposure = float(v("eksponering"))
    fmt = v("format", "PNG")
    r.image_settings.file_format = fmt
    if fmt == "JPEG":
        r.image_settings.quality = int(v("kvalitet", 95))
    r.use_persistent_data = True            # scenen bygges én gang og gjenbrukes mellom bildene
    return {"PNG": ".png", "JPEG": ".jpg", "OPEN_EXR": ".exr"}.get(fmt, ".png")


def bilder_i_jobb(j):
    """Gir (bildenummer eller None, filnavn uten endelse, kameraoppsett eller None) for hvert bilde i jobben."""
    navn, k = j["navn"], j.get("kamera", {})
    if j["type"] in ("still", "360"):
        yield None, navn, k
        return
    fra, til = j["bilder"]
    steg = int(j.get("steg", 1))
    for n in range(int(fra), int(til) + 1, steg):
        per = k.get("per_bilde")
        if per:
            start = int(k.get("forste_bilde", 1))
            yield n, f"{navn}_{n:04d}", per[n - start]
        else:
            yield n, f"{navn}_{n:04d}", None


def main():
    a = argumenter()
    if a.scene:
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.scene))
    sc = bpy.context.scene
    spes = les_json(a.jobber)
    felles = spes.get("felles", {})
    jobber = spes["jobber"]
    if a.kun:
        kun = [s for s in a.kun.split(",") if s]
        jobber = [j for j in jobber if any(j["navn"].startswith(s) for s in kun)]
    os.makedirs(a.ut, exist_ok=True)
    sc.render.engine = "CYCLES"
    typ, enheter = velg_enhet(sc, a.enhet)
    print(f"[mcty] enhet: {typ} {enheter}  Blender {bpy.app.version_string}", flush=True)
    kam = lag_kamera(sc)
    plan = [(j, n, fil, k) for j in jobber for n, fil, k in bilder_i_jobb(j)]
    sti_tider, sti_status = os.path.join(a.ut, "tider.json"), os.path.join(a.ut, "status.json")
    tider = les_json(sti_tider) if os.path.exists(sti_tider) else {}
    grense = a.tidsgrense_min * 60.0
    ferdig = hoppet = 0
    siste = 0.0
    kode = 0

    def skriv_status(tilstand, na=""):
        skriv_json(sti_status, {
            "tilstand": tilstand, "enhet": typ, "enheter": enheter, "bilder_totalt": len(plan),
            "ferdig_na": ferdig, "fantes_fra_for": hoppet, "igjen": len(plan) - ferdig - hoppet,
            "holder_pa_med": na, "siste_bilde_s": round(siste, 1), "brukt_s": round(time.time() - START, 1),
            "tidsgrense_s": grense, "oppdatert": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})

    skriv_status("starter")
    for j, n, fil, k in plan:
        mappe = os.path.join(a.ut, j["navn"])
        os.makedirs(mappe, exist_ok=True)
        ende = sett_innstillinger(sc, j, felles, a.prove)
        mal = os.path.join(mappe, fil + ende)
        if os.path.exists(mal) and os.path.getsize(mal) > 0 and not a.tving:
            hoppet += 1
            continue
        brukt = time.time() - START
        if grense and brukt + max(siste * 1.25, 20.0) > grense:
            print(f"[mcty] tidsgrensen på {a.tidsgrense_min:g} min nås før neste bilde er ferdig. Stopper.", flush=True)
            kode = 3
            break
        oppsett = j.get("kamera", {})
        if "objekt" in oppsett:
            sc.camera = bpy.data.objects[oppsett["objekt"]]      # kamera som ligger i scenen, med sin animasjon
        elif k:
            still_kamera(kam, k, j["type"] == "360")
            sc.camera = kam
        elif sc.camera is None:
            raise RuntimeError(f"jobben {j['navn']} har ikke kamera, og scenen har ikke noe aktivt kamera")
        if n is not None:
            sc.frame_set(n)
        skriv_status("rendrer", fil)
        sc.render.filepath = os.path.join(mappe, fil + ".del")     # skrives ferdig før den får riktig navn
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        siste = time.time() - t0
        os.replace(sc.render.filepath + ende, mal)
        ferdig += 1
        tider[fil] = {"sekunder": round(siste, 1), "enhet": typ, "enheter": enheter,
                      "px": [sc.render.resolution_x, sc.render.resolution_y], "prosent": sc.render.resolution_percentage,
                      "straler": sc.cycles.samples, "type": j["type"]}
        skriv_json(sti_tider, tider)
        print(f"[mcty] rendret {fil}{ende} på {siste:.1f} s ({ferdig + hoppet} av {len(plan)})", flush=True)
    skriv_status("ferdig" if kode == 0 else "stoppet av tidsgrensen")
    print(f"[mcty] {'ferdig' if kode == 0 else 'stoppet'}: {ferdig} rendret, {hoppet} fantes, "
          f"{len(plan) - ferdig - hoppet} igjen, {time.time() - START:.0f} s", flush=True)
    return kode


if __name__ == "__main__":
    try:
        kode = main()
    except Exception:
        import traceback
        traceback.print_exc()
        kode = 1
    sys.stdout.flush()
    # Blender bryr seg ikke om returverdien fra et skript: avslutt selv med riktig kode
    os._exit(kode)
