#!/usr/bin/env python3
"""Fase F, interiører: bytter møbelklossene i scenen mot møbler, innredning, lamper og materialer.

Leser geitevikja-v5.blend, lagrer geitevikja-v6-inne.blend. Den gamle filen endres ikke.

    python3 docs/3d-geitevikja/tools/scene/interior_f.py [--inn ...v5.blend] [--ut ...v6-inne.blend]

Plassering og grunnflate følger seksjonen "mobler" i data/geitevikja.modell.json (lest av symbolene
på A20-02 og A20-03). Høyder, stoler, sanitærutstyr, lamper, tepper og pynt står ikke på tegningene
og er illustrasjon. Ingenting her er en leveransebeskrivelse eller et materialvalg.

Alt bygges én gang for bolig A i husets lokale akser (meter) i samlingene F-e1 og F-e2. Bolig B er
den samme samlingen speilet om skilleveggen, og hus-ovre er de samme to en gang til.

Modeller og teksturer fra Poly Haven (CC0) hentes med hent_interior.py. Resten er laget her.
"""
import argparse
import math
import os
import sys

HER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HER)
sys.path.insert(0, os.path.dirname(HER))

import bpy
import numpy as np
from mathutils import Matrix, Vector

import felles
from felles import Mat, nett, srgb
from hus import husmatrise

RES = "/home/user/mcty-ressurser"
G2 = 2.886 + 0.005          # gulv 2. etasje, romflaten ligger 5 mm over dekket
G1 = 0.005
TAK2 = 2.886 + 2.700
TAK1 = 2.414
VARM = (1.0, 0.72, 0.45)    # lampelys, omtrent 2700 K


# ------------------------------------------------------------------ materialer

def tx(tid, kart):
    return f"{RES}/materialer/{tid}/{tid}_{kart}_2k.jpg"


def m_tekstur(navn, tid, flis, tone=1.0, metning=1.0, boks=True, bump=0.0, ruhet=None, mot=None, **inn):
    """Poly Haven-tekstur lagt i objektets egne akser (meter). mot=(andel, farge): toner mot en farge."""
    m = Mat("MCTY_F_" + navn)
    vek = m.vmath("SCALE", m.objektkoord(), skala=1.0 / flis)
    c = m.fsm(m.tekstur(tx(tid, "diff"), vek, True, boks), metning=metning, verdi=tone)
    if mot:
        c = m.bland(mot[0], c, mot[1])
    r = m.tekstur(tx(tid, "rough"), vek, False, boks) if ruhet is None else ruhet
    nrm = m.bump(m.gra(m.tekstur(tx(tid, "diff"), vek, True, boks)), bump, 0.002) if bump else None
    return m.ferdig(m.prinsipiell(c, r, nrm, **inn))


def m_farge(navn, farge, ruhet=0.5, stoy=0.0, **inn):
    m = Mat("MCTY_F_" + navn)
    c = farge
    if stoy:
        s = m.stoy(m.objektkoord(), 140.0, 2.0, 0.6)
        c = m.vmath("SCALE", farge, skala=m.math("ADD", 1.0 - stoy, m.math("MULTIPLY", s, 2 * stoy)))
    return m.ferdig(m.prinsipiell(c, ruhet, None, **inn))


def m_skjerm(navn, farge):
    """Lampeskjerm i stoff: slipper lyset gjennom."""
    m = Mat("MCTY_F_" + navn)
    pb = m.prinsipiell(farge, 0.9)
    tl = m.ny("ShaderNodeBsdfTranslucent")
    m.sett(tl.inputs["Color"], farge)
    a = m.ny("ShaderNodeMixShader")
    a.inputs[0].default_value = 0.6
    m.kobl(pb.outputs[0], a.inputs[1])
    m.kobl(tl.outputs[0], a.inputs[2])
    return m.ferdig(a)


def materialer():
    M = {}
    M["gulv"] = m_tekstur("gulv", "laminate_floor_03", 2.08, tone=1.12, metning=0.62, boks=False, bump=0.04,
                          mot=(0.16, srgb(205, 190, 165)))
    M["eik"] = m_tekstur("eik", "oak_veneer_01", 1.3, tone=0.95, metning=0.7, bump=0.03)
    M["sofa"] = m_tekstur("sofa", "poly_wool_herringbone", 0.33, tone=1.45, metning=0.5, bump=0.5,
                          mot=(0.35, srgb(196, 188, 172)), Sheen_Weight=0.35)
    M["teppe"] = m_tekstur("teppe", "poly_wool_herringbone", 0.9, tone=1.7, metning=0.3, bump=0.8,
                           mot=(0.45, srgb(214, 205, 188)), Sheen_Weight=0.3)
    M["pute"] = m_tekstur("pute", "rough_linen", 0.4, tone=0.9, metning=0.25, bump=0.4,
                          mot=(0.6, srgb(150, 124, 96)), Sheen_Weight=0.3)
    M["pute2"] = m_tekstur("pute2", "rough_linen", 0.4, tone=0.8, metning=0.35, bump=0.4,
                           mot=(0.55, srgb(92, 108, 104)), Sheen_Weight=0.3)
    M["dyne"] = m_tekstur("dyne", "cotton_jersey", 0.4, tone=1.25, metning=0.2, bump=0.25,
                          mot=(0.6, srgb(236, 232, 224)), Sheen_Weight=0.2)
    M["laken"] = m_tekstur("laken", "cotton_jersey", 0.4, tone=1.1, metning=0.2, bump=0.2,
                           mot=(0.6, srgb(214, 208, 196)))
    M["pledd"] = m_tekstur("pledd", "knitted_fleece", 0.35, tone=1.1, metning=0.5, bump=0.8,
                           mot=(0.35, srgb(150, 132, 110)), Sheen_Weight=0.5)
    M["handkle"] = m_tekstur("handkle", "waffle_pique_cotton", 0.25, tone=1.0, metning=0.0, bump=0.8,
                             mot=(0.55, srgb(186, 190, 186)), Sheen_Weight=0.3)
    M["flisgulv"] = m_tekstur("flisgulv", "marble_01", 1.5, tone=0.75, metning=0.35, boks=False, bump=0.05)
    M["flisvegg"] = m_tekstur("flisvegg", "marble_01", 1.5, tone=1.05, metning=0.25, bump=0.05)
    M["front"] = m_farge("front", srgb(172, 168, 156), 0.42, stoy=0.015)
    M["hvit"] = m_farge("hvit", srgb(232, 230, 224), 0.45, stoy=0.01)
    M["plate"] = m_farge("benkeplate", srgb(226, 223, 215), 0.22, stoy=0.05)
    M["sokkel"] = m_farge("sokkel", srgb(40, 40, 40), 0.5)
    M["svart"] = m_farge("svart", srgb(22, 22, 23), 0.35, Metallic=1.0)
    M["svartglass"] = m_farge("svartglass", srgb(8, 8, 9), 0.04)
    M["stal"] = m_farge("stal", srgb(190, 190, 188), 0.25, Metallic=1.0)
    M["porselen"] = m_farge("porselen", srgb(240, 240, 238), 0.08)
    M["speil"] = m_farge("speil", srgb(235, 238, 238), 0.02, Metallic=1.0)
    M["list"] = m_farge("list", srgb(236, 234, 228), 0.4)
    M["skjerm"] = m_skjerm("skjerm", srgb(232, 222, 204))
    M["glod"] = m_farge("glod", srgb(255, 240, 215), 0.5, Emission_Color=(1.0, 0.78, 0.52, 1.0), Emission_Strength=14.0)
    M["bok1"] = m_farge("bok1", srgb(196, 188, 170), 0.6)
    M["bok2"] = m_farge("bok2", srgb(70, 84, 84), 0.6)
    M["glass"] = bpy.data.materials["MCTY_rekkverk"]
    return M


