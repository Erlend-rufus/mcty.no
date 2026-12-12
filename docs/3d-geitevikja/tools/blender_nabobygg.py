#!/usr/bin/env python3
"""
Nabobyggene i Blender: import, materialer og kontrollbilder.

Leser den fulle filen fra bygg_nabobygg.py (--full): én node per bygningsdel, navn
nabobygg_<id>, med materialene «vegg», «tak», «vindu» og «karm», UV i meter og veggfargen som
hjørnefarge (COLOR_0). Filen er ikke Draco-komprimert, så Blender leser den direkte.

Fra et annet skript (hovedscenen):
    import blender_nabobygg
    objekter = blender_nabobygg.importer("/home/user/mcty-ressurser/nabobygg/nabobygg.glb",
                                         "/home/user/mcty-ressurser/materialer/mcty")
Objektene legges i samlingen «nabobygg». Koordinatene er modellens: x øst, y nord, z kote
(Blender snur aksene fra glTF selv), samme origo som geitevikja.glb.

Alene, for å lagre en blend-fil eller rendre kontrollbilder:
    python3 blender_nabobygg.py --glb nabobygg.glb --teksturer <mappe> --blend nabobygg.blend
    python3 blender_nabobygg.py --glb nabobygg.glb --teksturer <mappe> --omgivelser omg.glb --hus hus.glb \
        --himmel <fil.hdr> --ut <mappe> --kamera "navn=x,y,z>x,y,z@brennvidde" ...
omg.glb og hus.glb er geitevikja-omgivelser.glb og geitevikja.glb pakket ut med
bibliotek/dedraco.mjs. De gamle klossene (noden omgivelser__ute__nabobygg__nabobygg) fjernes.

Veggfarger og vinduer er ikke målt. Bildene er illustrasjoner og merkes slik.
"""
import argparse
import os
import sys

import bpy
from mathutils import Vector

# Tall fra assets/3d/bibliotek/materialer/materialer.json
KLEDNING_FLIS_M, KLEDNING_TONE = 1.184, (0.938, 0.8, 0.67)
TAK_FLIS_M, TAK_TONE = 2.0, (0.18, 0.18, 0.18)
TAKFARGE = (0.0595, 0.0685, 0.0802)       # #454A50 i lineært lys, som i bygg_nabobygg.py
VINDUFARGE = (0.013, 0.023, 0.033)        # #1E2A33
KARMFARGE = (0.815, 0.799, 0.753)         # #E9E7E1
GAMMEL_NODE = "omgivelser__ute__nabobygg__nabobygg"


def _bilde(sti, farge=True):
    b = bpy.data.images.load(sti, check_existing=True)
    b.colorspace_settings.name = "sRGB" if farge else "Non-Color"
    return b


def _materiale(navn):
    m = bpy.data.materials.get(navn) or bpy.data.materials.new(navn)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    return m, m.node_tree


def _struktur(nt, teksturer, navn, flis_m, tone):
    """Fargekartet delt på bibliotekets tone (så bare strukturen er igjen), ruhet og normal. UV er i meter."""
    n, l = nt.nodes, nt.links
    uv = n.new("ShaderNodeUVMap")
    skala = n.new("ShaderNodeMapping")
    skala.inputs["Scale"].default_value = (1 / flis_m, 1 / flis_m, 1)
    l.new(uv.outputs["UV"], skala.inputs["Vector"])
    ut = {}
    for kart, fil, farge in (("farge", f"{navn}_farge_2k.jpg", True), ("ruhet", f"{navn}_ruhet_2k.jpg", False), ("normal", f"{navn}_normal_2k.png", False)):
        sti = os.path.join(teksturer, fil) if teksturer else None
        if not sti or not os.path.exists(sti):
            continue
        t = n.new("ShaderNodeTexImage")
        t.image = _bilde(sti, farge)
        l.new(skala.outputs["Vector"], t.inputs["Vector"])
        ut[kart] = t.outputs["Color"]
    if "farge" in ut:
        d = n.new("ShaderNodeMix")
        d.data_type, d.blend_type = "RGBA", "DIVIDE"
        d.inputs["Factor"].default_value = 1.0
        l.new(ut["farge"], d.inputs["A"])
        d.inputs["B"].default_value = (*tone, 1)
        ut["farge"] = d.outputs["Result"]
    return ut


