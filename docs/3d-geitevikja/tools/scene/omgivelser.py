"""Nabobygg, himmel og sol, kameraer og etterbehandling (dis, glød) i kompositoren."""
import math
import os
from datetime import datetime, timedelta

import bpy
import numpy as np
from mathutils import Matrix, Vector

from felles import DATA, FRO, Mat, Tre, les_json, nett, samling, srgb
import hus as H

ETASJE_M = 2.7
SKYLYS = 1.6            # hvor lyse skyene er i forhold til himmelen
SOLTID = "2027-06-15T20:30+02:00"       # sommerkveld med lav sol fra nordvest. Ikke en solstudie


# ------------------------------------------------------------------ sol

def solposisjon(lat, lon, tid_utc):
    """Asimut (grader fra nord, med klokka) og høyde over horisonten. NOAA-formlene, som i render_film.py."""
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


def sol_for(mod, soltid=SOLTID):
    from pyproj import Transformer
    ox, oy = mod["modellorigo"]["utm"]
    lon, lat = Transformer.from_crs(25832, 4326, always_xy=True).transform(ox, oy)
    t = datetime.fromisoformat(soltid)
    utc = (t - t.utcoffset()).replace(tzinfo=None) if t.utcoffset() is not None else t
    asimut, hoyde = solposisjon(lat, lon, utc)
    return {"tidspunkt": soltid, "asimut": round(asimut, 2), "hoyde": round(hoyde, 2), "breddegrad": round(lat, 4), "lengdegrad": round(lon, 4)}


# ------------------------------------------------------------------ himmel