# ------------------------------------------------------------------ geometri

KUBE_F = np.array([[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])


def kube(dx, dy, dz):
    h = np.array([dx, dy, dz]) / 2
    v = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]]) * h
    return v, KUBE_F


class Bygger:
    """Lager deler i husets lokale akser. Mål inn i millimeter, z regnet fra gulvet i etasjen (self.g)."""

    bibliotek = {}          # modellene leses én gang og deles mellom etasjene

    def __init__(self, saml, g, mats):
        self.s, self.g, self.M = saml, g, mats
        self.T = Matrix.Identity(4)
        self.n = 0

    def _obj(self, navn, v, f, mat, senter, glatt=False, rot=(0, 0, 0)):
        self.n += 1
        o = nett(f"F.{navn}.{self.n:03d}", v, f, self.s, [self.M[mat] if isinstance(mat, str) else mat], glatt)
        lok = Matrix.Translation(Vector(senter)) @ Matrix.Rotation(math.radians(rot[2]), 4, "Z") \
            @ Matrix.Rotation(math.radians(rot[1]), 4, "Y") @ Matrix.Rotation(math.radians(rot[0]), 4, "X")
        o.matrix_world = self.T @ lok
        return o

    def boks(self, navn, x, y, z, mat, fas=1.5, rot=(0, 0, 0)):
        d = [(x[1] - x[0]) / 1000, (y[1] - y[0]) / 1000, (z[1] - z[0]) / 1000]
        c = ((x[0] + x[1]) / 2000, (y[0] + y[1]) / 2000, self.g + (z[0] + z[1]) / 2000)
        o = self._obj(navn, *kube(*d), mat, c, rot=rot)
        if fas and min(d) > fas / 400:
            m = o.modifiers.new("fas", "BEVEL")
            m.width, m.segments, m.limit_method = fas / 1000, 2, "ANGLE"
        return o

    def myk(self, navn, x, y, z, mat, r=35, sub=2, rynk=0.0, rot=(0, 0, 0), skala=0.3):
        d = [(x[1] - x[0]) / 1000, (y[1] - y[0]) / 1000, (z[1] - z[0]) / 1000]
        c = ((x[0] + x[1]) / 2000, (y[0] + y[1]) / 2000, self.g + (z[0] + z[1]) / 2000)
        o = self._obj(navn, *kube(*d), mat, c, True, rot)
        m = o.modifiers.new("fas", "BEVEL")
        m.width, m.segments = min(r / 1000, min(d) * 0.45), 3
        m = o.modifiers.new("myk", "SUBSURF")
        m.levels = m.render_levels = sub
        if rynk:
            t = bpy.data.textures.new("F-rynk", "CLOUDS")
            t.noise_scale = skala
            m = o.modifiers.new("rynk", "DISPLACE")
            m.texture, m.strength, m.mid_level, m.texture_coords = t, rynk / 1000, 0.5, "LOCAL"
        return o

    def dreid(self, navn, cx, cy, profil, mat, n=40, z0=0.0, rot=(0, 0, 0)):
        """Dreid form om en loddrett akse. profil: [(radius, z)] i millimeter nedenfra og opp, z fra z0."""
        p = np.array(profil, float) / 1000
        a = np.linspace(0, 2 * np.pi, n, endpoint=False)
        v = np.concatenate([np.column_stack([max(r, 0.0004) * np.cos(a), max(r, 0.0004) * np.sin(a), np.full(n, z)]) for r, z in p])
        f = []
        for i in range(len(p) - 1):
            for j in range(n):
                k = (j + 1) % n
                f.append([i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j])
        return self._obj(navn, v, np.array(f), mat, (cx / 1000, cy / 1000, self.g + z0 / 1000), True, rot)

    def syl(self, navn, cx, cy, r, z, mat, n=24, rot=(0, 0, 0)):
        return self.dreid(navn, cx, cy, [(0, 0), (r, 0), (r, z[1] - z[0]), (0, z[1] - z[0])], mat, n, z[0], rot)

    def ror(self, navn, a, b, r, mat, n=12):
        """Rett rør mellom to punkter (mm, z fra etasjegulvet)."""
        a, b = Vector(a) / 1000, Vector(b) / 1000
        lengde = (b - a).length
        ang = np.linspace(0, 2 * np.pi, n, endpoint=False)
        ring = np.column_stack([r / 1000 * np.cos(ang), r / 1000 * np.sin(ang)])
        v = np.concatenate([np.column_stack([ring, np.zeros(n)]), np.column_stack([ring, np.full(n, lengde)])])
        f = [[j, (j + 1) % n, n + (j + 1) % n, n + j] for j in range(n)]
        self.n += 1
        o = nett(f"F.{navn}.{self.n:03d}", v, np.array(f), self.s, [self.M[mat]], True)
        q = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
        o.matrix_world = self.T @ Matrix.Translation(a + Vector((0, 0, self.g))) @ q
        return o

    # -------------------------------------------------------------- modeller fra Poly Haven
    def _les(self, mid):
        if mid not in self.bibliotek:
            for_ = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=f"{RES}/modeller/{mid}/{mid}.gltf")
            bpy.context.view_layer.update()
            deler = []
            for o in set(bpy.data.objects) - for_:
                if o.type == "MESH":
                    deler.append((o.data, o.matrix_world.copy()))
            for o in set(bpy.data.objects) - for_:
                bpy.data.objects.remove(o)
            self.bibliotek[mid] = deler
        return self.bibliotek[mid]

    def sett(self, mid, x, y, z=0.0, rz=0.0, s=1.0, rx=0.0):
        ut = []
        lok = Matrix.Translation((x / 1000, y / 1000, self.g + z / 1000)) @ Matrix.Rotation(math.radians(rz), 4, "Z") \
            @ Matrix.Rotation(math.radians(rx), 4, "X") @ Matrix.Scale(s, 4)
        for data, mw in self._les(mid):
            self.n += 1
            o = bpy.data.objects.new(f"F.{mid}.{self.n:03d}", data)
            self.s.objects.link(o)
            o.matrix_world = self.T @ lok @ mw
            o["mcty_kilde"] = f"polyhaven.com/a/{mid} (CC0)"
            ut.append(o)
        return ut

    # -------------------------------------------------------------- lys
    def punktlys(self, navn, x, y, z, watt, radius=0.04, farge=VARM):
        d = bpy.data.lights.new("F." + navn, "POINT")
        d.energy, d.color, d.shadow_soft_size = watt, farge, radius
        o = bpy.data.objects.new("F." + navn, d)
        self.s.objects.link(o)
        o.matrix_world = self.T @ Matrix.Translation((x / 1000, y / 1000, self.g + z / 1000))
        o["mcty_lampe"] = True
        return o

    def downlight(self, x, y, tak, watt=18.0):
        """Innfelt lampe i himlingen: lysende skive og en spot rett ned."""
        self.syl("downlight", x, y, 38, (tak - 3, tak - 1), "glod", 20)
        self.dreid("downlight-ring", x, y, [(38, -4), (52, -4), (52, -1), (38, -1)], "hvit", 24, tak)
        d = bpy.data.lights.new("F.spot", "SPOT")
        d.energy, d.color, d.shadow_soft_size = watt, VARM, 0.03
        d.spot_size, d.spot_blend = math.radians(105), 0.7
        o = bpy.data.objects.new("F.spot", d)
        self.s.objects.link(o)
        o.matrix_world = self.T @ Matrix.Translation((x / 1000, y / 1000, self.g + (tak - 8) / 1000))
        o["mcty_lampe"] = True
        return o


