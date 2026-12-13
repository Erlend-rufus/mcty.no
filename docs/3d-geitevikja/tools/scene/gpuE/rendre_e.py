#!/usr/bin/env python3
"""Stillbilder og film fra den kanoniske scenen på leid skjermkort (fase E).

Kjøres i Blender på den leide maskinen (boks_kjor_e.sh), eller lokalt med bpy som modul:

    blender -b --python-use-system-env --python rendre_e.py -- still --kamera film.fra-sjosiden \
        --blend scene.blend --ut ut/stills --scenekode kanon/docs/3d-geitevikja/tools/scene
    blender -b --python-use-system-env --python rendre_e.py -- film --fra 1 --til 576 \
        --blend scene.blend --ut ut/film --scenekode kanon/docs/3d-geitevikja/tools/scene

still  Ett bilde per prosess, med render_scene.render(). Kameraene bygges først på nytt fra modelldataene
       (kameraer_pa_nytt.py), så scenefilen ikke trenger å pakkes på nytt når et ståsted eller en soltid
       endres. Sola flyttes bare én gang per prosess: Cycles henger når den flyttes flere ganger.
film   Alle bildene i én prosess. Kamerabanen leses fra `film.bane` i modelldataene, med samme glatting
       som tools/render_film.py. Det som ellers følger kameraet, holdes fast gjennom hele filmen, så
       ingenting spretter fra bilde til bilde og scenen ikke regnes ut på nytt for hvert bilde:
       - bunnvegetasjonen strøs rundt et fast punkt (midten av bebyggelsen) i stedet for kameraet,
       - underdelingen av terrenget (dicing) regnes fra ett fast kamera midt på banen.
       Bilder som finnes fra før, hoppes over. En avbrutt kjøring kan derfor startes på nytt.

Bildene er illustrasjoner. Merket «Illustrasjon» legges på i etterarbeidet (lag_stills.py og lag_film.py).
"""
import argparse
import json
import math
import os
import sys
import time

HER = os.path.dirname(os.path.abspath(__file__))
START = time.time()


def scenekode(mappe):
    for m in (mappe, os.environ.get("MCTY_SCENEKODE"), os.path.abspath(os.path.join(HER, ".."))):
        if m and os.path.exists(os.path.join(m, "render_scene.py")):
            if m not in sys.path:
                sys.path.insert(0, m)
            return m
    sys.exit("finner ikke render_scene.py. Oppgi --scenekode")


def velg_enhet(sc, onske):
    """Som velg_enhet() i rendre_360.py: OptiX, så CUDA, ellers prosessoren."""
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
        prefs.refresh_devices() if hasattr(prefs, "refresh_devices") else prefs.get_devices()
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


REF_HOYDE, REF_VINKEL = 900, 38.0     # bildet scenens kvalitetsnivåer er målt for: 1600 x 900, 38 grader loddrett


def kvalitet(rs, a, px, vinkel_grader):
    """Scenens kvalitetsnivå med endringene som er bedt om. Legges inn som et eget nivå, «e».
    Underdelingen (dicing) står i bildepunkter og bestemmer minne og forberedelsestid. Uten --dicing regnes den om,
    så terrenget deles like fint i meter som nivået gjør i 1600 x 900 med 38 graders bildevinkel: flere bildepunkter
    eller smalere linse gir ellers mange ganger mer geometri. --dicing-faktor under 1 deler finere."""
    q = dict(rs.KVALITET[a.kvalitet])
    for navn, verdi in (("straler", a.straler), ("terskel", a.terskel), ("minst", a.minst)):
        if verdi is not None:
            q[navn] = verdi
    if a.dicing is not None:
        q["dicing"] = a.dicing
    else:
        q["dicing"] = round(q["dicing"] * (px[1] / REF_HOYDE) * (REF_VINKEL / vinkel_grader) * a.dicing_faktor, 2)
    rs.KVALITET["e"] = q
    return q


