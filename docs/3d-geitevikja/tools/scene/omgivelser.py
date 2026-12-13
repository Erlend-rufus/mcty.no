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
SOLTID = "2027-06-15T21:30+02:00"       # sommerkveld med lav sol fra nordvest. Ikke en solstudie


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

SLOR_JEVNT = 0.06       # tynt, jevnt slør over hele himmelen (cirrostratus), 0 til 1
SLOR_STRIPER = 0.45     # dekning i stripene av høye skyer
SLOR_DEKKER = 0.55      # hvor mye av himmelen bak et tett slør som skjules. Under 1 skinner det blå gjennom
SLOR_LYS_FRA = 1.5      # skyenes lyshet i forhold til horisonten bort fra sola
SLOR_LYS_MOT = 0.03     # og i forhold til horisonten mot sola
SOL_GJENNOM = 0.7       # andel av det direkte sollyset som når fram gjennom slør og dis lavt på himmelen.
                        # Gir mykere skygger og en himmel som er lys i forhold til landskapet, som i kveldsbilder
AEROSOL = 1.6           # dis i lufta. Høyere tall gir blekere horisont og rødere, svakere sol
SKIVE_GRADER = 0.9      # solskiva slik kameraet ser den. Litt større enn den virkelige (0,53), med samme lysmengde
SKIVE_AVSTAND_M = 25000.0


def _retning(asimut, hoyde):
    az, el = math.radians(asimut), math.radians(hoyde)
    return Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))


def _himmelnode(t, sol, navn, skive):
    sky = t.ny("ShaderNodeTexSky", sky_type="MULTIPLE_SCATTERING")
    sky.name = navn
    sky.sun_disc = skive
    sky.sun_elevation = math.radians(sol["hoyde"])
    sky.sun_rotation = math.radians(sol["asimut"])
    sky.sun_size = math.radians(0.9)
    sky.sun_intensity = 0.36                 # skiva er større enn den virkelige, lysmengden er den samme
    sky.altitude = 30.0
    sky.air_density = 1.0
    sky.aerosol_density = AEROSOL
    sky.ozone_density = 1.0
    return sky