# ------------------------------------------------------------------ kledning langs romvegger (lister, fliser)

def _areal(p):
    return 0.5 * sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))


def veggkledning(b, navn, poly, z, t, mat, hull):
    """Tynn plate innenfor hver vegg i et rom. hull: [(x0, y0, x1, y1, z0, z1)] i mm, åpninger som skal stå åpne."""
    inn = 1.0 if _areal(poly) > 0 else -1.0
    for i in range(len(poly)):
        p, q = np.array(poly[i], float), np.array(poly[(i + 1) % len(poly)], float)
        L = float(np.linalg.norm(q - p))
        if L < 60:
            continue
        d = (q - p) / L
        nrm = np.array([-d[1], d[0]]) * inn
        kutt = []
        for hx0, hy0, hx1, hy1, hz0, hz1 in hull:
            hj = [np.array(c, float) for c in ((hx0, hy0), (hx1, hy0), (hx1, hy1), (hx0, hy1))]
            s = [float((c - p) @ d) for c in hj]
            av = [float((c - p) @ nrm) for c in hj]
            if min(av) > 60 or max(av) < -420:          # åpningen ligger ikke i denne veggen
                continue
            s0, s1 = max(0.0, min(s)), min(L, max(s))
            if s1 - s0 > 80 and hz1 > z[0] and hz0 < z[1]:
                kutt.append((s0, s1, max(hz0, z[0]), min(hz1, z[1])))
        grenser = sorted({0.0, L, *[k[0] for k in kutt], *[k[1] for k in kutt]})
        for s0, s1 in zip(grenser[:-1], grenser[1:]):
            if s1 - s0 < 5:
                continue
            sperret = sorted((k[2], k[3]) for k in kutt if k[0] <= s0 + 1 and k[1] >= s1 - 1)
            zz, felt = z[0], []
            for a, c in sperret:
                if a > zz + 5:
                    felt.append((zz, a))
                zz = max(zz, c)
            if z[1] > zz + 5:
                felt.append((zz, z[1]))
            for a, c in felt:
                mid = p + d * (s0 + s1) / 2 + nrm * t / 2
                vinkel = math.degrees(math.atan2(d[1], d[0]))
                o = b._obj(navn, *kube((s1 - s0) / 1000, t / 1000, (c - a) / 1000), mat,
                           (mid[0] / 1000, mid[1] / 1000, b.g + (a + c) / 2000), rot=(0, 0, vinkel))
                if t > 6:
                    m = o.modifiers.new("fas", "BEVEL")
                    m.width, m.segments, m.limit_method = 0.002, 2, "ANGLE"


