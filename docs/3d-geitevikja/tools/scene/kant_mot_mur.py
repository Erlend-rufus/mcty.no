"""Legger terrengkanten på tomta inn mot støttemurene i en ferdig scene (fase F).

Tomtas terreng i scenen («terreng-tomt» og «plata») er bygget fra bygg_modell.terreng() uten kanten
mot murene. I vest sto støttemuren inntil 1,3 m innenfor tomtegrensen, mens platået gikk helt ut til
grensen og falt ned som en bergflate utenfor muren, så muren ikke syntes. Nettmodellen ble rettet
med bygg_modell.mot_mur(). Her får scenen nøyaktig det samme terrenget:

- punkter på lav side av en mur regnes som eksisterende terreng, overkant mur er platånivå
- hjørnene i trekantene som går på tvers av et sprang, flyttes inn til murens midtlinje
- loddrette trekanter inne i muren fjernes

Hjørnene står i samme rekkefølge som rutenettet fra bygg_modell.terreng(), så de to nettene får nye
punkter og nye flater, mens materialer, underdeling og alt annet i scenen står urørt. Murene røres ikke.
Rettingen av kanten mellom platåene fra fase E (plata_mot_mur.py) erstattes av den samme regelen.

    python3 kant_mot_mur.py --inn geitevikja-v5.blend --ut <ny fil>.blend

Skriver aldri over innfilen og aldri den låste geitevikja.blend.
"""
import argparse
import os
import sys

HER = os.path.dirname(os.path.abspath(__file__))
for sti in (HER, os.path.dirname(HER)):
    if sti not in sys.path:
        sys.path.insert(0, sti)

PLATA = "plata"
TOMT = "terreng-tomt"
STORST_AVVIK = 1.0      # meter. Scenens punkter skal ligge der rutenettet sier, bortsett fra flyttingen i fase E


def rett(bpy):
    import numpy as np
    import bygg_modell
    from felles import glb_til_blender, modell
    mod = modell()
    gammel = bygg_modell.terreng(mod)
    ny = bygg_modell.terreng(mod, kant_mot_mur=True)
    v0 = glb_til_blender(bygg_modell.til_modell(mod, gammel["p"][:, 0], gammel["p"][:, 1], gammel["ny"]))
    v = glb_til_blender(bygg_modell.til_modell(mod, ny["p"][:, 0], ny["p"][:, 1], ny["ny"])).astype(np.float32)
    pf = ny["plata"][ny["flater"]].all(axis=1)
    for navn, flater in ((TOMT, ny["flater"][~pf]), (PLATA, ny["flater"][pf])):
        o = bpy.data.objects[navn]
        me = o.data
        if len(me.vertices) != len(v0):
            raise SystemExit(f"{navn} har {len(me.vertices)} punkter, rutenettet har {len(v0)}")
        co = np.zeros(len(v0) * 3)
        me.vertices.foreach_get("co", co)
        avvik = np.linalg.norm(co.reshape(-1, 3) - v0, axis=1).max()
        if avvik > STORST_AVVIK:
            raise SystemExit(f"{navn} følger ikke rutenettet (avvik {avvik:.2f} m)")
        nytt = bpy.data.meshes.new(navn)
        f = np.ascontiguousarray(flater, dtype=np.int32)
        nytt.vertices.add(len(v))
        nytt.vertices.foreach_set("co", v.ravel())
        nytt.loops.add(f.size)
        nytt.loops.foreach_set("vertex_index", f.ravel())
        nytt.polygons.add(len(f))
        nytt.polygons.foreach_set("loop_start", np.arange(len(f), dtype=np.int32) * 3)
        nytt.update(calc_edges=True)
        nytt.validate(verbose=False)
        for m in me.materials:
            nytt.materials.append(m)
        nytt.polygons.foreach_set("use_smooth", np.full(len(nytt.polygons), True))
        nytt.update()
        o.data = nytt
        bpy.data.meshes.remove(me)
        o["mcty_kant_mot_mur"] = "bygg_modell.mot_mur, fase F"
    return ny["mot_mur"]


def main():
    arg = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--inn", required=True)
    p.add_argument("--ut", required=True)
    a = p.parse_args(arg)
    inn, ut = os.path.abspath(a.inn), os.path.abspath(a.ut)
    if inn == ut or os.path.basename(ut) == "geitevikja.blend":
        raise SystemExit("skriver ikke over innfilen eller den låste scenen")
    import bpy
    bpy.ops.wm.open_mainfile(filepath=inn)
    i = rett(bpy)
    print(f"kant_mot_mur: {i['flyttet']} punkter flyttet inn til murens midtlinje (lengst {i['lengste_flytting_m']:.2f} m), "
          f"{i['omklassifisert']} punkter utenfor mur satt til eksisterende terreng, {i['fjernet_i_mur']} trekanter inne i muren fjernet")
    bpy.ops.wm.save_as_mainfile(filepath=ut)
    print(f"skrev {ut}: {os.path.getsize(ut)} byte")


if __name__ == "__main__":
    main()