def _flate(nt, farge_ut, kart, ruhet, normalstyrke=0.6):
    n, l = nt.nodes, nt.links
    pb, ut = n.new("ShaderNodeBsdfPrincipled"), n.new("ShaderNodeOutputMaterial")
    if "farge" in kart:
        g = n.new("ShaderNodeMix")
        g.data_type, g.blend_type = "RGBA", "MULTIPLY"
        g.inputs["Factor"].default_value = 1.0
        l.new(farge_ut, g.inputs["A"])
        l.new(kart["farge"], g.inputs["B"])
        farge_ut = g.outputs["Result"]
    l.new(farge_ut, pb.inputs["Base Color"])
    if "ruhet" in kart:
        l.new(kart["ruhet"], pb.inputs["Roughness"])
    else:
        pb.inputs["Roughness"].default_value = ruhet
    if "normal" in kart:
        nm = n.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = normalstyrke
        l.new(kart["normal"], nm.inputs["Color"])
        l.new(nm.outputs["Normal"], pb.inputs["Normal"])
    l.new(pb.outputs["BSDF"], ut.inputs["Surface"])
    return pb


def lag_materialer(teksturer, fargelag="Color"):
    """Fire materialer: NB_vegg (hjørnefarge ganger kledningsstruktur), NB_tak, NB_vindu og NB_karm."""
    m_vegg, nt = _materiale("NB_vegg")
    f = nt.nodes.new("ShaderNodeAttribute")
    f.attribute_name = fargelag
    _flate(nt, f.outputs["Color"], _struktur(nt, teksturer, "kledning", KLEDNING_FLIS_M, KLEDNING_TONE), 0.7)
    m_tak, nt = _materiale("NB_tak")
    c = nt.nodes.new("ShaderNodeRGB")
    c.outputs[0].default_value = (*TAKFARGE, 1)
    _flate(nt, c.outputs[0], _struktur(nt, teksturer, "tak", TAK_FLIS_M, TAK_TONE), 0.85, 1.0)
    m_vindu, nt = _materiale("NB_vindu")
    c = nt.nodes.new("ShaderNodeRGB")
    c.outputs[0].default_value = (*VINDUFARGE, 1)
    pb = _flate(nt, c.outputs[0], {}, 0.08)
    if "Specular IOR Level" in pb.inputs:
        pb.inputs["Specular IOR Level"].default_value = 0.8
    m_karm, nt = _materiale("NB_karm")
    c = nt.nodes.new("ShaderNodeRGB")
    c.outputs[0].default_value = (*KARMFARGE, 1)
    _flate(nt, c.outputs[0], {}, 0.5)
    return {"vegg": m_vegg, "tak": m_tak, "vindu": m_vindu, "karm": m_karm}


def importer(glb, teksturer=None, samling="nabobygg"):
    """Importerer nabobyggene i den åpne scenen. Returnerer objektene."""
    for o in bpy.context.selected_objects:
        o.select_set(False)
    bpy.ops.import_scene.gltf(filepath=glb)
    objekter = [o for o in bpy.context.selected_objects if o.type == "MESH"]
    lag = next((me.color_attributes[0].name for me in (o.data for o in objekter) if len(me.color_attributes)), "Color")
    mat = lag_materialer(teksturer, lag)
    sam = bpy.data.collections.get(samling) or bpy.data.collections.new(samling)
    if sam.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(sam)
    for o in objekter:
        for plass in o.material_slots:
            if plass.material and plass.material.name.split(".")[0] in mat:
                plass.material = mat[plass.material.name.split(".")[0]]
        for s in list(o.users_collection):
            s.objects.unlink(o)
        sam.objects.link(o)
    return objekter


