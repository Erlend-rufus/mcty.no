#!/usr/bin/env python3
"""Rendrer 360-bildene til 3D-visningen av Geitevikja i Cycles.

Ett likesidet 360-bilde (ekvirektangulært) per punkt: de åtte utsiktspunktene i øyehøyde
(`viser.utsiktspunkt` med `oyehoyde: true` i data/geitevikja.modell.json) og punktene ute
(`viser.panorama.ute` i samme fil). Scenen er den kanoniske Blender-scenen, se
docs/3d-geitevikja/FASE-C-scene.md. Hva som er målt og hva som er illustrasjon står der.

Selve renderingen gjør render_scene.render() i den kanoniske scenen, så lys, dis, materialer og
bunnvegetasjon er de samme som i stillbildene. Dette skriptet legger til det et 360-bilde
trenger i tillegg:

1. Ståstedet regnes fra modelldataene, på samme måte som i viser.js, så bildet og
   3D-visningen står i samme punkt. Kameraet står vannrett.
2. Sømmen, der bildet møter seg selv, legges så langt som mulig fra både blikkretningen og
   sola. Retningen midt i bildet skrives ved siden av bildet, så visningen vet hvor nord er.
3. Bildet rendres litt bredere enn 360 grader. Overlappet skjæres bort etter at støyen er
   fjernet, så sømmen ikke synes.
4. Utfilen er lineær (OpenEXR). Eksponering og tonekurve legges på etterpå av
   fremkall_360.py, så et rom og utsikten gjennom vinduet kan fremkalles hver for seg.
5. Store bilder rendres i loddrette strimler som fremkall_360.py setter sammen. Da slipper
   andre til på maskinen mellom strimlene, og et avbrudd koster bare én strimmel.
6. Underdelingen av terrenget holdes grov nok til at et kamera som ser hele scenen får
   plass i minnet, og prosessen kan få et eget minnetak.

Uten render_scene.py (testscenen fra fase B) rendrer skriptet selv, med egne innstillinger.

Bruk, fra repo-roten. Alt over to minutter skal gå under låsen, og køen tar låsen selv:

    python3 docs/3d-geitevikja/tools/scene/rendre_360.py liste
    python3 docs/3d-geitevikja/tools/scene/rendre_360.py retningstest
    flock /home/user/mcty-ressurser/render.lock \
      python3 docs/3d-geitevikja/tools/scene/rendre_360.py rendre --punkt hus-nedre-a-terrasse --kvalitet full
    python3 docs/3d-geitevikja/tools/scene/rendre_360.py ko --kvalitet full --minnetak 11500
                                                  # alle, i fire strimler hver, én strimmel om gangen under låsen

Deretter: python3 docs/3d-geitevikja/tools/scene/fremkall_360.py fremkall
"""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import time

HER = os.path.dirname(os.path.abspath(__file__))
ROT = os.path.abspath(os.path.join(HER, "..", "..", "..", ".."))
RESSURSER = "/home/user/mcty-ressurser"
LAS = os.path.join(RESSURSER, "render.lock")

# Kvalitetsnivåer. px er bredden på 360 grader. «straler» er taket: adaptiv sampling stopper
# før når støyen er under terskelen. Tallene er målt, se FASE-D-360.md.
# «kanon» er endringene fra samme nivå i render_scene.KVALITET når den kanoniske scenen brukes.
# «full» er 8192 piksler med 32 stråler: like mange stråler per grad som 4096 med 128, målt til 18 % mer
# tid og tydelig skarpere ved zoom. De mindre størrelsene lages av fremkall_360.py ved nedskalering.
KVALITET = {
    "prove": {"px": 1024, "straler": 24, "terskel": 0.12, "min": 8, "kanon": {}},
    "middels": {"px": 2048, "straler": 48, "terskel": 0.06, "min": 12, "kanon": {}},
    "full": {"px": 8192, "straler": 32, "terskel": 0.03, "min": 16,
             "kanon": {"straler": 32, "terskel": 0.03, "minst": 16}},
    # Reserven på prosessoren når 8192 tar for lang tid: 4096 piksler i ett stykke, en firedel av arbeidet.
    "reserve": {"px": 4096, "straler": 32, "terskel": 0.03, "min": 16, "kanon_fra": "full",
                "kanon": {"straler": 32, "terskel": 0.03, "minst": 16}},
    # På leid skjermkort (--enhet AUTO): hele bildet i ett, med fire ganger så mange stråler som «full».
    # Bygger på scenens «full». Målt på en L40S: 2 min 20 s til 4 min 50 s per bilde, se FASE-D-360.md.
    # Underdelingen er den samme som i «full» (8 piksler ved 8192). Med --dicing-gulv 2 (4 piksler) gikk
    # ståstedene inne og på tomta like fort, men en terrasse sto nesten fire minutter uten å bli ferdig med
    # å forberede geometrien på maskinens fire prosessorkjerner.
    "gpu": {"px": 8192, "straler": 128, "terskel": 0.02, "min": 64, "kanon_fra": "full", "dicing_4096": 4.0,
            "kanon": {"straler": 128, "terskel": 0.02, "minst": 64}},
}
OVERLAPP = 1 / 64  # del av bredden som rendres to ganger på hver side av sømmen
# Scenen forskyver berg og bakke (displacement) i småflater som måles i piksler i kamerabildet.
# Et 360-kamera ser hele scenen på én gang, så scenens tall for stillbilder (1,2 piksler i full
# kvalitet) gir langt mer geometri enn maskinen har minne til. Tallet er minste kantlengde i piksler
# når 360 grader er 4096 piksler, og følger bredden. Målt, se FASE-D-360.md.
DICING_4096 = 4.0


