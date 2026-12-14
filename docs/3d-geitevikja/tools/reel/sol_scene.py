"""Det sol-opptaket trenger i scenen (FASE-I2): kameraet, og himmel og sollys for hvert tidspunkt.

Brukes av bygg_sol.py og rendre_sol.py. Må kjøres i Blender, med tools/scene på søkestien.

Sola flyttes med omgivelser.flytt_sol(), som i resten av prosjektet. Det som følger av solas plass
(sollampas styrke og farge, solskiva og disfargene) måles av omgivelser.mal_himmel() med to små
renderinger i en egen scene. Det gjøres én gang per tidspunkt på forhånd (mal_dagen) og lagres, så selve
opptaket bare setter ferdige tall mellom bildene og Cycles får beholde scenen i minnet.
"""
import json
import math

import bpy
from mathutils import Vector

import tidslinje_sol as tls

NAVN = "reel.kamera-sol"
EGENSKAP = "mcty_reel_sol"


def kamera(sted=None, maal=None, vinkel=None):
    """Lager (eller flytter) det faste kameraet til sol-opptaket."""
    s, m, v = tls.kamera_sol()
    sted, maal, vinkel = sted or s, maal or m, vinkel or v
    o = bpy.data.objects.get(NAVN)
    if o is None:
        d = bpy.data.cameras.new(NAVN)
        o = bpy.data.objects.new(NAVN, d)
        bpy.data.collections["kameraer"].objects.link(o)
    d = o.data
    d.sensor_fit = "VERTICAL"
    d.angle_y = math.radians(vinkel)
    d.clip_start, d.clip_end = 0.1, 60000.0
    o.location = sted
    o.rotation_euler = (Vector(maal) - Vector(sted)).to_track_quat("-Z", "Y").to_euler()
    o["mcty_kilde"], o["mcty_opptak"] = "reel", "sol"
    return o


def _soldict(k):
    s = tls.soltid(k)
    # scenen har y mot rutenettets nord, så her brukes asimut dreid med meridiankonvergensen
    return {"tidspunkt": tls.soltid_iso(k), "asimut": s["asimut_rutenett"], "hoyde": s["hoyde"]}


def mal_dagen(sc, bilder):
    """Flytter sola til hvert tidspunkt, måler himmelen og returnerer tallene. Sola settes tilbake etterpå."""
    import omgivelser
    for_sol = {"tidspunkt": sc["mcty_soltid"], "asimut": float(sc["mcty_sol_asimut"]), "hoyde": float(sc["mcty_sol_hoyde"])}
    lo, so = bpy.data.objects["sollys"], bpy.data.objects["solskive"]
    em = so.data.materials[0].node_tree.nodes["skive"]
    ut = {}
    for k in bilder:
        omgivelser.flytt_sol(sc, _soldict(k))
        omgivelser.mal_himmel(sc)
        ut[str(k)] = {
            "klokke": tls.soltid(k)["klokke"],
            "lampe": [round(float(lo.data.energy), 5)] + [round(float(v), 5) for v in lo.data.color] + [bool(lo.hide_render)],
            "skive": [round(float(em.inputs["Strength"].default_value), 3)] + [round(float(v), 5) for v in em.inputs["Color"].default_value[:3]] + [bool(so.hide_render)],
            "horisont": [round(float(v), 5) for v in sc["mcty_horisont"]],
            "sollys": [round(float(v), 5) for v in sc["mcty_sollys"]],
        }
    omgivelser.flytt_sol(sc, for_sol)
    omgivelser.mal_himmel(sc)
    return ut


def lagre(sc, maalt):
    sc[EGENSKAP] = json.dumps({"dato": tls.DATO, "fra": tls.SOL_FRA, "til": tls.SOL_TIL, "antall": tls.SOL_TIDER, "bilder": maalt})


def les(sc):
    t = sc.get(EGENSKAP)
    if not t:
        return {}
    d = json.loads(t)
    if (d["dato"], d["fra"], d["til"], d["antall"]) != (tls.DATO, tls.SOL_FRA, tls.SOL_TIL, tls.SOL_TIDER):
        raise SystemExit("scenen er bygget for en annen dag enn tidslinje_sol.py. Kjør bygg_sol.py på nytt")
    return d["bilder"]


def sett(sc, k, maalt):
    """Stiller sola, himmelen, sollyset og disen til tidspunkt k (0 til SOL_TIDER - 1). Ingen rendering."""
    import omgivelser
    m = maalt[str(k)]
    omgivelser.flytt_sol(sc, _soldict(k))
    lo, so = bpy.data.objects["sollys"], bpy.data.objects["solskive"]
    lo.data.energy, lo.data.color, lo.hide_render = m["lampe"][0], m["lampe"][1:4], m["lampe"][4]
    em = so.data.materials[0].node_tree.nodes["skive"]
    em.inputs["Strength"].default_value = m["skive"][0]
    em.inputs["Color"].default_value = (*m["skive"][1:4], 1.0)
    so.hide_render = m["skive"][4]
    sc["mcty_horisont"], sc["mcty_sollys"] = m["horisont"], m["sollys"]
    omgivelser.still_dis(sc)
    return tls.soltid(k)