def apninger(mod, etasje):
    """Dører og vinduer som bokser (x0, y0, x1, y1, z0, z1) i mm, z fra gulvet i etasjen. Bare bolig A sin side."""
    e = next(x for x in mod["interior"]["etasjer"] if x["id"] == etasje)
    D = mod["typologi"]["ytre_mal"]["dybde"]
    ut = []
    for dor in e["dorer"]:
        xs, ys = [p[0] for p in dor], [p[1] for p in dor]
        ut.append((min(xs), min(ys), max(xs), max(ys), 0, mod["interior"]["dor_hoyde"]))
    nr = "1" if etasje == "e1" else "2"
    for a in mod["typologi"]["apninger"]:
        v, c, w = a["vegg"], a["senter"], a["b"] / 2
        z0 = a["bryst"] - e["gulv"]
        if v == "sor" + nr:
            ut.append((c - w, -100, c + w, 260, z0, z0 + a["h"]))
        elif v == "nord" + nr:
            ut.append((c - w, D - 260, c + w, D + 100, z0, z0 + a["h"]))
        elif v == "vest" + nr:
            ut.append((-100, c - w, 260, c + w, z0, z0 + a["h"]))
        elif v == "kropp_vest" + nr:
            ut.append((2950, c - w, 3300, c + w, z0, z0 + a["h"]))
    return ut


# ------------------------------------------------------------------ innredning

def skap(b, navn, x, y, h, front, kolonner=1, rader=(), mat="front", z0=100, grep=True, dybde_inn=0):
    """Skap med sokkel, kropp og fronter. front: '+x', '-x', '+y' eller '-y'. rader: delinger i høyden (mm)."""
    langs_x = front[1] == "y"
    fortegn = 1 if front[0] == "+" else -1
    b.boks(navn + "-sokkel", (x[0] + 40, x[1] - 40) if not langs_x else (x[0] + 2, x[1] - 2),
           (y[0] + 2, y[1] - 2) if not langs_x else (y[0] + 40, y[1] - 40), (0, z0), "sokkel", 0)
    kx, ky = list(x), list(y)
    t = 20
    if langs_x:
        ky[1 if fortegn > 0 else 0] -= fortegn * t
    else:
        kx[1 if fortegn > 0 else 0] -= fortegn * t
    b.boks(navn + "-kropp", kx, ky, (z0, h), mat, 1)
    lo, hi = (x if langs_x else y)
    bredde = (hi - lo) / kolonner
    zs = [z0, *rader, h]
    for k in range(kolonner):
        a, c = lo + k * bredde + 2, lo + (k + 1) * bredde - 2
        for r0, r1 in zip(zs[:-1], zs[1:]):
            topp = r1 - 2 - (26 if grep else 0)
            if langs_x:
                yy = (y[1] - t, y[1]) if fortegn > 0 else (y[0], y[0] + t)
                b.boks(navn + "-front", (a, c), yy, (r0 + 2, topp), mat, 1.5)
                if grep:
                    yg = (y[1] - t, y[1] - 12) if fortegn > 0 else (y[0] + 12, y[0] + t)
                    b.boks(navn + "-grep", (a, c), yg, (topp, r1 - 2), "sokkel", 0)
            else:
                xx = (x[1] - t, x[1]) if fortegn > 0 else (x[0], x[0] + t)
                b.boks(navn + "-front", xx, (a, c), (r0 + 2, topp), mat, 1.5)
                if grep:
                    xg = (x[1] - t, x[1] - 12) if fortegn > 0 else (x[0] + 12, x[0] + t)
                    b.boks(navn + "-grep", xg, (a, c), (topp, r1 - 2), "sokkel", 0)


def plate_med_hull(b, navn, x, y, z, hull, mat="plate"):
    """Benkeplate med rektangulært hull til vask."""
    hx, hy = hull
    b.boks(navn, (x[0], hx[0]), y, z, mat, 2)
    b.boks(navn, (hx[1], x[1]), y, z, mat, 2)
    b.boks(navn, hx, (y[0], hy[0]), z, mat, 2)
    b.boks(navn, hx, (hy[1], y[1]), z, mat, 2)
    d = 170
    b.boks("vask-bunn", hx, hy, (z[1] - d - 2, z[1] - d), "stal", 0)
    b.boks("vask-side", (hx[0] - 2, hx[0]), hy, (z[1] - d, z[1] - 1), "stal", 0)
    b.boks("vask-side", (hx[1], hx[1] + 2), hy, (z[1] - d, z[1] - 1), "stal", 0)
    b.boks("vask-side", hx, (hy[0] - 2, hy[0]), (z[1] - d, z[1] - 1), "stal", 0)
    b.boks("vask-side", hx, (hy[1], hy[1] + 2), (z[1] - d, z[1] - 1), "stal", 0)


def kran(b, x, y, z, retning, hoyde=300, ut=190, mat="svart"):
    """Enkel kjøkken- eller servantkran. retning: enhetsvektor (x, y) tuten peker."""
    b.syl("kran-fot", x, y, 24, (z, z + 30), mat)
    b.ror("kran", (x, y, z + 30), (x, y, z + hoyde), 11, mat)
    b.ror("kran", (x, y, z + hoyde - 6), (x + retning[0] * ut, y + retning[1] * ut, z + hoyde - 6), 10, mat)
    b.ror("kran", (x + retning[0] * ut, y + retning[1] * ut, z + hoyde - 6), (x + retning[0] * ut, y + retning[1] * ut, z + hoyde - 50), 10, mat)
    b.ror("kran-spak", (x - retning[1] * 24, y + retning[0] * 24, z + 60), (x - retning[1] * 80, y + retning[0] * 80, z + 75), 6, mat)