def _enkel(navn, farge, ruhet=0.9):
    m, nt = _materiale(navn)
    pb, ut = nt.nodes.new("ShaderNodeBsdfPrincipled"), nt.nodes.new("ShaderNodeOutputMaterial")
    pb.inputs["Base Color"].default_value = (*farge, 1)
    pb.inputs["Roughness"].default_value = ruhet
    nt.links.new(pb.outputs["BSDF"], ut.inputs["Surface"])
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glb", required=True)
    ap.add_argument("--teksturer")
    ap.add_argument("--blend", help="lagre scenen med nabobyggene som blend-fil")
    ap.add_argument("--omgivelser", help="geitevikja-omgivelser.glb uten Draco, som sammenheng i kontrollbildene")
    ap.add_argument("--hus", help="geitevikja.glb uten Draco")
    ap.add_argument("--himmel", help="HDRI")
    ap.add_argument("--ut", help="mappe for kontrollbilder")
    ap.add_argument("--kamera", action="append", default=[], help='"navn=x,y,z>x,y,z@brennvidde_mm", i modellkoordinater (x øst, y nord, z kote)')
    ap.add_argument("--vegetasjon", action="store_true", help="behold vegetasjonsflaten fra fase 7 i kontrollbildene")
    ap.add_argument("--straler", type=int, default=48)
    ap.add_argument("--bredde", type=int, default=1280)
    ap.add_argument("--hoyde", type=int, default=720)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else None)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    objekter = importer(a.glb, a.teksturer)
    print(f"{len(objekter)} bygningsdeler importert")
    if a.blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.blend), compress=True)
        print("lagret", a.blend)
    if not a.kamera:
        return
    # ----- sammenheng: terreng, sjø og tomtas hus, med enkle flater -----
    if a.omgivelser:
        bpy.ops.import_scene.gltf(filepath=a.omgivelser)
        for o in list(bpy.context.selected_objects):
            del_ = o.name.split("__")[2] if o.name.count("__") >= 2 else ""
            if o.name.startswith(GAMMEL_NODE) or (del_ == "vegetasjon" and not a.vegetasjon):
                bpy.data.objects.remove(o)
            elif o.type == "MESH":
                o.data.materials.clear()
                o.data.materials.append({"sjo": _enkel("K_sjo", (0.02, 0.06, 0.09), 0.08), "vegetasjon": _enkel("K_veg", (0.05, 0.11, 0.04))}.get(
                    del_, _enkel("K_terreng", (0.13, 0.16, 0.09))))
    if a.hus:
        bpy.ops.import_scene.gltf(filepath=a.hus)
    v = bpy.data.worlds.new("himmel")
    v.use_nodes = True
    sc.world = v
    if a.himmel:
        nt = v.node_tree
        t = nt.nodes.new("ShaderNodeTexEnvironment")
        t.image = bpy.data.images.load(a.himmel)
        nt.links.new(t.outputs["Color"], nt.nodes["Background"].inputs["Color"])
        nt.nodes["Background"].inputs["Strength"].default_value = 1.0
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = a.straler
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.render.resolution_x, sc.render.resolution_y = a.bredde, a.hoyde
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX" if "AgX" in [x.identifier for x in type(sc.view_settings).bl_rna.properties["view_transform"].enum_items] else "Filmic"
    os.makedirs(a.ut, exist_ok=True)
    for spes in a.kamera:
        navn, rest = spes.split("=")
        fra_til, brennvidde = rest.split("@")
        fra, til = (Vector([float(x) for x in s.split(",")]) for s in fra_til.split(">"))
        kd = bpy.data.cameras.new(navn)
        kd.lens, kd.clip_start, kd.clip_end = float(brennvidde), 0.5, 2000
        k = bpy.data.objects.new(navn, kd)
        sc.collection.objects.link(k)
        k.location = fra
        k.rotation_euler = (til - fra).to_track_quat("-Z", "Y").to_euler()
        sc.camera = k
        sc.render.filepath = os.path.join(a.ut, navn + ".png")
        try:
            bpy.ops.render.render(write_still=True)
        except RuntimeError as e:                                     # uten støyfjerner i denne installasjonen
            print("rendrer uten støyfjerning:", e)
            sc.cycles.use_denoising = False
            bpy.ops.render.render(write_still=True)
        print("skrev", sc.render.filepath)


if __name__ == "__main__":
    main()
