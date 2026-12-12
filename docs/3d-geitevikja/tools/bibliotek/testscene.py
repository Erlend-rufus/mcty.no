#!/usr/bin/env python3
"""Testscene for ressursbiblioteket: tomta og landskapet rundt, rendret i Cycles.

Leser de ekte filene (geitevikja.glb og geitevikja-omgivelser.glb) og endrer ingen av dem.
Terrenget får materialer etter terrengoppskriften, huset får struktur på de godkjente
arbeidsfargene, vegetasjonsflatene byttes ut med trær fra biblioteket, og himmelen er en HDRI.

Blender leser ikke Draco-komprimerte filer i denne installasjonen. Kjør først:
    node docs/3d-geitevikja/tools/bibliotek/dedraco.mjs assets/3d/geitevikja.glb /tmp/mcty-glb/hus.glb
    node docs/3d-geitevikja/tools/bibliotek/dedraco.mjs assets/3d/geitevikja-omgivelser.glb /tmp/mcty-glb/omg.glb
Deretter:
    python3 docs/3d-geitevikja/tools/bibliotek/testscene.py --glb /tmp/mcty-glb --ut /tmp/mcty-test

Trærne plasseres her fra kronehøyden i Kartverkets overflatemodell (lokale topper), eller fra
data/traer.json når den finnes (--traer). Det er en testoppstilling, ikke en registrering.
"""
import argparse
import json
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HER = os.path.dirname(os.path.abspath(__file__))
ROT = os.path.abspath(os.path.join(HER, "..", "..", "..", ".."))
sys.path.insert(0, HER)
import terrengoppskrift as oppskrift  # noqa: E402

TERRENG = ("berg", "lyng", "gress", "mose", "fjaere")


def bilde(sti, farge=True):
    b = bpy.data.images.load(sti, check_existing=True)
    b.colorspace_settings.name = "sRGB" if farge else "Non-Color"
    return b


class Bygger:
    """Liten hjelper for å sette sammen nodetrær uten å gjenta seg."""

    def __init__(self, navn):
        self.m = bpy.data.materials.new(navn)
        self.m.use_nodes = True
        self.nt = self.m.node_tree
        self.nt.nodes.clear()
        self.ut = self.ny("ShaderNodeOutputMaterial")

    def ny(self, type_, **egenskaper):
        n = self.nt.nodes.new(type_)
        for k, v in egenskaper.items():
            setattr(n, k, v)
        return n

    def sett(self, sokkel, v):
        if hasattr(v, "is_linked") or hasattr(v, "links"):
            self.nt.links.new(v, sokkel)
        else:
            sokkel.default_value = v

    def math(self, op, a, b=0.0, klem=False):
        n = self.ny("ShaderNodeMath", operation=op, use_clamp=klem)
        self.sett(n.inputs[0], a)
        self.sett(n.inputs[1], b)
        return n.outputs[0]

    def vmath(self, op, a, b=None, skala=None):
        n = self.ny("ShaderNodeVectorMath", operation=op)
        self.sett(n.inputs[0], a)
        if b is not None:
            self.sett(n.inputs[1], b)
        if skala is not None:
            self.sett(n.inputs["Scale"], skala)
        return n.outputs[0]

    def tekstur(self, sti, vektor, farge=True, boks=False):
        n = self.ny("ShaderNodeTexImage")
        n.image = bilde(sti, farge)
        if boks:
            n.projection = "BOX"
            n.projection_blend = 0.25
        self.nt.links.new(vektor, n.inputs["Vector"])
        return n.outputs["Color"]

    def posisjon(self):
        return self.ny("ShaderNodeNewGeometry").outputs["Position"]

    def normal_xy(self, normalfarge, styrke):
        """Bøyer flatenormalen med et tangentnormalkart lagt ovenfra (x øst, y nord). Trenger ingen UV."""
        geo = self.ny("ShaderNodeNewGeometry")
        d = self.vmath("SUBTRACT", normalfarge, (0.5, 0.5, 0.5))
        d = self.vmath("MULTIPLY", d, (2 * styrke, 2 * styrke, 0.0))
        return self.vmath("NORMALIZE", self.vmath("ADD", geo.outputs["Normal"], d))


