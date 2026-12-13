#!/usr/bin/env python3
"""Bygger trebiblioteket: Cycles-utgaver i en .blend og lette web-utgaver som GLB.

    python3 docs/3d-geitevikja/tools/bibliotek/lag_traer.py \
        --ressurser /home/user/mcty-ressurser --web assets/3d/bibliotek/traer

Krever at hent_ressurser.py er kjørt (kvist-, blad- og barkteksturer fra Poly Haven, CC0).
Gir:
  <ressurser>/traer/mcty-traer.blend       alle arter og varianter, 1 m høye, origo ved foten
  <ressurser>/traer/prosedyrisk/*.png      bark til bjørk, laget her
  <web>/<art>.glb                          LOD0, LOD1 og LOD2 (kryssplan) med ett atlas i WebP
  <web>/traer.json                         mål og anbefalte avstander
GLB-filene er ikke Draco-komprimert her. Det gjøres av bygg_bibliotek.sh etterpå.
"""
import argparse
import io
import json
import os
import struct
import sys
import time

import bpy
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tregen as tg  # noqa: E402

FRØ = 20261212
ATLAS = 1024

# Kvistatlas per art: (mappe, diff, alfa, normal, ruhet, ruter i piksler ved 2048, fargetone, gjennomlysning)
# rute: (x0, y0, x1, y1, fot) der fot er 'n' (nederst) eller 'v' (venstre)
ROT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
KVIST = {
    "furu": ("pine_tree_01", "twig_diff", "twig_alpha", "twig_nor_gl", "twig_rough",
             [(73, 90, 450, 905, "n"), (1334, 701, 1918, 1061, "v")], (0.75, 1.15, 1.10), 0.18),
    "gran": ("fir_sapling_medium", "twigs_diff", "twigs_alpha", "twigs_nor_gl", "twigs_rough",
             [(387, 95, 878, 638, "n"), (1336, 82, 1921, 755, "n"), (626, 819, 1320, 1588, "n"),
              (1299, 926, 1961, 1700, "n"), (1010, 532, 1292, 819, "n")], (0.70, 0.95, 1.50), 0.15),
    "bjork": ("shrub_03", "diff", "alpha", "nor_gl", "rough",
              [(650, 247, 1059, 738, "n"), (109, 82, 541, 619, "n"), (102, 1380, 496, 1853, "n"), (978, 1236, 1534, 1932, "n")],
              (0.42, 0.74, 1.00), 0.45),
}
KVIST["einer"] = KVIST["gran"][:6] + ((0.90, 1.05, 2.2), 0.12)
KVIST["kratt"] = KVIST["bjork"][:6] + ((0.48, 0.70, 1.15), 0.45)
KVIST["lyng"] = KVIST["gran"][:6] + ((1.40, 0.92, 1.35), 0.12)

# Bark: (mappe hos Poly Haven, rampe [(t, (r,g,b), teksturstyrke)]). t = bark_t fra tregen.
BARK = {
    "furu": ("pine_tree_01", [(0.0, (0.10, 0.08, 0.07), 1.0), (0.45, (0.13, 0.085, 0.06), 1.0), (0.7, (0.30, 0.13, 0.055), 0.6), (1.0, (0.24, 0.11, 0.05), 0.5)]),
    "gran": ("fir_tree_01", [(0.0, (0.085, 0.07, 0.06), 1.0), (1.0, (0.10, 0.07, 0.055), 1.0)]),
    "bjork": (None, [(0.0, (0.03, 0.028, 0.026), 1.0), (0.10, (0.12, 0.11, 0.10), 1.0), (0.2, (0.50, 0.485, 0.45), 1.0), (0.85, (0.44, 0.42, 0.385), 1.0), (0.95, (0.06, 0.035, 0.03), 0.3), (1.0, (0.04, 0.025, 0.02), 0.3)]),
    "einer": ("fir_tree_01", [(0.0, (0.11, 0.075, 0.055), 1.0), (1.0, (0.11, 0.075, 0.055), 1.0)]),
    "kratt": ("fir_tree_01", [(0.0, (0.07, 0.06, 0.055), 0.6), (1.0, (0.05, 0.035, 0.03), 0.4)]),
    "lyng": ("fir_tree_01", [(0.0, (0.06, 0.04, 0.03), 0.5), (1.0, (0.06, 0.04, 0.03), 0.5)]),
}

# Web: antall kort per LOD
WEB = {"furu": (60, 28), "gran": (84, 30), "bjork": (72, 28), "einer": (44, 16), "kratt": (36, 14), "lyng": (30, 10)}