def kjokken(b):
    # Kjøkkenøy: grunnflate fra modellen, 900 høy. Fronter mot kjøkkenet (nord), eik mot spisebordet
    x, y = (809, 2704), (2711, 3611)
    b.boks("oy-sokkel", (x[0] + 50, x[1] - 50), (y[0] + 60, y[1] - 60), (0, 100), "sokkel", 0)
    b.boks("oy-kropp", (x[0] + 20, x[1] - 20), (y[0] + 20, y[1] - 40), (100, 880), "eik", 2)
    bredde = (x[1] - x[0] - 40) / 4
    for k in range(4):
        a, c = x[0] + 20 + k * bredde + 2, x[0] + 20 + (k + 1) * bredde - 2
        for r0, r1 in ((100, 480), (480, 880)) if k in (1, 2) else ((100, 880),):
            b.boks("oy-front", (a, c), (y[1] - 40, y[1] - 20), (r0 + 2, r1 - 30), "front", 1.5)
            b.boks("oy-grep", (a, c), (y[1] - 40, y[1] - 30), (r1 - 30, r1 - 2), "sokkel", 0)
    b.boks("oy-plate", x, y, (880, 900), "plate", 2)
    b.boks("platetopp", (1380, 2160), (2900, 3420), (900, 905), "svartglass", 2)
    for cx, cy, r in ((1560, 3040, 95), (1560, 3290, 75), (1960, 3040, 75), (1960, 3290, 105)):
        b.dreid("kokesone", cx, cy, [(r - 2, 0), (r, 0), (r, 0.6), (r - 2, 0.6)], "stal", 40, 905)
    # Vestveggen: høyskap med stekeovn (grunnflate fra modellen), benk med vask under vindusbåndet
    skap(b, "hoyskap-v", (209, 809), (3944, 4544), 2100, "+x", 1, (780, 1400))
    b.boks("ovn", (806, 812), (3962, 4526), (800, 1372), "svartglass", 2)
    b.boks("ovn-handtak", (812, 836), (3990, 4498), (1310, 1322), "stal", 3)
    skap(b, "benk-v", (209, 809), (4544, 5627), 880, "+x", 2)
    skap(b, "benk-hjorne", (209, 809), (5627, 6227), 880, "+x", 1, grep=False)
    skap(b, "benk-n", (809, 1281), (5627, 6227), 880, "-y", 1)
    plate_med_hull(b, "benkeplate", (209, 811), (4544, 6227), (880, 900), ((330, 690), (4850, 5350)))
    b.boks("benkeplate", (811, 1281), (5625, 6227), (880, 900), "plate", 2)
    kran(b, 265, 5100, 900, (1, 0))
    b.boks("sprutvern", (209, 215), (4544, 6227), (900, 955), "plate", 0)
    # Nordveggen: høyskap (grunnflate fra modellen). Østsiden: kjøleskap bak front
    skap(b, "hoyskap-n", (1281, 1881), (5627, 6227), 2100, "-y", 1, (1300,))
    skap(b, "kjoleskap", (2353, 2953), (4570, 5170), 2100, "-x", 1, (820,))
    # litt på benken
    b.sett("potted_plant_04", 420, 5900, 900)
    b.sett("ceramic_vase_03", 560, 6050, 900, s=0.8)
    b.sett("wooden_bowl_01", 1090, 3160, 900, s=1.1)


def spisegruppe(b):
    x, y = (953, 2858), (1022, 1822)
    b.boks("spisebord", x, y, (708, 740), "eik", 4)
    for cx in (x[0] + 130, x[1] - 130):
        for cy in (y[0] + 110, y[1] - 110):
            b.boks("bordbein", (cx - 30, cx + 30), (cy - 30, cy + 30), (0, 708), "eik", 4)
    b.boks("sarg", (x[0] + 130, x[1] - 130), (y[0] + 100, y[0] + 120), (628, 708), "eik", 0)
    b.boks("sarg", (x[0] + 130, x[1] - 130), (y[1] - 120, y[1] - 100), (628, 708), "eik", 0)
    # stoler: ikke på tegningene. Ingen stol der 360-bildet fra stua står (2220, 2250)
    for cx, cy, rz in ((1400, 880, 178), (2410, 870, 184), (1250, 1985, 6), (1790, 2000, -8), (790, 1422, 92), (3030, 1422, -88)):
        b.sett("dining_chair_02", cx, cy, 0, rz)
    b.sett("ceramic_vase_01", 1905, 1422, 740, s=0.85)
    b.sett("wooden_bowl_01", 2330, 1380, 740)
    for cx in (1430, 2380):
        pendel(b, cx, 1422, 2700)
    for cx in (1300, 2210):
        pendel(b, cx, 3161, 2700)


def pendel(b, x, y, tak, watt=34.0):
    """Pendel med glasskule fra Poly Haven, hengt i himlingen, med en lyskilde i kula."""
    for o in b.sett("modern_ceiling_lamp_01", x, y, tak - 1173):
        o.visible_shadow = False
    b.punktlys("pendel", x, y, tak - 1173 + 390, watt, 0.09)


def sofa(b):
    # Grunnflate fra modellen: x 6117-7017 (rygg mot skilleveggen), y 390-2690
    x0, x1, y0, y1 = 6117, 7017, 390, 2690
    for cx in (x0 + 80, x1 - 80):
        for cy in (y0 + 80, y1 - 80):
            b.syl("sofabein", cx, cy, 18, (0, 110), "svart", 12)
    b.myk("sofa-ramme", (x0 + 30, x1), (y0, y1), (110, 250), "sofa", 25)
    b.myk("sofa-rygg", (x1 - 150, x1), (y0, y1), (240, 700), "sofa", 40)
    b.myk("sofa-arm", (x0 + 20, x1), (y0, y0 + 170), (240, 600), "sofa", 45)
    b.myk("sofa-arm", (x0 + 20, x1), (y1 - 170, y1), (240, 600), "sofa", 45)
    n, lo, hi = 3, y0 + 175, y1 - 175
    w = (hi - lo) / n
    for k in range(n):
        a, c = lo + k * w + 4, lo + (k + 1) * w - 4
        b.myk("sofa-sete", (x0, x1 - 170), (a, c), (245, 430), "sofa", 55, rynk=6)
        b.myk("sofa-ryggpute", (x1 - 330, x1 - 140), (a + 6, c - 6), (410, 820), "sofa", 60, rynk=8, rot=(0, 9, 0))
    b.myk("pute", (x1 - 560, x1 - 420), (y0 + 200, y0 + 650), (440, 880), "pute", 60, rynk=10, rot=(8, 20, 0))
    b.myk("pute", (x1 - 540, x1 - 400), (y1 - 700, y1 - 250), (440, 860), "pute2", 60, rynk=10, rot=(-6, 18, 0))
    b.myk("pledd", (x0 - 12, x0 + 420), (y1 - 150, y1 + 18), (300, 618), "pledd", 14, sub=2, rynk=8, skala=0.12)