def logg_trinn():
    """Skriver ut når Cycles går fra ett trinn til det neste (synkronisering, underdeling, BVH, stråler), med
    klokkeslett. Viser hvor tiden går mellom to filmbilder. Slås på med --trinn."""
    import bpy
    sist = {"n": "", "t": time.time()}

    def stat(*arg):
        t = next((x for x in arg if isinstance(x, str)), "")
        if not t:
            return
        siste = t.split("|")[-1].strip()
        n = " ".join(siste.split()[:2])
        if n.startswith("Sample"):
            n = "Sample"
        if n != sist["n"]:
            print("  trinn %7.1f s (+%.1f): %s" % (time.time() - START, time.time() - sist["t"], " | ".join(x.strip() for x in t.split("|")[-2:])[:90]), flush=True)
            sist["n"], sist["t"] = n, time.time()

    bpy.app.handlers.render_stats.append(stat)


# ---------------------------------------------------------------- stillbilder

def still(a):
    import bpy
    scenekode(a.scenekode)
    import render_scene as rs
    import kameraer_pa_nytt
    sc = rs.apne(os.path.abspath(a.blend))
    if a.trinn:
        logg_trinn()
    kameraer_pa_nytt.bygg_pa_nytt()
    kameraer_pa_nytt.dis_ikke_lyskilde()
    kam = rs.finn_kamera(a.kamera)
    px = tuple(int(v) for v in a.px.lower().split("x"))
    q = kvalitet(rs, a, px, math.degrees(kam.data.angle_y))
    enhet, enheter = velg_enhet(sc, a.enhet)
    print("enhet: %s %s. Stråler %d, terskel %g, underdeling %g bildepunkter" % (enhet, ", ".join(enheter), q["straler"], q["terskel"], q["dicing"]), flush=True)
    os.makedirs(a.ut, exist_ok=True)
    navn = a.navn or kam.name.split(".", 1)[-1]
    sti = os.path.join(a.ut, navn + ".png")
    sek = rs.render(kam.name, px=px, kvalitet="e", ut=sti, blend=os.path.abspath(a.blend), soltid=a.soltid or None,
                    eksponering=a.eksponering, maske=[m for m in (a.maske or "").split(",") if m], exr=a.exr)
    info = json.load(open(os.path.splitext(sti)[0] + ".json", encoding="utf-8"))
    info.update({"enhet": enhet, "enheter": enheter, "kvalitet_e": q, "kamera_sted": [round(v, 3) for v in kam.location],
                 "bildevinkel_grader": round(math.degrees(kam.data.angle_y), 2),
                 "linseforskyvning": [round(kam.data.shift_x, 4), round(kam.data.shift_y, 4)],
                 "sol_asimut": sc.get("mcty_sol_asimut"), "sol_hoyde": sc.get("mcty_sol_hoyde"),
                 "eksponering": round(float(sc.get("mcty_eksponering", 0.0)) + float(kam.get("mcty_eksponering", 0.0)) + a.eksponering, 3),
                 "prosess_s": round(time.time() - START, 1)})
    with open(os.path.splitext(sti)[0] + ".json", "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    print("rendret %s: %d x %d, %.0f s (hele prosessen %.0f s)" % (sti, px[0], px[1], sek, time.time() - START), flush=True)


# ---------------------------------------------------------------- film

def banepunkter(mod, midt, alt=None):
    """Kameraets sted og mål for hvert bilde. Naturlig kubisk spline gjennom film.bane, som i render_film.py,
    regnet uten scipy (Blenders Python har bare numpy). Et knutepunkt kan ha ser_mot_forskyvning_m [øst, nord]:
    da ser kameraet mot et punkt ved siden av midten av bebyggelsen, og forskyvningen glattes som resten.
    alt: navnet på en bane i film.bane_kandidater, til forhåndsvisning av baner som ikke er valgt."""
    import numpy as np
    film = mod["film"]
    n = int(round(film["varighet_s"] * film["bilder_per_s"]))
    felt = ("retning_grader", "avstand_m", "kote", "ser_mot_kote")
    knuter = film["bane_kandidater"][alt] if alt else film["bane"]
    y = np.array([[float(k[f]) for f in felt] + [float(v) for v in k.get("ser_mot_forskyvning_m", (0.0, 0.0))] for k in knuter])
    m = len(y)
    # naturlig spline med knuter i 0, 1, ..., m - 1: løs for andrederiverte
    A = np.zeros((m, m))
    B = np.zeros((m, y.shape[1]))
    A[0, 0] = A[-1, -1] = 1.0
    for i in range(1, m - 1):
        A[i, i - 1:i + 2] = (1.0, 4.0, 1.0)
        B[i] = 6.0 * (y[i - 1] - 2 * y[i] + y[i + 1])
    M = np.linalg.solve(A, B)

    def verdi(x):
        i = min(int(math.floor(x)), m - 2)
        t = x - i
        return ((1 - t) * y[i] + t * y[i + 1]
                + ((1 - t) ** 3 - (1 - t)) * M[i] / 6.0 + (t ** 3 - t) * M[i + 1] / 6.0)

    ut = {}
    for nr in range(1, n + 1):
        t = (nr - 1) / (n - 1)
        t = t * t * (3 - 2 * t)                       # myk start og stopp
        r, avst, kote, ser, dx, dy = (float(v) for v in verdi(t * (m - 1)))
        v = math.radians(r)
        k0 = mod["modellorigo"]["kote"]
        ut[nr] = ((midt[0] + avst * math.sin(v), midt[1] + avst * math.cos(v), kote - k0), (midt[0] + dx, midt[1] + dy, ser - k0))
    return ut


def fest_stro(anker):
    """Lar bunnvegetasjonen strøs rundt et fast objekt i stedet for det aktive kameraet."""
    import bpy
    o = bpy.data.objects.get("bunnvegetasjon")
    byttet = 0
    for m in (o.modifiers if o is not None else ()):
        if m.type != "NODES" or not m.node_group:
            continue
        nt = m.node_group
        for n in nt.nodes:
            if n.bl_idname != "GeometryNodeObjectInfo":
                continue
            inn = n.inputs["Object"]
            if inn.links and inn.links[0].from_node.bl_idname == "GeometryNodeInputActiveCamera":
                nt.links.remove(inn.links[0])
                inn.default_value = anker
                byttet += 1
        # Noden må bort, ikke bare kobles fra: så lenge den står i treet, regner Blender strøingen på nytt
        # hver gang kameraet flytter seg (målt: 21 s per filmbilde på fire kjerner, mot ingenting uten).
        for n in [n for n in nt.nodes if n.bl_idname == "GeometryNodeInputActiveCamera" and not any(u.links for u in n.outputs)]:
            nt.nodes.remove(n)
    return byttet


def film(a):
    import bpy
    from mathutils import Vector
    scenekode(a.scenekode)
    import render_scene as rs
    import kameraer_pa_nytt
    import omgivelser
    import vegetasjon
    from felles import modell
    sc = rs.apne(os.path.abspath(a.blend))
    if a.trinn:
        logg_trinn()
    mod = modell()
    midt = kameraer_pa_nytt.midten()
    kameraer_pa_nytt.dis_ikke_lyskilde()
    fs = mod["film"]
    soltid = a.soltid or fs.get("soltid") or sc.get("mcty_soltid")
    if soltid and soltid != sc.get("mcty_soltid"):
        rs.sett_soltid(sc, soltid)                     # én gang, før første bilde
    px = tuple(int(v) for v in a.px.lower().split("x"))
    bane = banepunkter(mod, midt, a.bane)
    vinkel = float(fs.get("film_bildevinkel_grader", fs["bildevinkel_grader"]))
    q = kvalitet(rs, a, px, vinkel)
    enhet, enheter = velg_enhet(sc, a.enhet)
    print("enhet: %s %s" % (enhet, ", ".join(enheter)), flush=True)

    def nytt_kamera(navn, sted, maal):
        kd = bpy.data.cameras.new(navn)
        kd.sensor_fit = "VERTICAL"
        kd.angle_y = math.radians(vinkel)
        kd.clip_start, kd.clip_end = 0.3, 30000
        o = bpy.data.objects.new(navn, kd)
        o.location = sted
        o.rotation_euler = (Vector(maal) - Vector(sted)).to_track_quat("-Z", "Y").to_euler()
        bpy.data.collections["kameraer"].objects.link(o)
        return o

    kam = nytt_kamera("film.kamera", *bane[1])
    midtbilde = bane[(len(bane) + 1) // 2]
    fast = nytt_kamera("film.fast", *midtbilde)        # underdelingen regnes herfra i alle bildene
    anker = bpy.data.objects.new("film.stro-anker", None)
    anker.location = (midt[0], midt[1], float(a.anker_kote))
    bpy.data.collections["kameraer"].objects.link(anker)
    sc.camera = kam
    r, c, vs = sc.render, sc.cycles, sc.view_settings
    r.compositor_device = "CPU"
    r.resolution_x, r.resolution_y, r.resolution_percentage = px[0], px[1], 100
    c.samples = int(q["straler"])
    c.use_adaptive_sampling = not a.alle_straler
    c.adaptive_threshold = float(q["terskel"])
    c.adaptive_min_samples = min(int(q.get("minst", 0)), int(q["straler"]))
    c.dicing_rate = float(q["dicing"])
    c.dicing_camera = fast
    c.offscreen_dicing_scale = 4.0
    c.glossy_bounces = q["glans"]
    c.max_bounces = q["lys"]
    if a.sprett == "ute":
        # Samme grenser som 360-bildene ute (rendre_360.py): sol og himmel gir lite lys etter andre sprett
        c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 4, 2, 3, 4
        c.transparent_max_bounces = 12
    if a.lystre is not None:
        c.use_light_tree = bool(a.lystre)          # scenen har én sol og himmelen: treet trengs ikke ute
    c.use_animated_seed = not a.fast_fro           # samme støymønster i alle bilder gir mindre flimmer i det som står stille
    r.use_persistent_data = True
    eksponering = float(sc.get("mcty_eksponering", vs.exposure)) + float(fs.get("film_eksponering", 0.0)) + a.eksponering
    vs.exposure = eksponering
    byttet = fest_stro(anker)
    o = bpy.data.objects.get("bunnvegetasjon")
    if o is not None:
        vegetasjon.sett_stro(o, 180.0, q["tetthet"] * a.stro_tetthet, q["rekkevidde"] * a.stro_rekkevidde)
    g = sc.compositing_node_group
    if g is not None and g.nodes.get("glod") is not None:
        g.nodes["glod"].inputs["Threshold"].default_value = omgivelser.GLOD_TERSKEL * 2.0 ** (-vs.exposure)
    ende = ".jpg" if a.format == "JPEG" else ".png"
    r.image_settings.file_format = a.format
    r.image_settings.color_mode = "RGB"
    if a.format == "JPEG":
        r.image_settings.quality = 96
    os.makedirs(a.ut, exist_ok=True)
    sidefil = os.path.join(a.ut, "film.json")
    tider = json.load(open(sidefil, encoding="utf-8")).get("tider", {}) if os.path.exists(sidefil) else {}
    grense = a.tidsgrense_min * 60.0
    siste, ferdig, hoppet, kode = 0.0, 0, 0, 0
    bilder = [n for n in range(a.fra, a.til + 1, a.steg) if (n - a.fra) // a.steg % a.av == a.del_]
    print("film: %d bilder (%d til %d, steg %d, del %d av %d), %d x %d, %d stråler, terskel %g, dicing %g, stro festet i %d lag, sol %s"
          % (len(bilder), a.fra, a.til, a.steg, a.del_ + 1, a.av, px[0], px[1], c.samples, c.adaptive_threshold, c.dicing_rate,
             byttet, sc.get("mcty_soltid")), flush=True)
    for n in bilder:
        mal = os.path.join(a.ut, "%04d%s" % (n, ende))
        if os.path.exists(mal) and os.path.getsize(mal) > 0 and not a.tving:
            hoppet += 1
            continue
        if grense and (time.time() - START) + max(siste * 1.25, 10.0) > grense:
            print("film: tidsgrensen på %g min nås før neste bilde er ferdig. Stopper." % a.tidsgrense_min, flush=True)
            kode = 3
            break
        sted, maal = bane[n]
        kam.location = sted
        kam.rotation_euler = (Vector(maal) - Vector(sted)).to_track_quat("-Z", "Y").to_euler()
        r.filepath = os.path.join(a.ut, "%04d.del" % n)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        siste = time.time() - t0
        os.replace(r.filepath + ende, mal)
        ferdig += 1
        tider["%04d" % n] = round(siste, 1)
        if ferdig <= 3 or ferdig % 10 == 0:
            print("film: bilde %d på %.1f s (%d rendret, %d fantes, %.0f s i alt)" % (n, siste, ferdig, hoppet, time.time() - START), flush=True)
            with open(sidefil + ".tmp", "w", encoding="utf-8") as f:
                json.dump({"tider": tider, "px": list(px), "straler": c.samples, "terskel": c.adaptive_threshold,
                           "dicing": c.dicing_rate, "soltid": sc.get("mcty_soltid"), "sol_asimut": sc.get("mcty_sol_asimut"),
                           "sol_hoyde": sc.get("mcty_sol_hoyde"), "eksponering": round(eksponering, 3), "enhet": enhet,
                           "enheter": enheter, "bildevinkel_grader": vinkel, "fast_fro": bool(a.fast_fro),
                           "alle_straler": bool(a.alle_straler), "minst": c.adaptive_min_samples,
                           "scene_bygget": str(sc.get("mcty_bygget", "")), "merknad": "Illustrasjon"}, f, ensure_ascii=False, indent=1)
            os.replace(sidefil + ".tmp", sidefil)
    print("film: %s. %d rendret, %d fantes, %.0f s" % ("ferdig" if kode == 0 else "stoppet", ferdig, hoppet, time.time() - START), flush=True)
    return kode


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="kommando", required=True)

    def felles(s):
        s.add_argument("--blend", required=True)
        s.add_argument("--ut", required=True)
        s.add_argument("--scenekode")
        s.add_argument("--enhet", choices=("CPU", "AUTO", "OPTIX", "CUDA"), default="AUTO")
        s.add_argument("--kvalitet", default="full", help="nivå i render_scene.KVALITET som det bygges på")
        s.add_argument("--straler", type=int)
        s.add_argument("--terskel", type=float)
        s.add_argument("--dicing", type=float, help="underdeling i bildepunkter. Uten den regnes den fra oppløsning og bildevinkel")
        s.add_argument("--dicing-faktor", type=float, default=1.0, help="ganges med den utregnede underdelingen. Under 1 er finere")
        s.add_argument("--minst", type=int)
        s.add_argument("--soltid")
        s.add_argument("--eksponering", type=float, default=0.0)
        s.add_argument("--trinn", action="store_true", help="logg trinnene i Cycles med klokkeslett")

    s = sub.add_parser("still")
    felles(s)
    s.add_argument("--kamera", required=True)
    s.add_argument("--navn", help="filnavn uten endelse. Standard er kameraets id")
    s.add_argument("--px", default="3840x2160")
    s.add_argument("--maske", help="kommaliste med samlinger som får hver sin maske, f.eks. hus,nabobygg. "
                   "Trenger Pillow, som Blender fra blender.org ikke har: brukes lokalt, ikke på den leide maskinen")
    s.add_argument("--exr", action="store_true", help="lagre også flerlags EXR med dybde")
    s.set_defaults(f=still)
    f = sub.add_parser("film")
    felles(f)
    f.add_argument("--bane", help="navn i film.bane_kandidater. Uten valget brukes film.bane")
    f.add_argument("--fra", type=int, default=1)
    f.add_argument("--til", type=int, default=576)
    f.add_argument("--steg", type=int, default=1)
    f.add_argument("--del", dest="del_", type=int, default=0, help="denne prosessens del av bildene, fra 0")
    f.add_argument("--av", type=int, default=1, help="antall prosesser som deler bildene mellom seg")
    f.add_argument("--px", default="1920x1080")
    f.add_argument("--format", choices=("PNG", "JPEG"), default="PNG")
    f.add_argument("--tidsgrense-min", type=float, default=0.0)
    f.add_argument("--tving", action="store_true")
    f.add_argument("--fast-fro", action="store_true", help="samme støymønster i alle bilder")
    f.add_argument("--alle-straler", action="store_true", help="ingen støyterskel: hvert bildepunkt får alle strålene")
    f.add_argument("--sprett", choices=("scene", "ute"), default="scene", help="ute: færre sprett, som 360-bildene ute")
    f.add_argument("--lystre", type=int, choices=(0, 1), help="0 slår av lystreet i Cycles. Uten valget brukes scenens")
    f.add_argument("--anker-kote", type=float, default=40.0, help="kote for punktet bunnvegetasjonen strøs rundt")
    f.add_argument("--stro-tetthet", type=float, default=1.0)
    f.add_argument("--stro-rekkevidde", type=float, default=1.0)
    f.set_defaults(f=film)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    kode = a.f(a) or 0
    sys.stdout.flush()
    os._exit(kode)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        import traceback
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
