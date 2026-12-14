"""Rendrer sol-opptaket til Instagram-filmen (FASE-I2) fra geitevikja-reel-sol.blend.

    blender -b --python rendre_sol.py -- --blend reel-sol.blend --ut ut/sol [--px 1080x1920]
        [--fra 0 --til 450 --steg 1] [--del 0 --av 2] [--straler 64] [--eksponering 0]

Kameraet står fast, og sola flyttes for hvert bilde: tidspunkt 0 er kl. 07.00 og tidspunkt 450 kl. 22.00
den 21. juni, med 2 minutter mellom hvert (tidslinje_sol.py og soltabell.json). Bildene heter etter
tidspunktet (0000.jpg til 0450.jpg). sol_snitt.py veier dem sammen til filmens 151 solbilder etterpå.
Støymønsteret er det samme i alle bilder, så det som står stille, flimrer ikke.
Ferdige bilder rendres ikke på nytt, så en avbrutt kjøring kan startes igjen. Ellers som rendre_reel.py:
bunnvegetasjonen festes til et fast punkt, terrenget underdeles fra kameraet, og Cycles beholder scenen
mellom bildene. Himmel og sollys for hvert tidspunkt er målt på forhånd av bygg_sol.py. Mangler de i
scenen (en fil som bare er bygget med bygg_reel.py), måles de her før første bilde.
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
import tidslinje_sol as tls  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--blend", required=True)
    ap.add_argument("--ut", required=True)
    ap.add_argument("--scenekode", default=os.path.abspath(os.path.join(HER, "..", "scene")))
    ap.add_argument("--px", default="%dx%d" % (tls.BREDDE, tls.HOYDE))
    ap.add_argument("--fra", type=int, default=0)
    ap.add_argument("--til", type=int, default=tls.SOL_TIDER - 1)
    ap.add_argument("--steg", type=int, default=1)
    ap.add_argument("--del", dest="del_", type=int, default=0)
    ap.add_argument("--av", type=int, default=1)
    ap.add_argument("--straler", type=int)
    ap.add_argument("--terskel", type=float)
    ap.add_argument("--eksponering", type=float, default=0.0, help="legges til eksponeringen fra tidslinje_sol.py")
    ap.add_argument("--kamera", help="sted, mål og bildevinkel som x,y,z,x,y,z,grader. Til prøver av ståsted")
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
    import sol_scene

    ende = ".jpg" if a.format == "JPEG" else ".png"
    fra, til = max(0, a.fra), min(tls.SOL_TIDER - 1, a.til)
    bilder = [n for n in range(fra, til + 1, a.steg) if (n - fra) // a.steg % a.av == a.del_]

    def finnes(n):
        f = os.path.join(a.ut, "%04d%s" % (n, ende))
        return os.path.exists(f) and os.path.getsize(f) > 0 and not a.tving

    os.makedirs(a.ut, exist_ok=True)
    if all(finnes(n) for n in bilder):
        print("sol: alle %d bildene finnes" % len(bilder), flush=True)
        return

    sc = rs.apne(os.path.abspath(a.blend))
    if sc.get("mcty_reel") is None:
        sys.exit("%s er ikke bygget med bygg_reel.py" % a.blend)
    p = tls.RENDER_SOL
    kameraer_pa_nytt.dis_ikke_lyskilde()
    midt = kameraer_pa_nytt.midten()
    px = tuple(int(v) for v in a.px.lower().split("x"))
    if a.kamera:
        v = [float(x) for x in a.kamera.split(",")]
        kam = sol_scene.kamera(tuple(v[0:3]), tuple(v[3:6]), v[6])
    else:
        kam = bpy.data.objects.get(sol_scene.NAVN) or sol_scene.kamera()
    vinkel = math.degrees(kam.data.angle_y)
    maalt = sol_scene.les(sc)
    if any(str(n) not in maalt for n in bilder):
        t0 = time.time()
        maalt = sol_scene.mal_dagen(sc, [n for n in bilder if not finnes(n)])
        print("himmelen målt for %d tidspunkter på %.0f s" % (len(maalt), time.time() - t0), flush=True)

    class Valg:                                     # det kvalitet() i rendre_e.py leser
        kvalitet, straler, terskel, minst, dicing, dicing_faktor = a.kvalitet, a.straler or p["straler"], a.terskel, None, None, 1.0
    q = rendre_e.kvalitet(rs, Valg, px, vinkel)
    enhet, enheter = rendre_e.velg_enhet(sc, a.enhet)
    print("enhet: %s %s" % (enhet, ", ".join(enheter)), flush=True)

    anker = bpy.data.objects.new("reel.stro-anker", None)
    anker.location = (midt[0], midt[1], 40.0)
    bpy.data.collections["kameraer"].objects.link(anker)
    for merke in sc.timeline_markers:      # merkene bytter kamera ved bildeskift, også under rendering
        merke.camera = None
    sc.camera = kam
    r, c, vs = sc.render, sc.cycles, sc.view_settings
    r.compositor_device = "CPU"
    r.resolution_x, r.resolution_y, r.resolution_percentage = px[0], px[1], 100
    c.samples = int(q["straler"])
    c.use_adaptive_sampling = True
    c.adaptive_threshold = float(q["terskel"])
    c.adaptive_min_samples = min(int(q.get("minst", 0)), int(q["straler"]))
    c.dicing_rate = float(q["dicing"])
    c.dicing_camera = kam                  # kameraet står stille, så terrenget underdeles fra det
    c.offscreen_dicing_scale = 4.0
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 5, 3, 3, 4
    c.transparent_max_bounces = 12
    c.use_animated_seed = False            # kameraet står stille: samme støymønster i alle bilder, ellers flimrer gress og grus
    c.seed = 0
    r.use_persistent_data = True
    grunn = float(sc.get("mcty_eksponering", vs.exposure)) + a.eksponering
    byttet = rendre_e.fest_stro(anker)
    o = bpy.data.objects.get("bunnvegetasjon")
    if o is not None:
        vegetasjon.sett_stro(o, 180.0, q["tetthet"], q["rekkevidde"])
    g = sc.compositing_node_group
    glod = g.nodes.get("glod") if g is not None else None
    for navn in [n for n in a.uten.split(",") if n]:
        for ob in bpy.data.collections[navn].all_objects:
            ob.hide_render = True
    r.image_settings.file_format = a.format
    r.image_settings.color_mode = "RGB"
    if a.format == "JPEG":
        r.image_settings.quality = 95
    print("sol: %d bilder (%d til %d, steg %d, del %d av %d), %d x %d, %d stråler, terskel %g, dicing %g, strø festet i %d lag, kamera %s"
          % (len(bilder), fra, til, a.steg, a.del_ + 1, a.av, px[0], px[1], c.samples, c.adaptive_threshold, c.dicing_rate, byttet,
             tuple(round(v, 2) for v in kam.location)), flush=True)
    tider, logg, ferdig, hoppet = {}, {}, 0, 0
    sidefil = os.path.join(a.ut, "opptak-%d.json" % a.del_)
    for n in bilder:
        mal = os.path.join(a.ut, "%04d%s" % (n, ende))
        if finnes(n):
            hoppet += 1
            continue
        s = sol_scene.sett(sc, n, maalt)
        eksponering = grunn + tls.eksponering(s["hoyde"])
        vs.exposure = eksponering
        if glod is not None:
            glod.inputs["Threshold"].default_value = omgivelser.GLOD_TERSKEL * 2.0 ** (-vs.exposure)
        sc.frame_set(tls.BLENDERBILDE + n)
        sc.camera = kam
        r.filepath = os.path.join(a.ut, "%04d.del%d" % (n, a.del_))
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        siste = time.time() - t0
        os.replace(r.filepath + ende, mal)
        ferdig += 1
        tider["%04d" % n] = round(siste, 1)
        logg["%04d" % n] = {"klokke": s["klokke"], "asimut": s["asimut"], "asimut_rutenett": s["asimut_rutenett"], "hoyde": s["hoyde"],
                            "eksponering": round(eksponering, 3), "sollampe": maalt[str(n)]["lampe"][0]}
        if ferdig <= 3 or ferdig % 10 == 0 or n == bilder[-1]:
            print("sol: bilde %d (kl. %s, sol %.1f grader fra nord, %.1f over horisonten) på %.1f s (%d rendret, %d fantes, %.0f s i alt)"
                  % (n, s["klokke"], s["asimut"], s["hoyde"], siste, ferdig, hoppet, time.time() - START), flush=True)
            with open(sidefil + ".tmp", "w", encoding="utf-8") as f:
                json.dump({"opptak": "sol", "dato": tls.DATO, "tider": tider, "bilder": logg, "px": list(px), "straler": c.samples,
                           "terskel": c.adaptive_threshold, "dicing": c.dicing_rate, "kamera": [round(v, 3) for v in kam.location],
                           "enhet": enhet, "enheter": enheter, "scene_bygget": str(sc.get("mcty_bygget", "")), "merknad": "Illustrasjon"},
                          f, ensure_ascii=False, indent=1)
            os.replace(sidefil + ".tmp", sidefil)
    print("sol: ferdig. %d rendret, %d fantes, %.0f s" % (ferdig, hoppet, time.time() - START), flush=True)


if __name__ == "__main__":
    try:
        main()
        sys.stdout.flush()
        os._exit(0)
    except SystemExit:
        raise
    except Exception:
        import traceback
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