def bokstabel(b, x, y, z, rz=0):
    for i, (w, d, h, m) in enumerate(((280, 210, 28, "bok2"), (250, 190, 22, "bok1"), (230, 170, 26, "bok2"))):
        zz = z + sum(v[2] for v in ((280, 210, 28), (250, 190, 22), (230, 170, 26))[:i])
        b.boks("bok", (x - w / 2, x + w / 2), (y - d / 2, y + d / 2), (zz, zz + h), m, 1.5, rot=(0, 0, rz + i * 9))


def bordlampe(b, x, y, z, watt=9.0, hoyde=420):
    b.dreid("lampefot", x, y, [(0, 0), (70, 0), (75, 10), (40, 30), (30, 120), (48, 200), (20, 240), (10, hoyde - 150)], "porselen", 32, z)
    b.dreid("lampeskjerm", x, y, [(120, 0), (95, 190)], "skjerm", 40, z + hoyde - 190)
    b.punktlys("bordlampe", x, y, z + hoyde - 90, watt, 0.035)


def gulvlampe(b, x, y, watt=22.0):
    b.syl("gulvlampe-fot", x, y, 140, (0, 14), "svart", 32)
    b.ror("gulvlampe-stang", (x, y, 14), (x, y, 1420), 9, "svart")
    b.dreid("gulvlampe-skjerm", x, y, [(210, 0), (150, 280)], "skjerm", 40, 1340)
    b.punktlys("gulvlampe", x, y, 1470, watt, 0.04)


def stue(b):
    sofa(b)
    b.sett("modern_arm_chair_01", 4760, 1010, 0, 98)
    b.sett("modern_arm_chair_01", 4760, 2070, 0, 83)
    b.sett("modern_coffee_table_01", 5617, 1540, 0, 0)
    b.sett("potted_plant_04", 5600, 1220, 390)
    bokstabel(b, 5620, 1840, 390, 12)
    b.myk("teppe", (4250, 6700), (480, 2610), (0, 14), "teppe", 5, sub=1)
    b.sett("side_table_01", 6730, 3000, 0, 90)
    bordlampe(b, 6760, 3060, 548)
    b.sett("standing_picture_frame_01", 6690, 2890, 548, -70)
    gulvlampe(b, 4330, 300)
    b.sett("potted_plant_01", 3560, 520, 0, 40)
    b.sett("potted_plant_02", 430, 3560, 0, 200, s=0.9)
    # bilder over sofaen, på skilleveggen (x 7017)
    b.sett("hanging_picture_frame_01", 7016, 1150, 1500, -90)
    b.sett("hanging_picture_frame_01", 7016, 1930, 1500, -90)
    b.sett("hanging_picture_frame_01", 210, 2600, 1500, 90, s=1.15)
    # innfelte lamper i himlingen
    for cx in (1300, 2500, 3700, 4900, 6100):
        for cy in (800, 2350):
            b.downlight(cx, cy, 2700, 13.0)
    for cx, cy in ((1500, 4350), (1500, 5200), (2350, 5700), (4200, 4050)):
        b.downlight(cx, cy, 2700, 16.0)


def seng(b, bredde, lengde=2000, dobbel=False, pledd=True):
    """Seng i egne akser: fotenden ved x=0, hodeenden ved x=lengde, bredden langs y. Plasseres med b.T."""
    L, W = lengde, bredde
    b.boks("seng-ramme", (20, L), (0, W), (120, 300), "eik", 4)
    for cx in (140, L - 140):
        for cy in (90, W - 90):
            b.boks("seng-bein", (cx - 25, cx + 25), (cy - 25, cy + 25), (0, 120), "eik", 2)
    b.boks("sengegavl", (L - 50, L), (-60, W + 60), (0, 1020), "eik", 4)
    b.myk("madrass", (30, L - 55), (15, W - 15), (300, 510), "laken", 45)
    b.myk("dyne", (0, L - 520), (-25, W + 25), (480, 585), "dyne", 40, sub=3, rynk=38, skala=0.3)
    b.myk("dyne-brett", (L - 760, L - 500), (-20, W + 20), (560, 625), "dyne", 30, sub=3, rynk=12, skala=0.15)
    n = 2 if dobbel else 1
    pw = (W - 60) / n
    for k in range(n):
        a = 30 + k * pw
        b.myk("hodepute", (L - 480, L - 90), (a + 20, a + pw - 20), (520, 700), "dyne", 75, sub=3, rynk=14, rot=(0, 14, 0))
    if dobbel:
        b.myk("pyntepute", (L - 560, L - 430), (W / 2 - 250, W / 2 + 250), (540, 880), "pute2", 60, rynk=10, rot=(0, 22, 0))
    if pledd:
        b.myk("sengepledd", (220, 760), (-45, W + 45), (470, 598), "pledd", 16, sub=2, rynk=10, skala=0.12)


def soverom2(b):
    # Seng 2000 x 1600 fra modellen: x 5066-7066 (hodeende mot skilleveggen), y 6141-7741
    b.T = Matrix.Translation((5.066, 6.141, 0))
    seng(b, 1600, 2000, dobbel=True)
    b.T = Matrix.Identity(4)
    for cy in (5918, 7964):
        b.sett("side_table_01", 6790, cy, 0, 0, s=0.9)
        bordlampe(b, 6810, cy, 494, 7.0, 380)
    b.sett("potted_plant_04", 6660, 5880, 494, 30, s=0.9)
    skap(b, "garderobe", (3077, 3677), (4689, 6395), 2100, "+x", 3, mat="hvit")
    b.myk("teppe-sov", (4300, 6200), (5880, 7990), (0, 14), "teppe", 5, sub=1)
    b.sett("hanging_picture_frame_01", 7065, 6941, 1560, -90, s=0.9)
    b.sett("potted_plant_02", 3420, 7800, 0, 120, s=0.85)
    for cx, cy in ((4300, 5600), (4300, 7400), (6000, 6940)):
        b.downlight(cx, cy, 2700, 9.0)


