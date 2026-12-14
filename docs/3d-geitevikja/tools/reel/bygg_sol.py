"""Bygger scenen til sol-versjonen av Instagram-filmen (FASE-I2) av geitevikja-reel.blend.

    blender -b --python bygg_sol.py -- --inn geitevikja-reel.blend --ut geitevikja-reel-sol.blend

Legger til kameraet reel.kamera-sol og måler himmel og sollys for hvert tidspunkt gjennom dagen (se
sol_scene.py). Tallene lagres i scenen (mcty_reel_sol), og rendre_sol.py setter dem bilde for bilde.
Ingenting annet endres: sola står igjen der den sto, og opptakene fra fase I kan rendres fra den nye
filen som før. Kildefilen røres ikke.
"""
import argparse
import json
import os
import sys
import time

import bpy

HER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HER)
sys.path.insert(0, os.path.abspath(os.path.join(HER, "..", "scene")))
import tidslinje_sol as tls  # noqa: E402
import sol_scene  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inn", required=True)
    ap.add_argument("--ut", required=True)
    ap.add_argument("--maaling", default=os.path.join(HER, "solmaaling.json"),
                    help="målt himmel og sollys per tidspunkt. Finnes filen og gjelder samme dag, brukes den. Ellers måles det, og filen skrives")
    ap.add_argument("--bare-maal", help="mål bare disse bildene (fra,til,steg) og skriv dem til --maaling. Lagrer ingen scene")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    if os.path.abspath(a.inn) == os.path.abspath(a.ut):
        sys.exit("--ut må være en annen fil enn --inn")
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.inn))
    sc = bpy.context.scene
    if sc.get("mcty_reel") is None:
        sys.exit("%s er ikke bygget med bygg_reel.py" % a.inn)
    t0 = time.time()
    nokkel = {"dato": tls.DATO, "fra": tls.SOL_FRA, "til": tls.SOL_TIL, "antall": tls.SOL_TIDER}
    if a.bare_maal:
        fra, til, steg = [int(x) for x in a.bare_maal.split(",")]
        with open(a.maaling, "w", encoding="utf-8") as f:
            json.dump(dict(nokkel, bilder=sol_scene.mal_dagen(sc, range(fra, til, steg))), f, ensure_ascii=False)
        print("målte %s på %.0f s" % (a.bare_maal, time.time() - t0), flush=True)
        return
    k = sol_scene.kamera()
    m = sc.timeline_markers.new("reel.sol", frame=tls.BLENDERBILDE)
    m.camera = k
    sc.frame_end = max(sc.frame_end, tls.BLENDERBILDE + tls.SOL_TIDER - 1)
    maalt = None
    if os.path.exists(a.maaling):
        with open(a.maaling, encoding="utf-8") as f:
            d = json.load(f)
        if all(d.get(n) == v for n, v in nokkel.items()) and len(d["bilder"]) == tls.SOL_TIDER:
            maalt = d["bilder"]
            print("bruker målingene i %s" % a.maaling, flush=True)
    if maalt is None:
        maalt = sol_scene.mal_dagen(sc, range(tls.SOL_TIDER))
        with open(a.maaling, "w", encoding="utf-8") as f:
            json.dump(dict(nokkel, bilder=maalt), f, ensure_ascii=False, indent=0)
    sol_scene.lagre(sc, maalt)
    sc["mcty_reel_sol_merknad"] = "Fase I2: sol og skygge 21. juni. Se docs/3d-geitevikja/FASE-I2.md"
    sc.frame_set(1)
    print("kamera %s på %s" % (k.name, tuple(round(v, 2) for v in k.location)), flush=True)
    for i in (0, 90, 180, 270, 360, 450):
        x = maalt[str(i)]
        print("  kl. %s: sollampe %.2f W/m2, farge %s" % (x["klokke"], x["lampe"][0], x["lampe"][1:4]), flush=True)
    print("himmel og sollys for %d tidspunkter, %.0f s. Sola står igjen på %s" % (len(maalt), time.time() - t0, sc["mcty_soltid"]), flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.ut), compress=True)
    print("lagret %s (%.1f MB)" % (a.ut, os.path.getsize(a.ut) / 1e6), flush=True)


if __name__ == "__main__":
    main()