def finn(mappe, rid, kart):
    d = os.path.join(mappe, "traer", rid)
    for f in sorted(os.listdir(d)):
        if f"_{kart}_2k" in f:
            return os.path.join(d, f)
    raise FileNotFoundError(f"{rid} {kart}. Kjør hent_ressurser.py.")


def uv_ruter(ruter):
    ut = []
    for x0, y0, x1, y1, fot in ruter:
        u0, u1, v0, v1 = x0 / 2048, x1 / 2048, 1 - y1 / 2048, 1 - y0 / 2048
        if fot == "n":
            ut.append([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
        else:  # fot til venstre, kvisten peker mot høyre
            ut.append([(u0, v1), (u0, v0), (u1, v0), (u1, v1)])
    return ut


def rampe(stopp, t):
    t = np.asarray(t, float)
    ts = [s[0] for s in stopp]
    c = np.stack([np.interp(t, ts, [s[1][i] for s in stopp]) for i in range(3)], -1)
    k = np.interp(t, ts, [s[2] for s in stopp])
    return c, k


def bjork_bark(sti, n=1024):
    """Hvit never med mørke lentiseller. Flislagt i begge retninger. Gråtone, snitt ca. 1."""
    rng = np.random.default_rng(FRØ)
    a = np.ones((n, n), np.float32)
    for _ in range(900):
        y, x = rng.integers(0, n, 2)
        l, h = rng.integers(8, 90), rng.integers(1, 4)
        m = rng.uniform(0.25, 0.7)
        xs = (np.arange(x, x + l) % n)
        for dy in range(h):
            a[(y + dy) % n, xs] *= m
    for _ in range(60):  # større sår
        y, x = rng.integers(0, n, 2)
        yy, xx = np.ogrid[:n, :n]
        dy = np.minimum(abs(yy - y), n - abs(yy - y)) / rng.uniform(6, 16)
        dx = np.minimum(abs(xx - x), n - abs(xx - x)) / rng.uniform(15, 50)
        a *= 1 - 0.75 * np.exp(-(dx ** 2 + dy ** 2))
    stoy = ndi.gaussian_filter(rng.normal(0, 1, (n, n)), (1.2, 6), mode="wrap")
    a *= 1 + 0.5 * stoy / abs(stoy).max()
    a = ndi.gaussian_filter(a, 0.7, mode="wrap")
    a = np.clip(a / a.mean(), 0, 1.4)
    Image.fromarray((np.clip(a / 1.4, 0, 1) * 255).astype(np.uint8)).save(sti)
    return a


# --------------------------------------------------------------------------- Blender

def bilde(sti, farge=True):
    b = bpy.data.images.load(sti, check_existing=True)
    b.colorspace_settings.name = "sRGB" if farge else "Non-Color"
    return b


def mat_kvist(art, mappe):
    rid, d, a, nor, ru, _, tone, gjennom = KVIST[art]
    m = bpy.data.materials.new(f"kvist_{art}")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N = nt.nodes.new
    ut = N("ShaderNodeOutputMaterial")
    pb = N("ShaderNodeBsdfPrincipled")
    td, ta, tn, tr = [N("ShaderNodeTexImage") for _ in range(4)]
    td.image = bilde(finn(mappe, rid, d))
    ta.image = bilde(finn(mappe, rid, a), False)
    tn.image = bilde(finn(mappe, rid, nor), False)
    tr.image = bilde(finn(mappe, rid, ru), False)
    mix = N("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1
    att = N("ShaderNodeAttribute")
    att.attribute_name = "farge"
    ton = N("ShaderNodeMix")
    ton.data_type = "RGBA"
    ton.blend_type = "MULTIPLY"
    ton.inputs["Factor"].default_value = 1
    ton.inputs["B"].default_value = (*tone, 1)
    nt.links.new(td.outputs["Color"], ton.inputs["A"])
    nt.links.new(ton.outputs["Result"], mix.inputs["A"])
    nt.links.new(att.outputs["Color"], mix.inputs["B"])
    nm = N("ShaderNodeNormalMap")
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(mix.outputs["Result"], pb.inputs["Base Color"])
    nt.links.new(tr.outputs["Color"], pb.inputs["Roughness"])
    nt.links.new(nm.outputs["Normal"], pb.inputs["Normal"])
    tl = N("ShaderNodeBsdfTranslucent")
    lys = N("ShaderNodeMix")
    lys.data_type = "RGBA"
    lys.blend_type = "MULTIPLY"
    lys.inputs["Factor"].default_value = 1
    lys.inputs["B"].default_value = (1.0, 1.0, 0.55, 1)
    nt.links.new(mix.outputs["Result"], lys.inputs["A"])
    nt.links.new(lys.outputs["Result"], tl.inputs["Color"])
    ms = N("ShaderNodeMixShader")
    ms.inputs[0].default_value = gjennom
    nt.links.new(pb.outputs[0], ms.inputs[1])
    nt.links.new(tl.outputs[0], ms.inputs[2])
    tp = N("ShaderNodeBsdfTransparent")
    ma = N("ShaderNodeMixShader")
    # skarp alfa: klipp ved 0,5 så Cycles slipper halvgjennomsiktige flater
    gr = N("ShaderNodeMath")
    gr.operation = "GREATER_THAN"
    gr.inputs[1].default_value = 0.5
    nt.links.new(ta.outputs["Color"], gr.inputs[0])
    nt.links.new(gr.outputs[0], ma.inputs[0])
    nt.links.new(tp.outputs[0], ma.inputs[1])
    nt.links.new(ms.outputs[0], ma.inputs[2])
    nt.links.new(ma.outputs[0], ut.inputs[0])
    return m


def mat_bark(art, mappe, bjork_sti):
    rid, stopp = BARK[art]
    m = bpy.data.materials.new(f"bark_{art}")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N = nt.nodes.new
    ut = N("ShaderNodeOutputMaterial")
    pb = N("ShaderNodeBsdfPrincipled")
    pb.inputs["Roughness"].default_value = 0.85
    att = N("ShaderNodeAttribute")
    att.attribute_name = "bark_t"
    cr = N("ShaderNodeValToRGB")
    el = cr.color_ramp.elements
    while len(el) > 1:
        el.remove(el[-1])
    for i, (t, c, _) in enumerate(stopp):
        e = el[0] if i == 0 else el.new(t)
        e.position = t
        e.color = (*c, 1)
    nt.links.new(att.outputs["Fac"], cr.inputs[0])
    td = N("ShaderNodeTexImage")
    if rid:
        td.image = bilde(finn(mappe, rid, "bark_diff"))
        tn = N("ShaderNodeTexImage")
        tn.image = bilde(finn(mappe, rid, "bark_nor_gl"), False)
        nm = N("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 1.5
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], pb.inputs["Normal"])
        px = np.asarray(td.image.pixels[:], np.float32).reshape(-1, 4)[::97, :3]
        snitt = float((px @ np.array([0.2126, 0.7152, 0.0722], np.float32)).mean())
    else:
        td.image = bilde(bjork_sti, False)
        bu = N("ShaderNodeBump")
        bu.inputs["Strength"].default_value = 0.3
        nt.links.new(td.outputs["Color"], bu.inputs["Height"])
        nt.links.new(bu.outputs["Normal"], pb.inputs["Normal"])
        snitt = 1 / 1.4
    # farge = rampe * (teksturens lyshet / snitt)
    bw = N("ShaderNodeRGBToBW")
    nt.links.new(td.outputs["Color"], bw.inputs[0])
    dv = N("ShaderNodeMath")
    dv.operation = "DIVIDE"
    dv.inputs[1].default_value = snitt
    nt.links.new(bw.outputs[0], dv.inputs[0])
    mix = N("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.85
    nt.links.new(cr.outputs["Color"], mix.inputs["A"])
    nt.links.new(dv.outputs[0], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], pb.inputs["Base Color"])
    nt.links.new(pb.outputs[0], ut.inputs[0])
    return m


def nett_objekt(navn, deler, materialer):
    """deler: liste av (V, N, UV, F, attributt-dict, materialindeks)."""
    V = np.concatenate([d[0] for d in deler])
    forsk = np.cumsum([0] + [len(d[0]) for d in deler])
    F = np.concatenate([d[3] + forsk[i] for i, d in enumerate(deler)])
    me = bpy.data.meshes.new(navn)
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", V.astype(np.float32).ravel())
    me.loops.add(len(F) * 3)
    me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel())
    me.polygons.add(len(F))
    me.polygons.foreach_set("loop_start", np.arange(0, len(F) * 3, 3, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(len(F), 3, np.int32))
    mi = np.concatenate([np.full(len(d[3]), d[5], np.int32) for d in deler])
    me.polygons.foreach_set("material_index", mi)
    me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
    me.update(calc_edges=True)
    uv = me.uv_layers.new(name="UVMap")
    UV = np.concatenate([d[2] for d in deler])
    uv.data.foreach_set("uv", UV[F.ravel()].astype(np.float32).ravel())
    for an in ("bark_t", "farge"):
        a = me.attributes.new(an, "FLOAT", "POINT")
        a.data.foreach_set("value", np.concatenate([d[4].get(an, np.ones(len(d[0]))) for d in deler]).astype(np.float32))
    # Ingen egne normaler i Cycles-versjonen: bøyde normaler på kort gir svarte flater når
    # de avviker mer enn 90 grader fra flatenormalen. Web-versjonen bruker dem (se bygg_web).
    for m in materialer:
        me.materials.append(m)
    ob = bpy.data.objects.new(navn, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def bygg_cycles(art, frø, mappe, mats):
    """Hele treet som geometri. Gir (objekt, info) der info brukes av web-utgaven."""
    gen = tg.ARTER[art][0]
    rng = np.random.default_rng(frø)
    H, ror, fester, grein = gen(rng)
    ruter = uv_ruter(KVIST[art][5])
    # noen få greinvarianter deles av alle fester
    varianter = []
    for i in range(4):
        gr, gk = grein(np.random.default_rng(frø * 7 + i))
        varianter.append((gr, gk, tg.kort_nett(gk, ruter)))
    deler = []
    for pts, rad, bt in ror:
        V, N, UV, F, T = tg.ror_nett(pts, rad, 10 if rad[0] > 0.06 else 6 if rad[0] > 0.02 else 4, uv_flis=0.9, t=bt)
        deler.append([V, N, UV, F, {"bark_t": T}, 0])
    valg = rng.integers(0, len(varianter), len(fester))
    for M, vi in zip(fester, valg):
        gr, gk, (V, N, UV, F, C) = varianter[vi]
        V2, N2 = tg.transformer(M, V, N)
        deler.append([V2, N2, UV, F, {"farge": C}, 1])
        s = np.linalg.norm(M[:3, 0])
        for pts, rad, bt in gr:
            Vr, Nr, UVr, Fr, Tr = tg.ror_nett(pts, rad, 4, uv_flis=0.9, t=bt)
            Vr, Nr = tg.transformer(M, Vr, Nr)
            deler.append([Vr, Nr, UVr, Fr, {"bark_t": Tr}, 0])
    topp = max(d[0][:, 2].max() for d in deler)
    for d in deler:
        d[0] = d[0] / topp
    ob = nett_objekt(f"{art}_{frø % 100:02d}", deler, mats)
    P = np.concatenate([d[0] for d in deler if d[5] == 1])
    info = dict(H=H, topp=topp, ror=ror, fester=fester, valg=valg, varianter=varianter, grein=grein,
                radius=float(np.percentile(np.hypot(P[:, 0], P[:, 1]), 97)),
                krone_bunn=float(np.percentile(P[:, 2], 2)))
    ob["art"] = art
    ob["virkelig_hoyde_m"] = H
    ob["kroneradius_ved_1m"] = info["radius"]
    return ob, info


# --------------------------------------------------------------------------- rendering

def render_oppsett(px):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 6
    sc.cycles.transparent_max_bounces = 24
    sc.render.film_transparent = True
    sc.render.resolution_x = sc.render.resolution_y = px
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.threads_mode = "AUTO"
    w = bpy.data.worlds.get("jevn") or bpy.data.worlds.new("jevn")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.25
    sc.world = w
    kam = bpy.data.objects.get("orto")
    if not kam:
        kam = bpy.data.objects.new("orto", bpy.data.cameras.new("orto"))
        sc.collection.objects.link(kam)
    kam.data.type = "ORTHO"
    kam.data.clip_start, kam.data.clip_end = 0.01, 100
    sc.camera = kam
    return sc, kam


def orto(ob_synlig, senter, se, opp, side, px, sti):
    """Ortografisk bilde av ob_synlig. Bildet dekker side x side rundt senter. Gir RGBA uint8."""
    from mathutils import Matrix, Vector
    sc, kam = render_oppsett(px)
    for o in sc.collection.objects:
        if o.type == "MESH":
            o.hide_render = o.name != ob_synlig.name
    se, opp = tg.enhet(se), np.asarray(opp, float)
    hoyre = tg.enhet(np.cross(se, opp))
    opp = np.cross(hoyre, se)
    R = np.stack([hoyre, opp, -se], 1)
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = np.asarray(senter) - se * 30
    kam.matrix_world = Matrix(M.tolist())
    kam.data.ortho_scale = side
    sc.render.filepath = sti
    bpy.ops.render.render(write_still=True)
    return np.array(Image.open(sti).convert("RGBA")), hoyre, opp


def fyll_kanter(rgba):
    """Sprer fargen fra nærmeste dekkende piksel ut i det gjennomsiktige, mot mørke render ved mipmapping."""
    a = rgba[..., 3]
    idx = ndi.distance_transform_edt(a < 32, return_distances=False, return_indices=True)
    ut = rgba.copy()
    ut[..., :3] = rgba[..., :3][idx[0], idx[1]]
    return ut


def avpremultipliser(rgba):
    return rgba  # PNG fra Blender er allerede rett alfa


# --------------------------------------------------------------------------- web

def lengst_fra(P, n, rng):
    """Velger n punkter med jevn spredning."""
    valgt = [int(rng.integers(len(P)))]
    d = np.linalg.norm(P - P[valgt[0]], axis=1)
    while len(valgt) < min(n, len(P)):
        i = int(np.argmax(d))
        valgt.append(i)
        d = np.minimum(d, np.linalg.norm(P - P[i], axis=1))
    return valgt


class Atlas:
    def __init__(self):
        self.b = np.zeros((ATLAS, ATLAS, 4), np.uint8)

    def sett(self, celle, rgba):
        """celle = (x0, y0, x1, y1) i piksler, origo øverst til venstre."""
        x0, y0, x1, y1 = celle
        im = Image.fromarray(rgba).resize((x1 - x0, y1 - y0), Image.LANCZOS)
        self.b[y0:y1, x0:x1] = np.array(im)

    @staticmethod
    def uv(celle, u, v, marg=3):
        """u, v i 0..1 innenfor cella (v opp) til atlas-uv (v opp)."""
        x0, y0, x1, y1 = celle
        x = x0 + marg + u * (x1 - x0 - 2 * marg)
        y = y1 - marg - v * (y1 - y0 - 2 * marg)
        return np.stack([x / ATLAS, 1 - y / ATLAS], -1)


CELLE = {"topp": (0, 0, 512, 512), "bark": (512, 0, 640, 512), "side": (640, 0, 1024, 512),
         "imp0": (0, 512, 512, 1024), "imp1": (512, 512, 1024, 1024)}


def bygg_web(art, ob, info, mappe, tmp, bjork_a):
    rng = np.random.default_rng(FRØ)
    atlas = Atlas()
    topp = info["topp"]
    # --- bilder av én grein, ovenfra og fra siden
    gr, gk, (V, N, UV, F, C) = info["varianter"][0]
    deler = [[V, N, UV, F, {"farge": C}, 1]]
    for pts, rad, bt in gr:
        Vr, Nr, UVr, Fr, Tr = tg.ror_nett(pts, rad, 4, uv_flis=0.9, t=bt)
        deler.append([Vr, Nr, UVr, Fr, {"bark_t": Tr}, 0])
    gob = nett_objekt(f"grein_{art}", deler, list(ob.data.materials))
    lo, hi = V.min(0) - 0.01, V.max(0) + 0.01
    sen = (lo + hi) / 2
    side = float(max(hi - lo)) * 1.02
    px = 1024

    def utsnitt(bilde, hoyre, opp, a0, a1):
        # a0, a1: bbox-hjørner projisert på (hoyre, opp), i bildekoordinater
        u0, u1 = sorted([((a0 - sen) @ hoyre) / side + 0.5, ((a1 - sen) @ hoyre) / side + 0.5])
        v0, v1 = sorted([((a0 - sen) @ opp) / side + 0.5, ((a1 - sen) @ opp) / side + 0.5])
        return bilde[int((1 - v1) * px):int((1 - v0) * px), int(u0 * px):int(u1 * px)]

    # ovenfra: bilde opp = +x (framover), høyre = -y  (se = -z, opp = x)
    b, h_, o_ = orto(gob, sen, (0, 0, -1), (1, 0, 0), side, px, f"{tmp}/{art}_topp.png")
    atlas.sett(CELLE["topp"], fyll_kanter(utsnitt(b, h_, o_, lo, hi)))
    topp_akser = (h_, o_)
    # fra siden: se = +y, opp = +x
    b, h_, o_ = orto(gob, sen, (0, 1, 0), (1, 0, 0), side, px, f"{tmp}/{art}_side.png")
    atlas.sett(CELLE["side"], fyll_kanter(utsnitt(b, h_, o_, lo, hi)))
    side_akser = (h_, o_)
    bpy.data.objects.remove(gob)

    def grein_kort(M, skala=1.0):
        """To kryssede kort i greinens lokale akser. Gir (V (8,3), UV (8,2), plan-normaler (8,3))."""
        ut_v, ut_uv, ut_n = [], [], []
        for (hh, oo), celle, nrm in ((topp_akser, "topp", np.array([0, 0, 1.0])), (side_akser, "side", np.array([0, -1.0, 0]))):
            hj = []
            for su, sv in ((0, 0), (1, 0), (1, 1), (0, 1)):
                # hjørne i bbox langs bildeaksene
                e_h = ((lo - sen) @ hh, (hi - sen) @ hh)
                e_o = ((lo - sen) @ oo, (hi - sen) @ oo)
                ph = min(e_h) + su * (max(e_h) - min(e_h))
                po = min(e_o) + sv * (max(e_o) - min(e_o))
                p = sen + hh * ph + oo * po
                p = np.array([p[0], p[1] * skala, p[2] * skala]) if skala != 1 else p
                p[0] *= skala if skala != 1 else 1
                hj.append(p)
                ut_uv.append(Atlas.uv(CELLE[celle], su, sv))
            ut_v += hj
            ut_n += [nrm] * 4
        Vv, Nn = tg.transformer(M, np.array(ut_v), np.array(ut_n))
        return Vv / topp, np.array(ut_uv), Nn

    # --- bark-stripe: bark_t langs v
    rid, stopp = BARK[art]
    hh_, ww_ = 512, 128
    if rid:
        tex = np.array(Image.open(finn(mappe, rid, "bark_diff")).convert("L").resize((512, 512), Image.LANCZOS), np.float32) / 255
        tex = np.tile(tex[:, :256], (2, 1))[:1024:2, ::2]  # 512 x 128, flislagt vannrett
        tex = tex / tex.mean()
    else:
        tex = np.array(Image.fromarray((bjork_a / 1.4 * 255).astype(np.uint8)).resize((ww_, hh_), Image.LANCZOS), np.float32) / 255 * 1.4
    tt = np.linspace(1, 0, hh_)[:, None] * np.ones((1, ww_))
    cc, kk = rampe(stopp, tt)
    lin = cc * (1 + (tex[..., None] - 1) * 0.85 * kk[..., None])
    srgb = np.clip(lin, 0, 1) ** (1 / 2.2)
    atlas.sett(CELLE["bark"], np.dstack([srgb * 255, np.full((hh_, ww_), 255)]).astype(np.uint8))

    # --- impostor: hele treet fra to sider
    W = 2 * info["radius"] * 1.12
    W = max(W, 0.35)
    imp = []
    for i, az in enumerate((0.0, np.pi / 2)):
        se = np.array([-np.cos(az), -np.sin(az), 0])
        b, h_, o_ = orto(ob, (0, 0, 0.51), se, (0, 0, 1), 1.02, px, f"{tmp}/{art}_imp{i}.png")
        # bildet dekker 1,02 x 1,02; kortet er W bredt
        x0 = int(px * (0.5 - W / 2 / 1.02))
        x1 = px - x0
        atlas.sett(CELLE[f"imp{i}"], fyll_kanter(b[:, max(0, x0):x1]))
        imp.append((h_, W))

    # --- nett
    Pf = np.array([M[:3, 3] for M in info["fester"]]) / topp
    senter = np.array([0, 0, (info["krone_bunn"] + 1) / 2])
    utstr = max(info["radius"], (1 - info["krone_bunn"]) / 2)

    def bark_ror(min_r, sider_stor, sider_liten, steg):
        Vs, Ns, UVs, Fs, n0 = [], [], [], [], 0
        for pts, rad, bt in info["ror"]:
            if rad[0] < min_r:
                continue
            idx = np.unique(np.concatenate([np.arange(0, len(pts), steg), [len(pts) - 1]]))
            V, N, UV, F, T = tg.ror_nett(pts[idx], rad[idx], sider_stor if rad[0] > 0.06 else sider_liten, t=bt[idx])
            uv = Atlas.uv(CELLE["bark"], UV[:, 0], T)
            Vs.append(V / topp)
            Ns.append(N)
            UVs.append(uv)
            Fs.append(F + n0)
            n0 += len(V)
        if not Vs:
            return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 2)), np.zeros((0, 3), int)
        return np.concatenate(Vs), np.concatenate(Ns), np.concatenate(UVs), np.concatenate(Fs)

    def kort_lod(antall):
        valgt = lengst_fra(Pf, antall, rng)
        skala = float(np.clip(np.sqrt(len(Pf) / len(valgt)) * 0.9, 1.0, 2.6))
        Vs, Ns, UVs, Cs, Fs, n0 = [], [], [], [], [], 0
        for i in valgt:
            V, UV, Npl = grein_kort(info["fester"][i], skala)
            ut = tg.enhet(V - senter)
            Npl = Npl * np.sign(np.sum(Npl * ut, 1, keepdims=True) + 1e-6)
            N = tg.enhet(0.3 * Npl + 0.7 * ut + np.array([0, 0, 0.25]))
            avst = np.linalg.norm((V - senter) / np.array([utstr, utstr, (1 - info["krone_bunn"]) / 2 + 1e-6]), axis=1)
            c = np.clip(0.55 + 0.5 * np.clip(avst, 0, 1), 0, 1) * rng.uniform(0.9, 1.0)
            Vs.append(V)
            Ns.append(N)
            UVs.append(UV)
            Cs.append(c)
            for q in (0, 4):
                Fs.append(np.array([[0, 1, 2], [0, 2, 3], [2, 1, 0], [3, 2, 0]]) + n0 + q)  # begge sider, samme normal
            n0 += 8
        return np.concatenate(Vs), np.concatenate(Ns), np.concatenate(UVs), np.concatenate(Fs), np.concatenate(Cs)

    lod = {}
    n0, n1 = WEB[art]
    busk = art in ("einer", "kratt", "lyng")
    for navn, ant, ror_arg in (("LOD0", n0, (0.018 if busk else 0.035, 7, 4, 1 if busk else 2)), ("LOD1", n1, (0.2 if busk else 0.07, 5, 3, 3))):
        Vb, Nb, UVb, Fb = bark_ror(*ror_arg)
        Vk, Nk, UVk, Fk, Ck = kort_lod(ant)
        lod[navn] = dict(V=np.concatenate([Vb, Vk]), N=np.concatenate([Nb, Nk]), UV=np.concatenate([UVb, UVk]),
                         F=np.concatenate([Fb, Fk + len(Vb)]), C=np.concatenate([np.ones(len(Vb)), Ck]))
    # LOD2: to kryssede plan
    Vs, Ns, UVs, Fs = [], [], [], []
    for i, (h_, Wk) in enumerate(imp):
        hj = [(-0.5, 0), (0.5, 0), (0.5, 1), (-0.5, 1)]
        V = np.array([h_ * a * Wk + np.array([0, 0, 1.02 * b]) for a, b in hj])
        se = np.cross(h_, [0, 0, 1])
        Ns.append(tg.enhet(np.array([h_ * a * 1.2 + np.array([0, 0, 0.6]) for a, b in hj])))
        Vs.append(V)
        UVs.append(np.array([Atlas.uv(CELLE[f"imp{i}"], a + 0.5, b, marg=1) for a, b in hj]))
        Fs.append(np.array([[0, 1, 2], [0, 2, 3], [2, 1, 0], [3, 2, 0]]) + 4 * i)
    lod["LOD2"] = dict(V=np.concatenate(Vs), N=np.concatenate(Ns), UV=np.concatenate(UVs), F=np.concatenate(Fs), C=np.ones(8))
    return atlas.b, lod


def skriv_glb(sti, art, lod, atlas_rgba, kvalitet, alfa_kvalitet=40):
    """Minimal GLB: ett materiale, ett atlas (WebP), ett nett per LOD."""
    buf = io.BytesIO()
    Image.fromarray(atlas_rgba).save(buf, "WEBP", quality=kvalitet, method=6, alpha_quality=alfa_kvalitet)
    webp = buf.getvalue()
    bin_ = bytearray()
    views, acc, meshes, nodes = [], [], [], []

    def legg(data, target=None):
        while len(bin_) % 4:
            bin_.append(0)
        v = {"buffer": 0, "byteOffset": len(bin_), "byteLength": len(data)}
        if target:
            v["target"] = target
        bin_.extend(data)
        views.append(v)
        return len(views) - 1

    def aks(arr, typ, comp, target, minmax=False):
        a = {"bufferView": legg(arr.tobytes(), target), "componentType": comp, "count": len(arr), "type": typ}
        if minmax:
            a["min"], a["max"] = arr.min(0).tolist(), arr.max(0).tolist()
        acc.append(a)
        return len(acc) - 1

    for navn in ("LOD0", "LOD1", "LOD2"):
        L = lod[navn]
        # glTF: y opp. Blender (x, y, z) -> (x, z, -y)
        V = np.stack([L["V"][:, 0], L["V"][:, 2], -L["V"][:, 1]], 1).astype(np.float32)
        N = np.stack([L["N"][:, 0], L["N"][:, 2], -L["N"][:, 1]], 1).astype(np.float32)
        UV = np.stack([L["UV"][:, 0], 1 - L["UV"][:, 1]], 1).astype(np.float32)
        C = np.repeat((np.clip(L["C"], 0, 1)[:, None] * 255).astype(np.uint8), 4, 1)
        C[:, 3] = 255
        prim = {"attributes": {"POSITION": aks(V, "VEC3", 5126, 34962, True), "NORMAL": aks(N, "VEC3", 5126, 34962),
                               "TEXCOORD_0": aks(UV, "VEC2", 5126, 34962)},
                "indices": aks(L["F"].astype(np.uint16).ravel(), "SCALAR", 5123, 34963), "material": 0}
        ci = aks(C, "VEC4", 5121, 34962)
        acc[ci]["normalized"] = True
        prim["attributes"]["COLOR_0"] = ci
        meshes.append({"name": f"{art}_{navn}", "primitives": [prim]})
        nodes.append({"name": f"{art}_{navn}", "mesh": len(meshes) - 1})
    bv = legg(webp)
    g = {"asset": {"version": "2.0", "generator": "MCTY lag_traer.py"},
         "extensionsUsed": ["EXT_texture_webp"], "extensionsRequired": ["EXT_texture_webp"],
         "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes,
         "materials": [{"name": f"tre_{art}", "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0, "roughnessFactor": 0.9},
                        "alphaMode": "MASK", "alphaCutoff": 0.4, "doubleSided": False}],
         "textures": [{"extensions": {"EXT_texture_webp": {"source": 0}}, "sampler": 0}],
         "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}],
         "images": [{"bufferView": bv, "mimeType": "image/webp", "name": f"atlas_{art}"}],
         "accessors": acc, "bufferViews": views, "buffers": [{"byteLength": 0}]}
    while len(bin_) % 4:
        bin_.append(0)
    g["buffers"][0]["byteLength"] = len(bin_)
    js = json.dumps(g, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    with open(sti, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(bin_)))
        f.write(struct.pack("<I4s", len(js), b"JSON") + js)
        f.write(struct.pack("<I4s", len(bin_), b"BIN\0") + bin_)
    return len(webp)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ressurser", default="/home/user/mcty-ressurser")
    p.add_argument("--web", default=os.path.join(ROT, "assets/3d/bibliotek/traer"))
    p.add_argument("--tmp", default="/tmp/mcty-traer")
    p.add_argument("--kun")
    p.add_argument("--kvalitet", type=int, default=55)
    p.add_argument("--maks-kb", type=int, default=165)
    a = p.parse_args()
    os.makedirs(a.web, exist_ok=True)
    os.makedirs(a.tmp, exist_ok=True)
    pros = os.path.join(a.ressurser, "traer", "prosedyrisk")
    os.makedirs(pros, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bjork_sti = os.path.join(pros, "bjork_bark_1k.png")
    bjork_a = bjork_bark(bjork_sti)
    oversikt = {}
    for art, (gen, nvar, navn, latin) in tg.ARTER.items():
        if a.kun and art != a.kun:
            continue
        t0 = time.time()
        mats = [mat_bark(art, a.ressurser, bjork_sti), mat_kvist(art, a.ressurser)]
        obs = []
        for v in range(nvar):
            ob, info = bygg_cycles(art, FRØ + 13 * v + sum(map(ord, art)), a.ressurser, mats)
            ob.name = f"{art}_{v + 1}"
            ob.location = (0, 0, 0)
            obs.append((ob, info))
        ob, info = obs[0]
        atlas, lod = bygg_web(art, ob, info, a.ressurser, a.tmp, bjork_a)
        Image.fromarray(atlas).save(f"{a.tmp}/{art}_atlas.png")
        sti = os.path.join(a.web, f"{art}.glb")
        # Stram inn kvalitet og størrelse til arten holder seg under budsjettet (150 kB).
        for px, kv, ak in ((1024, a.kvalitet, 40), (896, a.kvalitet, 40), (768, a.kvalitet, 40), (768, 50, 25), (640, 50, 30), (512, 45, 30)):
            at = atlas if px == 1024 else np.asarray(Image.fromarray(atlas).resize((px, px), Image.LANCZOS))
            nb = skriv_glb(sti, art, lod, at, kv, ak)
            if os.path.getsize(sti) <= a.maks_kb * 1000:
                break
        atlas_px = px
        oversikt[art] = {
            "navn": navn, "latin": latin, "fil": f"{art}.glb",
            "hoyde_i_fil_m": 1.0, "atlas_px": atlas_px, "typisk_hoyde_m": info["H"], "kroneradius_ved_1m": round(info["radius"], 3),
            "krone_starter_ved": round(info["krone_bunn"], 3),
            "lod": {k: {"node": f"{art}_{k}", "trekanter": int(len(v["F"]))} for k, v in lod.items()},
            "cycles": [o.name for o, _ in obs], "cycles_trekanter": [len(o.data.polygons) for o, _ in obs],
        }
        print(f"{art}: {time.time() - t0:.0f} s, atlas {nb / 1e3:.0f} kB, glb {os.path.getsize(sti) / 1e3:.0f} kB, "
              f"LOD {[len(v['F']) for v in lod.values()]}, Cycles {[len(o.data.polygons) for o, _ in obs]}", flush=True)
    if not a.kun:
        for o in bpy.context.scene.collection.objects:
            o.hide_render = False
        for i, o in enumerate([o for o in bpy.data.objects if o.type == "MESH"]):
            o.location = (i * 1.2, 0, 0)
        for im in bpy.data.images:
            if im.filepath:
                im.filepath = bpy.path.relpath(im.filepath, start=os.path.join(a.ressurser, "traer"))
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(a.ressurser, "traer", "mcty-traer.blend"), relative_remap=False)
        with open(os.path.join(a.web, "traer.json"), "w") as f:
            json.dump(oversikt, f, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
