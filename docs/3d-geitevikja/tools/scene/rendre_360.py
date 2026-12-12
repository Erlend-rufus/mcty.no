#!/usr/bin/env python3
"""Rendrer 360-bildene til 3D-visningen av Geitevikja i Cycles.

Ett likesidet 360-bilde (ekvirektangulært) per punkt: de åtte utsiktspunktene i øyehøyde
(`viser.utsiktspunkt` med `oyehoyde: true` i data/geitevikja.modell.json) og punktene ute
(`viser.panorama.ute` i samme fil). Scenen er den kanoniske Blender-scenen, se
docs/3d-geitevikja/FASE-C-scene.md. Hva som er målt og hva som er illustrasjon står der.

Skriptet gjør tre ting som et vanlig stillbilde ikke trenger:

1. Kameraet står vannrett. Midten av bildet peker i punktets blikkretning, og retningen
   skrives ved siden av bildet, så visningen vet hvor nord er.
2. Bildet rendres litt bredere enn 360 grader. Overlappet skjæres bort etter at støyen er
   fjernet, så det ikke blir en søm der bildet møter seg selv.
3. Utfilen er lineær (OpenEXR). Eksponering og tonekurve legges på etterpå av
   fremkall_360.py, så et rom og utsikten gjennom vinduet kan fremkalles hver for seg.

Bruk, fra repo-roten. Alt over to minutter skal gå under låsen, og køen tar låsen selv:

    python3 docs/3d-geitevikja/tools/scene/rendre_360.py liste
    python3 docs/3d-geitevikja/tools/scene/rendre_360.py retningstest
    flock /home/user/mcty-ressurser/render.lock \
      python3 docs/3d-geitevikja/tools/scene/rendre_360.py rendre --punkt hus-nedre-a-terrasse --kvalitet full
    python3 docs/3d-geitevikja/tools/scene/rendre_360.py ko --kvalitet full      # alle, ett om gangen under låsen

Deretter: python3 docs/3d-geitevikja/tools/scene/fremkall_360.py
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
KVALITET = {
    "prove": {"px": 1024, "straler": 24, "terskel": 0.12, "min": 8},
    "middels": {"px": 2048, "straler": 48, "terskel": 0.06, "min": 12},
    "full": {"px": 4096, "straler": 128, "terskel": 0.03, "min": 24},
}
OVERLAPP = 1 / 64  # del av bredden som rendres to ganger på hver side av sømmen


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

def apne(blend):
    """Åpner scenen. Bruker render_scene.apne() når den finnes, så scenens egne forberedelser blir med."""
    import bpy
    sys.path.insert(0, HER)
    try:
        import render_scene  # noqa: F401  (grensesnittet i FASE-C-scene.md)
    except ImportError:
        render_scene = None
    if render_scene is not None and hasattr(render_scene, "apne"):
        try:
            render_scene.apne(blend)
        except TypeError:
            render_scene.apne()
    else:
        bpy.ops.wm.open_mainfile(filepath=blend)
    return bpy.context.scene, render_scene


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
    sc, render_scene = apne(a.blend)
    ps = {p["id"]: p for p in punkter(modell, bakkefunksjon(sc))}
    if a.punkt not in ps:
        sys.exit("Ukjent punkt: %s. Kjente: %s" % (a.punkt, ", ".join(ps)))
    p = ps[a.punkt]
    if "pos" not in p:
        sys.exit("Fant ikke terrenget under " + p["id"])
    # Modelldataene er fasit for ståstedet, for 3D-visningen står i samme punkt. Scenens eget
    # kamera for utsiktspunktet brukes bare til å oppdage at scenen og modelldataene er ute av takt.
    sk = bpy.data.objects.get(p.get("kamera", ""))
    if sk is not None:
        avvik = math.dist(tuple(sk.matrix_world.translation), p["pos"])
        if avvik > 0.02:
            print("ADVARSEL: scenens kamera %s står %.3f m fra punktet regnet fra modelldataene" % (sk.name, avvik), flush=True)
    b, h, kant = sett_kamera(sc, p, px)
    innstillinger(sc, k, p["inne"], a.straler, a.terskel)
    if render_scene is not None and hasattr(render_scene, "for_kamera"):
        # Bunnvegetasjonen i scenen følger kameraet, se FASE-C-scene.md.
        render_scene.for_kamera(sc.camera)
    os.makedirs(a.ut, exist_ok=True)
    sti = os.path.join(a.ut, p["id"] + ".exr")
    sc.render.filepath = sti
    if a.lagre_blend:
        bpy.ops.wm.save_as_mainfile(filepath=a.lagre_blend, copy=True)
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    sek = round(time.time() - t0, 1)
    info = {
        "id": p["id"], "navn": p["navn"], "gruppe": p["gruppe"], "inne": p["inne"],
        "utsiktspunkt": p.get("utsiktspunkt"),
        "pos_scene": [round(v, 3) for v in p["pos"]],
        "midt_retning": round(p["retning"], 3),
        "start_retning": round(p["retning"], 3), "start_helning": round(p.get("helning", 0.0), 1),
        "px": [b, h], "kant": kant, "kvalitet": a.kvalitet,
        "straler": sc.cycles.samples, "terskel": round(sc.cycles.adaptive_threshold, 4),
        "sprett": [sc.cycles.max_bounces, sc.cycles.diffuse_bounces, sc.cycles.transparent_max_bounces],
        "sekunder": sek, "kjerner": os.cpu_count(), "scene": os.path.abspath(a.blend),
        "scene_endret": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(os.path.getmtime(a.blend))),
        "rendret": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "visning": {"transform": sc.view_settings.view_transform, "look": sc.view_settings.look,
                    "eksponering": round(sc.view_settings.exposure, 3)},
    }
    with open(os.path.join(a.ut, p["id"] + ".json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=1, ensure_ascii=False)
    print("rendret %s: %d x %d, %.0f s" % (sti, b, h, sek), flush=True)


# ---------------------------------------------------------------- kø

def ko(a):
    """Rendrer alle punktene, ett om gangen. Låsen tas per bilde, så andre slipper til mellom bildene."""
    modell = les_modell()
    ids = [p["id"] for p in punkter(modell)]
    if a.punkt:
        ids = [i for i in ids if i in a.punkt.split(",")]
    logg = os.path.join(a.ut, "ko.log")
    os.makedirs(a.ut, exist_ok=True)
    for i in ids:
        sidefil = os.path.join(a.ut, i + ".json")
        if os.path.exists(sidefil) and os.path.exists(os.path.join(a.ut, i + ".exr")) and not a.tving:
            gammel = json.load(open(sidefil, encoding="utf-8"))
            if gammel.get("kvalitet") == a.kvalitet and gammel.get("scene_endret") == time.strftime(
                    "%Y-%m-%dT%H:%M:%S", time.localtime(os.path.getmtime(a.blend))):
                print("hopper over", i, "(ferdig)", flush=True)
                continue
        kmd = ["flock", LAS, sys.executable, os.path.abspath(__file__), "rendre", "--punkt", i,
               "--kvalitet", a.kvalitet, "--blend", a.blend, "--ut", a.ut]
        for flagg, verdi in (("--px", a.px), ("--straler", a.straler), ("--terskel", a.terskel)):
            if verdi:
                kmd += [flagg, str(verdi)]
        t0 = time.time()
        with open(logg, "a", encoding="utf-8") as f:
            f.write("\n=== %s %s\n" % (time.strftime("%H:%M:%S"), " ".join(kmd)))
            f.flush()
            kode = subprocess.call(kmd, stdout=f, stderr=subprocess.STDOUT, cwd=ROT)
        print("%s: %s etter %.0f s (medregnet venting på låsen)" % (i, "ferdig" if kode == 0 else "FEIL %d" % kode, time.time() - t0), flush=True)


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

    r = sub.add_parser("rendre", help="ett punkt")
    felles(r)
    r.add_argument("--punkt", required=True)
    r.add_argument("--lagre-blend", help="lagre en kopi av scenen slik den rendres, til feilsøking")
    r.set_defaults(f=rendre)
    q = sub.add_parser("ko", help="alle punktene, ett om gangen under låsen")
    felles(q)
    q.add_argument("--punkt", help="kommaliste, ellers alle")
    q.add_argument("--tving", action="store_true", help="rendre også punkter som er ferdige")
    q.set_defaults(f=ko)
    t = sub.add_parser("retningstest", help="kontroller at retning og søm stemmer med visningen")
    t.add_argument("--ut", default=os.path.join(tempfile.gettempdir(), "mcty-360-retningstest"))
    t.set_defaults(f=retningstest)
    li = sub.add_parser("liste", help="punktene med ståsted og blikkretning")
    li.set_defaults(f=liste)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