# ---------------------------------------------------------------- punktene

def les_modell():
    with open(os.path.join(ROT, "data", "geitevikja.modell.json"), encoding="utf-8") as f:
        return json.load(f)


def fra_bygg(modell, bygg, mm):
    """Punkt i husets lokale akser (mm) til scenens akser: x øst, y nord, z kote. Som fraBygg i viser.js."""
    tb = next(b for b in modell["tomt"]["bygg"] if b["id"] == bygg)
    hb = next(b for b in modell["bygg"] if b["id"] == bygg)
    o = modell["modellorigo"]
    x, y, z = (v / 1000.0 for v in mm)
    e = tb["origo_utm"][0] + x * tb["x_retning"][0] + y * tb["y_retning"][0]
    n = tb["origo_utm"][1] + x * tb["x_retning"][1] + y * tb["y_retning"][1]
    return (e - o["utm"][0], n - o["utm"][1], hb["gulv_kote"] + z - o["kote"])


def retning(fra, til):
    """Kompassretning i rutenettet (0 er rutenettets nord, 90 er øst) fra ett punkt mot et annet."""
    return math.degrees(math.atan2(til[0] - fra[0], til[1] - fra[1])) % 360.0


def punkter(modell, bakke=None):
    """Alle 360-punktene. bakke(x, y) gir kote på terrenget, for punkter som står på bakken."""
    ut = []
    navn_bygg = modell["viser"].get("bygg_navn", {})
    for u in modell["viser"]["utsiktspunkt"]:
        if not (u.get("oyehoyde") and u.get("type") == "bygg"):
            continue
        pos = fra_bygg(modell, u["bygg"], u["lokal_mm"])
        mot = fra_bygg(modell, u["bygg"], u["ser_mot_lokal_mm"])
        ut.append({
            "id": u["id"], "navn": u["navn"], "gruppe": navn_bygg.get(u["bygg"], u["bygg"]),
            "utsiktspunkt": u["id"], "bygg": u["bygg"], "pos": pos, "retning": retning(pos, mot), "helning": 0.0,
            # inne: øyet står bak glass. lokal y er dybden inn i huset, fasaden mot sjøen er y = 0.
            "inne": u["lokal_mm"][1] > 0, "kamera": "viser." + u["id"],
        })
    # Fase H: punktene i omvisningen inne, uten eget utsiktspunkt i 3D-visningen.
    for u in modell["viser"].get("panorama", {}).get("inne", []):
        pos = fra_bygg(modell, u["bygg"], u["lokal_mm"])
        mot = fra_bygg(modell, u["bygg"], u["ser_mot_lokal_mm"])
        ut.append({
            "id": u["id"], "navn": u["navn"], "gruppe": navn_bygg.get(u["bygg"], u["bygg"]),
            "utsiktspunkt": None, "bygg": u["bygg"], "pos": pos, "retning": retning(pos, mot), "helning": 0.0,
            "inne": True, "kamera": "viser." + u.get("eksponering_som", ""),
            "eksponering_som": u.get("eksponering_som"),
        })
    for u in modell["viser"].get("panorama", {}).get("ute", []):
        o = modell["modellorigo"]
        p = {"id": u["id"], "navn": u["navn"], "gruppe": u.get("gruppe", "Ute"), "inne": False,
             "utsiktspunkt": u.get("utsiktspunkt"), "retning": float(u["ser_mot_grader"]),
             "helning": float(u.get("helning_grader", 0.0))}
        x, y = u["utm"][0] - o["utm"][0], u["utm"][1] - o["utm"][1]
        z = None
        if "kote" in u:
            z = u["kote"] - o["kote"]
        elif bakke is not None:
            grunn = bakke(x, y)
            z = None if grunn is None else grunn + u["over_bakken_m"]
        if z is not None:
            p["pos"] = (x, y, z)
        ut.append(p)
    return ut


# ---------------------------------------------------------------- scenen

def apne(blend, scenekode=None):
    """Åpner scenen. Returnerer (scene, render_scene). render_scene er None når modulen ikke finnes."""
    import bpy
    for mappe in (scenekode, os.environ.get("MCTY_SCENEKODE"), HER):
        if mappe and os.path.exists(os.path.join(mappe, "render_scene.py")):
            if mappe not in sys.path:
                sys.path.insert(0, mappe)
            break
    try:
        import render_scene  # grensesnittet i FASE-C-scene.md
    except ImportError:
        render_scene = None
    if render_scene is not None:
        render_scene.apne(blend)
    else:
        bpy.ops.wm.open_mainfile(filepath=blend)
    return bpy.context.scene, render_scene


def vinkel(a, b):
    """Minste vinkel fra a til b i grader, med fortegn."""
    return (b - a + 180.0) % 360.0 - 180.0


def midtretning(blikk, sol=None):
    """Retningen midt i bildet. Sømmen ligger 180 grader fra den.

    Sømmen legges midt i den største buen mellom blikkretningen og sola, altså så langt som
    mulig fra begge: gløden rundt sola og utsikten skal ikke krysse sømmen.
    """
    if sol is None:
        return blikk % 360.0
    d = (sol - blikk) % 360.0                 # buen med klokka fra blikket til sola
    som = blikk + d / 2 if d >= 180.0 else blikk + d + (360.0 - d) / 2
    return (som + 180.0) % 360.0


