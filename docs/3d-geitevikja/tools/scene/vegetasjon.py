"""Trær, kratt og bunnvegetasjon.

Trær og kratt står der laserdataene viser dem (data/traer.json): plass, topphøyde og kronebredde er målt.
Treslaget er målt bare for en femdel, resten velges her etter kroneform, høyde og terreng, med fast frø.
Bunnvegetasjonen (lyng, gress, einer under 2 m, steiner) finnes ikke i dataene. Den strøs med geometrinoder
etter terrengoppskriften, tettest nær det aktive kameraet.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector
from scipy.spatial import cKDTree

from felles import DATA, FRO, ROT, Mat, Tre, bilde, les_json, nett, samling, sett_gn, srgb
import terreng as T

ARTER = ("furu", "gran", "bjork", "einer", "kratt", "lyng")
STEINER = ("boulder_01", "rock_07", "rock_09", "stone_01", "rock_moss_set_01")


# ------------------------------------------------------------------ bibliotek

def _for_grunnfarge(mat):
    """Finner lenken inn til Base Color i et bibliotekmateriale."""
    pb = next(n for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    return pb, pb.inputs["Base Color"].links[0].from_socket


def _varier(mat, toner, styrke=1.0):
    """Ganger grunnfargen med en tone som varierer fra tre til tre (Object Info, Random)."""
    t = Tre(mat.node_tree)
    pb, kilde = _for_grunnfarge(mat)
    oi = t.ny("ShaderNodeObjectInfo")
    ramp = t.rampe(oi.outputs["Random"], [(i / (len(toner) - 1), (*c, 1.0)) for i, c in enumerate(toner)])
    ny = t.bland(styrke, kilde, ramp, "RGBA", "MULTIPLY")
    for l in list(kilde.links):
        if l.to_node.bl_idname in ("ShaderNodeBsdfPrincipled", "ShaderNodeMix") and l.to_socket.name in ("Base Color", "A") and l.to_node != ny.node:
            t.kobl(ny, l.to_socket)


def hent_bibliotek(res):
    """Henter trær, busker og lyng fra Fase B-biblioteket inn i samlingen bibliotek. Returnerer {art: [objekter]}."""
    bib = os.path.join(res, "traer", "mcty-traer.blend")
    with bpy.data.libraries.load(bib, link=False) as (fra, til):
        til.objects = [n for n in fra.objects if n.split("_")[0] in ARTER]
    rot = samling("bibliotek")
    arter = {}
    for o in til.objects:
        art = o.name.split("_")[0]
        samling("bib-" + art, rot).objects.link(o)
        arter.setdefault(art, []).append(o)
    for a in arter.values():
        a.sort(key=lambda o: o.name)
    mappe = os.path.dirname(bib)
    for b in bpy.data.images:
        if b.filepath.startswith("//"):
            b.filepath = os.path.join(mappe, b.filepath[2:])
    # toner: litt forskjell fra tre til tre, og lyng i brunt, olivengrønt og lilla
    M = bpy.data.materials
    _varier(M["kvist_furu"], [(1.35, 1.45, 1.1), (1.7, 1.7, 1.25), (1.9, 1.75, 1.15)])
    _varier(M["kvist_gran"], [(1.2, 1.35, 1.1), (1.5, 1.6, 1.25), (1.7, 1.65, 1.2)])
    _varier(M["kvist_bjork"], [(1.4, 1.6, 0.9), (1.7, 1.8, 1.0), (1.9, 1.75, 0.95)])
    _varier(M["kvist_kratt"], [(1.2, 1.35, 0.85), (1.45, 1.5, 0.9), (1.6, 1.45, 0.85)])
    _varier(M["kvist_einer"], [(1.1, 1.3, 1.05), (1.35, 1.5, 1.15), (1.5, 1.55, 1.1)])
    # løv og nåler glinser lite. Blanke flater på små kort gir prikker i lavt lys
    for navn in ("furu", "gran", "bjork", "kratt", "einer", "lyng"):
        for nd in M["kvist_" + navn].node_tree.nodes:
            if nd.bl_idname == "ShaderNodeBsdfPrincipled":
                if not nd.inputs["Roughness"].is_linked:
                    nd.inputs["Roughness"].default_value = max(nd.inputs["Roughness"].default_value, 0.7)
                nd.inputs["Specular IOR Level"].default_value = 0.25
    lyng = M["kvist_lyng"]
    tint = next(n for n in lyng.node_tree.nodes if n.name == "Mix.001")
    tint.inputs[7].default_value = (1.0, 1.0, 1.0, 1.0)
    k = T.MATTE_LYSHET
    _varier(lyng, [tuple(k * v for v in c) for c in ((1.6, 1.2, 0.7), (2.1, 1.2, 0.75), (2.4, 1.1, 1.2), (1.8, 1.3, 0.7), (2.6, 1.15, 1.4), (1.5, 1.2, 0.65))])
    return arter


def lag_gress(rng):
    """Gresstuer av enkle strå i ekte geometri. Tre varianter, 1 m høye i egne akser."""
    s = samling("bib-gress", samling("bibliotek"))
    m = Mat("MCTY_gress_tue")
    uv = m.ny("ShaderNodeTexCoord").outputs["UV"]
    langs = m.xyz(uv)[1]
    oi = m.ny("ShaderNodeObjectInfo")
    gronn = m.rampe(oi.outputs["Random"], [(0.0, srgb(66, 104, 44)), (0.4, srgb(88, 122, 50)), (0.75, srgb(112, 134, 58)), (1.0, srgb(140, 142, 72))])
    tipp = m.bland(0.5, gronn, srgb(150, 158, 88))
    c = m.bland(m.trapp(0.25, 1.0, langs), gronn, tipp)
    c = m.bland(m.trapp(0.3, 0.0, langs), c, srgb(58, 52, 30))
    c = m.vmath("SCALE", c, skala=T.MATTE_LYSHET)
    pb = m.prinsipiell(c, 0.55)
    pb.inputs["Specular IOR Level"].default_value = 0.3
    tl = m.ny("ShaderNodeBsdfTranslucent")
    m.kobl(c, tl.inputs["Color"])
    mx = m.ny("ShaderNodeMixShader")
    mx.inputs[0].default_value = 0.35
    m.kobl(pb.outputs[0], mx.inputs[1])
    m.kobl(tl.outputs[0], mx.inputs[2])
    mat = m.ferdig(mx)
    ut = []
    for nr, (n_blad, radius, lengde, boy, bredde) in enumerate(((54, 0.22, (0.55, 1.0), 0.55, 0.020), (38, 0.16, (0.7, 1.0), 0.3, 0.016),
                                                               (70, 0.34, (0.35, 0.8), 0.9, 0.024))):
        V, F, UV = [], [], []
        seg = 4
        for _ in range(n_blad):
            vink, r0 = rng.uniform(0, 6.283), radius * math.sqrt(rng.random())
            fot = np.array([r0 * math.cos(vink), r0 * math.sin(vink), 0.0])
            ret = vink + rng.normal(0, 0.9)
            ut_ = np.array([math.cos(ret), math.sin(ret), 0.0])
            side = np.array([-ut_[1], ut_[0], 0.0])
            L = rng.uniform(*lengde)
            b = boy * rng.uniform(0.4, 1.3)
            br = bredde * rng.uniform(0.7, 1.3)
            n0 = len(V)
            for k in range(seg + 1):
                t = k / seg
                # strået bøyer seg utover: lengden fordeles på en bue
                a = b * t * 1.2
                p = fot + ut_ * (L * (1 - math.cos(a)) / max(b * 1.2, 1e-3)) + np.array([0, 0, L * math.sin(a) / max(b * 1.2, 1e-3)])
                w = br * (1 - t) ** 0.7 + 0.001
                V += [p - side * w, p + side * w]
                UV += [(0.0, t), (1.0, t)]
            for k in range(seg):
                a0 = n0 + 2 * k
                F.append((a0, a0 + 1, a0 + 3, a0 + 2))
        V = np.array(V)
        V[:, 2] /= V[:, 2].max()
        o = nett(f"gress_{nr + 1}", V, np.array(F), s, [mat], glatt=True)
        lag = o.data.uv_layers.new(name="UVMap")
        uvs = np.array(UV)[np.array(F).ravel()]
        lag.data.foreach_set("uv", uvs.ravel())
        ut.append(o)
    return ut


def hent_steiner(res):
    """Skannede steiner (Poly Haven, CC0). Hver stein flyttes til origo, skaleres til 1 m bredde og tones mot grått."""
    s = samling("bib-stein", samling("bibliotek"))
    ut = []
    for id_ in STEINER:
        sti = os.path.join(res, "modeller", id_, id_ + ".gltf")
        if not os.path.exists(sti):
            continue
        for o in bpy.context.scene.objects:
            o.select_set(False)
        bpy.ops.import_scene.gltf(filepath=sti)
        for o in list(bpy.context.selected_objects):
            if o.type != "MESH":
                bpy.data.objects.remove(o)
                continue
            me = o.data
            me.transform(o.matrix_world)
            o.matrix_world = Matrix.Identity(4)
            co = np.zeros(len(me.vertices) * 3)
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            mn, mx = co.min(0), co.max(0)
            bredde = max(mx[0] - mn[0], mx[1] - mn[1])
            co -= [(mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mn[2] + 0.18 * (mx[2] - mn[2])]
            co /= bredde
            me.vertices.foreach_set("co", co.ravel())
            me.update()
            for c in list(o.users_collection):
                c.objects.unlink(o)
            s.objects.link(o)
            o.name = f"stein_{len(ut) + 1}"
            ut.append(o)
    # steinene er skannet andre steder: fargen dempes og trekkes mot det grå berget
    for mat in {m for o in ut for m in o.data.materials}:
        t = Tre(mat.node_tree)
        pb, kilde = _for_grunnfarge(mat)
        hs = t.ny("ShaderNodeHueSaturation")
        hs.inputs["Saturation"].default_value = 0.45
        hs.inputs["Value"].default_value = 1.1
        t.kobl(kilde, hs.inputs["Color"])
        ny = t.bland(0.35, hs.outputs[0], (0.2, 0.19, 0.17, 1.0))
        t.kobl(ny, pb.inputs["Base Color"])
    return ut


# ------------------------------------------------------------------ trær og kratt fra laserdataene

LOV_ANDEL = 0.52        # fase G: grunnandel løvtre blant trær der typen er usikker (var 0,20)
LOV_MAKS_M = 17.0       # høyere trær enn dette blir ikke løvtre (var 14 m)


def velg_art(typ, h, r, tett, kurv, kote, naer_hus, u):
    """Treslag for ett tre. typ: 0 usikker, 1 bartre, 2 løvtre. tett: antall trær innen 7 m. u: tilfeldig tall 0 til 1.
    Fase G: stedet har mye løvtrær (bjørk, or, rogn) blandet med furu og noe gran. Der målingen ikke skiller
    løv fra bar, er løvtre derfor det vanligste. Målte bartrær og løvtrær beholder typen sin."""
    slank = h / max(2 * r, 0.5)
    if typ == 2:
        return "bjork" if h >= 3.5 else "kratt"
    if typ == 1:
        if h > 12 or (slank > 1.9 and tett >= 3):
            return "gran"
        return "gran" if u < 0.25 else "furu"
    p_gran = 0.06 + (0.55 if (h > 17 and tett >= 3) else 0.0) + (0.12 if slank > 2.2 else 0.0)
    p_bjork = LOV_ANDEL + (0.18 if kurv > 0.03 else 0.0) + (0.15 if naer_hus else 0.0) - (0.12 if (kurv < -0.03 or kote < 6) else 0.0)
    if r > 0.5 * h:                       # bred, lav krone: ikke gran
        p_gran = 0.0
    if h < 3.5:
        p_bjork += 0.1
    p_gran, p_bjork = max(p_gran, 0.0), max(p_bjork, 0.03)
    if u < p_gran:
        return "gran"
    if u < p_gran + p_bjork:
        return "bjork" if h >= 3.0 else "kratt"
    return "furu" if h >= 2.2 else "einer"


def plasser_traer(felt, arter, nabobygg):
    td = les_json(os.path.join(DATA, "traer.json"))
    kroner = les_json(os.path.join(ROT, "assets", "3d", "bibliotek", "traer", "traer.json"))
    def kr(art):
        try:
            a = kroner["arter"][art] if "arter" in kroner else kroner[art]
            return float(a["kroneradius_ved_1m"])
        except Exception:
            return {"furu": 0.314, "gran": 0.179, "bjork": 0.367, "einer": 0.456, "kratt": 0.449}[art]
    saml = samling("traer")
    rng = np.random.default_rng(FRO + 2)
    kol = td["traer"]["kolonner"]
    R = np.array(td["traer"]["rader"], float)
    K = {k: R[:, i] for i, k in enumerate(kol)}
    x, y = K["x"], -K["z"]
    tre = cKDTree(np.column_stack([x, y]))
    tett = np.array([len(q) - 1 for q in tre.query_ball_point(np.column_stack([x, y]), 7.0)])
    bakke = felt.bakke(x, y)
    kurv = felt.kartverdi("kurv", x, y)
    sperret = felt.kartverdi("sperret", x, y)
    nabo_avst = np.full(len(x), 1e9)
    if nabobygg:
        senter = np.array([np.mean(b["fot"], axis=0) for b in nabobygg])
        nabo_avst = cKDTree(senter).query(np.column_stack([x, y]))[0]
    grenser = {"furu": (0.6, 1.9), "gran": (0.7, 1.6), "bjork": (0.6, 1.7), "einer": (0.6, 1.5), "kratt": (0.6, 1.6)}
    antall, hoppet = {}, 0
    for i in range(len(x)):
        u, v1, v2, v3 = rng.random(4)                     # trekkes alltid, så rekkefølgen er stabil
        if sperret[i] or bakke[i] < 0.6:
            hoppet += 1
            continue
        h = max(K["y_topp"][i] - bakke[i], 1.5)
        r = max(K["radius"][i] * 0.9, 0.4)
        art = velg_art(int(K["type"][i]), h, r, tett[i], kurv[i], bakke[i], nabo_avst[i] < 18.0, u)
        if art == "bjork" and h > LOV_MAKS_M:
            art = "furu"
        q = np.clip(r / (kr(art) * h), *grenser[art])
        mal = arter[art][int(v1 * len(arter[art])) % len(arter[art])]
        o = bpy.data.objects.new(f"tre_{art}_{i:04d}", mal.data)
        o.location = (x[i], y[i], bakke[i] - 0.08)
        o.scale = (q * h, q * h, h)
        o.rotation_euler = ((v2 - 0.5) * 0.08, (v3 - 0.5) * 0.08, v2 * 6.283)
        o["mcty_art"], o["mcty_type"], o["mcty_hoyde"], o["mcty_radius"] = art, int(K["type"][i]), round(float(h), 2), round(float(r), 2)
        saml.objects.link(o)
        antall[art] = antall.get(art, 0) + 1
    # kratt: ett punkt per 2 x 2 m med vegetasjon mellom 2 og 5 m
    kk = td["kratt"]["kolonner"]
    Q = np.array(td["kratt"]["rader"], float)
    C = {k: Q[:, i] for i, k in enumerate(kk)}
    cx, cy = C["x"], -C["z"]
    cb = felt.bakke(cx, cy)
    cs = felt.kartverdi("sperret", cx, cy)
    ck = felt.kartverdi("kurv", cx, cy)
    for i in range(len(cx)):
        u, v1, v2, v3, v4 = rng.random(5)
        if cs[i] or cb[i] < 0.6 or u > min(1.0, 0.35 + C["dekning"][i]):
            continue
        # fase G: mer løvkratt og småbjørk, mindre einer
        if v1 < 0.52:
            art = "kratt"
        elif v1 < 0.52 + (0.12 if ck[i] < 0 else 0.06):
            art = "einer"
        elif v1 < 0.93:
            art = "bjork"
        else:
            art = "furu"
        h = max(C["hoyde"][i], 1.6) * (0.75 + 0.25 * v2)
        b = h * (0.85 + 0.5 * v3) * (0.75 if art in ("bjork", "furu") else 1.0)
        mal = arter[art][int(v4 * len(arter[art])) % len(arter[art])]
        o = bpy.data.objects.new(f"kratt_{art}_{i:04d}", mal.data)
        o.location = (cx[i] + (v2 - 0.5) * 1.2, cy[i] + (v3 - 0.5) * 1.2, cb[i] - 0.06)
        o.scale = (b, b, h)
        o.rotation_euler = (0, 0, v4 * 6.283)
        o["mcty_art"], o["mcty_type"], o["mcty_hoyde"] = art, -1, round(float(h), 2)
        saml.objects.link(o)
        antall["kratt:" + art] = antall.get("kratt:" + art, 0) + 1
    antall["utelatt"] = hoppet
    return antall


# ------------------------------------------------------------------ bunnvegetasjon med geometrinoder

LAG = [
    # navn, samling, vekt per materiale (berg, lyng, gress, mose), tetthet per m2 nær kamera, høyde min og maks, bredde i forhold til høyde,
    # rekkevidde i meter, senkning i meter
    dict(navn="lyng", saml="bib-lyng", vekt=(0.0, 1.0, 0.03, 0.3), tetthet=6.5, hoyde=(0.22, 0.48), bredde=1.0, rekkevidde=320.0, senk=0.05, vokser=3.2),
    dict(navn="gress", saml="bib-gress", vekt=(0.0, 0.3, 1.0, 0.3), tetthet=24.0, hoyde=(0.14, 0.52), bredde=1.0, rekkevidde=170.0, senk=0.02, vokser=2.6, flekker=0.19),
    dict(navn="einer", saml="bib-einer", vekt=(0.0, 1.0, 0.06, 0.2), tetthet=0.03, hoyde=(0.35, 1.5), bredde=1.2, rekkevidde=400.0, senk=0.05, vokser=1.0),
    dict(navn="stein", saml="bib-stein", vekt=(0.45, 0.35, 0.3, 0.2), tetthet=0.11, hoyde=(0.1, 0.85), bredde=1.0, rekkevidde=250.0, senk=0.03, vokser=1.0),
]
NAER_M = 22.0           # innenfor denne avstanden fra kameraet er tettheten full


def stro_gruppe(lag, felt, kartmappe, terrengobjekter):
    """Geometrinoder for ett lag bunnvegetasjon. Tettheten faller med kvadratet av avstanden til det aktive
    kameraet, og hver tue blir tilsvarende større, så dekningen holder seg mens antallet holder seg nede."""
    g = bpy.data.node_groups.new("MCTY_stro_" + lag["navn"], "GeometryNodeTree")
    g.is_modifier = True
    I = g.interface
    I.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    I.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    for navn, typ, std in (("Tetthet", "NodeSocketFloat", 1.0), ("Rekkevidde", "NodeSocketFloat", lag["rekkevidde"]),
                           ("Synskjegle", "NodeSocketFloat", 180.0), ("Frø", "NodeSocketInt", 1)):
        s = I.new_socket(navn, in_out="INPUT", socket_type=typ)
        s.default_value = std
    t = Tre(g)
    inn, ut = t.ny("NodeGroupInput"), t.ny("NodeGroupOutput")
    saml = t.ny("GeometryNodeJoinGeometry")
    for o in terrengobjekter:
        oi = t.ny("GeometryNodeObjectInfo", transform_space="RELATIVE")
        oi.inputs["Object"].default_value = o
        t.kobl(oi.outputs["Geometry"], saml.inputs[0])
    pos = t.ny("GeometryNodeInputPosition").outputs[0]
    kam = t.ny("GeometryNodeObjectInfo", transform_space="RELATIVE")
    t.kobl(t.ny("GeometryNodeInputActiveCamera").outputs[0], kam.inputs["Object"])
    kampos = kam.outputs["Location"]
    rv = t.ny("FunctionNodeRotateVector")
    rv.inputs["Vector"].default_value = (0, 0, -1)
    t.kobl(kam.outputs["Rotation"], rv.inputs["Rotation"])

    def les(navn, uv):
        n = t.ny("GeometryNodeImageTexture", interpolation="Cubic", extension="EXTEND")
        n.inputs["Image"].default_value = bilde(os.path.join(kartmappe, navn + ".png"), False)
        t.kobl(uv, n.inputs["Vector"])
        return n.outputs["Color"]

    def felt_verdier():
        """Vekter, avstand og synskjegle i punktet der feltet regnes ut."""
        w = T.vekter_noder(t, pos, les, felt)
        fra_kam = t.vmath("SUBTRACT", pos, kampos)
        avst = t.vmath("LENGTH", fra_kam)
        cosv = t.vmath("DOT_PRODUCT", t.vmath("NORMALIZE", fra_kam), rv.outputs[0])
        grense = t.math("COSINE", t.math("RADIANS", inn.outputs["Synskjegle"]))
        i_syn = t.math("MAXIMUM", t.math("GREATER_THAN", cosv, grense), t.math("LESS_THAN", avst, 14.0))
        return w, avst, i_syn

    w, avst, i_syn = felt_verdier()
    vb, vl, vg, vm = lag["vekt"]
    vekt = t.math("ADD", t.math("ADD", t.math("MULTIPLY", w["berg"], vb), t.math("MULTIPLY", w["lyng"], vl)),
                  t.math("ADD", t.math("MULTIPLY", w["gress"], vg), t.math("MULTIPLY", w["mose"], vm)))
    lod = t.math("MINIMUM", t.math("POWER", t.math("DIVIDE", NAER_M, t.math("MAXIMUM", avst, 1.0)), 2.0), 1.0)
    innenfor = t.math("LESS_THAN", avst, inn.outputs["Rekkevidde"])
    tetthet = t.math("MULTIPLY", t.math("MULTIPLY", vekt, w["vekst"]), t.math("MULTIPLY", lod, t.math("MULTIPLY", innenfor, i_syn)))
    tetthet = t.math("MULTIPLY", t.math("MULTIPLY", tetthet, lag["tetthet"]), inn.outputs["Tetthet"])
    if lag.get("flekker"):
        # gresset står i flekker, med lyng alene imellom
        fl = t.stoy(t.vmath("ADD", w["flat"], (5.0, 47.0, 0.0)), lag["flekker"], 2.0, 0.5)
        tetthet = t.math("MULTIPLY", tetthet, t.trapp(0.36, 0.62, fl, ut=(0.12, 1.0)))
    dp = t.ny("GeometryNodeDistributePointsOnFaces", distribute_method="RANDOM")
    t.kobl(saml.outputs[0], dp.inputs["Mesh"])
    t.kobl(tetthet, dp.inputs["Density"])
    t.kobl(inn.outputs["Frø"], dp.inputs["Seed"])
    # hev tuene med samme relieff som materialet legger på terrenget
    hoyde_rel, _ = T.relieff_noder(t, pos, w)
    sp = t.ny("GeometryNodeSetPosition")
    t.kobl(dp.outputs["Points"], sp.inputs["Geometry"])
    t.kobl(t.vek(0.0, 0.0, t.math("SUBTRACT", t.math("MULTIPLY", hoyde_rel, 0.85), lag["senk"])), sp.inputs["Offset"])

    def tilf(lo, hi, fro, heltall=False):
        n = t.ny("FunctionNodeRandomValue", data_type="INT" if heltall else "FLOAT")
        n.inputs["Min"].default_value, n.inputs["Max"].default_value = (int(lo), int(hi)) if heltall else (float(lo), float(hi))
        n.inputs["Seed"].default_value = int(fro)
        return n.outputs[0]

    fjern = t.math("MAXIMUM", t.math("DIVIDE", avst, NAER_M), 1.0)
    vokser = lag["vokser"]
    f_xy = t.math("MINIMUM", t.math("POWER", fjern, 0.75), 3.0) if vokser > 1 else 1.0
    f_z = t.math("MINIMUM", t.math("POWER", fjern, 0.4), vokser) if vokser > 1 else 1.0
    hoy = tilf(lag["hoyde"][0], lag["hoyde"][1], 11)
    bre = t.math("MULTIPLY", hoy, t.math("MULTIPLY", tilf(0.8, 1.35, 12), lag["bredde"]))
    skala = t.vek(t.math("MULTIPLY", bre, f_xy), t.math("MULTIPLY", bre, f_xy), t.math("MULTIPLY", hoy, f_z))
    rot = t.vek(tilf(-0.12, 0.12, 13), tilf(-0.12, 0.12, 14), tilf(0.0, 6.283, 15))
    ci = t.ny("GeometryNodeCollectionInfo", transform_space="ORIGINAL")
    ci.inputs["Collection"].default_value = bpy.data.collections[lag["saml"]]
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    ip = t.ny("GeometryNodeInstanceOnPoints")
    t.kobl(sp.outputs[0], ip.inputs["Points"])
    t.kobl(ci.outputs[0], ip.inputs["Instance"])
    ip.inputs["Pick Instance"].default_value = True
    t.kobl(tilf(0, 1000, 16, heltall=True), ip.inputs["Instance Index"])
    t.kobl(rot, ip.inputs["Rotation"])
    t.kobl(skala, ip.inputs["Scale"])
    j = t.ny("GeometryNodeJoinGeometry")
    t.kobl(ip.outputs[0], j.inputs[0])
    t.kobl(inn.outputs["Geometry"], j.inputs[0])
    t.kobl(j.outputs[0], ut.inputs["Geometry"])
    return g


def bygg_bunnvegetasjon(felt, kartmappe, terrengobjekter):
    s = samling("bunnvegetasjon")
    o = nett("bunnvegetasjon", np.zeros((0, 3)), np.zeros((0, 3), int), s)
    o["mcty_illustrasjon"] = True
    for i, lag in enumerate(LAG):
        if lag["saml"] not in bpy.data.collections or not bpy.data.collections[lag["saml"]].objects:
            continue
        g = stro_gruppe(lag, felt, kartmappe, terrengobjekter)
        m = o.modifiers.new(lag["navn"], "NODES")
        m.node_group = g
        for it in g.interface.items_tree:
            if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.name == "Frø":
                sett_gn(m, it.identifier, 100 + i)
    return o


def sett_stro(o, synskjegle=None, tetthet=None, rekkevidde=None):
    """Setter parametrene i alle lagene: synskjegle (halv åpningsvinkel i grader, 180 er hele horisonten),
    tetthet (faktor) og rekkevidde (faktor på hvert lags egen rekkevidde)."""
    for m in o.modifiers:
        if m.type != "NODES" or not m.node_group:
            continue
        for it in m.node_group.interface.items_tree:
            if it.item_type != "SOCKET" or it.in_out != "INPUT":
                continue
            if it.name == "Synskjegle" and synskjegle is not None:
                sett_gn(m, it.identifier, float(synskjegle))
            if it.name == "Tetthet" and tetthet is not None:
                sett_gn(m, it.identifier, float(tetthet))
            if it.name == "Rekkevidde" and rekkevidde is not None:
                sett_gn(m, it.identifier, float(it.default_value) * float(rekkevidde))
    o.update_tag()