def mat_terreng(cyc, kart_sti, origo_kote, vest, sor, side):
    b = Bygger("MCTY_Terreng")
    pos = b.posisjon()
    sep = b.ny("ShaderNodeSeparateXYZ")
    b.nt.links.new(pos, sep.inputs[0])
    # kartet: helning, kurvatur og trehøyde fra 1 m-modellen
    kv = b.ny("ShaderNodeCombineXYZ")
    b.sett(kv.inputs[0], b.math("DIVIDE", b.math("SUBTRACT", sep.outputs["X"], vest), side))
    b.sett(kv.inputs[1], b.math("DIVIDE", b.math("SUBTRACT", sep.outputs["Y"], sor), side))
    kt = b.ny("ShaderNodeTexImage", extension="EXTEND", interpolation="Cubic")
    kt.image = bilde(kart_sti, False)
    b.nt.links.new(kv.outputs[0], kt.inputs["Vector"])
    ks = b.ny("ShaderNodeSeparateColor")
    b.nt.links.new(kt.outputs["Color"], ks.inputs[0])
    geo = b.ny("ShaderNodeNewGeometry")
    nz = b.ny("ShaderNodeSeparateXYZ")
    b.nt.links.new(geo.outputs["Normal"], nz.inputs[0])
    helning_geo = b.math("DEGREES", b.math("ARCCOSINE", b.math("ABSOLUTE", nz.outputs["Z"]), klem=True))
    helning = b.math("MAXIMUM", b.math("MULTIPLY", ks.outputs[0], 90.0), helning_geo)
    kurv = b.math("DIVIDE", b.math("SUBTRACT", ks.outputs[1], 0.5), 2.5)
    tre = b.math("MULTIPLY", ks.outputs[2], 25.0)
    st = b.ny("ShaderNodeTexNoise", noise_dimensions="3D")
    st.inputs["Scale"].default_value, st.inputs["Detail"].default_value = 0.22, 6.0
    b.nt.links.new(pos, st.inputs["Vector"])
    stoy = b.math("MULTIPLY", b.math("SUBTRACT", st.outputs["Fac"], 0.5), 2.4)
    grp = b.ny("ShaderNodeGroup")
    grp.node_tree = oppskrift.nodegruppe()
    b.sett(grp.inputs["Høyde"], b.math("ADD", sep.outputs["Z"], origo_kote))
    b.sett(grp.inputs["Helning"], helning)
    b.sett(grp.inputs["Kurvatur"], kurv)
    b.sett(grp.inputs["Støy"], stoy)
    b.sett(grp.inputs["Trehøyde"], tre)
    # skarpere overganger: vekt ** 2,5, normalisert
    utn = {"berg": "Berg", "lyng": "Lyng", "gress": "Gress", "mose": "Mose", "fjaere": "Fjære"}
    w = {k: b.math("POWER", grp.outputs[utn[k]], 2.5) for k in TERRENG}
    tot = w["berg"]
    for k in TERRENG[1:]:
        tot = b.math("ADD", tot, w[k])
    w = {k: b.math("DIVIDE", v, tot) for k, v in w.items()}
    info = json.load(open(os.path.join(ROT, "assets/3d/bibliotek/materialer/materialer.json")))["materialer"]
    farge = ruhet = normal = None
    for k in TERRENG:
        vek = b.vmath("SCALE", pos, skala=1.0 / info[k]["flis_m"])
        boks = k in ("berg", "fjaere")
        c = b.tekstur(f"{cyc}/{k}_farge_2k.jpg", vek, True, boks)
        if k == "berg":
            # samme tekstur i stor målestokk gir sva, skygger og lavflekker som ikke gjentar seg hver fjerde meter
            stor = b.tekstur(f"{cyc}/{k}_farge_2k.jpg", b.vmath("SCALE", pos, skala=1.0 / 27.0), True, True)
            lys_ = b.ny("ShaderNodeRGBToBW")
            b.nt.links.new(stor, lys_.inputs[0])
            c = b.vmath("SCALE", c, skala=b.math("ADD", 0.35, b.math("MULTIPLY", lys_.outputs[0], 2.6)))
        c = b.vmath("SCALE", c, skala=w[k])
        n = b.vmath("SCALE", b.tekstur(f"{cyc}/{k}_normal_2k.png", vek, False, boks), skala=w[k])
        r = b.math("MULTIPLY", b.tekstur(f"{cyc}/{k}_ruhet_2k.jpg", vek, False, boks), w[k])
        farge = c if farge is None else b.vmath("ADD", farge, c)
        normal = n if normal is None else b.vmath("ADD", normal, n)
        ruhet = r if ruhet is None else b.math("ADD", ruhet, r)
    # store flekker i tonen bryter opp flisleggingen
    mk = b.ny("ShaderNodeTexNoise", noise_dimensions="3D")
    mk.inputs["Scale"].default_value, mk.inputs["Detail"].default_value = 0.035, 3.0
    b.nt.links.new(pos, mk.inputs["Vector"])
    farge = b.vmath("SCALE", farge, skala=b.math("ADD", 0.72, b.math("MULTIPLY", mk.outputs["Fac"], 0.56)))
    # tuer og småkratt: mellomstor støy i tone og relieff der det vokser noe
    tu = b.ny("ShaderNodeTexNoise", noise_dimensions="3D")
    tu.inputs["Scale"].default_value, tu.inputs["Detail"].default_value, tu.inputs["Roughness"].default_value = 1.6, 5.0, 0.62
    b.nt.links.new(pos, tu.inputs["Vector"])
    gront = b.math("SUBTRACT", 1.0, b.math("ADD", w["berg"], w["fjaere"]), klem=True)
    tue = b.math("MULTIPLY", b.math("SUBTRACT", tu.outputs["Fac"], 0.5), gront)
    farge = b.vmath("SCALE", farge, skala=b.math("ADD", 1.0, b.math("MULTIPLY", tue, 1.1)))
    bn = b.ny("ShaderNodeBump")
    bn.inputs["Strength"].default_value, bn.inputs["Distance"].default_value = 0.6, 0.25
    b.nt.links.new(tue, bn.inputs["Height"])
    b.sett(bn.inputs["Normal"], b.normal_xy(normal, 1.0))
    pb = b.ny("ShaderNodeBsdfPrincipled")
    b.sett(pb.inputs["Base Color"], farge)
    b.sett(pb.inputs["Roughness"], ruhet)
    b.nt.links.new(bn.outputs[0], pb.inputs["Normal"])
    b.nt.links.new(pb.outputs[0], b.ut.inputs["Surface"])
    return b.m