def bad(b, servant, vegg, tak, toalett, dusj, handkle, speil_bredde=900):
    """Bad. servant: (x0, x1, y0, y1) fra modellen. vegg: 'sor' (servanten står mot veggen i sør).
    toalett: (x, y) midt på veggen bak, med retning. dusj: (x0, x1, y0, y1, åpen side)."""
    x0, x1, y0, y1 = servant
    b.boks("servantskap", (x0, x1), (y0, y1 - 20), (330, 790), "eik", 2)
    b.boks("servantskap-skuff", (x0 + 3, x1 - 3), (y1 - 20, y1), (333, 556), "eik", 1.5)
    b.boks("servantskap-skuff", (x0 + 3, x1 - 3), (y1 - 20, y1), (562, 787), "eik", 1.5)
    b.boks("servantplate", (x0 - 5, x1 + 5), (y0, y1 + 8), (790, 808), "plate", 2)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 + 20
    b.dreid("servant", cx, cy, [(60, 0), (150, 4), (196, 60), (205, 118), (198, 122), (186, 62), (140, 16), (0, 12)], "porselen", 48, 808)
    kran(b, cx, y0 + 70, 808, (0, 1), 260, 150)
    b.boks("speil", (cx - speil_bredde / 2, cx + speil_bredde / 2), (y0 + 1, y0 + 7), (1080, 1880), "speil", 0)
    b.boks("speil-ramme", (cx - speil_bredde / 2 - 8, cx + speil_bredde / 2 + 8), (y0, y0 + 4), (1072, 1888), "svart", 0)
    b.boks("lyslist", (cx - speil_bredde / 2 + 40, cx + speil_bredde / 2 - 40), (y0 + 2, y0 + 30), (1910, 1930), "glod", 3)
    b.punktlys("speillys", cx, y0 + 120, 1900, 10.0, 0.05)
    # vegghengt toalett foran innkasset sisterne
    tx_, ty_, rz = toalett
    b.T = Matrix.Translation((tx_ / 1000, ty_ / 1000, 0)) @ Matrix.Rotation(math.radians(rz), 4, "Z")
    b.boks("sisterne", (-450, 450), (-180, 0), (0, 1150), "flisvegg", 2)
    b.boks("sisterne-topp", (-455, 455), (-188, 0), (1150, 1166), "plate", 2)
    b.myk("toalett", (-185, 185), (-710, -180), (230, 420), "porselen", 120, sub=3)
    b.myk("toalett-lokk", (-180, 180), (-700, -200), (420, 446), "porselen", 12, sub=2)
    b.boks("spyleknapp", (-110, 110), (-186, -180), (960, 1090), "stal", 4)
    b.T = Matrix.Identity(4)
    # dusj: glassvegg og hode
    dx0, dx1, dy0, dy1, side = dusj
    if side == "y0":
        b.boks("dusjglass", (dx0 + (dx1 - dx0) * 0.45, dx1), (dy0 - 4, dy0 + 4), (0, 2000), "glass", 0)
        b.ror("dusjstang", (dx1 - 60, dy1 - 30, 1000), (dx1 - 60, dy1 - 30, 2080), 11, "svart")
        b.ror("dusjarm", (dx1 - 60, dy1 - 30, 2080), (dx1 - 60, dy1 - 330, 2080), 10, "svart")
        b.syl("dusjhode", dx1 - 60, dy1 - 330, 110, (2058, 2068), "svart", 32)
    else:
        b.boks("dusjglass", (dx1 - 4, dx1 + 4), (dy0, dy0 + (dy1 - dy0) * 0.6), (0, 2000), "glass", 0)
        b.ror("dusjstang", (dx0 + 30, dy1 - 60, 1000), (dx0 + 30, dy1 - 60, 2080), 11, "svart")
        b.ror("dusjarm", (dx0 + 30, dy1 - 60, 2080), (dx0 + 330, dy1 - 60, 2080), 10, "svart")
        b.syl("dusjhode", dx0 + 330, dy1 - 60, 110, (2058, 2068), "svart", 32)
    # håndklær på stang
    hx, hy, akse = handkle
    if akse == "x":
        b.ror("handklestang", (hx - 300, hy, 1250), (hx + 300, hy, 1250), 9, "svart")
        b.myk("handkle", (hx - 250, hx - 20), (hy - 22, hy + 22), (700, 1262), "handkle", 9, sub=2, rynk=5, skala=0.1)
        b.myk("handkle", (hx + 30, hx + 260), (hy - 22, hy + 22), (780, 1262), "handkle", 9, sub=2, rynk=5, skala=0.1)
    else:
        b.ror("handklestang", (hx, hy - 300, 1250), (hx, hy + 300, 1250), 9, "svart")
        b.myk("handkle", (hx - 22, hx + 22), (hy - 250, hy - 20), (700, 1262), "handkle", 9, sub=2, rynk=5, skala=0.1)
        b.myk("handkle", (hx - 22, hx + 22), (hy + 30, hy + 260), (780, 1262), "handkle", 9, sub=2, rynk=5, skala=0.1)
    for lx, ly in tak:
        b.downlight(lx, ly, round((TAK2 - G2 + 0.005) * 1000) if b.g > 1 else round((TAK1 - G1 + 0.005) * 1000), 9.0)


def etasje2(b, mod):
    kjokken(b)
    spisegruppe(b)
    stue(b)
    soverom2(b)
    bad(b, (685, 1685, 6351, 6831), "sor", ((900, 7300), (2150, 7300)), (2330, 8183, 0), (217, 1117, 7291, 8183, "y0"), (2280, 6400, "x"))
    hull = apninger(mod, "e2")
    for r in next(e for e in mod["interior"]["etasjer"] if e["id"] == "e2")["rom"]:
        if "-a-" not in r["id"]:
            continue
        if r["type"] in ("stue", "soverom", "gang"):
            veggkledning(b, "gulvlist", r["polygon"], (0, 58), 12, "list", hull)
        elif r["type"] == "vatrom":
            veggkledning(b, "veggflis", r["polygon"], (0, 2700), 8, "flisvegg", hull)


