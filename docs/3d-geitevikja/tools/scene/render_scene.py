#!/usr/bin/env python3
"""Rendrer et navngitt kamera i den kanoniske Geitevikja-scenen.

    flock /home/user/mcty-ressurser/render.lock python3 docs/3d-geitevikja/tools/scene/render_scene.py \
        --kamera film.fra-sjosiden --px 1600x900 --kvalitet full --ut /tmp/fra-sjosiden.png

Fra Python: render_scene.render("film.fra-sjosiden", px=(1600, 900), kvalitet="full", ut="/tmp/a.png").
Se docs/3d-geitevikja/FASE-C-scene.md. Bildene er illustrasjoner og skal merkes «Illustrasjon» der de vises
(valget --merk brenner merket inn).
"""
import argparse
import json
import math
import os
import sys
import time

HER = os.path.dirname(os.path.abspath(__file__))
if HER not in sys.path:
    sys.path.insert(0, HER)

import bpy

BLEND = "/home/user/mcty-ressurser/scene/geitevikja.blend"

KVALITET = {
    # stråler, støyterskel, bildepunkter per flate i underdelingen, tetthet i bunnvegetasjonen, rekkevidde
    # minst: stråler før et bildepunkt kan regnes som ferdig (0 lar Cycles velge)
    "prove": dict(straler=24, terskel=0.1, dicing=4.0, tetthet=0.55, rekkevidde=0.6, glans=3, lys=5, minst=8),
    "middels": dict(straler=96, terskel=0.04, dicing=2.5, tetthet=1.0, rekkevidde=1.0, glans=4, lys=8, minst=16),
    "full": dict(straler=320, terskel=0.015, dicing=2.0, tetthet=1.0, rekkevidde=1.0, glans=4, lys=8, minst=32),
}
# Underdelingen (dicing) bestemmer minnet. Målt for film.fra-sjosiden i 1600x900: 5,4 GB ved 8, 9,7 GB ved 2,0, og
# over maskinens grense på 14,3 GB ved 1,2. Derfor er 2,0 det fineste nivået. Fint relieff under den størrelsen
# kommer fra normalene (forskyvningsmetoden er BOTH), så bildet taper lite.


def apne(blend=None):
    """Åpner scenefilen. Endringer som gjøres etterpå lagres ikke."""
    blend = blend or BLEND
    if os.path.abspath(bpy.data.filepath or "") != os.path.abspath(blend):
        bpy.ops.wm.open_mainfile(filepath=blend)
        import omgivelser
        omgivelser.dis_uten_lyskilde()           # retter scenefiler bygget før dette ble lagt inn
    return bpy.context.scene


def kameraer():
    return sorted(o.name for o in bpy.data.collections["kameraer"].objects if o.type == "CAMERA")


def finn_kamera(navn):
    for n in (navn, "film." + navn, "viser." + navn):
        o = bpy.data.objects.get(n)
        if o is not None and o.type == "CAMERA":
            return o
    raise SystemExit(f"Fant ikke kameraet {navn!r}. Kameraer i scenen: {', '.join(kameraer())}")


def _stro(synskjegle, tetthet, rekkevidde):
    import vegetasjon
    o = bpy.data.objects.get("bunnvegetasjon")
    if o is not None:
        vegetasjon.sett_stro(o, synskjegle, tetthet, rekkevidde)


def _skjul(kam):
    """Skjuler gruppene kameraet ber om (planbildene). Returnerer objektene som ble skjult."""
    grupper = [g for g in str(kam.get("mcty_skjul", "")).split(",") if g]
    if not grupper:
        return []
    bygg = kam.get("mcty_bygg", "")
    skjult = []
    for o in bpy.data.objects:
        g = o.get("mcty_gruppe")
        if g is None or (bygg and o.get("mcty_bygg", bygg) != bygg):
            continue
        borte = g in grupper or (g == "himling-e2" and "tak" in grupper) or (g.startswith("himling") and "e2" in grupper)
        if borte and not o.hide_render:
            o.hide_render = True
            skjult.append(o)
    return skjult


def _merk(sti):
    from PIL import Image
    sys.path.insert(0, os.path.abspath(os.path.join(HER, "..")))
    from etterarbeid import merke
    im = Image.open(sti).convert("RGBA")
    im.alpha_composite(merke(*im.size))
    im.convert("RGB").save(sti)


def sett_soltid(sc, soltid):
    """Flytter sola til et annet tidspunkt (ISO 8601 med tidssone). Gjelder til filen åpnes på nytt."""
    import omgivelser
    from felles import modell
    sol = omgivelser.sol_for(modell(), soltid)
    omgivelser.flytt_sol(sc, sol)
    omgivelser.mal_himmel(sc)
    return sol


