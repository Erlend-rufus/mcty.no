#!/usr/bin/env python3
"""Fase G, omgivelser: legger fakta fra eierens fotoreferanse inn i en eksisterende scene.

    python3 docs/3d-geitevikja/tools/scene/omgivelser_g.py --inn <scene.blend> --ut <ny.blend> \
        [--nabobygg <full nabobygg.glb fra bygg_nabobygg.py>] [--uten-fjernhus]

Scenen i --inn endres ikke. Skriptet nekter å skrive over en fil som finnes.

Fotoreferansen (Google Street View og 3D, mai 2026) er bare lest som fakta: hva slags vegetasjon, hva slags
berg og hvilke farger nabobyggene har. Ingen bilder er brukt som tekstur, tegnet av eller projisert, og ingen
ligger i repoet. Det som gjøres her:

  1. Kartene for bakkedekket regnes på nytt med terreng.py slik den står nå (mer gress og eng, mindre lyng),
     og med den planerte flaten slik den står i scenen etter kant_mot_mur.py.
  2. Terrengmaterialet og fjernterrenget bygges på nytt (grå gneis med rosa og lyse årer, kantete blokker,
     mose og lav, grønnere gress).
  3. Trærne settes ut på nytt med vegetasjon.plasser_traer: samme målte plass, høyde og kronebredde, men
     flere løvtrær der målingen ikke skiller løv fra bar. Skriptet kontrollerer at plassene er uendret.
  4. Bunnvegetasjonen (geometrinoder) bygges på nytt med de nye vektene.
  5. Nabobyggene får veggfargene fra den nye filen fra bygg_nabobygg.py. Geometrien røres ikke.
  6. Spredte småhus på åsene utenfor det målte feltet (ikke målt, illustrasjon, fast frø).
  7. Dis, lysutvalg og kameraer settes som i fase E og F, bildene pakkes inn, og filen lagres.
"""
import argparse
import json
import math
import os
import sys
import time

HER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HER)
sys.path.insert(0, os.path.dirname(HER))

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import felles
from felles import Mat, modell, nett, samling, srgb
import hus as H
import kameraer_pa_nytt
import omgivelser as O
import terreng as T
import vegetasjon as V

RES = "/home/user/mcty-ressurser"
# Gresstuene (vegetasjon.lag_gress): de samme tonene som i koden, satt inn i materialet som alt finnes i scenen
GRESS_TONER = ((66, 104, 44), (88, 122, 50), (112, 134, 58), (140, 142, 72))
GRESS_TIPP = (150, 158, 88)
# Spredt bebyggelse på åsene rundt vika. Ikke målt: utenfor feltet med laserdata finnes ingen bygg i scenen.
FJERNHUS = {"antall": 110, "fra_m": 260.0, "til_m": 1700.0, "kote": (5.0, 130.0), "avstand_m": 38.0, "fro": felles.FRO + 71,
            "farger": ((226, 224, 216), (226, 224, 216), (213, 209, 197), (140, 48, 43), (92, 72, 56), (142, 143, 139), (79, 82, 86),
                       (176, 160, 118))}


def plata_flater():
    o = bpy.data.objects["plata"]
    me, M = o.data, o.matrix_world
    v = [M @ p.co for p in me.vertices]
    return [np.array([[v[i].x, v[i].y] for i in p.vertices]) for p in me.polygons]


