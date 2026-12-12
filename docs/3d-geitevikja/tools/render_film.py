#!/usr/bin/env python3
"""
Stillbilder og gjennomflyging av Geitevikja, rendret i Blender (Cycles) fra de samme
GLB-filene som webviseren bruker. Kameraer, dato og klokkeslett leses fra seksjonen
"film" i modelldataene. Solretningen regnes ut for tomtas posisjon.

Bruk:
    pip install bpy pyproj pillow numpy scipy trimesh mapbox_earcut
    python3 bygg_modell.py ../../../data/geitevikja.modell.json -o raa.glb --interior inne.glb
    python3 render_film.py ../../../data/geitevikja.modell.json raa.glb inne.glb <ut-mappe> [--bare stills|film] [--prove]

Skriver <ut-mappe>/stills/<id>.png og <ut-mappe>/film/0001.png og utover. Merkingen
«Illustrasjon» og komprimeringen gjøres etterpå med etterarbeid.py.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import bpy
from mathutils import Vector
from pyproj import Transformer


def solposisjon(lat: float, lon: float, tid_utc: datetime) -> tuple[float, float]:
    """Asimut (grader fra nord, med klokka) og høyde over horisonten. NOAA-formlene."""
    dag = tid_utc.timetuple().tm_yday
    time = tid_utc.hour + tid_utc.minute / 60
    g = 2 * math.pi / 365 * (dag - 1 + (time - 12) / 24)
    tidsjevning = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                            - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    dekl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    soltid = time * 60 + tidsjevning + 4 * lon
    timevinkel = math.radians(soltid / 4 - 180)
    b = math.radians(lat)
    cos_z = math.sin(b) * math.sin(dekl) + math.cos(b) * math.cos(dekl) * math.cos(timevinkel)
    z = math.acos(max(-1, min(1, cos_z)))
    asimut = math.degrees(math.atan2(math.sin(timevinkel),
                                     math.cos(timevinkel) * math.sin(b) - math.tan(dekl) * math.cos(b))) + 180
    return asimut % 360, 90 - math.degrees(z)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("modell", type=Path)
    ap.add_argument("glb", type=Path)
    ap.add_argument("interior", type=Path)
    ap.add_argument("ut", type=Path)
    ap.add_argument("--bare", choices=["stills", "film"])
    ap.add_argument("--prove", action="store_true", help="få stråler og hvert 48. bilde, for å se på utsnittene")
    ap.add_argument("--kun", help="bare stillbilder der id-en begynner slik")
    ap.add_argument("--maske", action="store_true", help="hvit maske av alt bygget, svart terreng, til sammensetting etter bildebearbeiding")
    ap.add_argument("--omgivelser", type=Path, help="høydedata rundt tomta (hent_hoyde.py). Gir terreng og havflate i stedet for en nøytral flate")
    ap.add_argument("--fra", type=int, default=1)
    ap.add_argument("--til", type=int, default=0)
    a = ap.parse_args()
    modell = json.loads(a.modell.read_text(encoding="utf-8"))
    film = modell["film"]
    origo = modell["modellorigo"]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    for sti in (a.glb, a.interior):
        bpy.ops.import_scene.gltf(filepath=str(sti))
    sc = bpy.context.scene
    nett = [o for o in sc.objects if o.type == "MESH"]
    for o in nett:
        # Navnene er <objekt>__<gruppe>__<materiale>__<del>, som i webviseren.
        d = o.name.split("__")
        o["objekt"], o["gruppe"] = d[0], d[1] if len(d) > 1 else "ute"
        for m in o.data.materials:
            if m and m.name.startswith(("glass", "rekkverk")):
                bsdf = m.node_tree.nodes.get("Principled BSDF")
                if bsdf:
                    bsdf.inputs["Roughness"].default_value = 0.05
                    if m.name.startswith("glass"):   # lysere glass enn i webviseren, så sola når inn i rommene
                        bsdf.inputs["Alpha"].default_value = film["glass_alfa"]

    # GLB: x øst, y opp, z sør. Blender etter import: x øst, y nord, z opp.
    def fra_utm(e, n, kote):
        return Vector((e - origo["utm"][0], n - origo["utm"][1], kote - origo["kote"]))

    def fra_bygg(bygg_id, mm):
        tb = next(b for b in modell["tomt"]["bygg"] if b["id"] == bygg_id)
        hb = next(b for b in modell["bygg"] if b["id"] == bygg_id)
        x, y, z = (v / 1000 for v in mm)
        return fra_utm(tb["origo_utm"][0] + x * tb["x_retning"][0] + y * tb["y_retning"][0],
                       tb["origo_utm"][1] + x * tb["x_retning"][1] + y * tb["y_retning"][1], hb["gulv_kote"] + z)

    hjørner = [o.matrix_world @ Vector(c) for o in nett if o["gruppe"] != "ute" for c in o.bound_box]
    midt = Vector([(min(h[i] for h in hjørner) + max(h[i] for h in hjørner)) / 2 for i in range(3)])

    def oppstilling(u):
        if u.get("type") == "bygg":
            return fra_bygg(u["bygg"], u["lokal_mm"]), fra_bygg(u["bygg"], u["ser_mot_lokal_mm"])
        v = math.radians(u["retning_grader"])
        pos = Vector((midt.x + u["avstand_m"] * math.sin(v), midt.y + u["avstand_m"] * math.cos(v), u["kote"] - origo["kote"]))
        mål = midt.copy()
        if "ser_mot_kote" in u:
            mål.z = u["ser_mot_kote"] - origo["kote"]
        return pos, mål

    # Sol og himmel for tomtas posisjon
    lon, lat = Transformer.from_crs(modell["tomt"]["koordinatsystem"], "EPSG:4326", always_xy=True).transform(*origo["utm"])
    lokal = datetime.fromisoformat(film["sol"]["tidspunkt"])
    utc = (lokal - timedelta(hours=film["sol"]["utc_forskyvning_timer"])).replace(tzinfo=timezone.utc)
    asimut, høyde = solposisjon(lat, lon, utc)
    print(f"Sol: {lat:.3f} N, {lon:.3f} Ø, {lokal:%d.%m.%Y %H:%M}: asimut {asimut:.1f}, høyde {høyde:.1f}")
    til_sol = Vector((math.sin(math.radians(asimut)) * math.cos(math.radians(høyde)),
                      math.cos(math.radians(asimut)) * math.cos(math.radians(høyde)), math.sin(math.radians(høyde))))
    sol = bpy.data.objects.new("sol", bpy.data.lights.new("sol", "SUN"))
    sol.data.energy = film["sol"]["styrke"]
    sol.data.angle = math.radians(0.53)
    sol.rotation_euler = (-til_sol).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(sol)
    verden = bpy.data.worlds.new("himmel")
    verden.use_nodes = True
    bg = verden.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.62, 0.74, 0.92, 1)
    bg.inputs["Strength"].default_value = film["sol"]["himmel_styrke"]
    sc.world = verden

    def enkelt(navn, farge, ruhet):
        m = bpy.data.materials.new(navn)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*farge, 1)
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = ruhet
        return m

    omgivelser = []          # alt som ikke er bygget og ikke er modellens eget terreng
    if a.omgivelser:
        # Terrenget rundt tomta fra Kartverkets høydemodell, og havflaten på kote 0.
        # Rutenettene ligger utenpå hverandre, det fineste nærmest tomta.
        from mathutils.bvhtree import BVHTree
        hd = json.loads(a.omgivelser.read_text(encoding="utf-8"))
        tomt_v, tomt_f = [], []
        for o in nett:
            if o.name.split("__")[2].split(".")[0] in ("terreng", "plata"):
                n0 = len(tomt_v)
                tomt_v += [o.matrix_world @ v.co for v in o.data.vertices]
                tomt_f += [[n0 + i for i in f.vertices] for f in o.data.polygons]
        tre = BVHTree.FromPolygons(tomt_v, tomt_f)
        flatt = BVHTree.FromPolygons([Vector((v.x, v.y, 0)) for v in tomt_v], tomt_f)
        tyngdepunkt = [sum((Vector((tomt_v[i].x, tomt_v[i].y, 0)) for i in f), Vector()) / len(f) for f in tomt_f]
        ce, cn = hd["senter_utm"]
        OVERGANG_M = 12.0
        ruter = sorted(hd["rutenett"], key=lambda g: -g["steg_m"])
        land = enkelt("omgivelser", modell["materialer"]["terreng"]["farge"], 1.0)
        for nr, g in enumerate(ruter):
            steg, halv = g["steg_m"], g["halv_m"]
            indre = ruter[nr + 1]["halv_m"] if nr + 1 < len(ruter) else -1
            n = len(g["z_dm"])
            vs, fs = [], []
            for i in range(n):
                for j in range(n):
                    p = fra_utm(ce - halv + j * steg, cn - halv + i * steg, g["z_dm"][i][j] / 10)
                    treff = tre.ray_cast(Vector((p.x, p.y, 500)), Vector((0, 0, -1)))[0]
                    if treff is not None:          # under tomtas eget terreng: legg høydemodellen rett under
                        p.z = treff.z - 0.05
                    elif steg <= 5:
                        # Like utenfor: jevn overgang fra kanten av tomtas terreng til høydemodellen,
                        # så det nye terrenget ikke står som en hylle over det gamle.
                        nær, _, flate, avst = flatt.find_nearest(Vector((p.x, p.y, 0)), OVERGANG_M)
                        if nær is not None:
                            inn = nær.lerp(tyngdepunkt[flate], 0.02)      # litt inn på flaten, så strålen treffer
                            kant = tre.ray_cast(Vector((inn.x, inn.y, 500)), Vector((0, 0, -1)))[0]
                            if kant is not None:
                                w = avst / OVERGANG_M
                                w = w * w * (3 - 2 * w)
                                p.z = kant.z * (1 - w) + p.z * w
                    vs.append(p)
            for i in range(n - 1):
                for j in range(n - 1):
                    x0, y0 = -halv + j * steg, -halv + i * steg
                    if max(abs(x0), abs(x0 + steg), abs(y0), abs(y0 + steg)) <= indre - steg:
                        continue                   # dekkes av et finere rutenett
                    fs.append((i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j))
            for i in range(n):                     # senk det grove nettet under det fine, så skjøten ikke gir glipe
                for j in range(n):
                    if max(abs(-halv + j * steg), abs(-halv + i * steg)) < indre:
                        vs[i * n + j].z -= 1.0
            me = bpy.data.meshes.new(f"omgivelser-{steg}")
            me.from_pydata(vs, [], fs)
            for f in me.polygons:
                f.use_smooth = True
            me.materials.append(land)
            o = bpy.data.objects.new(me.name, me)
            sc.collection.objects.link(o)
            omgivelser.append(o)
        bpy.ops.mesh.primitive_circle_add(vertices=96, radius=20000, fill_type="NGON", location=(midt.x, midt.y, 0.0))
        bakke = bpy.context.object
        bakke.data.materials.append(enkelt("hav", (0.05, 0.14, 0.2), 0.12))
    else:
        # Nøytral flate under terrengutsnittet, så kanten ikke står mot åpen himmel.
        lavest = min((o.matrix_world @ Vector(c)).z for o in nett for c in o.bound_box)
        bpy.ops.mesh.primitive_circle_add(vertices=64, radius=600, fill_type="NGON", location=(midt.x, midt.y, lavest - 0.05))
        bakke = bpy.context.object
        bakke.data.materials.append(enkelt("omgivelser", modell["materialer"]["terreng"]["farge"], 1.0))
    omgivelser.append(bakke)

    # Himlinger til interiørbildene. De skjules ellers, så en kan se ned i rommene.
    himlinger = []
    hvit = bpy.data.materials.new("himling")
    hvit.use_nodes = True
    hvit.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.9, 0.9, 0.88, 1)
    L, D = modell["typologi"]["ytre_mal"]["lengde"], modell["typologi"]["ytre_mal"]["dybde"]
    for b in modell["bygg"]:
        for e in modell["interior"]["etasjer"]:
            z = e["gulv"] + e["takhoyde"]
            hj = [fra_bygg(b["id"], p + (z,)) for p in ((0, 0), (L, 0), (L, D), (0, D))]
            nett_h = bpy.data.meshes.new("himling")
            nett_h.from_pydata(hj, [], [(0, 1, 2, 3)])
            nett_h.materials.append(hvit)
            o = bpy.data.objects.new("himling", nett_h)
            sc.collection.objects.link(o)
            himlinger.append(o)

    kam = bpy.data.objects.new("kamera", bpy.data.cameras.new("kamera"))
    kam.data.sensor_fit = "VERTICAL"
    kam.data.angle_y = math.radians(film["bildevinkel_grader"])
    kam.data.clip_start, kam.data.clip_end = 0.3, 30000
    sc.collection.objects.link(kam)
    sc.camera = kam

    def sikt(pos, mål):
        kam.location = pos
        kam.rotation_euler = (mål - pos).to_track_quat("-Z", "Y").to_euler()

    def vis(skjul_grupper, bare_bygg=None, med_himling=False):
        for o in nett:
            skjult = o["gruppe"] in skjul_grupper and (bare_bygg is None or o["objekt"] == bare_bygg)
            # Himlingene i interiørfilen er til webviseren. Her brukes himlingene under.
            o.hide_render = skjult or o["gruppe"].startswith("himling")
        for o in himlinger:
            o.hide_render = not med_himling

    r = sc.render
    r.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 8
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = film["sol"]["eksponering"]
    r.image_settings.file_format = "PNG"
    r.threads_mode = "AUTO"

    if a.maske:
        # Alt som er bygget blir hvitt, terreng og platåer svart. Brukes til å låse
        # bygningene når landskapet bearbeides i et bildeverktøy.
        def flat(navn, verdi):
            m = bpy.data.materials.new(navn)
            m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            e, ut = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
            e.inputs["Color"].default_value = (verdi, verdi, verdi, 1)
            nt.links.new(e.outputs["Emission"], ut.inputs["Surface"])
            return m
        hvit_m, svart_m = flat("maske-bygg", 1.0), flat("maske-terreng", 0.0)
        for o in nett:
            grunn = o.name.split("__")[2].split(".")[0] in ("terreng", "plata")
            o.data.materials.clear()
            o.data.materials.append(svart_m if grunn else hvit_m)
        for o in omgivelser:
            o.data.materials.clear()
            o.data.materials.append(svart_m)
        bg.inputs["Strength"].default_value = 0
        sol.data.energy = 0
        sc.cycles.use_denoising = False
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
        film = dict(film, stills_stråler=8, sol=dict(film["sol"], eksponering=0))

    if a.bare != "film":
        r.resolution_x, r.resolution_y = film["stills_px"]
        sc.cycles.samples = 12 if a.prove else film["stills_stråler"]
        if a.prove:
            r.resolution_percentage = 50
        for s in film["stills"]:
            if a.kun and not s["id"].startswith(a.kun):
                continue
            vis(s.get("skjul", []), s.get("bygg") if s.get("skjul") else None, s["id"].startswith("inne-"))
            sikt(*oppstilling(s))
            kam.data.angle_y = math.radians(s.get("bildevinkel_grader", film["bildevinkel_grader"]))
            sc.view_settings.exposure = film["sol"]["eksponering"] + s.get("eksponering", 0)
            r.filepath = str(a.ut / "stills" / s["id"])
            bpy.ops.render.render(write_still=True)
            print("skrev", r.filepath)

    if a.bare != "stills":
        vis([])
        kam.data.angle_y = math.radians(film["bildevinkel_grader"])
        sc.view_settings.exposure = film["sol"]["eksponering"]
        r.resolution_x, r.resolution_y = film["film_px"]
        sc.cycles.samples = 8 if a.prove else film["film_stråler"]
        n = round(film["varighet_s"] * film["bilder_per_s"])
        nøkler = film["bane"]
        from scipy.interpolate import CubicSpline
        felt = ("retning_grader", "avstand_m", "kote", "ser_mot_kote")
        kurve = CubicSpline(range(len(nøkler)), [[k[f] for f in felt] for k in nøkler], bc_type="natural")
        for i in range(a.fra, (a.til or n) + 1):
            if a.prove and (i - 1) % 48:
                continue
            t = (i - 1) / (n - 1)
            t = t * t * (3 - 2 * t)                      # myk start og stopp
            u = dict(zip(felt, (float(v) for v in kurve(t * (len(nøkler) - 1)))))
            sikt(*oppstilling(u))
            r.filepath = str(a.ut / "film" / f"{i:04d}")
            bpy.ops.render.render(write_still=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