def bygg_verden(sc, sol, styrke=1.0):
    """Fysisk himmel med solskive på riktig plass, og et tynt slør av høye skyer."""
    w = bpy.data.worlds.new("MCTY_himmel")
    w.use_nodes = True
    t = Tre(w.node_tree)
    t.nt.nodes.clear()
    ut = t.ny("ShaderNodeOutputWorld")
    sky = t.ny("ShaderNodeTexSky", sky_type="MULTIPLE_SCATTERING")
    sky.sun_disc = True
    sky.sun_elevation = math.radians(sol["hoyde"])
    sky.sun_rotation = math.radians(sol["asimut"])
    sky.sun_size = math.radians(0.9)
    sky.sun_intensity = 0.36                 # skiva er større enn den virkelige, lysmengden er den samme
    sky.altitude = 30.0
    sky.air_density = 1.0
    sky.aerosol_density = 3.2
    sky.ozone_density = 1.0
    # skyer: støy på et plan høyt over, strukket i vindretningen
    ret = t.ny("ShaderNodeTexCoord").outputs["Generated"]
    d = t.xyz(ret)
    nevner = t.math("MAXIMUM", t.math("ADD", d[2], 0.14), 0.05)
    px, py = t.math("DIVIDE", d[0], nevner), t.math("DIVIDE", d[1], nevner)
    v = t.vek(t.math("ADD", t.math("MULTIPLY", px, 0.34), t.math("MULTIPLY", py, 0.2)), t.math("SUBTRACT", t.math("MULTIPLY", py, 1.0), t.math("MULTIPLY", px, 0.45)), 0.0)
    n1 = t.stoy(v, 0.75, 6.0, 0.62, forvrengning=1.4)
    n2 = t.stoy(t.vek(px, py, 3.0), 0.22, 3.0, 0.5)
    slor = t.math("MULTIPLY", t.trapp(0.4, 0.75, n1), t.trapp(0.25, 0.7, n2))
    slor = t.math("MULTIPLY", slor, t.trapp(-0.02, 0.12, d[2]))
    # skyene lyser varmest i retningen mot sola
    sr = Vector((math.sin(math.radians(sol["asimut"])) * math.cos(math.radians(sol["hoyde"])),
                 math.cos(math.radians(sol["asimut"])) * math.cos(math.radians(sol["hoyde"])), math.sin(math.radians(sol["hoyde"]))))
    prikk = t.ny("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    prikk.name = "solretning"
    t.kobl(ret, prikk.inputs[0])
    prikk.inputs[1].default_value = tuple(sr)
    mot_sol = t.math("POWER", t.trapp(0.0, 1.0, prikk.outputs["Value"]), 3.0)
    skyfarge = t.bland(mot_sol, (1.5 * SKYLYS, 1.6 * SKYLYS, 1.8 * SKYLYS, 1.0), (16.0 * SKYLYS, 11.0 * SKYLYS, 6.5 * SKYLYS, 1.0))
    lysere = t.bland(1.0, sky.outputs[0], skyfarge, "RGBA", "LIGHTEN")
    farge = t.bland(t.math("MULTIPLY", slor, 0.85), sky.outputs[0], lysere)
    bg = t.ny("ShaderNodeBackground")
    t.kobl(farge, bg.inputs["Color"])
    bg.inputs["Strength"].default_value = styrke
    t.kobl(bg.outputs[0], ut.inputs["Surface"])
    sc.world = w
    w["mcty_slor"] = True
    # et tomt objekt som peker mot sola, til dem som trenger retningen
    lys = samling("lys")
    e = bpy.data.objects.new("sol", None)
    e.empty_display_type = "SINGLE_ARROW"
    e.rotation_euler = sr.to_track_quat("Z", "Y").to_euler()
    e["mcty_asimut"], e["mcty_hoyde"], e["mcty_tidspunkt"] = sol["asimut"], sol["hoyde"], sol["tidspunkt"]
    lys.objects.link(e)
    sc["mcty_soltid"] = sol["tidspunkt"]
    sc["mcty_sol_asimut"], sc["mcty_sol_hoyde"] = sol["asimut"], sol["hoyde"]
    return w


def flytt_sol(sc, sol):
    """Setter solas plass i himmelen som alt er bygget."""
    w = sc.world
    az, el = math.radians(sol["asimut"]), math.radians(sol["hoyde"])
    sr = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    for n in w.node_tree.nodes:
        if n.bl_idname == "ShaderNodeTexSky":
            n.sun_elevation, n.sun_rotation = el, az
        if n.name == "solretning":
            n.inputs[1].default_value = tuple(sr)
    e = bpy.data.objects.get("sol")
    if e is not None:
        e.rotation_euler = sr.to_track_quat("Z", "Y").to_euler()
        e["mcty_asimut"], e["mcty_hoyde"], e["mcty_tidspunkt"] = sol["asimut"], sol["hoyde"], sol["tidspunkt"]
    sc["mcty_soltid"] = sol["tidspunkt"]
    sc["mcty_sol_asimut"], sc["mcty_sol_hoyde"] = sol["asimut"], sol["hoyde"]


# ------------------------------------------------------------------ nabobygg

PALETT = [  # dempede farger som er vanlige på trehus langs kysten. sRGB
    (232, 229, 220), (232, 229, 220), (224, 220, 208), (201, 199, 192), (168, 170, 170), (120, 124, 126),
    (74, 70, 66), (62, 54, 48), (122, 62, 54), (186, 168, 128), (104, 112, 114), (214, 206, 186), (176, 172, 160),
]


def les_nabobygg(mod):
    d = les_json(os.path.join(DATA, "omgivelser-volumer.json"))
    ox, oy = mod["modellorigo"]["utm"]
    k0 = mod["modellorigo"]["kote"]
    ut = []
    for i, b in enumerate(d["bygg"]):
        if b.get("pa_tomta"):
            continue
        fot = np.array(b["fotavtrykk"], float) - [ox, oy]
        areal2 = np.sum(fot[:, 0] * np.roll(fot[:, 1], -1) - np.roll(fot[:, 0], -1) * fot[:, 1])
        if areal2 < 0:
            fot = fot[::-1]
        ut.append({"nr": i, "fot": fot, "topp": b["topp_kote"] - k0, "bunn": b["terreng_kote"][0] - k0 - 0.5,
                   "bakke": b["terreng_kote"][1] - k0, "areal": b["areal_m2"], "form": b["form"]})
    return ut


def les_nabobygg_takform(sti, mod):
    """Omrissene fra nabobygg.json (bygg_nabobygg.py): takomriss per bygningsdel, til maskene."""
    d = les_json(sti)
    ox, oy = mod["modellorigo"]["utm"]
    k0 = mod["modellorigo"]["kote"]
    ut = []
    for i, b in enumerate(d["bygg"]):
        fot = np.array(b.get("takomriss") or b["fotavtrykk"], float) - [ox, oy]
        h = b.get("hoyder", {})
        ut.append({"nr": i, "id": b.get("id", str(i)), "fot": fot, "topp": h.get("mone_kote", 0.0) - k0,
                   "bakke": h.get("terreng_maks", 0.0) - k0, "areal": b.get("areal_m2", 0.0), "form": b.get("takform", "")})
    return ut


def mat_nabovegg():
    """Malt trekledning i byggets egen farge (objektegenskapen mcty_farge), med vinduer som enkel tekstur.
    UV: x teller vindusfelt bortover veggen, y teller etasjer. Felt uten vindu har UV (0, 0)."""
    m = Mat("MCTY_nabovegg")
    at = m.ny("ShaderNodeAttribute", attribute_type="OBJECT", attribute_name="mcty_farge")
    pos = m.posisjon()
    p = m.xyz(pos)
    uv = m.xyz(m.ny("ShaderNodeTexCoord").outputs["UV"])
    fx, fy = m.math("FRACT", uv[0]), m.math("FRACT", uv[1])
    dx = m.math("ABSOLUTE", m.math("SUBTRACT", fx, 0.5))
    hv = m.ny("ShaderNodeTexWhiteNoise", noise_dimensions="2D")
    m.kobl(m.vek(m.math("FLOOR", uv[0]), m.math("FLOOR", uv[1]), 0.0), hv.inputs["Vector"])
    finnes = m.math("GREATER_THAN", hv.outputs["Value"], 0.22)
    og = lambda a, b: m.math("MULTIPLY", a, b)
    ramme = og(og(m.math("LESS_THAN", dx, 0.205), m.math("GREATER_THAN", fy, 0.32)), og(m.math("LESS_THAN", fy, 0.80), finnes))
    glass = og(og(m.math("LESS_THAN", dx, 0.18), m.math("GREATER_THAN", fy, 0.35)), og(m.math("LESS_THAN", fy, 0.77), finnes))
    glass = og(glass, m.math("GREATER_THAN", dx, 0.008))
    # liggende kledning: skygge under hvert bord
    bord = m.math("FRACT", m.math("DIVIDE", p[2], 0.145))
    riller = m.math("SUBTRACT", 1.0, m.trapp(0.0, 0.12, bord))
    tone = m.math("ADD", 0.9, m.math("MULTIPLY", m.stoy(pos, 0.7, 3.0, 0.6), 0.2))
    vegg = m.vmath("SCALE", at.outputs["Color"], skala=m.math("MULTIPLY", tone, m.math("SUBTRACT", 1.0, m.math("MULTIPLY", riller, 0.35))))
    c = m.bland(ramme, vegg, (0.78, 0.78, 0.75, 1.0))
    c = m.bland(glass, c, (0.02, 0.026, 0.032, 1.0))
    ruhet = m.bland(glass, 0.6, 0.04, "FLOAT")
    nrm = m.bump(m.math("MULTIPLY", m.math("SUBTRACT", 1.0, riller), m.math("SUBTRACT", 1.0, ramme)), 0.5, 0.01)
    pb = m.prinsipiell(c, ruhet, nrm)
    return m.ferdig(pb)


def mat_nabotak():
    m = Mat("MCTY_nabotak")
    pos = m.posisjon()
    oi = m.ny("ShaderNodeObjectInfo")
    grunn = m.rampe(oi.outputs["Random"], [(0.0, (0.035, 0.036, 0.04, 1)), (0.5, (0.055, 0.055, 0.058, 1)), (0.8, (0.075, 0.06, 0.055, 1)), (1.0, (0.11, 0.05, 0.04, 1))])
    tone = m.math("ADD", 0.8, m.math("MULTIPLY", m.stoy(pos, 1.3, 4.0, 0.6), 0.4))
    c = m.vmath("SCALE", grunn, skala=tone)
    nrm = m.bump(m.stoy(pos, 22.0, 2.0, 0.5), 0.3, 0.005)
    return m.ferdig(m.prinsipiell(c, 0.7, nrm))


def _vegg_uv(lengde, etasjer, k, med_vindu):
    """UV for ett veggfelt i etasje k. Vindusfeltene er om lag 3,2 m brede."""
    n = int(round(lengde / 3.2)) if (med_vindu and lengde >= 2.6) else 0
    if n == 0 or k < 0 or k >= etasjer:
        return [(0.0, 0.0)] * 4
    return [(0.0, float(k)), (float(n), float(k)), (float(n), float(k + 1)), (0.0, float(k + 1))]


def bygg_nabobygg(liste, mats):
    """Volumene fra laserdataene: fotavtrykk med flatt tak på målt høyde. Farge og vinduer er illustrasjon."""
    saml = samling("nabobygg")
    rng = np.random.default_rng(FRO + 3)
    ut = []
    for b in liste:
        fot, topp, bunn, bakke = b["fot"], b["topp"], b["bunn"], b["bakke"]
        senter = fot.mean(axis=0)
        hoyde = topp - bakke
        etasjer = int(hoyde // 2.5) if hoyde >= 2.3 else 0
        med_vindu = not (b["areal"] < 42 and hoyde < 3.6)             # uthus og garasjer får ingen vinduer
        n = len(fot)
        V, F, UV, MI = [], [], [], []
        nivaer = [bunn, bakke + 0.25] + [bakke + 0.25 + ETASJE_M * (k + 1) for k in range(etasjer) if bakke + 0.25 + ETASJE_M * (k + 1) < topp - 0.3] + [topp]
        for i in range(n):
            a, c = fot[i], fot[(i + 1) % n]
            lengde = float(np.hypot(*(c - a)))
            for j in range(len(nivaer) - 1):
                z0, z1 = nivaer[j], nivaer[j + 1]
                i0 = len(V)
                V += [(a[0], a[1], z0), (c[0], c[1], z0), (c[0], c[1], z1), (a[0], a[1], z1)]
                F.append((i0, i0 + 1, i0 + 2, i0 + 3))
                hel = j >= 1 and (z1 - z0) > ETASJE_M - 0.01
                UV += _vegg_uv(lengde, 99, j - 1, med_vindu and hel)
                MI.append(2 if j == 0 else 0)
        i0 = len(V)
        V += [(q[0], q[1], topp) for q in fot]
        F.append(tuple(range(i0, i0 + n)))
        UV += [(0.0, 0.0)] * n
        MI.append(1)
        V = np.array(V) - [senter[0], senter[1], bakke]
        o = nett(f"nabobygg_{b['nr']:02d}", V, F, saml, [mats["nabovegg"], mats["nabotak"], mats["sokkel"]],
                 matrise=Matrix.Translation((senter[0], senter[1], bakke)))
        lag = o.data.uv_layers.new(name="UVMap")
        lag.data.foreach_set("uv", np.array(UV, np.float32).ravel())
        o.data.polygons.foreach_set("material_index", np.array(MI, np.int32))
        farge = PALETT[int(rng.integers(len(PALETT)))]
        o["mcty_farge"] = [float(x) for x in srgb(*farge)[:3]]
        o["mcty_kilde"] = "Kartverket NHM DOM 1 m: fotavtrykk og takhøyde. Farge og vinduer er illustrasjon"
        o["mcty_topp_kote"], o["mcty_areal_m2"] = round(float(topp), 2), float(b["areal"])
        ut.append(o)
    return ut


def bygg_nabobygg_glb(sti, mats, mod):
    """Nabobygg med målte takformer fra en GLB (samme akser som de andre GLB-filene i prosjektet).
    Flater som heller mindre enn 60 grader regnes som tak, resten som vegg."""
    saml = samling("nabobygg")
    for o in bpy.context.scene.objects:
        o.select_set(False)
    bpy.ops.import_scene.gltf(filepath=sti)
    rng = np.random.default_rng(FRO + 3)
    ut = []
    for o in list(bpy.context.selected_objects):
        if o.type != "MESH":
            continue
        for c in list(o.users_collection):
            c.objects.unlink(o)
        saml.objects.link(o)
        me = o.data
        me.materials.clear()
        for m in (mats["nabovegg"], mats["nabotak"], mats["sokkel"]):
            me.materials.append(m)
        nz = np.zeros(len(me.polygons) * 3)
        me.polygons.foreach_get("normal", nz)
        rot = np.array(o.matrix_world.to_3x3())
        nz = (nz.reshape(-1, 3) @ rot.T)[:, 2]
        me.polygons.foreach_set("material_index", (nz > 0.5).astype(np.int32))
        if not me.uv_layers:
            me.uv_layers.new(name="UVMap")
        me.uv_layers[0].data.foreach_set("uv", np.zeros(len(me.loops) * 2, np.float32))
        farge = PALETT[int(rng.integers(len(PALETT)))]
        o["mcty_farge"] = [float(x) for x in srgb(*farge)[:3]]
        o["mcty_kilde"] = "nabobygg fra laserdata med takform: " + os.path.basename(sti)
        ut.append(o)
    return ut


# ------------------------------------------------------------------ kameraer

def bebyggelsens_midte(husobjekter):
    hj = [o.matrix_world @ Vector(c) for o in husobjekter for c in o.bound_box]
    return Vector([(min(h[i] for h in hj) + max(h[i] for h in hj)) / 2 for i in range(3)])


def bygg_kameraer(mod, midt):
    """Ett kamera per utsiktspunkt i viser.utsiktspunkt og film.stills, regnet ut som i viser.js og render_film.py."""
    saml = samling("kameraer")
    k0 = mod["modellorigo"]["kote"]
    film = mod["film"]
    ut = []

    def sted(u):
        if u["type"] == "bane":
            v = math.radians(u["retning_grader"])
            pos = Vector((midt.x + u["avstand_m"] * math.sin(v), midt.y + u["avstand_m"] * math.cos(v), u["kote"] - k0))
            maal = midt.copy()
            if "ser_mot_kote" in u:
                maal.z = u["ser_mot_kote"] - k0
            return pos, maal
        M = H.husmatrise(mod, u["bygg"])
        return M @ (Vector(u["lokal_mm"]) / 1000.0), M @ (Vector(u["ser_mot_lokal_mm"]) / 1000.0)

    for kilde, liste in (("viser", mod["viser"]["utsiktspunkt"]), ("film", film["stills"])):
        for u in liste:
            pos, maal = sted(u)
            kd = bpy.data.cameras.new(f"{kilde}.{u['id']}")
            kd.sensor_fit = "VERTICAL"
            vinkel = u.get("bildevinkel_grader") or u.get("synsfelt_grader") or film["bildevinkel_grader"]
            kd.angle_y = math.radians(vinkel)
            inne = u["type"] == "bygg" and (u.get("oyehoyde") or u["id"].startswith("inne-"))
            kd.clip_start, kd.clip_end = (0.05 if inne else 0.3), 30000
            o = bpy.data.objects.new(f"{kilde}.{u['id']}", kd)
            o.location = pos
            o.rotation_euler = (maal - pos).to_track_quat("-Z", "Y").to_euler()
            o["mcty_kilde"], o["mcty_id"], o["mcty_navn"], o["mcty_type"] = kilde, u["id"], u.get("navn", ""), u["type"]
            o["mcty_eksponering"] = float(u.get("eksponering", 0.0))
            o["mcty_skjul"] = ",".join(u.get("skjul", []))
            o["mcty_bygg"] = u.get("bygg", "")
            o["mcty_inne"] = bool(inne)
            o["mcty_maal"] = [float(x) for x in maal]
            saml.objects.link(o)
            ut.append(o)
    for i, u in enumerate(film.get("bane", [])):
        pos, maal = sted(dict(u, type="bane"))
        e = bpy.data.objects.new(f"bane.{i}", None)
        e.empty_display_type = "ARROWS"
        e.location = pos
        e.rotation_euler = (maal - pos).to_track_quat("-Z", "Y").to_euler()
        e["mcty_maal"] = [float(x) for x in maal]
        saml.objects.link(e)
    return ut


# ------------------------------------------------------------------ kompositor: dis og glød

DIS_DYBDE_M = 20000.0


def bygg_kompositor(sc, sol, dis_lengde_m=2600.0, dis_maks=0.92):
    """Dis etter avstand, med farge hentet fra himmelen like over, og en svak glød rundt det lyseste.
    Nodene som render_scene.py stiller på har faste navn: dis_blur_a, dis_blur_b, dis_lokal, dis_styrke, glod."""
    vl = sc.view_layers[0]
    vl.use_pass_mist = True
    sc.world.mist_settings.start = 0.0
    sc.world.mist_settings.depth = DIS_DYBDE_M
    sc.world.mist_settings.falloff = "LINEAR"
    g = bpy.data.node_groups.new("MCTY_etterbehandling", "CompositorNodeTree")
    g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    sc.compositing_node_group = g
    t = Tre(g)
    rl = t.ny("CompositorNodeRLayers")
    rl.scene = sc
    ut = t.ny("NodeGroupOutput")
    bilde, mist = rl.outputs["Image"], rl.outputs["Mist"]
    himmel = t.math("GREATER_THAN", mist, 0.9995)
    avstand = t.math("MULTIPLY", mist, DIS_DYBDE_M)
    fak = t.math("MULTIPLY", t.math("SUBTRACT", 1.0, t.math("EXPONENT", t.math("DIVIDE", avstand, -dis_lengde_m))), dis_maks)
    styrke = t.ny("ShaderNodeMath", operation="MULTIPLY")
    styrke.name = "dis_styrke"
    t.kobl(fak, styrke.inputs[0])
    styrke.inputs[1].default_value = 1.0
    fak = t.math("MULTIPLY", styrke.outputs[0], t.math("SUBTRACT", 1.0, himmel), klem=True)
    # himmelfargen like over: himmelen alene, glattet ut og delt på glattet maske
    bare_himmel = t.bland(himmel, (0.0, 0.0, 0.0, 1.0), bilde)
    ba = t.ny("CompositorNodeBlur")
    ba.name = "dis_blur_a"
    t.kobl(bare_himmel, ba.inputs["Image"])
    maske_farge = t.ny("CompositorNodeCombineColor")
    for i in range(3):
        t.kobl(himmel, maske_farge.inputs[i])
    bb = t.ny("CompositorNodeBlur")
    bb.name = "dis_blur_b"
    t.kobl(maske_farge.outputs[0], bb.inputs["Image"])
    for n in (ba, bb):
        n.inputs["Size"].default_value = (120.0, 120.0)
        n.inputs["Extend Bounds"].default_value = False
    vekt = t.ny("CompositorNodeRGBToBW")
    t.kobl(bb.outputs[0], vekt.inputs[0])
    nevner = t.ny("CompositorNodeCombineColor")
    mx = t.math("MAXIMUM", vekt.outputs[0], 0.002)
    for i in range(3):
        t.kobl(mx, nevner.inputs[i])
    lokal = t.bland(1.0, ba.outputs[0], nevner.outputs[0], "RGBA", "DIVIDE")
    # fast disfarge der ingen himmel er i nærheten: lys, varm gråblå som himmelen ved horisonten
    fast = (0.62, 0.60, 0.58, 1.0)
    lokal_vekt = t.ny("ShaderNodeMath", operation="MULTIPLY", use_clamp=True)
    lokal_vekt.name = "dis_lokal"
    t.kobl(t.math("MULTIPLY", vekt.outputs[0], 6.0, klem=True), lokal_vekt.inputs[0])
    lokal_vekt.inputs[1].default_value = 1.0
    disfarge = t.bland(lokal_vekt.outputs[0], fast, lokal)
    med_dis = t.bland(fak, bilde, disfarge)
    gl = t.ny("CompositorNodeGlare")
    gl.name = "glod"
    gl.inputs["Type"].default_value = "Bloom"
    gl.inputs["Threshold"].default_value = 3.0
    gl.inputs["Strength"].default_value = 0.12
    gl.inputs["Size"].default_value = 0.6
    t.kobl(med_dis, gl.inputs["Image"])
    t.kobl(gl.outputs["Image"], ut.inputs[0])
    g["mcty_fast_disfarge"] = list(fast[:3])
    return g