def mat_flate(navn, cyc, flis, ovenfra=True, bump=0.0):
    """Ett materiale fra biblioteket på en flate. ovenfra: lagt ut i grunnplanet. Ellers boksprojeksjon."""
    b = Bygger("MCTY_" + navn)
    pos = b.posisjon()
    vek = b.vmath("SCALE", pos, skala=1.0 / flis)
    c = b.tekstur(f"{cyc}/{navn}_farge_2k.jpg", vek, True, not ovenfra)
    r = b.tekstur(f"{cyc}/{navn}_ruhet_2k.jpg", vek, False, not ovenfra)
    pb = b.ny("ShaderNodeBsdfPrincipled")
    b.sett(pb.inputs["Base Color"], c)
    b.sett(pb.inputs["Roughness"], r)
    if ovenfra:
        b.sett(pb.inputs["Normal"], b.normal_xy(b.tekstur(f"{cyc}/{navn}_normal_2k.png", vek, False), 1.0))
    elif bump:
        bn = b.ny("ShaderNodeBump")
        bn.inputs["Strength"].default_value, bn.inputs["Distance"].default_value = bump, 0.02
        b.nt.links.new(c, bn.inputs["Height"])
        b.nt.links.new(bn.outputs[0], pb.inputs["Normal"])
    b.nt.links.new(pb.outputs[0], b.ut.inputs["Surface"])
    return b.m


