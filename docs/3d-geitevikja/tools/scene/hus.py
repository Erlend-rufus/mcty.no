"""Husene, murene og interiøret, med materialer.

Geometrien kommer fra bygg_modell.py, som leser tegningenes mål fra data/geitevikja.modell.json. Ingen mål
endres her. Det som legges til (takbeslag, vannbrett, gardiner, spiler i gjerdet) er illustrasjon og ligger i
samlingen hus-detaljer, innenfor eller noen millimeter utenpå de målte flatene.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector

import bygg_modell
from felles import FRO, Mat, glb_til_blender, nett, samling, srgb

BORD_M = 0.148           # dekkmål på kledningsbordene. Illustrasjon, ikke materialvalg
SPALTE_M = 0.009
KLEDNING_LYS = (203, 176, 138)      # sRGB. Illustrasjon, ikke materialvalg
KLEDNING_MORK = (184, 152, 112)
KLEDNING_GRA = (160, 151, 138)


def husmatrise(mod, bygg_id):
    tb = next(b for b in mod["tomt"]["bygg"] if b["id"] == bygg_id)
    hb = next(b for b in mod["bygg"] if b["id"] == bygg_id)
    o = mod["modellorigo"]
    xr, yr = tb["x_retning"], tb["y_retning"]
    return Matrix(((xr[0], yr[0], 0, tb["origo_utm"][0] - o["utm"][0]),
                   (xr[1], yr[1], 0, tb["origo_utm"][1] - o["utm"][1]),
                   (0, 0, 1, hb["gulv_kote"] - o["kote"]),
                   (0, 0, 0, 1)))


def husflater(mod):
    """Omrisset av hvert hus med takutstikk og terrasse, i modellens akser. Brukes til maskene."""
    t = mod["typologi"]
    L, D, u = t["ytre_mal"]["lengde"] / 1000, t["ytre_mal"]["dybde"] / 1000, t["tak"]["utstikk"] / 1000
    ut = []
    for b in mod["bygg"]:
        M = husmatrise(mod, b["id"])
        hj = [(-u, -t["terrasse"]["dybde"] / 1000 - 0.1), (L + u, -t["terrasse"]["dybde"] / 1000 - 0.1), (L + u, D + u), (-u, D + u)]
        ut.append([tuple((M @ Vector((x, y, 0)))[:2]) for x, y in hj])
    return ut


# ------------------------------------------------------------------ materialer

def mat_kledning(tre=None):
    """Stående trekledning: lys furu eller gran som har begynt å gråne. Bordene deles i husets egne akser, så de
    står loddrett og følger veggen rundt hjørnene. tre: feltet materialer.kledning.tre i modelldataene."""
    tre = tre or {}
    BORD_M, SPALTE_M = tre.get("bordbredde_mm", 148) / 1000.0, tre.get("spalte_mm", 9) / 1000.0
    fs = tre.get("farger_srgb", {})
    KLEDNING_LYS, KLEDNING_MORK, KLEDNING_GRA = (tuple(fs.get(k, s)) for k, s in (("lys", globals()["KLEDNING_LYS"]), ("mork", globals()["KLEDNING_MORK"]), ("graning", globals()["KLEDNING_GRA"])))
    m = Mat("MCTY_kledning")
    ok = m.objektkoord()
    p = m.xyz(ok)
    vt = m.ny("ShaderNodeVectorTransform", vector_type="NORMAL", convert_from="WORLD", convert_to="OBJECT")
    m.kobl(m.geo.outputs["Normal"], vt.inputs[0])
    n = m.xyz(vt.outputs[0])
    langs_y = m.math("GREATER_THAN", m.math("ABSOLUTE", n[0]), 0.5)           # vegg i planet x = konstant
    u = m.bland(langs_y, p[0], p[1], "FLOAT")
    bu = m.math("DIVIDE", u, BORD_M)
    nr = m.math("FLOOR", bu)
    br = m.math("FRACT", bu)
    kant = m.math("MULTIPLY", m.math("MINIMUM", br, m.math("SUBTRACT", 1.0, br)), BORD_M)      # meter til nærmeste bordkant
    spalte = m.math("SUBTRACT", 1.0, m.trapp(SPALTE_M * 0.35, SPALTE_M * 0.9, kant))
    hv = m.ny("ShaderNodeTexWhiteNoise", noise_dimensions="2D")
    m.kobl(m.vek(nr, m.math("ADD", m.math("MULTIPLY", langs_y, 37.0), m.math("FLOOR", m.math("DIVIDE", p[2], 2.86))), 0.0), hv.inputs["Vector"])
    tilf = m.xyz(hv.outputs["Color"])
    # årer: støy strukket langs bordet, forskjøvet per bord
    aarer = m.stoy(m.vek(m.math("MULTIPLY", u, 55.0), m.math("ADD", m.math("MULTIPLY", p[2], 1.6), m.math("MULTIPLY", tilf[0], 50.0)), m.math("MULTIPLY", nr, 3.7)), 1.0, 4.0, 0.6, forvrengning=0.8)
    kvist = m.voronoi(m.vek(m.math("MULTIPLY", u, 22.0), m.math("ADD", m.math("MULTIPLY", p[2], 3.0), m.math("MULTIPLY", tilf[1], 30.0)), nr), 1.0)
    kvist = m.math("MULTIPLY", m.trapp(0.11, 0.05, kvist), m.math("GREATER_THAN", tilf[2], 0.35))
    lys, mork, gra = srgb(*KLEDNING_LYS), srgb(*KLEDNING_MORK), srgb(*KLEDNING_GRA)
    c = m.bland(m.trapp(0.15, 0.85, tilf[0]), lys, mork)
    c = m.bland(m.math("MULTIPLY", m.trapp(0.35, 0.75, aarer), 0.28), c, m.vmath("SCALE", mork, skala=0.78))
    c = m.bland(m.math("MULTIPLY", kvist, 0.55), c, (0.12, 0.06, 0.03, 1.0))
    # gråning: ujevn, sterkest der været tar (mot bakken og i felt), svakere per bord
    vaer = m.stoy(m.vek(m.math("MULTIPLY", u, 0.6), m.math("MULTIPLY", p[2], 0.35), langs_y), 1.0, 3.0, 0.55)
    graa = m.math("ADD", m.math("MULTIPLY", m.trapp(0.3, 0.75, vaer), 0.32), m.math("MULTIPLY", tilf[1], 0.18))
    c = m.bland(graa, c, gra)
    c = m.bland(m.math("MULTIPLY", spalte, 0.9), c, (0.012, 0.01, 0.008, 1.0))
    hoyde = m.math("ADD", m.math("MULTIPLY", m.math("SUBTRACT", 1.0, spalte), 0.006), m.math("MULTIPLY", aarer, 0.0006))
    nrm = m.bump(hoyde, 1.0, 1.0)
    ruhet = m.math("ADD", 0.58, m.math("MULTIPLY", aarer, 0.14))
    pb = m.prinsipiell(c, ruhet, nrm)
    pb.inputs["Specular IOR Level"].default_value = 0.35
    return m.ferdig(pb)


def mat_enkel(navn, farge, ruhet=0.5, metall=0.0, stoy=0.06, bump=0.0, skala=6.0):
    """Ensfarget flate med litt ujevnhet i tone og glans."""
    m = Mat("MCTY_" + navn)
    pos = m.posisjon()
    s = m.stoy(pos, skala, 3.0, 0.6)
    c = m.vmath("SCALE", farge, skala=m.math("ADD", 1.0 - stoy, m.math("MULTIPLY", s, 2 * stoy)))
    r = m.math("ADD", ruhet - 0.05, m.math("MULTIPLY", s, 0.1))
    nrm = m.bump(m.stoy(pos, skala * 9, 2.0, 0.5), bump, 0.002) if bump else None
    return m.ferdig(m.prinsipiell(c, r, nrm, Metallic=metall))


def mat_tekstur(navn, res, flis, tone=1.0, metning=1.0, ovenfra=False, bump=0.0, normalstyrke=1.0, speil=0.5, matt=False):
    """Materiale fra biblioteket, lagt i verdenskoordinater. ovenfra: i grunnplanet. Ellers boksprojeksjon."""
    m = Mat("MCTY_" + navn)
    cyc = os.path.join(res, "materialer", "mcty")
    pos = m.posisjon()
    vek = m.vmath("SCALE", pos, skala=1.0 / flis)
    c = m.tekstur(f"{cyc}/{navn}_farge_2k.jpg", vek, True, not ovenfra)
    r = m.tekstur(f"{cyc}/{navn}_ruhet_2k.jpg", vek, False, not ovenfra)
    stor = m.math("ADD", 0.86, m.math("MULTIPLY", m.stoy(pos, 0.45, 4.0, 0.6), 0.28))
    c = m.vmath("SCALE", m.fsm(c, metning=metning, verdi=tone), skala=stor)
    if ovenfra:
        nrm = m.normal_ovenfra(m.tekstur(f"{cyc}/{navn}_normal_2k.png", vek, False), normalstyrke)
    else:
        nrm = m.bump(m.gra(c), bump, 0.01) if bump else None
    if matt:
        # helt matt flate uten gjenskinn, som strødd takbelegg. Ellers blir taket lyst i motlys
        d = m.ny("ShaderNodeBsdfDiffuse")
        m.kobl(c, d.inputs["Color"])
        d.inputs["Roughness"].default_value = 1.0
        if nrm is not None:
            m.kobl(nrm, d.inputs["Normal"])
        return m.ferdig(d)
    return m.ferdig(m.prinsipiell(c, r, nrm, Specular_IOR_Level=speil))


def mat_betong(navn, res, tone=0.32):
    """Plasstøpt betong i murene: forskalingsbord, renner og lysere og mørkere felt."""
    m = Mat("MCTY_" + navn)
    cyc = os.path.join(res, "materialer", "mcty")
    pos = m.posisjon()
    p = m.xyz(pos)
    vek = m.vmath("SCALE", pos, skala=1.0 / 2.0)
    c = m.tekstur(f"{cyc}/mur_farge_2k.jpg", vek, True, True)
    r = m.tekstur(f"{cyc}/mur_ruhet_2k.jpg", vek, False, True)
    c = m.fsm(c, metning=0.5, verdi=tone / 0.6)                        # teksturen har snitt 0,6, betong i dagen om lag 0,3
    felt = m.math("ADD", 0.82, m.math("MULTIPLY", m.stoy(pos, 0.5, 4.0, 0.6), 0.36))
    renner = m.stoy(m.vmath("MULTIPLY", pos, (2.5, 2.5, 0.12)), 1.0, 3.0, 0.6)
    c = m.vmath("SCALE", c, skala=m.math("MULTIPLY", felt, m.math("SUBTRACT", 1.0, m.math("MULTIPLY", m.trapp(0.5, 0.8, renner), 0.3))))
    bord = m.math("FRACT", m.math("DIVIDE", p[2], 0.15))
    fuge = m.math("SUBTRACT", 1.0, m.trapp(0.0, 0.06, m.math("MINIMUM", bord, m.math("SUBTRACT", 1.0, bord))))
    nrm = m.bump(m.math("ADD", m.math("MULTIPLY", fuge, -0.002), m.math("MULTIPLY", m.gra(c), 0.003)), 0.8, 1.0)
    return m.ferdig(m.prinsipiell(c, r, nrm))


def mat_glass(navn, tone=(0.64, 0.70, 0.68), speil_min=0.13, speil_gang=2.2, ior=1.5):
    """Glass som i arkitekturvisualisering: gjennomsiktig med speiling som øker mot streifende vinkel. Lar lyset
    gå inn i rommene, og gir ikke støy slik ekte lysbrytning gjør."""
    m = Mat("MCTY_" + navn)
    tr = m.ny("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (*tone, 1)
    gl = m.ny("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.0
    gl.inputs["Color"].default_value = (0.95, 0.97, 1.0, 1)
    # Speiling etter Schlick, regnet fra vinkelen alene. Fresnel-noden regner med eta = 1/IOR på baksiden av
    # ruta, og da blir alt utenfor 41,8 grader fra normalen totalrefleksjon: ruta blir et speil på svart.
    # Funnet av 360-agenten. Med Layer Weight er ruta lik fra begge sider.
    lv = m.ny("ShaderNodeLayerWeight")
    lv.inputs["Blend"].default_value = 0.5
    f0 = ((ior - 1.0) / (ior + 1.0)) ** 2
    schlick = m.math("MULTIPLY_ADD", m.math("POWER", lv.outputs["Facing"], 5.0), 1.0 - f0, f0)
    fak = m.math("MAXIMUM", m.math("MULTIPLY", schlick, speil_gang), speil_min, klem=True)
    mx = m.ny("ShaderNodeMixShader")
    m.kobl(fak, mx.inputs[0])
    m.kobl(tr.outputs[0], mx.inputs[1])
    m.kobl(gl.outputs[0], mx.inputs[2])
    return m.ferdig(mx)


def mat_gardin():
    m = Mat("MCTY_gardin")
    pos = m.posisjon()
    c = m.vmath("SCALE", srgb(232, 227, 216), skala=m.math("ADD", 0.9, m.math("MULTIPLY", m.stoy(pos, 3.0, 2.0, 0.5), 0.2)))
    pb = m.prinsipiell(c, 0.85)
    tl = m.ny("ShaderNodeBsdfTranslucent")
    m.kobl(c, tl.inputs["Color"])
    tr = m.ny("ShaderNodeBsdfTransparent")
    a = m.ny("ShaderNodeMixShader")
    a.inputs[0].default_value = 0.45
    m.kobl(pb.outputs[0], a.inputs[1])
    m.kobl(tl.outputs[0], a.inputs[2])
    b = m.ny("ShaderNodeMixShader")
    b.inputs[0].default_value = 0.18
    m.kobl(a.outputs[0], b.inputs[1])
    m.kobl(tr.outputs[0], b.inputs[2])
    return m.ferdig(b)


def mat_parkett():
    m = Mat("MCTY_parkett")
    pos = m.posisjon()
    p = m.xyz(pos)
    bord = m.math("FLOOR", m.math("DIVIDE", m.math("ADD", p[0], m.math("MULTIPLY", p[1], 0.8)), 0.18))
    hv = m.ny("ShaderNodeTexWhiteNoise", noise_dimensions="1D")
    m.kobl(bord, hv.inputs["W"])
    c = m.bland(hv.outputs["Value"], srgb(186, 150, 108), srgb(160, 124, 86))
    aarer = m.stoy(m.vmath("MULTIPLY", pos, (3.0, 40.0, 1.0)), 1.0, 3.0, 0.6)
    c = m.bland(m.math("MULTIPLY", aarer, 0.25), c, srgb(120, 90, 60))
    return m.ferdig(m.prinsipiell(c, 0.35))


def husmaterialer(mod, res):
    toner = {k: v["farge"] for k, v in mod["materialer"].items() if isinstance(v, dict) and "farge" in v}
    lin = lambda k, f=1.0: (*[c ** 2.2 * f for c in toner[k]], 1.0)
    mats = {
        "kledning": mat_kledning(mod["materialer"]["kledning"].get("tre")),
        "mork": mat_enkel("mork", srgb(34, 34, 36), 0.5, stoy=0.08),
        "karm": mat_enkel("karm", srgb(28, 29, 31), 0.38, stoy=0.03),
        "beslag": mat_enkel("beslag", srgb(70, 72, 75), 0.32, metall=1.0, stoy=0.04),
        # mørkt, strødd takbelegg som glinser lite. Tegningene angir ikke farge på taket
        "tak": mat_tekstur("tak", res, 2.0, tone=0.45, ovenfra=True, matt=True),
        "glass": mat_glass("glass"),
        "rekkverk": mat_glass("rekkverk", (0.88, 0.94, 0.92), 0.06, 1.5),
        "sokkel": mat_tekstur("sokkel", res, 2.0, tone=0.36, metning=0.6, bump=0.15),
        "dekke": mat_tekstur("dekke", res, 2.0, tone=0.38, metning=0.7, ovenfra=True),
        "mur": mat_betong("mur", res),
        "gjerde": mat_enkel("gjerde", srgb(40, 40, 42), 0.55, stoy=0.1),
        "innervegg": mat_enkel("innervegg", lin("innervegg", 0.85), 0.6, stoy=0.02),
        "trapp": mat_enkel("trapp", srgb(176, 142, 104), 0.4, stoy=0.05),
        "innredning": mat_enkel("innredning", srgb(226, 224, 218), 0.4, stoy=0.02),
        "mobel": mat_enkel("mobel", srgb(150, 118, 84), 0.5, stoy=0.06),
        "tekstil": mat_enkel("tekstil", srgb(128, 126, 120), 0.9, stoy=0.1, bump=0.3),
        "gulv": mat_parkett(),
        "flis": mat_enkel("flis", srgb(150, 150, 148), 0.3, stoy=0.05),
        "gardin": mat_gardin(),
    }
    return mats


# ------------------------------------------------------------------ geometri

def _boks(x, y, z):
    x0, x1 = sorted(x)
    y0, y1 = sorted(y)
    z0, z1 = sorted(z)
    v = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0], [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], float)
    f = np.array([[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
    return v, f


class Bokser:
    def __init__(self):
        self.v, self.f, self.n = [], [], 0

    def boks(self, x, y, z):
        v, f = _boks(x, y, z)
        self.legg(v, f)

    def legg(self, v, f):
        self.v.append(np.asarray(v, float))
        self.f.append(np.asarray(f) + self.n)
        self.n += len(v)

    def nett(self):
        return np.vstack(self.v), np.vstack(self.f)

    def __bool__(self):
        return bool(self.v)


VEGGER = None


def vegger(t):
    """Veggene i bygg_hus: navn -> (akse, linje, retning ut, gulvnivå). Samme tall som bygg_modell.bygg_hus."""
    h = t["hoyder"]
    L, D = t["ytre_mal"]["lengde"], t["ytre_mal"]["dybde"]
    sor, kropp = t["etasje1"]["blokker"]
    kx0, kx1 = kropp["x"]
    return {
        "sor1": ("y", 0, -1, h["gulv1"]), "vest1": ("x", 0, -1, h["gulv1"]), "ost1": ("x", L, +1, h["gulv1"]),
        "kropp_vest1": ("x", kx0, -1, h["gulv1"]), "kropp_ost1": ("x", kx1, +1, h["gulv1"]), "nord1": ("y", D, +1, h["gulv1"]),
        "sor2": ("y", 0, -1, h["gulv2"]), "nord2": ("y", D, +1, h["gulv2"]), "vest2": ("x", 0, -1, h["gulv2"]), "ost2": ("x", L, +1, h["gulv2"]),
    }


def detaljer(t, rng):
    """Takbeslag, vannbrett og gardiner i husets lokale akser (millimeter). Illustrasjon."""
    h = t["hoyder"]
    L, D, u = t["ytre_mal"]["lengde"], t["ytre_mal"]["dybde"], t["tak"]["utstikk"]
    kl, tyk = t["vegg"]["kledning_utenfor_mallinje"], t["vegg"]["tykkelse_innover"]
    beslag, gardiner = Bokser(), {"e1": Bokser(), "e2": Bokser()}
    # takbeslag: list på toppen av gesimsen hele veien rundt, med dryppkant
    zt = h["topp_gesims"]
    for (x, y) in (((-u - 10, L + u + 10), (-u - 10, -u + 130)), ((-u - 10, L + u + 10), (D + u - 130, D + u + 10)),
                   ((-u - 10, -u + 130), (-u + 130, D + u - 130)), ((L + u - 130, L + u + 10), (-u + 130, D + u - 130))):
        beslag.boks(x, y, (zt, zt + 4))
    for (x, y) in (((-u - 10, L + u + 10), (-u - 10, -u - 2)), ((-u - 10, L + u + 10), (D + u + 2, D + u + 10)),
                   ((-u - 10, -u - 2), (-u - 2, D + u + 2)), ((L + u + 2, L + u + 10), (-u - 2, D + u + 2))):
        beslag.boks(x, y, (zt - 45, zt + 4))
    vg = vegger(t)
    for o in t["apninger"]:
        akse, linje, ut, gulv = vg[o["vegg"]]
        gardin = gardiner["e2" if o["vegg"].endswith("2") else "e1"]
        lo, hi = o["senter"] - o["b"] / 2, o["senter"] + o["b"] / 2
        bunn, topp = o["bryst"], o["bryst"] + o["h"]
        ytre, indre = linje + ut * kl, linje - ut * tyk

        def b(samler, langs, dybde, z):
            if akse == "x":
                samler.boks(dybde, langs, z)
            else:
                samler.boks(langs, dybde, z)

        if o["type"] == "vindu" and bunn - gulv > 300:
            b(beslag, (lo - 12, hi + 12), (ytre - ut * 45, ytre + ut * 22), (bunn - 16, bunn + 4))
        if o["type"] == "dor" or rng.random() > 0.72:
            continue
        # gardiner: to felt i lett stoff, trukket til hver side, 70 mm innenfor veggen
        dyp = indre - ut * 70
        z0 = gulv + 15 if bunn - gulv < 400 else bunn - 140
        z1 = topp + 70
        andel = rng.uniform(0.14, 0.24)
        for a0, a1 in ((lo - 40, lo + o["b"] * andel), (hi - o["b"] * andel, hi + 40)):
            s = np.arange(a0, a1 + 1, 14.0)
            fase = rng.uniform(0, 6.28)
            bolge = 20 * np.sin(2 * np.pi * s / rng.uniform(75, 100) + fase) + 6 * np.sin(2 * np.pi * s / 31 + fase)
            dd = dyp - ut * (25 + bolge)
            if akse == "x":
                bunnpkt = np.column_stack([dd, s, np.full(len(s), z0)])
            else:
                bunnpkt = np.column_stack([s, dd, np.full(len(s), z0)])
            topppkt = bunnpkt.copy()
            topppkt[:, 2] = z1
            n = len(s)
            f = np.array([[i, i + 1, n + i + 1, n + i] for i in range(n - 1)])
            gardin.legg(np.vstack([bunnpkt, topppkt]), f)
    return {"beslag": beslag, "gardin-e1": gardiner["e1"], "gardin-e2": gardiner["e2"]}


def _innside(o, t, materiale):
    """Ytterveggene er massive i modellen, med kledning på alle sider. Flatene som vender inn mot rommene
    (i planet veggtykkelsen innenfor mållinjen) får innerveggens farge, så rommene ikke er kledd med utvendig panel."""
    me = o.data
    n = len(me.polygons)
    if not n:
        return 0
    nrm, sen = np.zeros(n * 3), np.zeros(n * 3)
    me.polygons.foreach_get("normal", nrm)
    me.polygons.foreach_get("center", sen)
    nrm, sen = nrm.reshape(-1, 3), sen.reshape(-1, 3) * 1000.0            # millimeter i husets akser
    tyk = t["vegg"]["tykkelse_innover"]
    inne = np.zeros(n, bool)
    for akse, linje, ut, _gulv in vegger(t).values():
        i = 0 if akse == "x" else 1
        inne |= (nrm[:, i] * -ut > 0.9) & (np.abs(sen[:, i] - (linje - ut * tyk)) < 3.0)
    if inne.any():
        me.materials.append(materiale)
        me.polygons.foreach_set("material_index", inne.astype(np.int32))
        me.update()
    return int(inne.sum())


def bygg_hus(mod, mats):
    """Lager husene som objekter med egne akser. Returnerer objektene."""
    hus_s = samling("hus")
    det_s = samling("hus-detaljer", hus_s)
    t = mod["typologi"]
    deler = bygg_modell.bygg_hus(t, bygg_modell.trappehull(mod)).nett_gruppert()
    rng = np.random.default_rng(FRO + 1)
    det = detaljer(t, rng)
    ut = []
    for b in mod["bygg"]:
        s = samling(b["id"], hus_s)
        M = husmatrise(mod, b["id"])
        for (grp, mat, kilde), (v, f) in deler.items():
            navn = f"{b['id']}__{grp}__{mat}__{kilde}"
            m = mats[mat]
            if mat == "mork" and kilde == "apninger":
                m = mats["karm"]
            o = nett(navn, v / 1000.0, f, s, [m], matrise=M)
            if grp == "tak" and kilde == "tak":
                # oversiden av gesimskassen er takflaten
                o.data.materials.append(mats["tak"])
                nz = np.zeros(len(o.data.polygons) * 3)
                o.data.polygons.foreach_get("normal", nz)
                o.data.polygons.foreach_set("material_index", (nz.reshape(-1, 3)[:, 2] > 0.9).astype(np.int32))
            if mat == "kledning":
                _innside(o, t, mats["innervegg"])
            o["mcty_gruppe"], o["mcty_del"], o["mcty_bygg"] = grp, kilde, b["id"]
            ut.append(o)
        for navn_d, grp, bokser in (("beslag", "tak", det["beslag"]), ("gardin", "e1", det["gardin-e1"]), ("gardin", "e2", det["gardin-e2"])):
            if not bokser:
                continue
            v, f = bokser.nett()
            o = nett(f"{b['id']}__{grp}__{navn_d}__detalj", v / 1000.0, f, det_s, [mats[navn_d]], glatt=(navn_d == "gardin"), matrise=M)
            o["mcty_gruppe"], o["mcty_del"], o["mcty_bygg"], o["mcty_illustrasjon"] = grp, navn_d, b["id"], True
            ut.append(o)
    return ut


def bygg_murer(mod, mats):
    """Støttemurene fra bygg_modell, og gjerdet oppå dem som spiler (A30-03 viser spilegjerde)."""
    s = samling("murer", samling("hus"))
    d = bygg_modell.Deler()
    bygg_modell.murer(mod, d)
    ut = []
    for (_, mat, kilde), (v, f) in d.nett_gruppert().items():
        if mat != "mur":
            continue
        o = nett(f"murer__ute__{mat}__{kilde}", glb_til_blender(v), f, s, [mats["mur"]])
        o["mcty_gruppe"], o["mcty_del"] = "ute", kilde
        ut.append(o)
    mm = mod["murer"]
    gj = mm["gjerde_hoyde"] / 1000.0
    ox, oy, k0 = *mod["modellorigo"]["utm"], mod["modellorigo"]["kote"]
    spiler = Bokser()
    SPILE, CC, TYK = 0.045, 0.09, 0.02
    for kj in mod["tomt"]["murlinjer"]:
        spes = mm[kj["kjede"]]
        pkt, st = np.array(kj["punkter"]), np.array(kj["stasjon_m"])
        topp = spes["topp_kote"] - k0
        ss = np.arange(CC / 2, st[-1], CC)
        ee, nn = np.interp(ss, st, pkt[:, 0]) - ox, np.interp(ss, st, pkt[:, 1]) - oy
        de, dn = np.gradient(ee), np.gradient(nn)
        lg = np.hypot(de, dn)
        tx, ty = de / lg, dn / lg
        for x, y, ax, ay in zip(ee, nn, tx, ty):
            nx, ny = -ay, ax
            hj = []
            for sa, sn in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                hj.append((x + sa * SPILE / 2 * ax + sn * TYK / 2 * nx, y + sa * SPILE / 2 * ay + sn * TYK / 2 * ny))
            v = np.array([[*p, topp + 0.03] for p in hj] + [[*p, topp + gj] for p in hj])
            f = np.array([[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
            spiler.legg(v, f)
        # to liggende lekter bak spilene
        s2 = np.unique(np.concatenate([np.arange(0, st[-1], 0.5), st]))
        e2, n2 = np.interp(s2, st, pkt[:, 0]) - ox, np.interp(s2, st, pkt[:, 1]) - oy
        d2 = np.gradient(np.column_stack([e2, n2]), axis=0)
        d2 /= np.linalg.norm(d2, axis=1)[:, None]
        nrm = np.column_stack([-d2[:, 1], d2[:, 0]])
        for z0 in (topp + 0.12, topp + gj - 0.16):
            for i in range(len(s2) - 1):
                hj = []
                for j in (i, i + 1):
                    for sn in (-0.5, 0.5):
                        hj.append((e2[j] + (sn * 0.02 + 0.02) * nrm[j, 0], n2[j] + (sn * 0.02 + 0.02) * nrm[j, 1]))
                a, b_, c, d_ = hj
                v = np.array([[*a, z0], [*b_, z0], [*d_, z0], [*c, z0], [*a, z0 + 0.045], [*b_, z0 + 0.045], [*d_, z0 + 0.045], [*c, z0 + 0.045]])
                spiler.legg(v, np.array([[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]))
    v, f = spiler.nett()
    o = nett("murer__ute__mork__gjerde", v, f, s, [mats["gjerde"]])
    o["mcty_gruppe"], o["mcty_del"] = "ute", "gjerde"
    ut.append(o)
    return ut


def bygg_interior(mod, mats):
    """Innervegger, gulv, trapp og møbler fra bygg_modell.interior_deler. Illustrasjon av planløsningen."""
    s = samling("interior")
    deler, _ = bygg_modell.interior_deler(mod)
    romtype = {f"rom-{r['id']}": r["type"] for e in mod["interior"]["etasjer"] for r in e["rom"]}
    ut = []
    for navn, (v, f, mat) in deler.items():
        if mat.startswith("rom-"):
            m = {"ute": mats["dekke"], "vatrom": mats["flis"], "bod": mats["flis"]}.get(romtype.get(mat), mats["gulv"])
        else:
            m = mats.get(mat, mats["innervegg"])
        o = nett(navn, glb_til_blender(v), np.asarray(f), s, [m])
        d = navn.split("__")
        o["mcty_gruppe"], o["mcty_del"], o["mcty_bygg"] = d[1], d[3], d[0]
        ut.append(o)
    return ut