def bygg_verden(sc, sol, styrke=1.0):
    """Fysisk himmel med solskive på riktig plass, et tynt slør og striper av høye skyer.
    Skyenes farge hentes fra den samme himmelmodellen (horisonten mot og fra sola), så de følger tidspunktet."""
    w = bpy.data.worlds.new("MCTY_himmel")
    w.use_nodes = True
    t = Tre(w.node_tree)
    t.nt.nodes.clear()
    ut = t.ny("ShaderNodeOutputWorld")
    sky = _himmelnode(t, sol, "himmel", False)
    # himmelens farge lavt mot sola og lavt fra sola: to faste retninger inn i den samme modellen
    mot = _himmelnode(t, sol, "himmel_mot", False)
    fra = _himmelnode(t, sol, "himmel_fra", False)
    vm = t.ny("ShaderNodeCombineXYZ")
    vm.name = "retning_mot"
    vf = t.ny("ShaderNodeCombineXYZ")
    vf.name = "retning_fra"
    t.kobl(vm.outputs[0], mot.inputs["Vector"])
    t.kobl(vf.outputs[0], fra.inputs["Vector"])
    # skyer: støy på et plan høyt over, strukket i vindretningen
    ret = t.ny("ShaderNodeTexCoord").outputs["Generated"]
    d = t.xyz(ret)
    nevner = t.math("MAXIMUM", t.math("ADD", d[2], 0.10), 0.04)
    px, py = t.math("DIVIDE", d[0], nevner), t.math("DIVIDE", d[1], nevner)
    v = t.vek(t.math("ADD", t.math("MULTIPLY", px, 0.30), t.math("MULTIPLY", py, 0.16)), t.math("SUBTRACT", t.math("MULTIPLY", py, 1.0), t.math("MULTIPLY", px, 0.42)), 0.0)
    n1 = t.stoy(v, 0.62, 3.5, 0.55, forvrengning=1.2)
    n2 = t.stoy(t.vek(px, py, 3.0), 0.16, 2.0, 0.5)
    slor = t.math("MULTIPLY", t.trapp(0.42, 0.72, n1), t.trapp(0.3, 0.62, n2))
    # ned mot horisonten ses skyene fra siden og flyter sammen. Stripene tones ut der, ellers blir støyen så
    # fin at den flimrer i speilinger
    slor = t.math("MULTIPLY", slor, t.trapp(0.03, 0.24, d[2]))
    dekke = t.math("ADD", SLOR_JEVNT, t.math("MULTIPLY", slor, SLOR_STRIPER), klem=True)
    dekke = t.math("MULTIPLY", dekke, t.trapp(-0.02, 0.05, d[2]))
    # skyene er lyst opp av sola: varmt hvite overalt, og klart lysest i retningen mot sola
    prikk = t.ny("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    prikk.name = "solretning"
    t.kobl(ret, prikk.inputs[0])
    mot_sol = t.math("POWER", t.trapp(0.0, 1.0, prikk.outputs["Value"]), 4.0)
    varm = t.ny("ShaderNodeVectorMath", operation="SCALE")
    t.kobl(mot.outputs[0], varm.inputs[0])
    varm.inputs["Scale"].default_value = SLOR_LYS_MOT
    kjolig = t.ny("ShaderNodeVectorMath", operation="SCALE")
    t.kobl(fra.outputs[0], kjolig.inputs[0])
    kjolig.inputs["Scale"].default_value = SLOR_LYS_FRA
    grunn = t.ny("ShaderNodeVectorMath", operation="ADD")
    t.kobl(varm.outputs[0], grunn.inputs[0])
    t.kobl(kjolig.outputs[0], grunn.inputs[1])
    sterk = t.ny("ShaderNodeVectorMath", operation="SCALE")
    t.kobl(mot.outputs[0], sterk.inputs[0])
    sterk.inputs["Scale"].default_value = 0.3
    skyfarge = t.bland(mot_sol, grunn.outputs[0], sterk.outputs[0])
    # Himmelen har ingen solskive. Lyset fra sola kommer fra en sollampe med samme lysmengde og farge som
    # skiva i himmelmodellen (mal_himmel), som gir langt mindre støy enn en liten, sterk flekk i himmelen.
    # Speilinger ser lampa, og kameraet ser en lysende skive langt borte (objektet solskive).
    # sløret er tynt: det legger lys til, og skjuler bare delvis det blå bak
    bak = t.ny("ShaderNodeVectorMath", operation="SCALE")
    t.kobl(sky.outputs[0], bak.inputs[0])
    t.kobl(t.math("SUBTRACT", 1.0, t.math("MULTIPLY", dekke, SLOR_DEKKER)), bak.inputs["Scale"])
    lagt = t.ny("ShaderNodeVectorMath", operation="SCALE")
    t.kobl(skyfarge, lagt.inputs[0])
    t.kobl(dekke, lagt.inputs["Scale"])
    sum_ = t.ny("ShaderNodeVectorMath", operation="ADD")
    t.kobl(bak.outputs[0], sum_.inputs[0])
    t.kobl(lagt.outputs[0], sum_.inputs[1])
    farge = sum_.outputs[0]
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
    lys.objects.link(e)
    ld = bpy.data.lights.new("sollys", "SUN")
    ld.angle = math.radians(0.545)
    ld.energy = 3.0
    lo = bpy.data.objects.new("sollys", ld)
    lys.objects.link(lo)
    # solskiva kameraet ser: en lysende skive 25 km borte som ikke lyser opp noe og ikke speiles
    n = 48
    r = SKIVE_AVSTAND_M * math.tan(math.radians(SKIVE_GRADER / 2))
    me = bpy.data.meshes.new("solskive")
    me.from_pydata([(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), 0.0) for i in range(n)], [], [list(range(n))])
    mat = bpy.data.materials.new("MCTY_solskive")
    mat.use_nodes = True
    mt = Tre(mat.node_tree)
    mt.nt.nodes.clear()
    em = mt.ny("ShaderNodeEmission")
    em.name = "skive"
    mt.kobl(em.outputs[0], mt.ny("ShaderNodeOutputMaterial").inputs["Surface"])
    mat.cycles.emission_sampling = "NONE"
    me.materials.append(mat)
    so = bpy.data.objects.new("solskive", me)
    so.visible_diffuse = so.visible_glossy = so.visible_transmission = so.visible_volume_scatter = so.visible_shadow = False
    so["mcty_illustrasjon"] = True
    lys.objects.link(so)
    flytt_sol(sc, sol)
    return w