def _toppminne_mb():
    """Største minnebruk i prosessen så langt. Maskinen har én felles minnegrense, så tallet sier om to
    renderinger får plass samtidig."""
    try:
        import resource
        return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
    except Exception:
        return None


def render(kamera, px=None, kvalitet="full", ut=None, panorama=False, maske=(), exr=False, straler=None,
           eksponering=0.0, blend=None, merk=False, soltid=None):
    """Rendrer ett bilde og returnerer rendertiden i sekunder."""
    sc = apne(blend)
    kam = finn_kamera(kamera)
    # Solas tidspunkt: det som er bedt om, ellers kameraets eget (mcty_soltid), ellers scenens
    standard = sc.get("mcty_soltid_standard") or sc.get("mcty_soltid")
    sc["mcty_soltid_standard"] = standard
    onsket = soltid or kam.get("mcty_soltid") or standard
    if onsket and onsket != sc.get("mcty_soltid"):
        sett_soltid(sc, onsket)
    q = dict(KVALITET[kvalitet])
    if straler:
        q["straler"] = int(straler)
    px = tuple(px) if px else ((4096, 2048) if panorama else (1600, 900))
    ut = ut or os.path.join(os.getcwd(), kam.name + (".pano" if panorama else "") + ".png")
    r, c, vs = sc.render, sc.cycles, sc.view_settings
    for_tilstand = dict(kamera=sc.camera, type=kam.data.type, rot=kam.rotation_euler.copy(), eksponering=vs.exposure,
                        px=(r.resolution_x, r.resolution_y), fil=r.filepath)
    sc.camera = kam
    r.compositor_device = "CPU"
    r.resolution_x, r.resolution_y, r.resolution_percentage = px[0], px[1], 100
    c.samples = q["straler"]
    c.adaptive_threshold = q["terskel"]
    c.adaptive_min_samples = min(int(q.get("minst", 0)), q["straler"])
    c.dicing_rate = q["dicing"]
    c.glossy_bounces = q["glans"]
    c.max_bounces = q["lys"]
    vs.exposure = float(sc.get("mcty_eksponering", for_tilstand["eksponering"])) + float(kam.get("mcty_eksponering", 0.0)) + float(eksponering)
    if panorama:
        kam.data.type = "PANO"
        kam.data.panorama_type = "EQUIRECTANGULAR"
        # vannrett kamera med samme kompassretning, så horisonten ligger midt i bildet
        fram = kam.matrix_world.to_3x3() @ __import__("mathutils").Vector((0, 0, -1))
        kam.rotation_euler = (math.pi / 2, 0.0, math.atan2(-fram.x, fram.y))
        kjegle = 180.0
    else:
        diag = math.hypot(px[0], px[1]) / px[1] * math.tan(kam.data.angle_y / 2)
        kjegle = min(180.0, math.degrees(math.atan(diag)) + 10.0)
    _stro(kjegle, q["tetthet"], q["rekkevidde"])
    g = sc.compositing_node_group
    if g is not None:
        import omgivelser
        n = g.nodes.get("glod")
        if n is not None:                       # terskelen gjelder lysheten etter eksponering
            n.inputs["Threshold"].default_value = omgivelser.GLOD_TERSKEL * 2.0 ** (-vs.exposure)
    skjult = _skjul(kam)
    os.makedirs(os.path.dirname(os.path.abspath(ut)), exist_ok=True)
    r.filepath = ut
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    sc.view_layers[0].use_pass_z = bool(exr)
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    sekunder = round(time.time() - t0, 1)
    rot = os.path.splitext(ut)[0]
    if exr:
        ims = r.image_settings
        ims.media_type = "MULTI_LAYER_IMAGE"          # Blender 5: flerlags EXR er en egen medietype
        ims.file_format = "OPEN_EXR_MULTILAYER"
        ims.color_depth = "32"
        bpy.data.images["Render Result"].save_render(rot + ".exr", scene=sc)
        ims.media_type = "IMAGE"
        ims.file_format = "OPEN_EXR"
        ims.color_depth = "32"
        bpy.data.images["Render Result"].save_render(rot + ".lin.exr", scene=sc)
        ims.file_format = "PNG"
        ims.color_depth = "8"
        ims.color_mode = "RGB"
    for navn in maske or ():
        _maske(sc, navn, f"{rot}-maske-{navn}.png")
    if merk:
        _merk(ut)
    for o in skjult:
        o.hide_render = False
    kam.data.type = for_tilstand["type"]
    kam.rotation_euler = for_tilstand["rot"]
    vs.exposure = for_tilstand["eksponering"]
    r.filepath = for_tilstand["fil"]
    with open(rot + ".json", "w", encoding="utf-8") as f:
        json.dump({"kamera": kam.name, "px": list(px), "kvalitet": kvalitet, "straler": q["straler"], "panorama": bool(panorama),
                   "sekunder": sekunder, "kjerner": os.cpu_count(), "minne_mb": _toppminne_mb(),
                   "scene_bygget": sc.get("mcty_bygget", ""),
                   "soltid": sc.get("mcty_soltid", ""), "merknad": "Illustrasjon"}, f, ensure_ascii=False, indent=1)
    print(f"[render_scene] {kam.name} {px[0]}x{px[1]} {kvalitet}: {sekunder} s -> {ut}", flush=True)
    return sekunder