def etasje1(b, mod):
    # Senger 900 x 2000 fra modellen, hodeenden mot veggen i sør (y 209)
    for x0 in (3506, 6166):
        b.T = Matrix.Translation((x0 / 1000, 2.209, 0)) @ Matrix.Rotation(math.radians(-90), 4, "Z")
        seng(b, 900, 2000)
        b.T = Matrix.Identity(4)
        b.sett("side_table_01", x0 - 300, 470, 0, 0, s=0.9)
        bordlampe(b, x0 - 300, 470, 494, 7.0, 380)
        b.myk("teppe-sov", (x0 - 900, x0 + 500), (900, 2700), (0, 14), "teppe", 5, sub=1)
    b.sett("potted_plant_02", 2150, 3150, 0, 60, s=0.8)
    b.sett("hanging_picture_frame_01", 4531, 1700, 1500, 90, s=0.9)
    for cx, cy in ((3100, 1900), (5800, 1900), (4200, 4600), (6200, 4600)):
        b.downlight(cx, cy, 2414, 10.0)
    bad(b, (5375, 6375, 5753, 6253), "sor", ((4300, 6900), (5700, 6900), (6530, 7700)), (4050, 8158, 0),
        (6081, 6973, 7266, 8158, "y0"), (3242 + 60, 7000, "y"))
    hull = apninger(mod, "e1")
    for r in next(e for e in mod["interior"]["etasjer"] if e["id"] == "e1")["rom"]:
        if "-a-" not in r["id"]:
            continue
        if r["type"] in ("stue", "soverom", "gang"):
            veggkledning(b, "gulvlist", r["polygon"], (0, 58), 12, "list", hull)
        elif r["type"] == "vatrom":
            veggkledning(b, "veggflis", r["polygon"], (0, 2414), 8, "flisvegg", hull)


# ------------------------------------------------------------------ scene

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inn", default=f"{RES}/scene/geitevikja-v5.blend")
    ap.add_argument("--ut", default=f"{RES}/scene/geitevikja-v6-inne.blend")
    a = ap.parse_args()
    assert os.path.abspath(a.inn) != os.path.abspath(a.ut)
    bpy.ops.wm.open_mainfile(filepath=a.inn)
    mod = felles.modell()
    inter = bpy.data.collections["interior"]
    # 1. Klossene ut
    for o in list(inter.objects):
        if o.get("mcty_del") == "mobler":
            bpy.data.objects.remove(o)
    # 2. Gulv, vegger og himling over i husets egne akser, så tekstur og bordretning følger huset
    Ms = {bid: husmatrise(mod, bid) for bid in ("hus-nedre", "hus-ovre")}
    for o in inter.objects:
        M = Ms[o["mcty_bygg"]]
        o.data.transform(M.inverted())
        o.matrix_world = M
    mats = materialer()
    for o in inter.objects:
        for sl in o.material_slots:
            if sl.material.name == "MCTY_parkett":
                sl.material = mats["gulv"]
            elif sl.material.name == "MCTY_flis":
                sl.material = mats["flisgulv"]
    # 3. Innhold for bolig A, etasje for etasje
    saml = {}
    for eid, g, bygg in (("e1", G1, etasje1), ("e2", G2, etasje2)):
        s = bpy.data.collections.new("F-" + eid)
        b = Bygger(s, g, mats)
        bygg(b, mod)
        saml[eid] = s
        print(eid, len(s.objects), "objekter", flush=True)
    # lyset i pendlene: kula lyser svakt selv
    kule = bpy.data.materials.get("modern_ceiling_globe")
    if kule is not None:
        pb = next(n for n in kule.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
        pb.inputs["Emission Color"].default_value = (1.0, 0.8, 0.55, 1.0)
        pb.inputs["Emission Strength"].default_value = 3.0
    # glasset i bilderammene: modellene kommer med gjennomsiktighet i en alfakanal som ikke følger jpg-filene
    for m in bpy.data.materials:
        if "picture_frame" in m.name and m.name.endswith("_glass"):
            t = Mat(m.name)
            gl = t.ny("ShaderNodeBsdfGlossy")
            gl.inputs["Roughness"].default_value = 0.03
            tr = t.ny("ShaderNodeBsdfTransparent")
            mx = t.ny("ShaderNodeMixShader")
            mx.inputs[0].default_value = 0.06
            t.kobl(tr.outputs[0], mx.inputs[1])
            t.kobl(gl.outputs[0], mx.inputs[2])
            t.ferdig(mx)
    for m in bpy.data.materials:
        if "picture_frame" in m.name and m.name.endswith("_artwork"):
            pb = next(n for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
            for sokkel, v in (("Metallic", 0.0), ("Roughness", 0.55)):
                for l in list(pb.inputs[sokkel].links):
                    m.node_tree.links.remove(l)
                pb.inputs[sokkel].default_value = v
    # 4. Fire boliger: A og speilet B i begge husene
    ms = felles.samling("interior-mobler")
    L = mod["typologi"]["ytre_mal"]["lengde"] / 1000
    speil = Matrix.Translation((L, 0, 0)) @ Matrix.Scale(-1, 4, (1, 0, 0))
    for bid, M in Ms.items():
        for bolig, S in (("a", Matrix.Identity(4)), ("b", speil)):
            for eid, s in saml.items():
                e = bpy.data.objects.new(f"{bid}__{eid}__mobler-{bolig}", None)
                e.instance_type, e.instance_collection = "COLLECTION", s
                e.empty_display_size = 0.3
                ms.objects.link(e)
                e.matrix_world = M @ S
                e["mcty_gruppe"], e["mcty_del"], e["mcty_bygg"] = eid, "mobler", bid
    # 5. Kameraer inne
    # Ståsted, bildevinkel og linseforskyvning (skift_y) står i film.stills i modelldataene. Kameraene inne
    # står vannrett, så loddrette linjer blir loddrette, og blikket senkes med forskyvningen.
    import kameraer_pa_nytt
    kameraer_pa_nytt.bygg_pa_nytt(mod)
    sc = bpy.context.scene
    sc["mcty_interior"] = "Fase F: møbler og innredning som illustrasjon, se FASE-F.md"
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=a.ut, compress=True)
    print("lagret", a.ut, os.path.getsize(a.ut) // 1000000, "MB")


if __name__ == "__main__":
    main()
