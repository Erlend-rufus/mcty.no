#!/usr/bin/env python3
"""Bygger den kanoniske Blender-scenen for Geitevikja og lagrer den som .blend.

    python3 docs/3d-geitevikja/tools/scene/bygg_scene.py [--ressurser <mappe>] [--ut <fil.blend>] [--nabobygg <fil.glb>]

Alt hentes fra de samme kildene som webviseren: data/geitevikja.modell.json (hus, murer, tomteterreng, kameraer),
Kartverkets høydedata i docs/3d-geitevikja/data/ og trærne i docs/3d-geitevikja/data/traer.json. Materialer, trær og
bunnvegetasjon kommer fra ressursbiblioteket (Fase B) og noen ekstra CC0-ressurser (hent_ekstra.py).
Grensesnittet er beskrevet i docs/3d-geitevikja/FASE-C-scene.md.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
import numpy as np

import felles
from felles import ROT, modell, samling
import hus as H
import omgivelser as O
import terreng as T
import vegetasjon as V

RESSURSER = "/home/user/mcty-ressurser"
EKSPONERING = -2.3      # blendertrinn. Himmelen er fysisk, så bildet må mørknes som i et kamera


def finn_nabobygg(ressurser, glb=None):
    """Finner den fulle nabobyggfilen (ikke Draco), dataene og importmodulen fra bygg_nabobygg.py og blender_nabobygg.py.
    Returnerer (None, None, None) når noe mangler, og da brukes volumene fra fase 7."""
    import importlib
    glb = glb or os.path.join(ressurser, "nabobygg", "nabobygg.glb")
    if not os.path.exists(glb):
        return None, None, None
    data = next((p for p in (os.path.join(felles.DATA, "nabobygg.json"), os.path.join(os.path.dirname(glb), "nabobygg.json")) if os.path.exists(p)), None)
    for mappe in (felles.VERKTOY, os.path.dirname(glb)):
        if os.path.exists(os.path.join(mappe, "blender_nabobygg.py")):
            if mappe not in sys.path:
                sys.path.append(mappe)
            return (glb, data, importlib.import_module("blender_nabobygg")) if data else (None, None, None)
    return None, None, None


def render_oppsett(sc):
    """Faste innstillinger. Kvalitetsnivåene settes av render_scene.py."""
    r = sc.render
    r.engine = "CYCLES"
    c = sc.cycles
    c.device = "CPU"
    c.samples = 96
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.02
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    c.max_bounces = 8
    c.diffuse_bounces = 3
    c.glossy_bounces = 4
    c.transmission_bounces = 8
    c.transparent_max_bounces = 32
    c.volume_bounces = 0
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.sample_clamp_indirect = 8.0
    c.dicing_rate = 1.5
    c.offscreen_dicing_scale = 6.0
    c.max_subdivisions = 10
    c.filter_width = 1.5
    r.use_persistent_data = False
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1600, 900, 100
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.film_transparent = False
    r.compositor_device = "CPU"              # maskinen har ingen GPU, og kompositoren velger ellers GPU
    r.threads_mode = "FIXED"
    r.threads = os.cpu_count() or 4
    vs = sc.view_settings
    vs.view_transform = "AgX"
    vs.look = "AgX - Medium High Contrast"
    vs.exposure = EKSPONERING
    sc["mcty_eksponering"] = EKSPONERING
    vs.gamma = 1.0
    sc.unit_settings.system = "METRIC"


def bygg(ressurser=RESSURSER, ut=None, nabobygg_glb=None, soltid=O.SOLTID, lagre=True):
    t0 = time.time()
    logg = {"tider_s": {}}

    def steg(navn, t):
        logg["tider_s"][navn] = round(time.time() - t, 1)
        print(f"[bygg_scene] {navn}: {logg['tider_s'][navn]} s", flush=True)

    ut = ut or os.path.join(ressurser, "scene", "geitevikja.blend")
    # Kartene og loggen hører til én bestemt blend-fil (scenen peker på kartene med sti). En scene som lagres
    # under et annet navn, får derfor sin egen kartmappe og logg, så en eldre scene ved siden av ikke endres.
    stamme = os.path.splitext(os.path.basename(ut))[0]
    egen = stamme != "geitevikja"
    kartmappe = os.path.join(os.path.dirname(ut), "kart-" + stamme if egen else "kart")
    loggfil = os.path.join(os.path.dirname(ut), stamme + ".json" if egen else "scene.json")
    os.makedirs(os.path.dirname(ut), exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = "Geitevikja"
    mod = modell()
    for navn in ("hus", "interior", "terreng", "sjo", "traer", "bunnvegetasjon", "nabobygg", "kameraer", "lys", "bibliotek"):
        samling(navn)

    # ---- felt og kart
    t = time.time()
    felt = T.Felt(mod)
    # nabobygg: målte takformer fra bygg_nabobygg.py når den fulle filen finnes, ellers volumene fra fase 7
    nabo_glb, nabo_json, nabo_modul = finn_nabobygg(ressurser, nabobygg_glb)
    nabo = O.les_nabobygg_takform(nabo_json, mod) if nabo_glb else O.les_nabobygg(mod)
    ox, oy = mod["modellorigo"]["utm"]
    murlinjer = [np.array(k["punkter"], float)[:, :2] - [ox, oy] for k in mod["tomt"]["murlinjer"]]
    logg["terrengandeler"] = felt.lag_kart(kartmappe, nabo, H.husflater(mod), murlinjer)
    steg("kart", t)

    # ---- materialer
    t = time.time()
    mats = H.husmaterialer(mod, ressurser)
    mats.update({"terreng": T.mat_terreng(felt, kartmappe, ressurser), "fjernterreng": T.mat_fjernterreng(ressurser),
                 "plata": T.mat_grus(ressurser), "sjo": T.mat_sjo(felt, kartmappe),
                 "nabovegg": O.mat_nabovegg(), "nabotak": O.mat_nabotak()})
    steg("materialer", t)

    # ---- hus, murer, interiør
    t = time.time()
    husobj = H.bygg_hus(mod, mats)
    H.bygg_murer(mod, mats)
    H.bygg_interior(mod, mats)
    midt = O.bebyggelsens_midte([o for o in husobj if not o.get("mcty_illustrasjon")])
    logg["bebyggelsens_midte"] = [round(v, 3) for v in midt]
    steg("hus", t)

    # ---- terreng, sjø, nabobygg
    t = time.time()
    naer, tomt, plata, fjern = T.bygg_terreng(felt, mats)
    T.bygg_sjo(mats["sjo"])
    if nabo_glb:
        nb = nabo_modul.importer(nabo_glb, os.path.join(ressurser, "materialer", "mcty"))
        for o in nb:
            o["mcty_kilde"] = "Kartverket NHM DOM 1 m: fotavtrykk, høyder og takform (bygg_nabobygg.py). Farge og vinduer er illustrasjon"
        O.demp_nabobygg()
        logg["nabobygg"] = {"kilde": nabo_glb, "data": nabo_json, "antall": len(nb)}
    else:
        nb = O.bygg_nabobygg(nabo, mats)
        logg["nabobygg"] = {"kilde": "docs/3d-geitevikja/data/omgivelser-volumer.json", "antall": len(nb)}
    steg("terreng", t)

    # ---- vegetasjon
    t = time.time()
    arter = V.hent_bibliotek(ressurser)
    V.lag_gress(np.random.default_rng(felles.FRO + 4))
    steiner = V.hent_steiner(ressurser)
    logg["bibliotek"] = {a: [o.name for o in ol] for a, ol in arter.items()}
    logg["bibliotek"]["stein"] = [o.name for o in steiner]
    logg["traer"] = V.plasser_traer(felt, arter, nabo)
    V.bygg_bunnvegetasjon(felt, kartmappe, [naer, tomt])
    bpy.data.collections["bibliotek"].hide_render = True
    bpy.data.collections["bibliotek"].hide_viewport = True
    steg("vegetasjon", t)

    # ---- lys, kameraer, etterbehandling
    t = time.time()
    sol = O.sol_for(mod, soltid)
    logg["sol"] = sol
    O.bygg_verden(sc, sol)
    logg["dis_i_materialer"] = O.legg_dis_i_materialer()
    O.mal_himmel(sc)
    kameraer = O.bygg_kameraer(mod, midt)
    sc.camera = bpy.data.objects["film.fra-sjosiden"]
    logg["kameraer"] = [k.name for k in kameraer]
    render_oppsett(sc)
    O.bygg_kompositor(sc, sol)
    sc["mcty_soltid_standard"] = sol["tidspunkt"]       # scenens soltid. Kameraer kan ha sin egen (mcty_soltid)
    sc["mcty_bygget"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    sc["mcty_ressurser"] = ressurser
    steg("lys og kameraer", t)

    logg["objekter"] = {s.name: len(s.all_objects) for s in sc.collection.children}
    logg["samlet_s"] = round(time.time() - t0, 1)
    if lagre:
        bpy.ops.wm.save_as_mainfile(filepath=ut)
        logg["fil"] = ut
        logg["fil_mb"] = round(os.path.getsize(ut) / 1e6, 1)
        with open(loggfil, "w", encoding="utf-8") as f:
            json.dump(logg, f, ensure_ascii=False, indent=1)
    print(json.dumps(logg, ensure_ascii=False, indent=1))
    return logg


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ressurser", default=RESSURSER)
    ap.add_argument("--ut")
    ap.add_argument("--nabobygg", help="GLB med nabobygg med målte takformer, uten Draco. Standard: <ressurser>/nabobygg/nabobygg.glb hvis den finnes")
    ap.add_argument("--soltid", default=O.SOLTID, help="tidspunkt for solas plass, ISO 8601 med tidssone")
    a = ap.parse_args()
    bygg(a.ressurser, a.ut, a.nabobygg, a.soltid)


if __name__ == "__main__":
    main()
