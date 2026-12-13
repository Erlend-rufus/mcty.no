#!/usr/bin/env python3
"""Bygger kameraene i en ferdig scene på nytt fra modelldataene, uten å bygge resten av scenen.

Kameraene i scenen lages av omgivelser.bygg_kameraer() fra `viser.utsiktspunkt` og `film.stills` i
data/geitevikja.modell.json. Når bare ståsteder, bildevinkler eller soltider er endret, er det nok å
bytte kameraene. Terreng, hus, trær, nabobygg og lys står urørt.

    flock /home/user/mcty-ressurser/render.lock python3 docs/3d-geitevikja/tools/scene/kameraer_pa_nytt.py \
        --inn /home/user/mcty-ressurser/scene/geitevikja-v2.blend --ut /home/user/mcty-ressurser/scene/geitevikja-v3.blend

Fra Python, i en scene som alt er åpen: kameraer_pa_nytt.bygg_pa_nytt(). Da lagres ingenting.
Den låste scenen geitevikja.blend skrives aldri over: --ut må være en annen fil enn --inn.
"""
import argparse
import os
import sys

HER = os.path.dirname(os.path.abspath(__file__))
if HER not in sys.path:
    sys.path.insert(0, HER)

import bpy
from mathutils import Vector


def midten():
    """Midten av bebyggelsen, slik scenen ble bygget med. Leses fra et kamera som ser rett mot den."""
    o = bpy.data.objects.get("viser.fugl")
    if o is not None and o.get("mcty_maal") is not None and o.get("mcty_type") == "bane":
        return Vector([float(v) for v in o["mcty_maal"]])
    import omgivelser
    hus = [o for o in bpy.data.collections["hus"].all_objects if o.type == "MESH" and o.name.startswith("hus-")
           and not o.get("mcty_illustrasjon")]
    return omgivelser.bebyggelsens_midte(hus)


def bygg_pa_nytt(mod=None):
    """Fjerner kameraene og banepunktene i samlingen «kameraer» og bygger dem fra modelldataene."""
    import omgivelser
    from felles import modell
    mod = mod or modell()
    midt = midten()
    sc = bpy.context.scene
    aktivt = sc.camera.name if sc.camera else "film.fra-sjosiden"
    for o in list(bpy.data.collections["kameraer"].objects):
        data = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if data is not None and data.users == 0:
            bpy.data.cameras.remove(data)
    ut = omgivelser.bygg_kameraer(mod, midt)
    sc.camera = bpy.data.objects.get(aktivt) or bpy.data.objects["film.fra-sjosiden"]
    return ut


def dis_ikke_lyskilde():
    """Tar disen ut av lysutvalget i Cycles. Bildet blir det samme, forberedelsen kortere og sikrere.

    Nesten alle materialene går gjennom nodegruppen MCTY_dis, som legger på litt lys for luftperspektivet.
    Cycles regner da hver eneste flate i scenen som en lyskilde og bygger lystreet over alle sammen. Målt i
    fase E: 14 til 28 sekunder per start, og i tre av rundt tretti starter ble byggingen aldri ferdig
    (ccl::LightTree::recursive_build, sett med gdb). Med emission_sampling NONE hentes dislyset fortsatt inn
    av strålene som treffer flatene, så forventningen i bildet er uendret. Bare sola og himmelen velges som lys.
    """
    n = 0
    for m in bpy.data.materials:
        if not m.use_nodes or m.name == "MCTY_solskive":
            continue
        if any(x.bl_idname == "ShaderNodeGroup" and x.node_tree and x.node_tree.name.startswith("MCTY_dis")
               for x in m.node_tree.nodes):
            if m.cycles.emission_sampling != "NONE":
                m.cycles.emission_sampling = "NONE"
                n += 1
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--inn", required=True)
    ap.add_argument("--ut", required=True)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    if os.path.abspath(a.inn) == os.path.abspath(a.ut):
        sys.exit("--ut må være en annen fil enn --inn")
    if os.path.basename(a.ut) == "geitevikja.blend":
        sys.exit("geitevikja.blend er låst. Velg et annet navn")
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.inn))
    kam = bygg_pa_nytt()
    print("dis tatt ut av lysutvalget i", dis_ikke_lyskilde(), "materialer")
    bpy.context.scene["mcty_kameraer_fra"] = os.path.basename(a.inn)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.ut))
    for o in kam:
        print(f"{o.name:34s} {tuple(round(v, 2) for v in o.location)}  soltid {o.get('mcty_soltid') or '(scenens)'}")
    print("lagret", a.ut)


if __name__ == "__main__":
    main()