def bakkefunksjon(sc):
    """Kote på terrenget under et punkt: stråle rett ned gjennom scenen, første treff på terreng."""
    import bpy
    from mathutils import Vector
    dg = bpy.context.evaluated_depsgraph_get()

    def kote(x, y):
        start = Vector((x, y, 500.0))
        for _ in range(40):
            treff, sted, _n, _i, obj, _m = sc.ray_cast(dg, start, Vector((0, 0, -1)))
            if not treff:
                return None
            n = obj.name.lower()
            if "terreng" in n or "plata" in n:
                return sted.z
            start = sted + Vector((0, 0, -0.01))
        return None
    return kote


def sett_kamera(sc, p, px, overlapp=OVERLAPP):
    """Vannrett panoramakamera i punktet. Returnerer (bredde, hoyde, kant): kant er pikslene som skjæres bort på hver side."""
    import bpy
    kant = int(round(px * overlapp / 2)) * 2
    b, h = px + 2 * kant, px // 2
    kam = bpy.data.objects.get("panorama-360")
    if kam is None:
        kam = bpy.data.objects.new("panorama-360", bpy.data.cameras.new("panorama-360"))
        sc.collection.objects.link(kam)
    kd = kam.data
    kd.type = "PANO"
    if hasattr(kd, "panorama_type"):
        kd.panorama_type = "EQUIRECTANGULAR"
    else:  # eldre Blender
        kd.cycles.panorama_type = "EQUIRECTANGULAR"
    mal = kd if hasattr(kd, "longitude_min") else kd.cycles
    mal.longitude_min, mal.longitude_max = -math.pi * b / px, math.pi * b / px
    mal.latitude_min, mal.latitude_max = -math.pi / 2, math.pi / 2
    kd.clip_start, kd.clip_end = 0.05, 30000
    kam.location = p["pos"]
    # Kameraet ser langs lokal -Z. (90, 0, -retning) gir vannrett blikk i kompassretningen, med opp langs +Z.
    kam.rotation_euler = (math.pi / 2, 0.0, -math.radians(p["retning"]))
    sc.camera = kam
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = b, h, 100
    return b, h, kant


def velg_enhet(sc, onske):
    """Velger hva Cycles rendrer på. AUTO tar OptiX, så CUDA, ellers prosessoren. Gir (type, navn på enhetene).

    Som velg_enhet() i tools/gpu/render_gpu.py. Støyfjerningen går på skjermkortet når rendringen gjør det.
    """
    import bpy
    rekke = {"AUTO": ("OPTIX", "CUDA"), "OPTIX": ("OPTIX",), "CUDA": ("CUDA",), "CPU": ()}[onske]
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
    except KeyError:
        prefs = None
    for typ in rekke if prefs else ():
        try:
            prefs.compute_device_type = typ
        except TypeError:
            continue
        if hasattr(prefs, "refresh_devices"):
            prefs.refresh_devices()
        else:
            prefs.get_devices()
        kort = [d for d in prefs.devices if d.type == typ]
        if kort:
            for d in prefs.devices:
                d.use = d.type == typ
            sc.cycles.device = "GPU"
            if hasattr(sc.cycles, "denoising_use_gpu"):
                sc.cycles.denoising_use_gpu = True
            return typ, [d.name for d in kort]
    if onske not in ("AUTO", "CPU"):
        sys.exit("Fant ikke noe skjermkort for %s" % onske)
    sc.cycles.device = "CPU"
    return "CPU", ["%d kjerner" % (os.cpu_count() or 1)]


def innstillinger(sc, k, inne, straler=None, terskel=None):
    """Cycles for 360: valgene er begrunnet i FASE-D-360.md."""
    c = sc.cycles
    sc.render.engine = "CYCLES"
    c.device = "CPU"
    c.samples = straler or k["straler"]
    c.use_adaptive_sampling = True
    c.adaptive_threshold = terskel or k["terskel"]
    c.adaptive_min_samples = min(k["min"], c.samples)
    c.use_denoising = True
    c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    try:
        c.denoising_prefilter = "ACCURATE"
    except (TypeError, AttributeError):
        pass
    # Sprett. Ute kommer nesten alt lyset direkte fra sol og himmel. Inne må lyset få sprette fra
    # gulv til tak før rommet får riktig lysnivå.
    c.max_bounces = 8 if inne else 4
    c.diffuse_bounces = 5 if inne else 2
    c.glossy_bounces = 4 if inne else 3
    c.transmission_bounces = 6 if inne else 4
    c.volume_bounces = 0
    # Bladverk og nåler er gjennomsiktige kort. For få sprett gir svarte flekker i tette kroner.
    c.transparent_max_bounces = 12
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.sample_clamp_indirect = 10.0
    c.sample_clamp_direct = 0.0
    c.use_light_tree = True
    sc.render.use_persistent_data = True
    sc.render.threads_mode = "AUTO"
    sc.render.use_border = False
    sc.render.film_transparent = False
    sc.render.use_motion_blur = False
    # Lineær utfil. Tonekurven legges på i fremkall_360.py.
    im = sc.render.image_settings
    im.file_format = "OPEN_EXR"
    im.color_mode = "RGB"
    im.color_depth = "16"
    im.exr_codec = "ZIP"


