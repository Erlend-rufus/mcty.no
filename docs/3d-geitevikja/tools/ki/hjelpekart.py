#!/usr/bin/env python3
"""Hjelpekart fra samme kamera som Cycles-renderingen: dybde, normaler, klasser og masker.

Kartene er fasiten i KI-kontrollen (kontroll.py) og maskene i låsingen (sett_sammen.py).
De rendres med én stråle per piksel og uten lyssprett, så de koster sekunder, ikke minutter.
Med --render rendres også selve bildet i full kvalitet. Det tar flere minutter og SKAL
kjøres under  flock /home/user/mcty-ressurser/render.lock.

    python3 hjelpekart.py --blend scene.blend --ut /tmp/kart \
        --kamera fra-sjosiden=film:fra-sjosiden --kamera fugl=viser:fugl \
        --kamera pano-terrasse=viser:hus-ovre-a-terrasse:pano

Kamera angis som navn=kilde:id[:pano]. Kilde er film (film.stills i modelldataene),
viser (viser.utsiktspunkt) eller objekt (et kameraobjekt i .blend-fila). Med :pano
rendres et likesidet 360-bilde (2:1) fra kameraets posisjon.

Klassene bestemmes av samling i den kanoniske scenen (FASE-C-scene.md: hus, murer, interior,
nabobygg, traer, bunnvegetasjon, terreng, sjo) og av objektnavn i testscenen fra fase B, se
KLASSER. Trær får i tillegg et løpenummer (kratt får ikke det), og stamme og krone skilles på
materialnavn (bark_*, kvist_*).

Den kanoniske scenen rendres med hovedscenens eget renderskript, så lys, dis og
bunnvegetasjon blir som i leveransen, og kartene lages i samme kjøring med samme strøing:

    flock /home/user/mcty-ressurser/render.lock python3 hjelpekart.py \
        --blend /home/user/mcty-ressurser/scene/geitevikja.blend --ut /tmp/kart --render \
        --render-modul docs/3d-geitevikja/tools/scene --kvalitet middels \
        --kamera fra-sjosiden=objekt:film.fra-sjosiden
"""
import argparse
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HER = os.path.dirname(os.path.abspath(__file__))
ROT = os.path.abspath(os.path.join(HER, "..", "..", "..", ".."))

# id, navn, farge i klassekartet, regel på objektnavn
KLASSER = [
    (0, "himmel", (150, 190, 235), None),
    (1, "hus", (230, 60, 50), lambda n: n.startswith("hus-")),
    (2, "mur", (240, 150, 40), lambda n: n.startswith("murer")),
    (3, "nabobygg", (200, 60, 200), lambda n: "nabobygg" in n),
    (4, "tre", (30, 120, 40), lambda n: n.startswith("tre_")),
    (5, "tue", (120, 170, 80), lambda n: n.startswith("tue_")),
    (6, "terreng", (150, 130, 100), lambda n: "__terreng__" in n or "__fjernterreng__" in n),
    (7, "plata", (110, 110, 110), lambda n: "__plata__" in n),
    (8, "sjo", (40, 80, 170), lambda n: "__sjo__" in n),
    (9, "annet", (90, 90, 90), None),              # geometri uten klasse. Måles ikke, låses ikke
]
KLASSE_ID = {k[1]: k[0] for k in KLASSER}
STAMME, KRONE = 1, 2
TRINN = 3000      # pass_index er 16 bit (maks 32767): klasse * TRINN + løpenummer


def klasse_for(navn):
    for kid, _, _, regel in KLASSER:
        if regel and regel(navn):
            return kid
    return None


def er_kanonisk():
    return "kameraer" in bpy.data.collections and "traer" in bpy.data.collections


