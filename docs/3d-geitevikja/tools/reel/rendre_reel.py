"""Rendrer ett opptak til Instagram-filmen (FASE-I) fra geitevikja-reel.blend.

    blender -b --python rendre_reel.py -- --blend reel.blend --opptak ute --ut ut/ute [--px 1080x1920]
        [--fra 0 --til 373 --steg 1] [--del 0 --av 2] [--straler 128] [--soltid ...] [--eksponering 0]

Opptakene (ute, stue, terrasse), soltid, eksponering og stråler står i tidslinje.py. Bildene heter etter
filmbildet (0000.jpg er første bilde i filmen). Ferdige bilder rendres ikke på nytt, så en avbrutt kjøring
kan startes igjen. Bygger på film() i ../scene/gpuE/rendre_e.py: bunnvegetasjonen festes til et fast punkt,
terrenget underdeles fra ett fast kamera, og Cycles beholder scenen mellom bildene.
"""
import argparse
import json
import math
import os
import sys
import time

HER = os.path.dirname(os.path.abspath(__file__))
START = time.time()
sys.path.insert(0, HER)
import tidslinje as tl  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--blend", required=True)
    ap.add_argument("--opptak", required=True, choices=sorted(tl.OPPTAK))
    ap.add_argument("--ut", required=True)
    ap.add_argument("--scenekode", default=os.path.abspath(os.path.join(HER, "..", "scene")))
    ap.add_argument("--px", default="%dx%d" % (tl.BREDDE, tl.HOYDE))
    ap.add_argument("--fra", type=int)
    ap.add_argument("--til", type=int)
    ap.add_argument("--steg", type=int, default=1)
    ap.add_argument("--del", dest="del_", type=int, default=0)
    ap.add_argument("--av", type=int, default=1)
    ap.add_argument("--straler", type=int)
    ap.add_argument("--terskel", type=float)
    ap.add_argument("--soltid")
    ap.add_argument("--eksponering", type=float, default=0.0, help="legges til opptakets eksponering")
    ap.add_argument("--enhet", choices=("CPU", "AUTO", "OPTIX", "CUDA"), default="AUTO")
    ap.add_argument("--kvalitet", default="full")
    ap.add_argument("--format", choices=("PNG", "JPEG"), default="JPEG")
    ap.add_argument("--uten", default="", help="kommaliste med samlinger som skjules (bare til raske prøver)")
    ap.add_argument("--tving", action="store_true")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])

    import bpy
    sys.path.insert(0, a.scenekode)
    sys.path.insert(0, os.path.join(a.scenekode, "gpuE"))
    import render_scene as rs
    import rendre_e
    import kameraer_pa_nytt
    import omgivelser
    import vegetasjon

    sc = rs.apne(os.path.abspath(a.blend))
    if sc.get("mcty_reel") is None:
        sys.exit("%s er ikke bygget med bygg_reel.py" % a.blend)
    p = tl.RENDER[a.opptak]
    kameraer_pa_nytt.dis_ikke_lyskilde()
    midt = kameraer_pa_nytt.midten()
    soltid = a.soltid or p["soltid"]
    if soltid != sc.get("mcty_soltid"):
        rs.sett_soltid(sc, soltid)                  # én gang, før første bilde
    px = tuple(int(v) for v in a.px.lower().split("x"))
    kam = bpy.data.objects["reel.kamera-" + a.opptak]
    fra, til = tl.OPPTAK[a.opptak]
    fra = fra if a.fra is None else max(fra, a.fra)
    til = til if a.til is None else min(til, a.til)
    vinkel = tl.kamera(a.opptak, fra)[2]

    class Valg:                                     # det kvalitet() i rendre_e.py leser
        kvalitet, straler, terskel, minst, dicing, dicing_faktor = a.kvalitet, a.straler or p["straler"], a.terskel, None, None, 1.0
    q = rendre_e.kvalitet(rs, Valg, px, vinkel)
    enhet, enheter = rendre_e.velg_enhet(sc, a.enhet)
    print("enhet: %s %s" % (enhet, ", ".join(enheter)), flush=True)

    # Terrenget underdeles fra ett fast kamera, så bakken ikke endrer form fra bilde til bilde
    fast_bilde = int(4.5 * tl.FPS) if a.opptak == "ute" else (fra + til) // 2
    sted, maal, _ = tl.kamera(a.opptak, fast_bilde)
    from mathutils import Vector
    fd = bpy.data.cameras.new("reel.fast")
    fd.sensor_fit = "VERTICAL"
    fd.angle_y = math.radians(vinkel)
    fast = bpy.data.objects.new("reel.fast", fd)
    fast.location = sted
    fast.rotation_euler = (Vector(maal) - Vector(sted)).to_track_quat("-Z", "Y").to_euler()
    bpy.data.collections["kameraer"].objects.link(fast)
    anker = bpy.data.objects.new("reel.stro-anker", None)
    anker.location = (midt[0], midt[1], 40.0)
    bpy.data.collections["kameraer"].objects.link(anker)

    for merke in sc.timeline_markers:      # merkene bytter kamera ved bildeskift, også under rendering:
        merke.camera = None                # løs dem (kun i minnet) så opptaket holder sitt eget kamera
    sc.camera = kam
    r, c, vs = sc.render, sc.cycles, sc.view_settings
    r.compositor_device = "CPU"
    r.resolution_x, r.resolution_y, r.resolution_percentage = px[0], px[1], 100
    c.samples = int(q["straler"])
    c.use_adaptive_sampling = True
    c.adaptive_threshold = float(q["terskel"])
    c.adaptive_min_samples = min(int(q.get("minst", 0)), int(q["straler"]))
    c.dicing_rate = float(q["dicing"])
    c.dicing_camera = fast
    c.offscreen_dicing_scale = 4.0
    c.glossy_bounces = q["glans"]
    c.max_bounces = q["lys"]
    if p["sprett"] == "ute":
        c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 5, 3, 3, 4
        c.transparent_max_bounces = 12
    c.use_animated_seed = True
    r.use_persistent_data = True
    eksponering = float(sc.get("mcty_eksponering", vs.exposure)) + p["eksponering"] + a.eksponering
    vs.exposure = eksponering
    byttet = rendre_e.fest_stro(anker)
    o = bpy.data.objects.get("bunnvegetasjon")
    if o is not None:
        vegetasjon.sett_stro(o, 180.0, q["tetthet"], q["rekkevidde"])
    g = sc.compositing_node_group
    if g is not None and g.nodes.get("glod") is not None:
        g.nodes["glod"].inputs["Threshold"].default_value = omgivelser.GLOD_TERSKEL * 2.0 ** (-vs.exposure)
    for navn in [n for n in a.uten.split(",") if n]:
        for ob in bpy.data.collections[navn].all_objects:
            ob.hide_render = True
    ende = ".jpg" if a.format == "JPEG" else ".png"
    r.image_settings.file_format = a.format
    r.image_settings.color_mode = "RGB"
    if a.format == "JPEG":
        r.image_settings.quality = 95
    os.makedirs(a.ut, exist_ok=True)
    bilder = [n for n in range(fra, til + 1, a.steg) if (n - fra) // a.steg % a.av == a.del_]
    print("reel %s: %d bilder (%d til %d, steg %d, del %d av %d), %d x %d, %d stråler, terskel %g, dicing %g, strø festet i %d lag, sol %s, eksponering %.2f"
          % (a.opptak, len(bilder), fra, til, a.steg, a.del_ + 1, a.av, px[0], px[1], c.samples, c.adaptive_threshold, c.dicing_rate,
             byttet, sc.get("mcty_soltid"), eksponering), flush=True)
    tider, ferdig, hoppet = {}, 0, 0
    sidefil = os.path.join(a.ut, "opptak-%d.json" % a.del_)
    for n in bilder:
        mal = os.path.join(a.ut, "%04d%s" % (n, ende))
        if os.path.exists(mal) and os.path.getsize(mal) > 0 and not a.tving:
            hoppet += 1
            continue
        sc.frame_set(n + 1)
        r.filepath = os.path.join(a.ut, "%04d.del%d" % (n, a.del_))
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        siste = time.time() - t0
        os.replace(r.filepath + ende, mal)
        ferdig += 1
        tider["%04d" % n] = round(siste, 1)
        if ferdig <= 3 or ferdig % 10 == 0 or n == bilder[-1]:
            print("reel %s: bilde %d på %.1f s (%d rendret, %d fantes, %.0f s i alt)" % (a.opptak, n, siste, ferdig, hoppet, time.time() - START), flush=True)
            with open(sidefil + ".tmp", "w", encoding="utf-8") as f:
                json.dump({"opptak": a.opptak, "tider": tider, "px": list(px), "straler": c.samples, "terskel": c.adaptive_threshold,
                           "dicing": c.dicing_rate, "soltid": sc.get("mcty_soltid"), "sol_asimut": sc.get("mcty_sol_asimut"),
                           "sol_hoyde": sc.get("mcty_sol_hoyde"), "eksponering": round(eksponering, 3), "enhet": enhet, "enheter": enheter,
                           "scene_bygget": str(sc.get("mcty_bygget", "")), "merknad": "Illustrasjon"}, f, ensure_ascii=False, indent=1)
            os.replace(sidefil + ".tmp", sidefil)
    print("reel %s: ferdig. %d rendret, %d fantes, %.0f s" % (a.opptak, ferdig, hoppet, time.time() - START), flush=True)
    sys.stdout.flush()
    os._exit(0)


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