def rendre(a):
    import bpy
    k = KVALITET[a.kvalitet]
    px = a.px or k["px"]
    modell = les_modell()
    a.blend = os.path.abspath(a.blend)
    sc, render_scene = apne(a.blend, a.scenekode)
    ps = {p["id"]: p for p in punkter(modell, bakkefunksjon(sc))}
    if a.punkt not in ps:
        sys.exit("Ukjent punkt: %s. Kjente: %s" % (a.punkt, ", ".join(ps)))
    p = ps[a.punkt]
    if "pos" not in p:
        sys.exit("Fant ikke terrenget under " + p["id"])
    if a.flytt:
        p["pos"] = tuple(float(v) for v in a.flytt.split(","))
    # Modelldataene er fasit for ståstedet, for 3D-visningen står i samme punkt. Scenens eget
    # kamera for utsiktspunktet brukes til eksponeringen og til å oppdage at scenen og
    # modelldataene er ute av takt.
    sk = bpy.data.objects.get("viser." + p["utsiktspunkt"]) if p.get("utsiktspunkt") else None
    if sk is None and p.get("eksponering_som"):
        # Punkt i omvisningen (fase H): eksponering og nærgrense fra scenens kamera i stua i samme bolig.
        sk = bpy.data.objects.get("viser." + p["eksponering_som"])
    if sk is not None and not a.flytt and p.get("utsiktspunkt"):
        avvik = math.dist(tuple(sk.matrix_world.translation), p["pos"])
        if avvik > 0.02:
            print("ADVARSEL: scenens kamera %s står %.3f m fra punktet regnet fra modelldataene" % (sk.name, avvik), flush=True)
    # Har scenens kamera i punktet sitt eget tidspunkt for sola, får 360-bildet samme lys som stillbildet
    # derfra. Sola flyttes før sømmen plasseres, for sømmen legges bort fra sola.
    egen_soltid = str(sk.get("mcty_soltid", "") or "") if sk is not None else ""
    if egen_soltid and render_scene is not None and hasattr(render_scene, "sett_soltid"):
        render_scene.sett_soltid(sc, egen_soltid)
    blikk = p["retning"]
    sol = sc.get("mcty_sol_asimut")
    p = dict(p, retning=midtretning(blikk, None if sol is None else float(sol)))
    b, h, kant = sett_kamera(sc, p, px)
    os.makedirs(a.ut, exist_ok=True)
    strimmel = None
    if a.strimmel:
        strimmel = tuple(int(v) for v in a.strimmel.split("/"))
        if len(strimmel) != 2 or not 0 <= strimmel[0] < strimmel[1] or px % strimmel[1]:
            sys.exit("--strimmel k/n: k fra 0 til n - 1, og bredden %d må gå opp i n" % px)
        if render_scene is None:
            sys.exit("--strimmel krever den kanoniske scenen")
    navn = p["id"] + (".s%dav%d" % strimmel if strimmel else "")
    sti = os.path.join(a.ut, navn + ".exr")
    info = {
        "id": p["id"], "navn": p["navn"], "gruppe": p["gruppe"], "inne": p["inne"],
        "utsiktspunkt": p.get("utsiktspunkt"),
        "pos_scene": [round(v, 3) for v in p["pos"]],
        "midt_retning": round(p["retning"], 3),
        "start_retning": round(blikk, 3), "start_helning": round(p.get("helning", 0.0), 1),
        "px": [b, h], "kant": kant, "kvalitet": a.kvalitet,
    }
    if strimmel:
        # Kolonnene strimmelen dekker i det brede bildet (med overlapp på begge sider), fra og med, til.
        x0 = strimmel[0] * px // strimmel[1]
        info["strimmel"], info["strimmel_px"] = list(strimmel), [x0, x0 + px // strimmel[1] + 2 * kant]
    if render_scene is not None:
        sek = _rendre_kanonisk(a, sc, render_scene, p, sk, (b, h), sti, info)
    else:
        innstillinger(sc, k, p["inne"], a.straler, a.terskel)
        sc.render.filepath = sti
        if a.lagre_blend:
            bpy.ops.wm.save_as_mainfile(filepath=a.lagre_blend, copy=True)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        sek = round(time.time() - t0, 1)
        info["visning"] = {"transform": sc.view_settings.view_transform, "look": sc.view_settings.look,
                           "eksponering": round(sc.view_settings.exposure, 3)}
    info.update({
        "straler": sc.cycles.samples, "terskel": round(sc.cycles.adaptive_threshold, 4),
        "sprett": [sc.cycles.max_bounces, sc.cycles.diffuse_bounces, sc.cycles.transparent_max_bounces],
        "sekunder": sek, "kjerner": os.cpu_count(), "scene": a.blend,
        "scene_endret": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(os.path.getmtime(a.blend))),
        "scene_bygget": str(sc.get("mcty_bygget", "")), "soltid": str(sc.get("mcty_soltid", "")),
        "sol_asimut": None if sol is None else round(float(sol), 2),
        "rendret": time.strftime("%Y-%m-%dT%H:%M:%S"),
    })
    try:
        import resource
        info["minne_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)   # største minnebruk
    except (ImportError, ValueError):
        pass
    with open(os.path.join(a.ut, navn + ".json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=1, ensure_ascii=False)
    print("rendret %s: %d x %d%s, %.0f s" % (sti, b, h, " (strimmel %d av %d)" % (strimmel[0] + 1, strimmel[1]) if strimmel else "", sek), flush=True)


def symmetrisk_glass():
    """Lar glasset speile likt fra begge sider. Returnerer navnene på materialene som ble endret.

    Rutene i scenen er tynne bokser, og glasset er en blanding av gjennomsiktig og blankt, styrt av
    Fresnel-noden. Noden regner baksiden av en flate som overgangen fra glass til luft. Strålen som
    har gått inn i ruta treffer den andre siden innenfra, og mer enn 41,8 grader fra flatens normal
    blir det totalrefleksjon: ruta slipper ingenting gjennom, og blir en mørk, skarpt avgrenset
    sirkel rundt punktet rett foran kameraet. I et 360-bilde ser en alltid glass i slike vinkler.
    Her byttes noden mot samme kurve regnet fra vinkelen alene (Schlicks tilnærming), så ruta er
    like gjennomsiktig og like blank fra begge sider. Endringen gjelder bare denne renderingen.
    """
    import bpy
    endret = []
    for m in bpy.data.materials:
        nt = m.node_tree
        if nt is None or not any(n.bl_idname == "ShaderNodeBsdfTransparent" for n in nt.nodes):
            continue
        for fr in [n for n in nt.nodes if n.bl_idname == "ShaderNodeFresnel" and n.outputs[0].links]:
            ior = float(fr.inputs["IOR"].default_value)
            f0 = ((ior - 1.0) / (ior + 1.0)) ** 2
            lw = nt.nodes.new("ShaderNodeLayerWeight")       # Facing: 1 - |cos| av vinkelen mot normalen
            lw.inputs["Blend"].default_value = 0.5
            pot = nt.nodes.new("ShaderNodeMath")
            pot.operation = "POWER"
            pot.inputs[1].default_value = 5.0
            nt.links.new(lw.outputs["Facing"], pot.inputs[0])
            sch = nt.nodes.new("ShaderNodeMath")
            sch.operation = "MULTIPLY_ADD"                   # f0 + (1 - f0) * (1 - |cos|)^5
            sch.inputs[1].default_value = 1.0 - f0
            sch.inputs[2].default_value = f0
            nt.links.new(pot.outputs[0], sch.inputs[0])
            for lenke in list(fr.outputs[0].links):
                nt.links.new(sch.outputs[0], lenke.to_socket)
            endret.append(m.name)
    return sorted(set(endret))


def _rendre_kanonisk(a, sc, rs, p, sk, px, sti, info):
    """Rendrer med render_scene.render(), og lagrer resultatet lineært ved siden av."""
    import bpy
    kam = sc.camera                                    # panorama-360 fra sett_kamera()
    for o in list(kam.users_collection):
        o.objects.unlink(kam)
    bpy.data.collections["kameraer"].objects.link(kam)
    # Egenskapene render() leser fra kameraet: eksponering som scenens kamera i samme punkt.
    kam["mcty_eksponering"] = float(sk.get("mcty_eksponering", 0.0)) if sk is not None else 0.0
    kam["mcty_skjul"] = ""
    kam["mcty_soltid"] = str(sk.get("mcty_soltid", "") or "") if sk is not None else ""   # tomt: scenens tidspunkt
    kam["mcty_inne"] = bool(p["inne"])
    kam.data.clip_start = sk.data.clip_start if (sk is not None and p.get("bygg")) else 0.05
    bpy.context.view_layer.update()
    # Kvalitetsnivået er scenens eget, med endringene som er målt for 360-bilder.
    k = KVALITET[a.kvalitet]
    q = dict(rs.KVALITET[k.get("kanon_fra", a.kvalitet)], **k.get("kanon", {}))
    if "dicing" in q:
        gulv = a.dicing_gulv if a.dicing_gulv else k.get("dicing_4096", DICING_4096)
        q["dicing"] = round(max(float(q["dicing"]), gulv * (px[0] - 2 * info["kant"]) / 4096.0), 2)
    if a.straler:
        q["straler"] = a.straler
    if a.terskel:
        q["terskel"] = a.terskel
    if a.kanon:
        # Enkelttall i scenens kvalitetsnivå, til målinger: navn=verdi,navn=verdi
        import ast
        for par in a.kanon.split(","):
            navn, verdi = par.split("=", 1)
            if navn.strip() not in q:
                sys.exit("--kanon: ukjent navn %s. Kjente: %s" % (navn.strip(), ", ".join(sorted(q))))
            q[navn.strip()] = ast.literal_eval(verdi.strip())
    rs.KVALITET["360"] = q
    if "minst" in q:                                   # eldre render_scene.py setter ikke denne selv
        sc.cycles.adaptive_min_samples = min(int(q["minst"]), int(q["straler"]))
    vs = sc.view_settings
    eksponering = float(sc.get("mcty_eksponering", vs.exposure)) + float(kam["mcty_eksponering"]) + a.eksponering
    kanon = os.path.splitext(sti)[0] + ".kanon.png"
    # Gløden i scenens etterbehandling regnes i bildeplanet. I et 360-bilde henger den ikke sammen
    # over sømmen. Den slås derfor av her, og fremkall_360.py legger på en glød med samme terskel
    # og styrke som henger sammen rundt hele bildet.
    g = getattr(sc, "compositing_node_group", None)
    glod = g.nodes.get("glod") if g is not None else None
    if glod is not None and a.glod != "kanon":
        glod.mute = True
    info["glod"] = a.glod if glod is not None else "ingen"
    if glod is not None:
        # Scenens egne tall, så fremkall_360.py kan legge på den samme gløden. Terskelen gjelder etter eksponering.
        om = sys.modules.get("omgivelser")
        info["glod_scene"] = {
            "terskel": float(getattr(om, "GLOD_TERSKEL", glod.inputs["Threshold"].default_value * 2.0 ** eksponering)),
            "styrke": float(glod.inputs["Strength"].default_value),
            "storrelse": float(glod.inputs["Size"].default_value),
        }
    if a.glass == "symmetrisk":
        info["glass_symmetrisk"] = symmetrisk_glass()
    if a.cycles:
        # Enkeltinnstillinger i Cycles, til målinger: navn=verdi,navn=verdi
        import ast
        satt = {}
        for par in a.cycles.split(","):
            navn, verdi = par.split("=", 1)
            setattr(sc.cycles, navn.strip(), ast.literal_eval(verdi.strip()))
            satt[navn.strip()] = ast.literal_eval(verdi.strip())
        info["cycles"] = satt
    r = sc.render
    if a.utsnitt:
        # Bare en del av bildet, for å måle tid og støy i full oppløsning. Brøker av bildet fra øverste venstre hjørne.
        x0, x1, y0, y1 = (float(v) for v in a.utsnitt.split(","))
        r.use_border, r.use_crop_to_border = True, True
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0, x1, 1.0 - y1, 1.0 - y0
        info["utsnitt"] = [x0, x1, y0, y1]
    elif info.get("strimmel"):
        # En loddrett strimmel av bildet. Litt over hele piksler, så avrundingen i Blender treffer riktig kolonne.
        x0, x1 = info["strimmel_px"]
        r.use_border, r.use_crop_to_border = True, True
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = (x0 + 0.01) / px[0], (x1 + 0.01) / px[0], 0.0, 1.0
    else:
        r.use_border = False
    if a.lagre_blend:
        bpy.ops.wm.save_as_mainfile(filepath=a.lagre_blend, copy=True)
    info["enhet"], info["enheter"] = velg_enhet(sc, a.enhet)
    print("enhet: %s %s" % (info["enhet"], ", ".join(info["enheter"])), flush=True)
    sek = rs.render(kam.name, px=px, kvalitet="360", ut=kanon, panorama=True, eksponering=a.eksponering, blend=a.blend)
    # Resultatet ligger fortsatt i minnet. Lagres lineært (uten tonekurve) for fremkall_360.py.
    im = sc.render.image_settings
    for_ = (im.file_format, im.color_mode, im.color_depth)
    im.file_format, im.color_mode, im.color_depth, im.exr_codec = "OPEN_EXR", "RGB", "16", "ZIP"
    bpy.data.images["Render Result"].save_render(sti, scene=sc)
    if info.get("strimmel"):
        # Bredden leses fra filen. «Render Result» oppgir 0 x 0 når Blender kjører uten vindu.
        lagret = bpy.data.images.load(sti, check_existing=False)
        bredde = lagret.size[0]
        bpy.data.images.remove(lagret)
        if bredde != info["strimmel_px"][1] - info["strimmel_px"][0]:
            sys.exit("Strimmelen ble %d piksler bred, ventet %d" % (bredde, info["strimmel_px"][1] - info["strimmel_px"][0]))
    im.file_format = for_[0]
    im.color_mode, im.color_depth = for_[1], for_[2]
    info["visning"] = {"transform": vs.view_transform, "look": vs.look, "eksponering": round(eksponering, 3)}
    info["kanon"] = {k: q[k] for k in sorted(q)}
    info["kanon_bilde"] = os.path.basename(kanon)
    return sek


# ---------------------------------------------------------------- kø

def ko(a):
    """Rendrer alle punktene, ett om gangen. Låsen tas per bilde, så andre slipper til mellom bildene.

    Med --strimler n deles hvert bilde i n loddrette strimler som rendres hver for seg og settes sammen av
    fremkall_360.py. Da slipper andre til oftere, minnebruken faller, og et avbrutt bilde mister bare én strimmel.
    """
    modell = les_modell()
    ids = [p["id"] for p in punkter(modell)]
    if a.punkt:                                         # i rekkefølgen som er oppgitt
        ukjent = [i for i in a.punkt.split(",") if i not in ids]
        if ukjent:
            sys.exit("Ukjent punkt: %s. Kjente: %s" % (", ".join(ukjent), ", ".join(ids)))
        ids = a.punkt.split(",")
    logg = os.path.join(a.ut, "ko.log")
    os.makedirs(a.ut, exist_ok=True)
    n = a.strimler or (4 if (a.px or KVALITET[a.kvalitet]["px"]) >= 8192 else 1)
    for i, k in [(i, k) for i in ids for k in range(n)]:
        navn = i + (".s%dav%d" % (k, n) if n > 1 else "")
        merke = navn if n == 1 else "%s, strimmel %d av %d" % (i, k + 1, n)
        sidefil = os.path.join(a.ut, navn + ".json")
        if os.path.exists(sidefil) and os.path.exists(os.path.join(a.ut, navn + ".exr")) and not a.tving:
            gammel = json.load(open(sidefil, encoding="utf-8"))
            if gammel.get("kvalitet") == a.kvalitet and gammel.get("scene_endret") == time.strftime(
                    "%Y-%m-%dT%H:%M:%S", time.localtime(os.path.getmtime(a.blend))):
                print("hopper over", merke, "(ferdig)", flush=True)
                continue
        kmd = ["flock", LAS, sys.executable, os.path.abspath(__file__), "rendre", "--punkt", i,
               "--kvalitet", a.kvalitet, "--blend", a.blend, "--ut", a.ut]
        if n > 1:
            kmd += ["--strimmel", "%d/%d" % (k, n)]
        for flagg, verdi in (("--px", a.px), ("--straler", a.straler), ("--terskel", a.terskel),
                             ("--scenekode", a.scenekode), ("--eksponering", a.eksponering), ("--glod", a.glod),
                             ("--cycles", a.cycles), ("--glass", a.glass), ("--kanon", a.kanon),
                             ("--minnetak", a.minnetak)):
            if verdi:
                kmd += [flagg, str(verdi)]
        t0 = time.time()
        with open(logg, "a", encoding="utf-8") as f:
            f.write("\n=== %s %s\n" % (time.strftime("%H:%M:%S"), " ".join(kmd)))
            f.flush()
            kode = subprocess.call(kmd, stdout=f, stderr=subprocess.STDOUT, cwd=ROT)
        print("%s %s: %s etter %.0f s (medregnet venting på låsen)" % (
            time.strftime("%H:%M:%S"), merke, "ferdig" if kode == 0 else "FEIL %d" % kode, time.time() - t0), flush=True)
        time.sleep(3)                                   # den som venter på låsen, slipper til før neste bilde


# ---------------------------------------------------------------- kontroll av retningen

def retningstest(a):
    """Rendrer fire fargede kuler i nord, øst, sør og vest og én rett opp, og kontrollerer hvor de havner.

    Fasit for visningen: kolonnen for kompassretning r er (0,5 + (r - midt_retning) / 360) * bredden,
    altså at retningen øker mot høyre, og at øverste rad er rett opp.
    """
    import bpy
    import numpy as np
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    verden = bpy.data.worlds.new("v")
    verden.use_nodes = True
    verden.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
    sc.world = verden
    farger = {"nord": (0, (1, 0, 0)), "ost": (90, (0, 1, 0)), "sor": (180, (0, 0, 1)), "vest": (270, (1, 1, 0))}
    steder = {n: (10 * math.sin(math.radians(r)), 10 * math.cos(math.radians(r)), 0.0) for n, (r, _f) in farger.items()}
    steder["opp"] = (0.0, 0.0, 10.0)
    alle = dict(farger, opp=(None, (1, 0, 1)))
    for n, (_r, f) in alle.items():
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.6, location=steder[n])
        o = bpy.context.object
        m = bpy.data.materials.new(n)
        m.use_nodes = True
        m.node_tree.nodes.clear()
        e = m.node_tree.nodes.new("ShaderNodeEmission")
        e.inputs[0].default_value = (*f, 1)
        ut = m.node_tree.nodes.new("ShaderNodeOutputMaterial")
        m.node_tree.links.new(e.outputs[0], ut.inputs[0])
        o.data.materials.append(m)
    px = 720
    feil = 0
    for midt in (0.0, 267.0, 300.0):
        b, h, kant = sett_kamera(sc, {"pos": (0, 0, 0), "retning": midt}, px)
        innstillinger(sc, KVALITET["prove"], False, straler=64, terskel=0.001)
        sc.cycles.use_denoising = False
        sc.view_settings.view_transform = "Standard"
        sti = os.path.join(a.ut, "retningstest-%03d.exr" % midt)
        os.makedirs(a.ut, exist_ok=True)
        sc.render.filepath = sti
        bpy.ops.render.render(write_still=True)
        bilde = bpy.data.images.load(sti)
        arr = np.empty(b * h * 4, dtype=np.float32)
        bilde.pixels.foreach_get(arr)
        arr = arr.reshape(h, b, 4)[::-1, :, :3]  # rad 0 øverst
        bpy.data.images.remove(bilde)
        kjerne = arr[:, kant:kant + px]
        for n, (r, f) in alle.items():
            maske = np.all(np.abs(kjerne - np.array(f, dtype=np.float32)) < 0.25, axis=2)
            if not maske.any():
                print("FEIL: fant ikke", n)
                feil += 1
                continue
            rad, kol = np.nonzero(maske)
            if r is None:
                ok = rad.mean() < h * 0.06
                print("%s midt %3.0f: opp ligger i rad %.1f av %d" % ("OK  " if ok else "FEIL", midt, rad.mean(), h))
            else:
                # sirkulært middel, kula kan ligge over sømmen
                v = np.angle(np.mean(np.exp(1j * kol / px * 2 * np.pi))) % (2 * np.pi) / (2 * np.pi) * px
                fasit = ((0.5 + (r - midt) / 360.0) % 1.0) * px - 0.5  # pikselmidten ligger en halv piksel inn
                avvik = (v - fasit + px / 2) % px - px / 2
                ok = abs(avvik) < 0.75 and abs(rad.mean() - (h - 1) / 2) < 0.75
                print("%s midt %3.0f: %-4s kolonne %.1f, fasit %.1f, rad %.1f (horisonten er %.1f)" % (
                    "OK  " if ok else "FEIL", midt, n, v, fasit, rad.mean(), (h - 1) / 2))
            feil += 0 if ok else 1
        # overlappet: venstre kant skal vise det samme som kolonnene innenfor høyre kant
        if kant:
            # Kantene på kulene har tilfeldig støy, så bildene er ikke like piksel for piksel. Middelet skal være det.
            d = np.abs(arr[:, :kant] - arr[:, px:px + kant])
            ok = float(d.mean()) < 0.004 and float(d.max()) < 0.25
            print("%s midt %3.0f: overlappet på %d px viser det samme på begge sider av sømmen (middelavvik %.4f, største %.3f)" % (
                "OK  " if ok else "FEIL", midt, kant, d.mean(), d.max()))
            feil += 0 if ok else 1
    print("retningstest:", "bestått" if not feil else "%d feil" % feil)
    sys.exit(1 if feil else 0)


def liste(a):
    modell = les_modell()
    for p in punkter(modell):
        pos = ("%.2f, %.2f, kote %.2f" % p["pos"]) if "pos" in p else "(fra scenen)"
        r = ("%.1f" % p["retning"]) if "retning" in p else "(fra scenen)"
        print("%-24s %-28s %-10s inne=%-5s ståsted %s, blikk %s grader" % (p["id"], p["navn"], p["gruppe"], p["inne"], pos, r))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="kommando", required=True)

    def felles(s):
        s.add_argument("--blend", default=os.path.join(RESSURSER, "scene", "geitevikja.blend"))
        s.add_argument("--ut", default=os.path.join(RESSURSER, "360", "exr"), help="mappe for EXR og sidefiler (utenfor git)")
        s.add_argument("--kvalitet", choices=list(KVALITET), default="middels")
        s.add_argument("--px", type=int, help="bredde på 360 grader, overstyrer kvalitetsnivået")
        s.add_argument("--straler", type=int)
        s.add_argument("--terskel", type=float)
        s.add_argument("--eksponering", type=float, default=0.0, help="legges til scenens eksponering (blendertrinn)")
        s.add_argument("--scenekode", help="mappe med render_scene.py, hvis den ikke ligger ved siden av dette skriptet")
        s.add_argument("--glod", choices=("egen", "kanon"), default="egen",
                       help="egen: scenens glød slås av og legges på av fremkall_360.py. kanon: scenens egen glød")
        s.add_argument("--cycles", help="navn=verdi,navn=verdi: enkeltinnstillinger i Cycles, til målinger")
        s.add_argument("--kanon", help="navn=verdi,navn=verdi: enkelttall i scenens kvalitetsnivå, f.eks. dicing=2.4")
        s.add_argument("--minnetak", type=int, help="MB: prosessen stopper selv hvis den ber om mer minne enn dette, "
                                                    "i stedet for at maskinens felles grense rammer andres arbeid")
        s.add_argument("--enhet", choices=("CPU", "AUTO", "OPTIX", "CUDA"), default="CPU",
                       help="hva Cycles rendrer på. AUTO: skjermkort med OptiX, så CUDA, ellers prosessoren")
        s.add_argument("--dicing-gulv", type=float,
                       help="minste kantlengde i underdelingen, i piksler når 360 grader er 4096 piksler. "
                            "Standard er nivåets eget tall, ellers %g" % DICING_4096)
        s.add_argument("--glass", choices=("symmetrisk", "kanon"), default="symmetrisk",
                       help="symmetrisk: glasset speiler likt fra begge sider, se symmetrisk_glass(). kanon: som i scenen")

    r = sub.add_parser("rendre", help="ett punkt")
    felles(r)
    r.add_argument("--punkt", required=True)
    r.add_argument("--lagre-blend", help="lagre en kopi av scenen slik den rendres, til feilsøking")
    r.add_argument("--flytt", help="x,y,z i scenens akser: prøv et annet ståsted uten å endre modelldataene")
    r.add_argument("--utsnitt", help="x0,x1,y0,y1 som brøker av bildet: rendre bare en del, for å måle tid og støy")
    r.add_argument("--strimmel", help="k/n: rendre strimmel k (fra 0) av n loddrette strimler, med overlapp mot naboene")
    r.set_defaults(f=rendre)
    q = sub.add_parser("ko", help="alle punktene, ett om gangen under låsen")
    felles(q)
    q.add_argument("--punkt", help="kommaliste, rendres i den rekkefølgen. Ellers alle, i modelldataenes rekkefølge")
    q.add_argument("--tving", action="store_true", help="rendre også punkter som er ferdige")
    q.add_argument("--strimler", type=int, help="del hvert bilde i så mange loddrette strimler (standard: 4 fra 8192 piksler, ellers 1)")
    q.set_defaults(f=ko)
    t = sub.add_parser("retningstest", help="kontroller at retning og søm stemmer med visningen")
    t.add_argument("--ut", default=os.path.join(tempfile.gettempdir(), "mcty-360-retningstest"))
    t.set_defaults(f=retningstest)
    li = sub.add_parser("liste", help="punktene med ståsted og blikkretning")
    li.set_defaults(f=liste)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    if getattr(a, "minnetak", None) and a.kommando == "rendre":
        import resource
        tak = int(a.minnetak) * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (tak, tak))
    a.f(a)


if __name__ == "__main__":
    main()
