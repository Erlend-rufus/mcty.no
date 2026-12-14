"""Bygger geitevikja-reel.blend av geitevikja-v7.blend (FASE-I). Den gamle filen endres ikke.

    python3 docs/3d-geitevikja/tools/reel/bygg_reel.py \
        --inn /home/user/mcty-ressurser/scene/geitevikja-v7.blend \
        --ut  /home/user/mcty-ressurser/scene/geitevikja-reel.blend

Det som legges til:
  * 30 bilder per sekund og 750 bilder
  * tre kameraer med nøkkelbilder (reel.kamera-ute, -stue, -terrasse), bundet til merker på tidslinjen
  * to løftepunkter (reel.loft-tak og reel.loft-e2) som taket og 2. etasje i nedre hus henger på
  * beslagene på nedre hus delt etter etasje, så ingenting blir hengende igjen i lufta
  * lampene som er festet i himlingen flyttet til egne samlinger (F-e1-tak og F-e2-tak), så de følger
    etasjen over når den løftes
Kjøres også på den leide maskinen, mot den pakkede scenen (se boks_kjor_reel.sh).
"""
import argparse
import os
import sys

import bpy
from mathutils import Vector

HER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HER)
import tidslinje as tl  # noqa: E402

BYGG = "hus-nedre"
I_HIMLINGEN = ("F.spot", "F.downlight", "F.pendel", "F.modern_ceiling_lamp")
ETASJER = (("e1", -1e9, 26.0), ("e2", 26.0, 29.0))      # beslag under taket: gruppe, fra og til kote


def _del_beslag():
    """Beslagene på nedre hus ligger i ett objekt i gruppen tak, men noen sitter på 1. og 2. etasje."""
    import bmesh
    o = bpy.data.objects.get(BYGG + "__tak__beslag__detalj")
    if o is None:
        return []
    nye = []
    for gruppe, fra, til in ETASJER + (("tak", 29.0, 1e9),):
        ny = o if gruppe == "tak" else o.copy()
        if gruppe != "tak":
            ny.data = o.data.copy()
            ny.name = "%s__%s__beslag__detalj" % (BYGG, gruppe)
            ny["mcty_gruppe"] = gruppe
            for s in o.users_collection:
                s.objects.link(ny)
        bm = bmesh.new()
        bm.from_mesh(ny.data)
        m = ny.matrix_world
        bort = [f for f in bm.faces if not fra <= (m @ f.calc_center_median()).z < til]
        bmesh.ops.delete(bm, geom=bort, context="FACES")
        bm.to_mesh(ny.data)
        bm.free()
        nye.append((ny.name, len(ny.data.polygons)))
    return nye


def _himlingslamper():
    """Flytter det som er festet i himlingen ut av møbelsamlingene, og lager forekomster av de nye samlingene."""
    ut = {}
    for etasje in ("e1", "e2"):
        fra = bpy.data.collections["F-" + etasje]
        til = bpy.data.collections.new("F-%s-tak" % etasje)
        flyttet = 0
        for o in list(fra.all_objects):
            if o.name.startswith(I_HIMLINGEN):
                for s in list(o.users_collection):
                    s.objects.unlink(o)
                til.objects.link(o)
                flyttet += 1
        nye = []
        for mo in [o for o in bpy.data.objects if o.instance_type == "COLLECTION" and o.instance_collection == fra]:
            ny = mo.copy()
            ny.name = mo.name.replace("__mobler-", "__himlingslys-")
            ny.instance_collection = til
            ny["mcty_gruppe"] = "himling-" + etasje
            for s in mo.users_collection:
                s.objects.link(ny)
            nye.append(ny.name)
        ut[etasje] = (flyttet, nye)
    return ut


def _loftepunkt(navn, hva):
    p = bpy.data.objects.new(navn, None)
    p.empty_display_size = 2.0
    bpy.data.collections["kameraer"].objects.link(p)
    for i in range(tl.ANTALL):
        p.location = (0.0, 0.0, tl.loft(i, hva))
        p.keyframe_insert("location", index=2, frame=i + 1)
    p.location = (0.0, 0.0, 0.0)                   # objektene henges på mens punktet står i ro på bakken
    return p


def _heng_pa(p, grupper):
    bpy.context.view_layer.update()
    n = 0
    for o in bpy.data.objects:
        if o.get("mcty_bygg", BYGG if o.name.startswith(BYGG + "__") else "") != BYGG or o.get("mcty_gruppe") not in grupper:
            continue
        if o.parent is not None:
            continue
        verden = o.matrix_world.copy()
        o.parent = p
        o.matrix_parent_inverse.identity()
        o.matrix_world = verden
        n += 1
    return n


def _kamera(navn):
    kd = bpy.data.cameras.new("reel.kamera-" + navn)
    kd.sensor_fit = "VERTICAL"
    kd.clip_start, kd.clip_end = (0.3, 30000) if navn == "ute" else (0.05, 30000)
    o = bpy.data.objects.new("reel.kamera-" + navn, kd)
    o.rotation_mode = "QUATERNION"
    bpy.data.collections["kameraer"].objects.link(o)
    fra, til = tl.OPPTAK[navn]
    forrige = None
    import math
    for i in range(fra, til + 1):
        sted, maal, vinkel = tl.kamera(navn, i)
        o.location = sted
        q = (Vector(maal) - Vector(sted)).to_track_quat("-Z", "Y")
        if forrige is not None and q.dot(forrige) < 0:
            q.negate()
        forrige = q.copy()
        o.rotation_quaternion = q
        kd.angle_y = math.radians(vinkel)
        o.keyframe_insert("location", frame=i + 1)
        o.keyframe_insert("rotation_quaternion", frame=i + 1)
    o["mcty_kilde"] = "reel"
    o["mcty_opptak"] = navn
    return o


def bygg(sc):
    sc.render.fps = tl.FPS
    sc.render.fps_base = 1.0
    sc.frame_start, sc.frame_end = 1, tl.ANTALL
    sc.render.resolution_x, sc.render.resolution_y = tl.BREDDE, tl.HOYDE
    print("beslag:", _del_beslag(), flush=True)
    print("himlingslamper:", _himlingslamper(), flush=True)
    tak = _loftepunkt("reel.loft-tak", "tak")
    e2 = _loftepunkt("reel.loft-e2", "e2")
    print("henger på taket: %d objekter" % _heng_pa(tak, ("tak", "himling-e2")), flush=True)
    print("henger på 2. etasje: %d objekter" % _heng_pa(e2, ("e2", "himling-e1")), flush=True)
    for navn in tl.OPPTAK:
        k = _kamera(navn)
        m = sc.timeline_markers.new("reel." + navn, frame=tl.OPPTAK[navn][0] + 1)
        m.camera = k
    sc.camera = bpy.data.objects["reel.kamera-ute"]
    sc["mcty_reel"] = "Fase I: Instagram-film. Se docs/3d-geitevikja/FASE-I.md"
    sc.frame_set(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inn", required=True)
    ap.add_argument("--ut", required=True)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    if os.path.abspath(a.inn) == os.path.abspath(a.ut):
        sys.exit("--ut må være en annen fil enn --inn")
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.inn))
    bygg(bpy.context.scene)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.ut), compress=True)
    print("lagret %s (%.1f MB)" % (a.ut, os.path.getsize(a.ut) / 1e6), flush=True)


if __name__ == "__main__":
    main()