def _maske(sc, samling, sti):
    """Hvitt der samlingen er synlig fra kameraet, svart ellers. Alt annet rendres som utsparing."""
    from PIL import Image
    s = bpy.data.collections.get(samling)
    if s is None:
        raise SystemExit(f"Fant ikke samlingen {samling!r}")
    med = set(s.all_objects)
    r, c = sc.render, sc.cycles
    endret = []
    for o in sc.objects:
        if o.type in ("MESH", "CURVE") and o not in med and not o.is_holdout:
            o.is_holdout = True
            endret.append(o)
    for_ = dict(straler=c.samples, stoy=c.use_denoising, gj=r.film_transparent, komp=r.use_compositing, fil=r.filepath,
                modus=r.image_settings.color_mode, terskel=c.adaptive_threshold)
    c.samples, c.use_denoising, c.adaptive_threshold = 12, False, 0.1
    r.film_transparent, r.use_compositing = True, False
    r.image_settings.color_mode = "RGBA"
    r.filepath = sti
    bpy.ops.render.render(write_still=True)
    a = Image.open(sti).convert("RGBA").split()[3]
    a.save(sti)
    for o in endret:
        o.is_holdout = False
    c.samples, c.use_denoising, c.adaptive_threshold = for_["straler"], for_["stoy"], for_["terskel"]
    r.film_transparent, r.use_compositing = for_["gj"], for_["komp"]
    r.image_settings.color_mode = for_["modus"]
    r.filepath = for_["fil"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--kamera", action="append", default=[])
    ap.add_argument("--px")
    ap.add_argument("--kvalitet", choices=list(KVALITET), default="full")
    ap.add_argument("--ut")
    ap.add_argument("--panorama", action="store_true")
    ap.add_argument("--maske", action="append", default=[])
    ap.add_argument("--exr", action="store_true")
    ap.add_argument("--straler", type=int)
    ap.add_argument("--eksponering", type=float, default=0.0)
    ap.add_argument("--blend")
    ap.add_argument("--merk", action="store_true", help="brenner «Illustrasjon» inn i bildet")
    ap.add_argument("--soltid", help="annet tidspunkt for solas plass enn scenens, ISO 8601 med tidssone")
    ap.add_argument("--liste", action="store_true")
    a = ap.parse_args()
    sc = apne(a.blend)
    if a.liste:
        print("Kameraer:")
        for n in kameraer():
            o = bpy.data.objects[n]
            egen = f"  (egen soltid {o['mcty_soltid']})" if o.get("mcty_soltid") else ""
            print(f"  {n:34s} {o.get('mcty_navn', '')}{egen}")
        print("Samlinger:")
        for s in sc.collection.children:
            print(f"  {s.name:16s} {len(s.all_objects)} objekter")
        print("Sol:", sc.get("mcty_soltid", ""), "asimut", sc.get("mcty_sol_asimut", ""), "høyde", sc.get("mcty_sol_hoyde", ""))
        return
    if not a.kamera:
        ap.error("oppgi --kamera, eller --liste for å se hvilke som finnes")
    px = tuple(int(v) for v in a.px.lower().split("x")) if a.px else None
    tider = {}
    for navn in a.kamera:
        if len(a.kamera) > 1:
            mappe = a.ut or os.getcwd()
            ut = os.path.join(mappe, navn + (".pano" if a.panorama else "") + ".png")
        else:
            ut = a.ut
        tider[navn] = render(navn, px, a.kvalitet, ut, a.panorama, a.maske, a.exr, a.straler, a.eksponering, a.blend, a.merk, a.soltid)
    print(json.dumps(tider, ensure_ascii=False))


if __name__ == "__main__":
    main()