def bytt_traer(felt, nabo):
    saml = bpy.data.collections["traer"]
    for_ = {o.name.split("_", 2)[0] + o.name[-5:]: (round(o.location.x, 3), round(o.location.y, 3), round(o.scale.z, 3), o["mcty_art"]) for o in saml.objects}
    for o in list(saml.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    arter = {}
    for art in ("furu", "gran", "bjork", "einer", "kratt"):
        arter[art] = sorted(bpy.data.collections["bib-" + art].objects, key=lambda o: o.name)
    antall = V.plasser_traer(felt, arter, nabo)
    etter = {o.name.split("_", 2)[0] + o.name[-5:]: (round(o.location.x, 3), round(o.location.y, 3), round(o.scale.z, 3), o["mcty_art"]) for o in saml.objects}
    # trærne (ikke krattet, som trekkes på nytt) skal stå på samme sted med samme høyde
    tre_for = {k: v for k, v in for_.items() if k.startswith("tre")}
    tre_etter = {k: v for k, v in etter.items() if k.startswith("tre")}
    if set(tre_for) != set(tre_etter):
        raise SystemExit(f"trærne stemmer ikke: {len(tre_for)} før, {len(tre_etter)} etter")
    flyttet = sum(1 for k in tre_for if tre_for[k][:3] != tre_etter[k][:3])
    if flyttet:
        raise SystemExit(f"{flyttet} trær har fått ny plass eller høyde")
    byttet = sum(1 for k in tre_for if tre_for[k][3] != tre_etter[k][3])
    tell = lambda d: {a: sum(1 for v in d.values() if v[3] == a) for a in sorted({v[3] for v in d.values()})}
    return {"plasser_traer": antall, "traer": len(tre_for), "byttet_treslag": byttet, "treslag_for": tell(tre_for), "treslag_etter": tell(tre_etter),
            "kratt_for": tell({k: v for k, v in for_.items() if k.startswith("kratt")}),
            "kratt_etter": tell({k: v for k, v in etter.items() if k.startswith("kratt")})}


def bytt_bunnvegetasjon(felt, kartmappe):
    gammel = bpy.data.objects["bunnvegetasjon"]
    terreng = []
    for m in gammel.modifiers:
        if m.type == "NODES" and m.node_group:
            for n in m.node_group.nodes:
                if n.bl_idname == "GeometryNodeObjectInfo" and n.inputs["Object"].default_value is not None:
                    o = n.inputs["Object"].default_value
                    if o not in terreng:
                        terreng.append(o)
    grupper = [m.node_group for m in gammel.modifiers if m.type == "NODES" and m.node_group]
    data = gammel.data
    bpy.data.objects.remove(gammel, do_unlink=True)
    if data.users == 0:
        bpy.data.meshes.remove(data)
    for g in grupper:
        if g.users == 0:
            bpy.data.node_groups.remove(g)
    V.bygg_bunnvegetasjon(felt, kartmappe, terreng)
    return [o.name for o in terreng]


def gress_tuer():
    m = bpy.data.materials.get("MCTY_gress_tue")
    if m is None:
        return False
    for n in m.node_tree.nodes:
        if n.bl_idname == "ShaderNodeValToRGB" and len(n.color_ramp.elements) == 4:
            for e, c in zip(n.color_ramp.elements, GRESS_TONER):
                e.color = srgb(*c)
        if n.bl_idname == "ShaderNodeMix" and n.data_type == "RGBA" and not n.inputs[7].links and not n.inputs[0].links and abs(n.inputs[0].default_value - 0.5) < 1e-6:
            n.inputs[7].default_value = srgb(*GRESS_TIPP)          # inngang 7 er farge B i blandingsnoden
    return True


def nye_nabofarger(glb):
    """Henter hjørnefargene fra den nye filen og legger dem på objektene som står i scenen. Nettene er de samme
    (bygg_nabobygg.py gir like nett fra kjøring til kjøring), så bare fargelaget byttes."""
    saml = bpy.data.collections["nabobygg"]
    gamle = {o.name: o for o in saml.objects}
    for o in bpy.context.scene.objects:
        o.select_set(False)
    for_mat = set(bpy.data.materials)
    bpy.ops.import_scene.gltf(filepath=glb)
    nye = [o for o in bpy.context.selected_objects]
    byttet, mangler = 0, []
    for o in nye:
        if o.type != "MESH":
            continue
        mal = gamle.get(o.name.split(".")[0])
        if mal is None or not len(o.data.color_attributes):
            mangler.append(o.name)
            continue
        fra, til = o.data.color_attributes[0], mal.data.color_attributes[0]
        if len(fra.data) != len(til.data) or fra.domain != til.domain:
            mangler.append(o.name)
            continue
        buf = np.zeros(len(fra.data) * 4, np.float32)
        fra.data.foreach_get("color", buf)
        til.data.foreach_set("color", buf)
        mal.data.update()
        for k in o.keys():
            if k.startswith("veggfarge"):
                mal[k] = o[k]
        byttet += 1
    for o in nye:
        d = o.data if o.type == "MESH" else None
        bpy.data.objects.remove(o, do_unlink=True)
        if d is not None and d.users == 0:
            bpy.data.meshes.remove(d)
    for m in set(bpy.data.materials) - for_mat:
        bpy.data.materials.remove(m)
    tak = bpy.data.materials.get("NB_tak")
    if tak is not None:
        import blender_nabobygg
        for n in tak.node_tree.nodes:
            if n.bl_idname == "ShaderNodeRGB":
                n.outputs[0].default_value = (*blender_nabobygg.TAKFARGE, 1.0)
    return {"byttet": byttet, "uten_treff": mangler}


def fjernhus(felt):
    """Små hus med saltak på åsene utenfor det målte feltet. Plass, størrelse og farge er trukket med fast frø.
    Ikke målt. Uten dem er åsene over vika tomme, mens de i virkeligheten har spredt bebyggelse."""
    P = FJERNHUS
    fjern = bpy.data.objects["terreng-fjern"]
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(fjern, dg)
    Mi = fjern.matrix_world.inverted()
    rng = np.random.default_rng(P["fro"])
    k0 = felt.kote0
    halv = felt.side / 2.0
    cx, cy = felt.vest + halv, felt.sor + halv
    m_vegg = Mat("MCTY_fjernhus_vegg")
    at = m_vegg.ny("ShaderNodeAttribute", attribute_type="OBJECT", attribute_name="mcty_farge")
    m_vegg = m_vegg.ferdig(m_vegg.prinsipiell(at.outputs["Color"], 0.8))
    m_tak = Mat("MCTY_fjernhus_tak")
    m_tak = m_tak.ferdig(m_tak.prinsipiell((0.035, 0.037, 0.04, 1.0), 0.7))
    saml = samling("fjernhus", bpy.data.collections["nabobygg"])
    plasser, forsok = [], 0
    while len(plasser) < P["antall"] and forsok < 60000:
        forsok += 1
        a, r = rng.uniform(0, 2 * math.pi), math.sqrt(rng.uniform(P["fra_m"] ** 2, P["til_m"] ** 2))
        x, y = r * math.cos(a), r * math.sin(a)
        if abs(x - cx) < halv + 15 and abs(y - cy) < halv + 15:          # inne i feltet er alle bygg målt
            continue
        treff = bvh.ray_cast(Mi @ Vector((x, y, 2000.0)), Vector((0, 0, -1)))
        if treff[0] is None or treff[1].z < 0.93:
            continue
        z = (fjern.matrix_world @ treff[0]).z
        if not (P["kote"][0] <= z + k0 <= P["kote"][1]):
            continue
        if any((x - q[0]) ** 2 + (y - q[1]) ** 2 < P["avstand_m"] ** 2 for q in plasser):
            continue
        # klynger: husene står i grender, ikke jevnt utover
        if 0.5 + 0.5 * math.sin(x * 0.011 + 1.3) * math.cos(y * 0.013 - 0.4) < rng.uniform(0.25, 0.9):
            continue
        plasser.append((x, y, z))
    for i, (x, y, z) in enumerate(plasser):
        L, B, h = rng.uniform(9, 14), rng.uniform(6.5, 8.5), rng.uniform(3.0, 5.6)
        m = B / 2 * math.tan(math.radians(rng.uniform(24, 36)))
        v = np.array([(-L / 2, -B / 2, -1.5), (L / 2, -B / 2, -1.5), (L / 2, B / 2, -1.5), (-L / 2, B / 2, -1.5),
                      (-L / 2, -B / 2, h), (L / 2, -B / 2, h), (L / 2, B / 2, h), (-L / 2, B / 2, h), (-L / 2, 0, h + m), (L / 2, 0, h + m)])
        f = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 7, 8), (5, 9, 6), (4, 5, 9, 8), (6, 7, 8, 9)]
        o = nett(f"fjernhus_{i:03d}", v, f, saml, [m_vegg, m_tak],
                 matrise=Matrix.Translation((x, y, z)) @ Matrix.Rotation(rng.uniform(0, math.pi), 4, "Z"))
        o.data.polygons.foreach_set("material_index", np.array([0, 0, 0, 0, 0, 0, 1, 1], np.int32))
        c = P["farger"][int(rng.integers(len(P["farger"])))]
        o["mcty_farge"] = [float(q) * O.NABO_VERDI for q in srgb(*c)[:3]]
        o["mcty_illustrasjon"] = True
        o["mcty_kilde"] = "Ikke målt. Antatt spredt bebyggelse utenfor feltet med laserdata, fase G"
    return {"antall": len(plasser), "forsok": forsok}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--inn", required=True)
    ap.add_argument("--ut", required=True)
    ap.add_argument("--nabobygg", default=f"{RES}/nabobygg/nabobygg-v7.glb")
    ap.add_argument("--ressurser", default=RES)
    ap.add_argument("--uten-fjernhus", action="store_true")
    a = ap.parse_args()
    ut = os.path.abspath(a.ut)
    if os.path.exists(ut):
        raise SystemExit(f"{ut} finnes. Skriptet skriver ikke over scenefiler")
    t0 = time.time()
    logg = {"inn": os.path.abspath(a.inn), "ut": ut}
    bpy.ops.wm.open_mainfile(filepath=a.inn)
    sc = bpy.context.scene
    mod = modell()
    stamme = os.path.splitext(os.path.basename(ut))[0]
    kartmappe = os.path.join(os.path.dirname(ut), "kart-" + stamme)

    # 1. kart
    felt = T.Felt(mod)
    nabo = O.les_nabobygg_takform(os.path.join(felles.DATA, "nabobygg.json"), mod)
    ox, oy = mod["modellorigo"]["utm"]
    murlinjer = [np.array(k["punkter"], float)[:, :2] - [ox, oy] for k in mod["tomt"]["murlinjer"]]
    logg["terrengandeler"] = felt.lag_kart(kartmappe, nabo, H.husflater(mod), murlinjer, plata_flater=plata_flater())
    print("[omgivelser_g] kart", logg["terrengandeler"], flush=True)

    # 2. materialer. Mat() bruker materialet som finnes og bygger nodene på nytt, så objektene beholder det
    T.mat_terreng(felt, kartmappe, a.ressurser)
    T.mat_fjernterreng(a.ressurser)
    T.mat_sjo(felt, kartmappe)
    logg["gress_tuer"] = gress_tuer()

    # 3. og 4. vegetasjon
    logg["traer"] = bytt_traer(felt, nabo)
    print("[omgivelser_g] trær", json.dumps(logg["traer"], ensure_ascii=False), flush=True)
    logg["bunnvegetasjon_pa"] = bytt_bunnvegetasjon(felt, kartmappe)

    # 5. og 6. bygg
    logg["nabobygg"] = nye_nabofarger(a.nabobygg)
    print("[omgivelser_g] nabobygg", logg["nabobygg"], flush=True)
    if not a.uten_fjernhus:
        logg["fjernhus"] = fjernhus(felt)
        print("[omgivelser_g] fjernhus", logg["fjernhus"], flush=True)

    # 7. dis, lys, kameraer
    nye = ("MCTY_terreng", "MCTY_fjernterreng", "MCTY_sjo", "MCTY_fjernhus_vegg", "MCTY_fjernhus_tak")
    unntak = tuple(m.name for m in bpy.data.materials if m.name not in nye)
    logg["dis_lagt_i"] = O.legg_dis_i_materialer(unntak=unntak)
    logg["dis_ikke_lyskilde"] = kameraer_pa_nytt.dis_ikke_lyskilde()
    logg["kameraer"] = len(kameraer_pa_nytt.bygg_pa_nytt(mod))
    sc["mcty_bygget"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    sc["mcty_fase"] = "G: omgivelser etter fotoreferanse (vegetasjon, berg, nabofarger)"
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=ut, compress=True)
    logg["fil_mb"] = round(os.path.getsize(ut) / 1e6, 1)
    logg["samlet_s"] = round(time.time() - t0, 1)
    with open(os.path.splitext(ut)[0] + ".json", "w", encoding="utf-8") as f:
        json.dump(logg, f, ensure_ascii=False, indent=1)
    print(json.dumps(logg, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