def flytt_sol(sc, sol):
    """Setter solas plass i himmelen som alt er bygget."""
    w = sc.world
    az, el = math.radians(sol["asimut"]), math.radians(sol["hoyde"])
    sr = _retning(sol["asimut"], sol["hoyde"])
    for n in w.node_tree.nodes:
        if n.bl_idname == "ShaderNodeTexSky":
            n.sun_elevation, n.sun_rotation = el, az
        if n.name == "solretning":
            n.inputs[1].default_value = tuple(sr)
        if n.name in ("retning_mot", "retning_fra"):
            r = _retning(sol["asimut"] + (0.0 if n.name == "retning_mot" else 180.0), 3.0)
            for i in range(3):
                n.inputs[i].default_value = r[i]
    for navn in ("sol", "sollys", "solskive"):
        e = bpy.data.objects.get(navn)
        if e is not None:
            e.rotation_euler = sr.to_track_quat("Z", "Y").to_euler()
            if navn == "solskive":
                e.location = sr * SKIVE_AVSTAND_M
            e["mcty_asimut"], e["mcty_hoyde"], e["mcty_tidspunkt"] = sol["asimut"], sol["hoyde"], sol["tidspunkt"]
    sc["mcty_soltid"] = sol["tidspunkt"]
    sc["mcty_sol_asimut"], sc["mcty_sol_hoyde"] = sol["asimut"], sol["hoyde"]


def _les_exr(fil, b, h):
    im = bpy.data.images.load(fil)
    a = np.array(im.pixels[:], dtype=np.float32).reshape(h, b, 4)[:, :, :3]     # rad 0 er nederst
    bpy.data.images.remove(im)
    return a