def kanoniske_klasser():
    """Objektnavn -> klasse etter samling i den kanoniske scenen. Senere linjer overstyrer tidligere."""
    ut = {}
    # bunnvegetasjonen er strødd med geometrinoder, og det strødde får pass_index fra kildeobjektene i bibliotek
    for samling, klasse in (("bibliotek", "tue"), ("hus", "hus"), ("interior", "hus"), ("murer", "mur"), ("nabobygg", "nabobygg"),
                            ("traer", "tre"), ("bunnvegetasjon", "tue"), ("terreng", "terreng"), ("sjo", "sjo")):
        s = bpy.data.collections.get(samling)
        for o in (s.all_objects if s else ()):
            ut[o.name] = KLASSE_ID[klasse]
    if "plata" in ut:
        ut["plata"] = KLASSE_ID["plata"]
    return ut


def still_pano(kam):
    """Likesidet 360-kamera: vannrett, med samme kompassretning som kameraet hadde (midt i bildet)."""
    fram = kam.matrix_world.to_3x3() @ Vector((0, 0, -1))
    kam.rotation_euler = (math.pi / 2, 0.0, math.atan2(-fram.x, fram.y))
    kam.data.type = "PANO"
    try:
        kam.data.panorama_type = "EQUIRECTANGULAR"
    except AttributeError:
        kam.data.cycles.panorama_type = "EQUIRECTANGULAR"


def oppstilling(modell, nett, spes):
    """Posisjon, mål og bildevinkel for et kamera i modelldataene. Samme regning som render_film.py og testscene.py."""
    origo = modell["modellorigo"]
    film = modell["film"]
    kilde, kid = spes[0], spes[1]
    if kilde == "film":
        u = next(s for s in film["stills"] if s["id"] == kid)
    elif kilde == "viser":
        u = next(s for s in modell["viser"]["utsiktspunkt"] if s["id"] == kid)
    else:
        raise SystemExit(f"ukjent kamerakilde: {kilde}")
    hjorner = [o.matrix_world @ Vector(c) for o in nett if o.name.startswith("hus-") for c in o.bound_box]
    midt = Vector([(min(h[i] for h in hjorner) + max(h[i] for h in hjorner)) / 2 for i in range(3)])

    def fra_bygg(bygg_id, mm):
        tb = next(b for b in modell["tomt"]["bygg"] if b["id"] == bygg_id)
        hb = next(b for b in modell["bygg"] if b["id"] == bygg_id)
        x, y, z = (v / 1000 for v in mm)
        e = tb["origo_utm"][0] + x * tb["x_retning"][0] + y * tb["y_retning"][0]
        n = tb["origo_utm"][1] + x * tb["x_retning"][1] + y * tb["y_retning"][1]
        return Vector((e - origo["utm"][0], n - origo["utm"][1], hb["gulv_kote"] + z - origo["kote"]))

    if u.get("type") == "bygg":
        pos, maal = fra_bygg(u["bygg"], u["lokal_mm"]), fra_bygg(u["bygg"], u["ser_mot_lokal_mm"])
    else:
        v = math.radians(u["retning_grader"])
        pos = Vector((midt.x + u["avstand_m"] * math.sin(v), midt.y + u["avstand_m"] * math.cos(v), u["kote"] - origo["kote"]))
        maal = midt.copy()
        if "ser_mot_kote" in u:
            maal.z = u["ser_mot_kote"] - origo["kote"]
    vinkel = u.get("bildevinkel_grader", u.get("synsfelt_grader", film["bildevinkel_grader"]))
    return pos, maal, vinkel


def les_exr(sti):
    import OpenEXR
    ut = {}
    with OpenEXR.File(sti) as f:
        for del_ in f.parts:                       # Blender 5 skriver hvert pass som egen del
            for navn, k in del_.channels.items():
                ut[navn] = np.asarray(k.pixels)
    return ut


def finn(kan, *deler):
    """Finner en kanal uansett hvordan Blender har satt sammen lagnavnet."""
    for navn, v in kan.items():
        if all(d in navn for d in deler):
            return v
    raise KeyError(f"{deler} finnes ikke blant {sorted(kan)}")