def mat_sjo(cyc, info):
    b = Bygger("MCTY_sjo")
    pos = b.posisjon()
    n1 = b.tekstur(f"{cyc}/sjo_normal_2k.png", b.vmath("SCALE", pos, skala=1.0 / info["flis_m"]), False)
    rot = b.ny("ShaderNodeMapping")
    rot.inputs["Rotation"].default_value = (0, 0, 0.9)
    rot.inputs["Scale"].default_value = (1 / info["flis2_m"],) * 3
    b.nt.links.new(pos, rot.inputs["Vector"])
    n2 = b.tekstur(f"{cyc}/sjo_normal_2k.png", rot.outputs[0], False)
    n = b.vmath("SCALE", b.vmath("ADD", n1, n2), skala=0.5)
    pb = b.ny("ShaderNodeBsdfPrincipled")
    pb.inputs["Base Color"].default_value = (*info["tone_lin"], 1)
    pb.inputs["Roughness"].default_value = info["ruhet"]
    pb.inputs["IOR"].default_value = info["ior"]
    b.sett(pb.inputs["Normal"], b.normal_xy(n, info["normalstyrke"]))
    b.nt.links.new(pb.outputs[0], b.ut.inputs["Surface"])
    return b.m


def mat_glass(navn, tone, klart):
    """Vinduer: mørk, blank flate som speiler himmelen. Rekkverk: klart glass med svak speiling."""
    b = Bygger("MCTY_" + navn)
    if klart:
        tr = b.ny("ShaderNodeBsdfTransparent")
        tr.inputs["Color"].default_value = (0.90, 0.94, 0.95, 1)
        gl = b.ny("ShaderNodeBsdfGlossy")
        gl.inputs["Roughness"].default_value = 0.02
        fr = b.ny("ShaderNodeFresnel")
        fr.inputs["IOR"].default_value = 1.5
        mx = b.ny("ShaderNodeMixShader")
        b.nt.links.new(fr.outputs[0], mx.inputs[0])
        b.nt.links.new(tr.outputs[0], mx.inputs[1])
        b.nt.links.new(gl.outputs[0], mx.inputs[2])
        b.nt.links.new(mx.outputs[0], b.ut.inputs["Surface"])
    else:
        pb = b.ny("ShaderNodeBsdfPrincipled")
        pb.inputs["Base Color"].default_value = (tone[0] * 0.07, tone[1] * 0.07, tone[2] * 0.07, 1)
        pb.inputs["Roughness"].default_value = 0.03
        pb.inputs["IOR"].default_value = 1.5
        b.nt.links.new(pb.outputs[0], b.ut.inputs["Surface"])
    return b.m


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ressurser", default="/home/user/mcty-ressurser")
    p.add_argument("--glb", default="/tmp/mcty-glb", help="mappe med hus.glb og omg.glb uten Draco")
    p.add_argument("--ut", default="/tmp/mcty-test")
    p.add_argument("--himmel", default="ettermiddag")
    p.add_argument("--sol-asimut", type=float, default=255.0, help="hvor sola i himmelen skal stå, grader fra nord")
    p.add_argument("--eksponering", type=float, default=-0.8)
    p.add_argument("--straler", type=int, default=128)
    p.add_argument("--px", default="1600x900")
    p.add_argument("--kun")
    p.add_argument("--traer", help="data/traer.json fra laserdataene. Uten: lokale topper i kronehøyden")
    p.add_argument("--lagre", help="lagre scenen som .blend")
    p.add_argument("--uten-render", action="store_true", help="bare bygg scenen (og skriv trærne)")
    p.add_argument("--tuer", type=int, default=60000, help="antall forsøk på å plassere lave tuer rundt tomta")
    p.add_argument("--tue-radius", type=float, default=120.0)
    p.add_argument("--skriv-traer", help="skriv plasseringen av trærne som JSON, til webtesten")
    a = p.parse_args()
    os.makedirs(a.ut, exist_ok=True)
    cyc = os.path.join(a.ressurser, "materialer", "mcty")
    modell = json.load(open(os.path.join(ROT, "data/geitevikja.modell.json")))
    origo = modell["modellorigo"]
    minfo = json.load(open(os.path.join(ROT, "assets/3d/bibliotek/materialer/materialer.json")))["materialer"]
    himler = json.load(open(os.path.join(ROT, "assets/3d/bibliotek/himmel/himmel.json")))["himler"]
    meta, dtm, dom = oppskrift.les_omgivelser()
    vest, sor, side = meta["vest"] - origo["utm"][0], meta["sor"] - origo["utm"][1], meta["side_m"]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    for f in ("hus.glb", "omg.glb"):
        bpy.ops.import_scene.gltf(filepath=os.path.join(a.glb, f))
    sc = bpy.context.scene
    nett = [o for o in sc.objects if o.type == "MESH"]

    # ---- materialer
    toner = {k: v["farge"] for k, v in modell["materialer"].items() if isinstance(v, dict) and "farge" in v}
    mats = {
        "terreng": mat_terreng(cyc, os.path.join(a.ressurser, "terreng", "terrengkart.png"), origo["kote"], vest, sor, side),
        "plata": mat_flate("grus", cyc, minfo["grus"]["flis_m"]),
        "sjo": mat_sjo(cyc, minfo["sjo"]),
        "kledning": mat_flate("kledning", cyc, minfo["kledning"]["flis_m"], ovenfra=False, bump=0.35),
        "mork": mat_flate("mork", cyc, 1.0, ovenfra=False),
        "tak": mat_flate("tak", cyc, 2.0),
        "betong": mat_flate("betong", cyc, 2.5, ovenfra=False, bump=0.1),
        "mur": mat_flate("mur", cyc, 2.0, ovenfra=False, bump=0.25),
        "dekke": mat_flate("dekke", cyc, 2.0),
        "sokkel": mat_flate("sokkel", cyc, 2.0, ovenfra=False, bump=0.1),
        "glass": mat_glass("glass", toner["glass"], False),
        "rekkverk": mat_glass("rekkverk", toner["rekkverk"], True),
    }
    mats["fjernterreng"] = mats["terreng"]
    nabo = bpy.data.materials.new("MCTY_nabobygg")     # nabobygg er volumer uten detaljer: nøytral, matt flate
    nabo.use_nodes = True
    nabo.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.27, 0.26, 0.24, 1)
    nabo.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
    for o in nett:
        d = o.name.split("__")
        mnavn = d[2].split(".")[0] if len(d) > 2 else ""
        if len(d) > 3 and d[1] == "tak" and d[3].startswith("tak"):
            mnavn = "tak"
        if mnavn == "nabobygg":
            o.data.materials.clear()
            o.data.materials.append(nabo)
        if mnavn == "vegetasjon":
            o.hide_render = True          # kroneflatene erstattes av trær
        elif mnavn in mats:
            o.data.materials.clear()
            o.data.materials.append(mats[mnavn])
        for pl in o.data.polygons:
            pl.use_smooth = mnavn in ("terreng", "fjernterreng")

    # ---- trær
    bib = os.path.join(a.ressurser, "traer", "mcty-traer.blend")
    with bpy.data.libraries.load(bib, link=True) as (fra, til):
        til.objects = [n for n in fra.objects if n.split("_")[0] in ("furu", "gran", "bjork", "einer", "kratt", "lyng")]
    arter = {}
    for o in til.objects:
        arter.setdefault(o.name.split("_")[0], []).append(o)
    dg = bpy.context.evaluated_depsgraph_get()

    def bvh(filter_):
        V, F = [], []
        for o in nett:
            if not filter_(o.name):
                continue
            me = o.data
            n0 = len(V)
            V += [o.matrix_world @ v.co for v in me.vertices]
            F += [[n0 + i for i in pl.vertices] for pl in me.polygons]
        return BVHTree.FromPolygons(V, F)

    bakke = bvh(lambda n: "__terreng__" in n)
    hinder = bvh(lambda n: any(s in n for s in ("__plata__", "nabobygg", "hus-", "murer")))
    rng = np.random.default_rng(4)
    kandidater = []
    if a.traer and os.path.exists(a.traer):
        for t in json.load(open(a.traer))["traer"]:
            kandidater.append((t["x"], t["y"], t["hoyde"], t.get("type", "usikker")))
    else:
        from scipy import ndimage as nd
        chm = np.clip(nd.median_filter(dom - dtm, 3), 0, 30)
        g = nd.gaussian_filter(chm, 1.0)
        topp = (g == nd.maximum_filter(g, 5)) & (g > 1.3)
        for r, k in zip(*np.nonzero(topp)):
            kandidater.append((vest + k + 0.5 + rng.uniform(-0.4, 0.4), sor + side - r - 0.5 + rng.uniform(-0.4, 0.4), float(chm[r, k]), "usikker"))
    samling = bpy.data.collections.new("traer")
    sc.collection.children.link(samling)
    antall, plassert = {}, []
    for x, y, h, typ in kandidater:
        if hinder.ray_cast(Vector((x, y, 500)), Vector((0, 0, -1)))[0] is not None:
            continue
        treff = bakke.ray_cast(Vector((x, y, 500)), Vector((0, 0, -1)))[0]
        if treff is None or treff.z + origo["kote"] < 0.8:
            continue
        u = rng.random()
        if typ == "lovtre":
            art = "bjork" if h > 3 else "kratt"
        elif typ == "bartre":
            art = "einer" if h < 2.5 else ("gran" if u < 0.15 else "furu")
        elif h < 3.2:
            art = "einer" if u < 0.4 else ("kratt" if u < 0.8 else "furu")
        else:
            art = "furu" if u < 0.58 else ("bjork" if u < 0.88 else "gran")
        if art == "bjork" and h > 11:
            art = "furu"
        h = max(h, 1.0) * rng.uniform(0.95, 1.1)
        mal = arter[art][rng.integers(len(arter[art]))]
        o = bpy.data.objects.new(f"tre_{art}", mal.data)
        o.location = (x, y, treff.z - 0.05)
        b = h * rng.uniform(0.9, 1.15) * (1.25 if art in ("furu", "bjork") else 1.0)
        o.scale = (b, b, h)
        o.rotation_euler = (0, 0, rng.uniform(0, 6.28))
        plassert.append({"art": art, "x": round(x, 2), "y": round(y, 2), "z": round(treff.z - 0.05, 2),
                         "h": round(h, 2), "b": round(b, 2), "rot": round(o.rotation_euler.z, 2)})
        samling.objects.link(o)
        antall[art] = antall.get(art, 0) + 1
    # ---- bunnvegetasjon: lave tuer av lyng og kratt der oppskriften sier det vokser noe
    helning, kurv, tre = oppskrift.terrengkart(dtm, dom, meta["rute_m"])
    tuer, tueliste = 0, []
    for _ in range(a.tuer):
        rad, vin = a.tue_radius * math.sqrt(rng.random()), rng.uniform(0, 6.28)
        x, y = rad * math.cos(vin), rad * math.sin(vin)
        k, rr = int(x - vest), int(side - (y - sor))
        if not (0 <= k < dtm.shape[1] and 0 <= rr < dtm.shape[0]):
            continue
        w = oppskrift.vekter(dtm[rr, k], helning[rr, k], kurv[rr, k], rng.uniform(-0.6, 0.3), tre[rr, k])
        if rng.random() > w["lyng"] + 0.6 * w["mose"] + 0.35 * w["gress"]:
            continue
        if hinder.ray_cast(Vector((x, y, 500)), Vector((0, 0, -1)))[0] is not None:
            continue
        treff = bakke.ray_cast(Vector((x, y, 500)), Vector((0, 0, -1)))[0]
        if treff is None:
            continue
        u = rng.random()
        art = "lyng" if u < 0.86 else ("einer" if u < 0.94 else "kratt")
        mal = arter[art][rng.integers(len(arter[art]))]
        o = bpy.data.objects.new(f"tue_{art}", mal.data)
        o.location = (x, y, treff.z - 0.04)
        hh = rng.uniform(0.25, 0.5) if art == "lyng" else rng.uniform(0.5, 1.3)
        b_ = hh * rng.uniform(0.9, 1.5)
        o.scale = (b_, b_, hh)
        o.rotation_euler = (rng.normal(0, 0.12), rng.normal(0, 0.12), rng.uniform(0, 6.28))
        samling.objects.link(o)
        tuer += 1
        if art == "lyng" and math.hypot(x, y) < 62:
            tueliste.append([round(x, 1), round(y, 1), round(treff.z - 0.04, 1), round(hh, 2), round(b_, 2)])
    antall["tuer"] = tuer
    print("trær:", antall, flush=True)
    if a.skriv_traer:
        json.dump({"_merknad": "Testoppstilling fra testscene.py: x øst, y nord, z opp i modellens akser, meter. Ikke en registrering.",
                   "traer": plassert, "tuer_merknad": "Lyngtuer innenfor 62 m fra origo: [x, y, z, høyde, bredde]",
                   "tuer": tueliste}, open(a.skriv_traer, "w"), separators=(",", ":"), ensure_ascii=False)

    # ---- himmel
    hm = himler[a.himmel]
    verden = bpy.data.worlds.new("himmel")
    verden.use_nodes = True
    nt = verden.node_tree
    bg = nt.nodes["Background"]
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(os.path.join(a.ressurser, hm["cycles"]))
    tk, mp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping")
    if hm["sol"]:
        sx, sy, _ = hm["sol"]["blender_retning"]
        naa = math.atan2(sy, sx)
        mp.inputs["Rotation"].default_value = (0, 0, -((math.radians(90 - a.sol_asimut)) - naa))
    nt.links.new(tk.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs[0], env.inputs["Vector"])
    nt.links.new(env.outputs[0], bg.inputs["Color"])
    sc.world = verden

    # ---- kamera og render
    hjorner = [o.matrix_world @ Vector(c) for o in nett if o.name.startswith("hus-") for c in o.bound_box]
    midt = Vector([(min(h[i] for h in hjorner) + max(h[i] for h in hjorner)) / 2 for i in range(3)])
    kam = bpy.data.objects.new("kamera", bpy.data.cameras.new("kamera"))
    kam.data.sensor_fit = "VERTICAL"
    kam.data.clip_start, kam.data.clip_end = 0.3, 30000
    sc.collection.objects.link(kam)
    sc.camera = kam
    film = modell["film"]
    visning = {u["id"]: u for u in modell["viser"]["utsiktspunkt"]}
    oppsett = {
        "fra-sjosiden": next(s for s in film["stills"] if s["id"] == "fra-sjosiden"),
        "fugleperspektiv": visning["fugl"],
        "fra-vika": next(s for s in film["stills"] if s["id"] == "fra-vika"),
    }
    r = sc.render
    r.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = a.straler
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 8
    sc.cycles.transparent_max_bounces = 24
    sc.cycles.sample_clamp_indirect = 10
    r.use_persistent_data = True
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = a.eksponering
    r.resolution_x, r.resolution_y = (int(v) for v in a.px.split("x"))
    r.image_settings.file_format = "PNG"
    if a.lagre:
        bpy.ops.wm.save_as_mainfile(filepath=a.lagre)
    tider = {}
    for navn, u in oppsett.items():
        if a.kun and not navn.startswith(a.kun):
            continue
        if a.uten_render:
            break
        v = math.radians(u["retning_grader"])
        pos = Vector((midt.x + u["avstand_m"] * math.sin(v), midt.y + u["avstand_m"] * math.cos(v), u["kote"] - origo["kote"]))
        maal = midt.copy()
        if "ser_mot_kote" in u:
            maal.z = u["ser_mot_kote"] - origo["kote"]
        kam.location = pos
        kam.rotation_euler = (maal - pos).to_track_quat("-Z", "Y").to_euler()
        kam.data.angle_y = math.radians(u.get("bildevinkel_grader", film["bildevinkel_grader"]))
        r.filepath = os.path.join(a.ut, f"{navn}-{a.himmel}")
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        tider[f"{navn}-{a.himmel}"] = round(time.time() - t0, 1)
        print("rendret", r.filepath, tider[f"{navn}-{a.himmel}"], "s", flush=True)
    sti = os.path.join(a.ut, "tider.json")
    alle = json.load(open(sti)) if os.path.exists(sti) else {}
    alle.update({k: {"sekunder": v, "px": a.px, "straler": a.straler, "kjerner": os.cpu_count(), "traer": antall} for k, v in tider.items()})
    json.dump(alle, open(sti, "w"), indent=1)


if __name__ == "__main__":
    main()