def mal_himmel(sc, px=96, ut=None):
    """Måler himmelen som alt er bygget, og stiller det som avhenger av den:
    - fargen langs horisonten lagres i scenen (mcty_horisont: 16 retninger fra nord med klokka, 2 til 8 grader
      over horisonten). Brukes til disfargen.
    - lysmengden og fargen i solskiva måles, og sollampa settes til det samme (mcty_sollys: W/m2 for R, G, B).
    Kalles når scenen bygges og hver gang sola flyttes."""
    import tempfile
    tmp = bpy.data.scenes.new("mcty_himmelmaling")
    fil = ut or os.path.join(tempfile.gettempdir(), f"mcty_himmel_{os.getpid()}.exr")
    try:
        tmp.world = sc.world
        kd = bpy.data.cameras.new("mcty_himmelmaling")
        ko = bpy.data.objects.new("mcty_himmelmaling", kd)
        tmp.collection.objects.link(ko)
        tmp.camera = ko
        r = tmp.render
        r.engine = "CYCLES"
        tmp.cycles.device = "CPU"
        tmp.cycles.samples = 4
        tmp.cycles.use_denoising = False
        tmp.cycles.use_adaptive_sampling = False
        r.image_settings.file_format = "OPEN_EXR"
        r.image_settings.color_depth = "32"
        r.filepath = fil
        # hele himmelen
        kd.type = "PANO"
        kd.panorama_type = "EQUIRECTANGULAR"
        ko.rotation_euler = (math.pi / 2, 0.0, 0.0)      # ser mot nord, opp er opp
        r.resolution_x, r.resolution_y, r.resolution_percentage = px, px // 2, 100
        bpy.ops.render.render(write_still=True, scene=tmp.name)
        a = _les_exr(fil, px, px // 2)
        # solskiva: et smalt utsnitt rett mot sola, i en himmel som har skive
        n, vinkel = 48, math.radians(2.4)
        sr = _retning(float(sc["mcty_sol_asimut"]), float(sc["mcty_sol_hoyde"]))
        mw = bpy.data.worlds.new("mcty_solmaling")
        mw.use_nodes = True
        mt = Tre(mw.node_tree)
        mt.nt.nodes.clear()
        ms = _himmelnode(mt, {"asimut": float(sc["mcty_sol_asimut"]), "hoyde": float(sc["mcty_sol_hoyde"])}, "himmel", True)
        ms.sun_size = math.radians(SKIVE_GRADER)
        mb = mt.ny("ShaderNodeBackground")
        mt.kobl(ms.outputs[0], mb.inputs["Color"])
        mt.kobl(mb.outputs[0], mt.ny("ShaderNodeOutputWorld").inputs["Surface"])
        tmp.world = mw
        kd.type = "PERSP"
        kd.sensor_fit = "VERTICAL"
        kd.angle_y = vinkel
        kd.clip_start, kd.clip_end = 0.1, 1000.0
        ko.rotation_euler = (-sr).to_track_quat("Z", "Y").to_euler()
        r.resolution_x = r.resolution_y = n
        tmp.cycles.samples = 16
        bpy.ops.render.render(write_still=True, scene=tmp.name)
        s = _les_exr(fil, n, n)
        if ut is None:
            os.remove(fil)
    finally:
        for o in list(tmp.collection.objects):
            d = o.data
            bpy.data.objects.remove(o)
            if d is not None and d.users == 0:
                bpy.data.cameras.remove(d)
        bpy.data.scenes.remove(tmp)
        mw = bpy.data.worlds.get("mcty_solmaling")
        if mw is not None:
            bpy.data.worlds.remove(mw)
    h = px // 2
    r0, r1 = int(h * (90 + 2) / 180), int(h * (90 + 8) / 180) + 1
    band = np.median(a[r0:r1], axis=0)                  # px kolonner. kolonne 0 er asimut -180 (sør), midten er nord
    ring = []
    for i in range(16):
        az = i * 22.5
        k = int(round(((az + 180.0) % 360.0) / 360.0 * px)) % px
        kol = [(k + j) % px for j in range(-2, 3)]
        ring.append([float(x) for x in np.median(band[kol], axis=0)])
    sc["mcty_horisont"] = [x for c in ring for x in c]
    # lysmengden i skiva: summen av det som er lysere enn himmelen rundt, ganget med romvinkelen til hvert bildepunkt
    rundt = np.median(np.concatenate([s[:6].reshape(-1, 3), s[-6:].reshape(-1, 3)]), axis=0)
    punkt = (2 * math.tan(vinkel / 2) / n) ** 2
    E = np.clip(s - rundt, 0.0, None).sum((0, 1)) * punkt
    E = E * SOL_GJENNOM                                 # slør og dis tar noe av det direkte lyset
    sc["mcty_sollys"] = [float(x) for x in E]
    lo = bpy.data.objects.get("sollys")
    if lo is not None:
        styrke = float(E.max())
        lo.data.energy = styrke
        lo.data.color = tuple(float(x) / styrke for x in E) if styrke > 1e-6 else (1.0, 1.0, 1.0)
        lo.hide_render = styrke <= 1e-6
    so = bpy.data.objects.get("solskive")
    if so is not None:
        L = E / (math.pi * math.radians(SKIVE_GRADER / 2) ** 2)          # radians i skiva
        em = so.data.materials[0].node_tree.nodes["skive"]
        em.inputs["Strength"].default_value = float(L.max()) if L.max() > 0 else 0.0
        em.inputs["Color"].default_value = (*(L / max(float(L.max()), 1e-9)), 1.0)
        so.hide_render = float(L.max()) <= 1e-3
    still_dis(sc)
    return ring, a


def horisontfarge(sc, asimut, bredde=50.0):
    """Himmelens farge langs horisonten i en retning (grader fra nord), midlet over en sektor."""
    v = sc.get("mcty_horisont")
    if v is None:
        return None
    ring = np.array(list(v), float).reshape(16, 3)
    vekt = np.array([max(0.0, 1.0 - abs(((i * 22.5 - asimut + 180.0) % 360.0) - 180.0) / bredde) for i in range(16)])
    return tuple((ring * vekt[:, None]).sum(0) / max(vekt.sum(), 1e-6))


# ------------------------------------------------------------------ nabobygg

PALETT = [  # nøytrale, lite mettede farger som er vanlige på trehus langs kysten. sRGB. Antatt, ikke målt.
    # Samme toner som i bygg_nabobygg.py. Brukes bare når filen med målte takformer mangler.
    (201, 198, 189), (168, 161, 150), (181, 180, 173), (142, 143, 139), (98, 101, 106), (179, 168, 146),
    (127, 138, 144), (122, 80, 73), (163, 144, 104), (77, 71, 65), (130, 137, 121), (181, 180, 173), (168, 161, 150),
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

# Eget lys for enkelte kameraer. Fugleperspektivet ser mot nordvest, rett mot kveldssola, og terrenget blir
# flatt i motlys. Morgensol fra nordøst gir lavt sidelys fra det ståstedet. Feltene `soltid` og `eksponering`
# på et utsiktspunkt i modelldataene går foran.
KAMERA_LYS = {"film.fugleperspektiv": {"soltid": "2027-06-15T06:30+02:00", "eksponering": -0.3}}
# Veggfargene på nabobyggene er antatt, ikke målt. Paletten i bygg_nabobygg.py er allerede nøytral og lite mettet.
# Her dempes den litt til, så byggene ikke trekker blikket fra tomta i lavt kveldslys.
NABO_METNING = 0.8
NABO_VERDI = 0.8


def demp_nabobygg():
    """Demper de antatte veggfargene på nabobyggene (materialene fra blender_nabobygg.py)."""
    m = bpy.data.materials.get("NB_vegg")
    if m is None or m.get("mcty_dempet"):
        return False
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.bl_idname != "ShaderNodeAttribute":
            continue
        hs = nt.nodes.new("ShaderNodeHueSaturation")
        hs.inputs["Saturation"].default_value = NABO_METNING
        hs.inputs["Value"].default_value = NABO_VERDI
        for l in list(n.outputs["Color"].links):
            nt.links.new(hs.outputs["Color"], l.to_socket)
        nt.links.new(n.outputs["Color"], hs.inputs["Color"])
    m["mcty_dempet"] = True
    tk = bpy.data.materials.get("NB_tak")
    if tk is not None:                                   # takene gjøres helt matte, ellers blir de lyse i motlys
        nt = tk.node_tree
        for n in list(nt.nodes):
            if n.bl_idname == "ShaderNodeBsdfPrincipled":
                d = nt.nodes.new("ShaderNodeBsdfDiffuse")
                d.inputs["Roughness"].default_value = 1.0
                for navn, til in (("Base Color", "Color"), ("Normal", "Normal")):
                    if n.inputs[navn].links:
                        nt.links.new(n.inputs[navn].links[0].from_socket, d.inputs[til])
                for l in list(n.outputs[0].links):
                    nt.links.new(d.outputs[0], l.to_socket)
    k = bpy.data.materials.get("NB_karm")
    if k is not None:
        for n in k.node_tree.nodes:
            if n.bl_idname == "ShaderNodeRGB":
                c = n.outputs[0].default_value
                n.outputs[0].default_value = (c[0] * 0.8, c[1] * 0.8, c[2] * 0.8, 1.0)
    return True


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
            lys = KAMERA_LYS.get(o.name, {})
            o["mcty_eksponering"] = float(u.get("eksponering", lys.get("eksponering", 0.0)))
            o["mcty_soltid"] = u.get("soltid", lys.get("soltid", ""))       # tomt: scenens soltid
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

DIS_LENGDE_M = 6000.0    # avstanden der disen har tatt omtrent to tredeler av sikten
DIS_MAKS = 0.92
DIS_SOLPREG = 0.06      # hvor mye av gjenskinnet rundt sola disen tar opp. 0 gir samme disfarge i alle retninger
GLOD_TERSKEL = 5.0      # glød rundt det som er lysere enn dette etter eksponering (1.0 er middels lyst)


def disgruppe():
    """Nodegruppen MCTY_dis: dis etter avstand fra kameraet, lagt inn sist i hvert materiale.
    Fargen er himmelens farge ved horisonten, varmere og lysere i retningen mot sola. Gjelder bare det kameraet
    ser direkte (også gjennom glass). Styres med nodene dis_styrke, dis_rolig, dis_solside og dis_solretning."""
    g = bpy.data.node_groups.get("MCTY_dis")
    if g is not None:
        return g
    g = bpy.data.node_groups.new("MCTY_dis", "ShaderNodeTree")
    g.interface.new_socket("Flate", in_out="INPUT", socket_type="NodeSocketShader")
    g.interface.new_socket("Flate", in_out="OUTPUT", socket_type="NodeSocketShader")
    t = Tre(g)
    inn, ut = t.ny("NodeGroupInput"), t.ny("NodeGroupOutput")
    kam = t.ny("ShaderNodeCameraData")
    sti = t.ny("ShaderNodeLightPath")
    styrke = t.ny("ShaderNodeValue")
    styrke.name = "dis_styrke"
    styrke.outputs[0].default_value = 1.0
    f = t.math("MULTIPLY", t.math("SUBTRACT", 1.0, t.math("EXPONENT", t.math("DIVIDE", kam.outputs["View Distance"], -DIS_LENGDE_M))), DIS_MAKS)
    f = t.math("MULTIPLY", t.math("MULTIPLY", f, styrke.outputs[0]), sti.outputs["Is Camera Ray"], klem=True)
    rolig, solside = t.ny("ShaderNodeRGB"), t.ny("ShaderNodeRGB")
    rolig.name, solside.name = "dis_rolig", "dis_solside"
    rolig.outputs[0].default_value = (6.0, 6.0, 5.6, 1.0)
    solside.outputs[0].default_value = (40.0, 30.0, 16.0, 1.0)
    geo = t.ny("ShaderNodeNewGeometry")
    prikk = t.ny("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    prikk.name = "dis_solretning"
    t.kobl(geo.outputs["Incoming"], prikk.inputs[0])
    prikk.inputs[1].default_value = (0.0, -1.0, 0.0)                 # minus solretningen: Incoming peker mot kameraet
    w = t.math("MULTIPLY", t.math("POWER", t.math("MAXIMUM", prikk.outputs["Value"], 0.0), 3.0), DIS_SOLPREG)
    farge = t.bland(w, rolig.outputs[0], solside.outputs[0])
    em = t.ny("ShaderNodeEmission")
    t.kobl(farge, em.inputs["Color"])
    mx = t.ny("ShaderNodeMixShader")
    t.kobl(f, mx.inputs[0])
    t.kobl(inn.outputs[0], mx.inputs[1])
    t.kobl(em.outputs[0], mx.inputs[2])
    t.kobl(mx.outputs[0], ut.inputs[0])
    return g


def dis_uten_lyskilde():
    """Disen er en emisjon som bare kameraet ser. Cycles kan ikke se det på forhånd, og med emisjonsprøving
    AUTO blir da hver trekant i hvert materiale med dis en lyskilde i lystreet. Lystreet ble så stort at
    oppbyggingen (LightTree::build) kunne henge eller krasje, se FASE-D-lystre.md. Disen skal ikke lyse opp
    noe, så materialene settes til NONE. Bildet blir det samme. Returnerer hvor mange materialer som ble endret.
    Kalles når scenen bygges og når den åpnes for rendering, så også eldre scenefiler blir rettet."""
    g = bpy.data.node_groups.get("MCTY_dis")
    if g is None:
        return 0
    n_ = 0
    for m in bpy.data.materials:
        if not m.node_tree or m.cycles.emission_sampling == "NONE":
            continue
        if any(n.bl_idname == "ShaderNodeGroup" and n.node_tree == g for n in m.node_tree.nodes):
            m.cycles.emission_sampling = "NONE"
            n_ += 1
    return n_


def legg_dis_i_materialer(unntak=("MCTY_solskive", "MCTY_glass", "MCTY_rekkverk", "MCTY_gardin")):
    """Setter MCTY_dis inn foran utgangen i alle materialer som har en flate koblet til. Kan kjøres flere ganger.
    I løv og kvister, der flaten blandes med gjennomsiktighet til slutt, legges disen på den synlige delen,
    ellers ville hvert gjennomsiktige lag fått sitt eget lille tillegg av dis. Glass får ingen dis.
    Materialene med dis får emisjonsprøving NONE (dis_uten_lyskilde)."""
    g = disgruppe()
    n_ = 0

    def er_dis(node):
        return node.bl_idname == "ShaderNodeGroup" and node.node_tree == g

    for m in bpy.data.materials:
        if m.name in unntak or not m.node_tree:
            continue
        nt = m.node_tree
        for ut in [n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"]:
            sok = ut.inputs["Surface"]
            if not sok.links:
                continue
            fra = sok.links[0].from_socket
            if er_dis(fra.node):
                continue
            if fra.node.bl_idname == "ShaderNodeMixShader":
                grener = [i for i in fra.node.inputs[1:3] if i.links]
                tr = [i for i in grener if i.links[0].from_node.bl_idname == "ShaderNodeBsdfTransparent"]
                synlig = [i for i in grener if i not in tr]
                if tr and len(synlig) == 1:
                    sok, fra = synlig[0], synlig[0].links[0].from_socket
                    if er_dis(fra.node):
                        continue
            gn = nt.nodes.new("ShaderNodeGroup")
            gn.node_tree = g
            gn.name = "MCTY_dis"
            nt.links.new(fra, gn.inputs[0])
            nt.links.new(gn.outputs[0], sok)
            n_ += 1
    dis_uten_lyskilde()
    return n_


def still_dis(sc):
    """Setter disfargene og solretningen etter himmelen som er målt (mcty_horisont)."""
    g = bpy.data.node_groups.get("MCTY_dis")
    ring = sc.get("mcty_horisont")
    if g is None or ring is None:
        return
    ring = np.array(list(ring), float).reshape(16, 3)
    glatt = (ring + 0.5 * np.roll(ring, 1, 0) + 0.5 * np.roll(ring, -1, 0)) / 2.0
    rolig = np.median(ring, axis=0)
    i = int(round((float(sc["mcty_sol_asimut"]) % 360.0) / 22.5)) % 16
    g.nodes["dis_rolig"].outputs[0].default_value = (*rolig, 1.0)
    g.nodes["dis_solside"].outputs[0].default_value = (*glatt[i], 1.0)
    sr = _retning(float(sc["mcty_sol_asimut"]), float(sc["mcty_sol_hoyde"]))
    g.nodes["dis_solretning"].inputs[1].default_value = tuple(-sr)


def bygg_kompositor(sc, sol):
    """En svak glød rundt det lyseste. Disen ligger i materialene (MCTY_dis), ikke her, fordi et snitt av
    avstanden i hvert bildepunkt gir prikker der glass og løv slipper enkelte stråler langt av gårde."""
    g = bpy.data.node_groups.new("MCTY_etterbehandling", "CompositorNodeTree")
    g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    sc.compositing_node_group = g
    t = Tre(g)
    rl = t.ny("CompositorNodeRLayers")
    rl.scene = sc
    ut = t.ny("NodeGroupOutput")
    gl = t.ny("CompositorNodeGlare")
    gl.name = "glod"
    gl.inputs["Type"].default_value = "Bloom"
    gl.inputs["Threshold"].default_value = GLOD_TERSKEL * 2.0 ** (-float(sc.view_settings.exposure))
    gl.inputs["Strength"].default_value = 0.10
    gl.inputs["Size"].default_value = 0.5
    t.kobl(rl.outputs["Image"], gl.inputs["Image"])
    t.kobl(gl.outputs["Image"], ut.inputs[0])
    return g