def blokk(a, s, funksjon):
    h, w = a.shape[0] // s, a.shape[1] // s
    return funksjon(a[:h * s, :w * s].reshape(h, s, w, s, *a.shape[2:]), axis=(1, 3))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--blend", required=True)
    p.add_argument("--modell", default=os.path.join(ROT, "data/geitevikja.modell.json"))
    p.add_argument("--kamera", action="append", required=True, help="navn=kilde:id[:pano]")
    p.add_argument("--ut", required=True)
    p.add_argument("--px", default="1600x900")
    p.add_argument("--pano-px", default="2048x1024")
    p.add_argument("--skala", type=int, default=2, help="kartene rendres så mange ganger større, for myke maskekanter")
    p.add_argument("--render", action="store_true", help="render også selve bildet (kjør under flock)")
    p.add_argument("--straler", type=int, default=128)
    p.add_argument("--render-modul", help="mappen med hovedscenens render_scene.py; brukes til selve bildet i den kanoniske scenen")
    p.add_argument("--kvalitet", default="middels", help="kvalitetsnivå i render_scene.py (prove, middels, full)")
    p.add_argument("--uten-kart", action="store_true")
    a = p.parse_args()
    os.makedirs(a.ut, exist_ok=True)
    modell = json.load(open(a.modell))

    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.blend))
    sc = bpy.context.scene
    nett = [o for o in bpy.data.objects if o.type == "MESH"]      # også kildeobjekter som ikke ligger i scenen
    r = sc.render

    # ---- klasser og løpenummer
    kanonisk = er_kanonisk()
    klasse_av = kanoniske_klasser() if kanonisk else {o.name: klasse_for(o.name) for o in nett}
    teller = {}
    for o in nett:
        kid = klasse_av.get(o.name)
        if kid is None:
            o.pass_index = 0
            continue
        # løpenummer bare for trær; kratt (mcty_type -1 i den kanoniske scenen) kontrolleres som klasse, ikke enkeltvis
        nr = 0
        if kid == KLASSE_ID["tre"] and int(o.get("mcty_type", 0)) >= 0:
            teller[kid] = teller.get(kid, 0) + 1
            nr = teller[kid]
        o.pass_index = kid * TRINN + min(nr, TRINN - 1)
    for m in bpy.data.materials:
        try:
            m.pass_index = STAMME if m.name.startswith("bark_") else (KRONE if m.name.startswith("kvist_") else 0)
        except Exception:
            pass

    for kspes in a.kamera:
        navn, spes = kspes.split("=", 1)
        spes = spes.split(":")
        pano = spes[-1] == "pano"
        for_kam = None
        if spes[0] == "objekt":
            kam = sc.objects[spes[1]]
            for_kam = (kam.data.type, kam.rotation_euler.copy())
        else:
            kam = sc.objects.get("ki_kamera") or bpy.data.objects.new("ki_kamera", bpy.data.cameras.new("ki_kamera"))
            if kam.name not in sc.collection.objects:
                sc.collection.objects.link(kam)
            pos, maal, vinkel = oppstilling(modell, nett, spes)
            kam.location = pos
            kam.data.clip_start, kam.data.clip_end = 0.1 if pano else 0.3, 30000
            if pano:
                d = maal - pos
                kam.rotation_euler = (math.pi / 2, 0, math.atan2(-d.x, d.y))    # vannrett, midten av bildet ser mot målet
            else:
                kam.rotation_euler = (maal - pos).to_track_quat("-Z", "Y").to_euler()
                kam.data.type = "PERSP"
                kam.data.sensor_fit = "VERTICAL"
                kam.data.angle_y = math.radians(vinkel)
        if pano and not (a.render and a.render_modul):
            still_pano(kam)
        sc.camera = kam
        bx, by = (int(v) for v in (a.pano_px if pano else a.px).split("x"))
        info = {"navn": navn, "kamera": kspes, "px": [bx, by], "pano": pano,
                "posisjon": [round(v, 3) for v in kam.location], "rotasjon": [round(v, 5) for v in kam.rotation_euler]}

        if a.render and a.render_modul:
            # hovedscenens renderskript setter eksponering, dis, underdeling og strøing av bunnvegetasjon,
            # og lar kamera, oppløsning og strøing stå, så kartene under får samme geometri
            if a.render_modul not in sys.path:
                sys.path.insert(0, os.path.abspath(a.render_modul))
            import render_scene
            info["render_s"] = render_scene.render(kam.name, px=(bx, by), kvalitet=a.kvalitet, ut=os.path.join(a.ut, navn + ".png"),
                                                   panorama=pano, blend=os.path.abspath(a.blend))
            info["kvalitet"] = a.kvalitet
            if pano:
                still_pano(kam)
        elif a.render_modul:
            # bare kart: sett samme strøing og underdeling som renderskriptet ville brukt, så kartene passer til bildet
            if a.render_modul not in sys.path:
                sys.path.insert(0, os.path.abspath(a.render_modul))
            import render_scene
            q = render_scene.KVALITET[a.kvalitet]
            kjegle = 180.0 if pano else min(180.0, math.degrees(math.atan(math.hypot(bx, by) / by * math.tan(kam.data.angle_y / 2))) + 10.0)
            render_scene._stro(kjegle, q["tetthet"], q["rekkevidde"])
            sc.cycles.dicing_rate = q["dicing"]
        if a.render and not a.render_modul:
            import time
            r.resolution_x, r.resolution_y, r.resolution_percentage = bx, by, 100
            sc.cycles.samples = a.straler
            r.image_settings.file_format = "PNG"
            r.filepath = os.path.join(a.ut, navn)
            t0 = time.time()
            bpy.ops.render.render(write_still=True)
            info["render_s"] = round(time.time() - t0, 1)
            info["straler"] = a.straler
            print("rendret", navn, info["render_s"], "s", flush=True)

        if not a.uten_kart:
            lagre = dict(samples=sc.cycles.samples, adaptive=sc.cycles.use_adaptive_sampling, denoise=sc.cycles.use_denoising,
                         bounces=sc.cycles.max_bounces, persist=r.use_persistent_data, komp=r.use_compositing)
            r.use_compositing = False
            vl = sc.view_layers[0]
            vl.use_pass_z = vl.use_pass_normal = vl.use_pass_object_index = vl.use_pass_material_index = True
            vl.pass_alpha_threshold = 0.5
            # glassrekkverket skal med i husmasken: tett materiale i kartrenderingen
            byttet = []
            tett = bpy.data.materials.new("ki_tett")
            for o in nett:
                for i, m in enumerate(o.data.materials):
                    if m and "rekkverk" in m.name:
                        byttet.append((o, i, m))
                        o.data.materials[i] = tett
            s = a.skala
            r.resolution_x, r.resolution_y, r.resolution_percentage = bx * s, by * s, 100
            sc.cycles.samples, sc.cycles.use_adaptive_sampling, sc.cycles.use_denoising = 1, False, False
            sc.cycles.max_bounces = 0
            try:
                r.image_settings.media_type = "MULTI_LAYER_IMAGE"
            except Exception:
                pass
            r.image_settings.file_format = "OPEN_EXR_MULTILAYER"
            r.image_settings.color_depth = "32"
            exr = os.path.join(a.ut, navn + "-kart.exr")
            r.filepath = exr
            bpy.ops.render.render(write_still=True)
            for o, i, m in byttet:
                o.data.materials[i] = m
            bpy.data.materials.remove(tett)
            try:
                r.image_settings.media_type = "IMAGE"
            except Exception:
                pass
            r.image_settings.file_format = "PNG"
            sc.cycles.samples, sc.cycles.use_adaptive_sampling, sc.cycles.use_denoising = lagre["samples"], lagre["adaptive"], lagre["denoise"]
            sc.cycles.max_bounces = lagre["bounces"]
            r.use_compositing = lagre["komp"]

            kan = les_exr(exr)
            idx = np.rint(finn(kan, "Object Index")).astype(np.int32)
            mat = np.rint(finn(kan, "Material Index")).astype(np.int32)
            z = finn(kan, "Depth")
            nrm = np.stack([finn(kan, "Normal.X"), finn(kan, "Normal.Y"), finn(kan, "Normal.Z")], -1)
            klasse = (idx // TRINN).astype(np.uint8)
            instans = (idx % TRINN).astype(np.uint16)
            himmel = (idx == 0) & (z > 1e9)
            klasse[himmel] = 0
            klasse[(idx == 0) & ~himmel] = KLASSE_ID["annet"]
            del_ = np.zeros_like(klasse)
            del_[(klasse == KLASSE_ID["tre"]) & (mat == STAMME)] = STAMME
            del_[(klasse == KLASSE_ID["tre"]) & (mat == KRONE)] = KRONE
            dyp = np.where(himmel, np.inf, z).astype(np.float32)
            np.savez_compressed(os.path.join(a.ut, navn + "-kart.npz"), klasse=klasse, instans=instans, tredel=del_,
                                dybde=dyp, normal=nrm.astype(np.float16), skala=s,
                                klassenavn=np.array([k[1] for k in KLASSER]))
            os.remove(exr)

            from PIL import Image
            # dekningsmasker i bildets oppløsning (0..255), myke kanter fra overrenderingen
            def dekning(m):
                return (blokk(m.astype(np.float32), s, np.mean) * 255).round().astype(np.uint8)
            for mnavn, m in {
                "hus": (klasse == 1) | (klasse == 2), "nabo": klasse == 3, "tre": klasse == 4, "stamme": del_ == STAMME,
                "tue": klasse == 5, "terreng": (klasse == 6) | (klasse == 7) | (klasse == 5), "sjo": klasse == 8, "himmel": klasse == 0,
            }.items():
                Image.fromarray(dekning(m)).save(os.path.join(a.ut, f"{navn}-maske-{mnavn}.png"))
            farger = np.array([k[2] for k in KLASSER], np.uint8)
            kf = farger[klasse].astype(np.float32)
            kf[del_ == STAMME] = (110, 70, 30)
            Image.fromarray(blokk(kf, s, np.mean).round().astype(np.uint8)).save(os.path.join(a.ut, navn + "-klasser.png"))
            # dybdekart til KI-referanse: nært er lyst, logaritmisk, himmel svart
            endelig = np.isfinite(dyp)
            d = np.where(endelig, dyp, np.nan)
            naer, fjern = np.nanpercentile(d, 0.5), np.nanpercentile(d, 99.5)
            dl = 1 - (np.log(np.clip(d, naer, fjern)) - math.log(naer)) / (math.log(fjern) - math.log(naer))
            dl = np.where(endelig, 0.08 + 0.92 * dl, 0)
            Image.fromarray((blokk(dl.astype(np.float32), s, np.mean) * 255).round().astype(np.uint8)).save(os.path.join(a.ut, navn + "-dybde.png"))
            nf = np.where(endelig[..., None], nrm * 0.5 + 0.5, 0.5).astype(np.float32)
            Image.fromarray((blokk(nf, s, np.mean) * 255).round().astype(np.uint8)).save(os.path.join(a.ut, navn + "-normal.png"))
            info["klasser_andel"] = {k[1]: round(float((klasse == k[0]).mean()), 4) for k in KLASSER}
            info["traer_i_bildet"] = int(len(np.unique(instans[klasse == 4])))
            info["dybde_m"] = [round(float(naer), 1), round(float(fjern), 1)]
            print("kart", navn, info["klasser_andel"], flush=True)
        if for_kam:
            kam.data.type, kam.rotation_euler = for_kam
        json.dump(info, open(os.path.join(a.ut, navn + "-kamera.json"), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
