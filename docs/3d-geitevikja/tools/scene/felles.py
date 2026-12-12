"""Felles hjelpere for scenebyggingen i Fase C: stier, samlinger, trekantnett og nodetrær."""
import json
import os
import sys

import bpy
import numpy as np

HER = os.path.dirname(os.path.abspath(__file__))
VERKTOY = os.path.abspath(os.path.join(HER, ".."))
ROT = os.path.abspath(os.path.join(HER, "..", "..", "..", ".."))
DATA = os.path.join(ROT, "docs", "3d-geitevikja", "data")
for _p in (VERKTOY, os.path.join(VERKTOY, "bibliotek")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

FRO = 20261212          # fast frø for alt som er tilfeldig i scenen


def les_json(sti):
    with open(sti, encoding="utf-8") as f:
        return json.load(f)


def modell():
    return les_json(os.path.join(ROT, "data", "geitevikja.modell.json"))


def glb_til_blender(v):
    """GLB (x øst, y opp, z sør) til Blender (x øst, y nord, z opp)."""
    v = np.asarray(v, float)
    return np.column_stack([v[:, 0], -v[:, 2], v[:, 1]])


# ------------------------------------------------------------------ samlinger og nett

def samling(navn, forelder=None):
    s = bpy.data.collections.get(navn)
    if s is None:
        s = bpy.data.collections.new(navn)
        (forelder or bpy.context.scene.collection).children.link(s)
    return s


def nett(navn, v, f, saml, materialer=(), glatt=False, matrise=None):
    """Lager et nettobjekt av hjørner (n x 3) og flater (m x 3 eller m x 4, eller liste av lister)."""
    me = bpy.data.meshes.new(navn)
    v = np.asarray(v, np.float32)
    if isinstance(f, np.ndarray) and f.ndim == 2:
        k = f.shape[1]
        me.vertices.add(len(v))
        me.vertices.foreach_set("co", v.ravel())
        me.loops.add(f.size)
        me.loops.foreach_set("vertex_index", f.astype(np.int32).ravel())
        me.polygons.add(len(f))
        me.polygons.foreach_set("loop_start", np.arange(len(f), dtype=np.int32) * k)
        me.update(calc_edges=True)
        me.validate(verbose=False)
    else:
        me.from_pydata([tuple(p) for p in v], [], [tuple(int(i) for i in fl) for fl in f])
        me.update()
    for m in materialer:
        me.materials.append(m)
    # Blender regner flater uten egenskapen sharp_face som glatte, så flat skyggelegging må settes uttrykkelig
    if len(me.polygons):
        me.polygons.foreach_set("use_smooth", np.full(len(me.polygons), bool(glatt)))
        me.update()
    o = bpy.data.objects.new(navn, me)
    if matrise is not None:
        o.matrix_world = matrise
    saml.objects.link(o)
    return o


def bilde(sti, farge=True):
    b = bpy.data.images.load(sti, check_existing=True)
    b.colorspace_settings.name = "sRGB" if farge else "Non-Color"
    return b


def srgb(r, g, b):
    """sRGB 0-255 til lineær farge med alfa."""
    lin = lambda c: ((c / 255 + 0.055) / 1.055) ** 2.4 if c / 255 > 0.04045 else c / 255 / 12.92
    return (lin(r), lin(g), lin(b), 1.0)


# ------------------------------------------------------------------ nodetrær

class Tre:
    """Liten hjelper for å sette sammen nodetrær. Virker for materialer, verden, geometrinoder og kompositor,
    siden regne- og teksturnodene heter det samme i alle."""

    def __init__(self, nt):
        self.nt = nt

    def ny(self, type_, **egenskaper):
        n = self.nt.nodes.new(type_)
        for k, v in egenskaper.items():
            setattr(n, k, v)
        return n

    def kobl(self, fra, til):
        self.nt.links.new(fra, til)

    def sett(self, sokkel, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.nt.links.new(v, sokkel)
        elif v is not None:
            if isinstance(v, (tuple, list)):
                n = len(sokkel.default_value) if hasattr(sokkel.default_value, "__len__") else 1
                v = tuple(v)
                if n == 3 and len(v) == 4:
                    v = v[:3]
                elif n == 4 and len(v) == 3:
                    v = (*v, 1.0)
            sokkel.default_value = v

    def math(self, op, a, b=0.0, c=None, klem=False):
        n = self.ny("ShaderNodeMath", operation=op, use_clamp=klem)
        self.sett(n.inputs[0], a)
        self.sett(n.inputs[1], b)
        if c is not None:
            self.sett(n.inputs[2], c)
        return n.outputs[0]

    def vmath(self, op, a, b=None, skala=None):
        n = self.ny("ShaderNodeVectorMath", operation=op)
        self.sett(n.inputs[0], a)
        if b is not None:
            self.sett(n.inputs[1], b)
        if skala is not None:
            self.sett(n.inputs["Scale"], skala)
        return n.outputs["Value"] if op in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else n.outputs[0]

    def trapp(self, a, b, x, ut=(0.0, 1.0), myk=True):
        """Myk trapp fra ut[0] til ut[1] mens x går fra a til b."""
        n = self.ny("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP" if myk else "LINEAR")
        self.sett(n.inputs["Value"], x)
        self.sett(n.inputs["From Min"], a)
        self.sett(n.inputs["From Max"], b)
        self.sett(n.inputs["To Min"], ut[0])
        self.sett(n.inputs["To Max"], ut[1])
        return n.outputs[0]

    def bland(self, fak, a, b, type_="RGBA", modus="MIX"):
        n = self.ny("ShaderNodeMix", data_type=type_)
        if type_ == "RGBA":
            n.blend_type = modus
        ia = {"FLOAT": (2, 3), "VECTOR": (4, 5), "RGBA": (6, 7)}[type_]
        self.sett(n.inputs[0], fak)
        self.sett(n.inputs[ia[0]], a)
        self.sett(n.inputs[ia[1]], b)
        return n.outputs[{"FLOAT": 0, "VECTOR": 1, "RGBA": 2}[type_]]

    def stoy(self, vektor, skala, detalj=3.0, ruhet=0.5, forvrengning=0.0, dim="3D", farge=False):
        n = self.ny("ShaderNodeTexNoise", noise_dimensions=dim)
        self.sett(n.inputs["Vector"], vektor)
        self.sett(n.inputs["Scale"], skala)
        self.sett(n.inputs["Detail"], detalj)
        self.sett(n.inputs["Roughness"], ruhet)
        self.sett(n.inputs["Distortion"], forvrengning)
        return n.outputs["Color" if farge else "Fac"]

    def voronoi(self, vektor, skala, trekk="F1", ut="Distance", tilfeldig=1.0):
        n = self.ny("ShaderNodeTexVoronoi", feature=trekk)
        self.sett(n.inputs["Vector"], vektor)
        self.sett(n.inputs["Scale"], skala)
        self.sett(n.inputs["Randomness"], tilfeldig)
        return n.outputs[ut]

    def xyz(self, vektor):
        n = self.ny("ShaderNodeSeparateXYZ")
        self.sett(n.inputs[0], vektor)
        return n.outputs

    def vek(self, x=0.0, y=0.0, z=0.0):
        n = self.ny("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            self.sett(n.inputs[i], v)
        return n.outputs[0]

    def rampe(self, fak, stopp, interp="LINEAR"):
        """stopp: [(posisjon, (r, g, b, a)), ...]"""
        n = self.ny("ShaderNodeValToRGB")
        n.color_ramp.interpolation = interp
        el = n.color_ramp.elements
        while len(el) < len(stopp):
            el.new(0.5)
        for e, (p, c) in zip(el, stopp):
            e.position, e.color = p, c
        self.sett(n.inputs[0], fak)
        return n.outputs["Color"]


class Mat(Tre):
    """Et materiale med tomt nodetre og ferdig utgang."""

    def __init__(self, navn):
        self.m = bpy.data.materials.get(navn) or bpy.data.materials.new(navn)
        self.m.use_nodes = True
        super().__init__(self.m.node_tree)
        self.nt.nodes.clear()
        self.ut = self.ny("ShaderNodeOutputMaterial")
        self._geo = None

    @property
    def geo(self):
        if self._geo is None:
            self._geo = self.ny("ShaderNodeNewGeometry")
        return self._geo

    def posisjon(self):
        return self.geo.outputs["Position"]

    def objektkoord(self):
        return self.ny("ShaderNodeTexCoord").outputs["Object"]

    def tekstur(self, sti, vektor, farge=True, boks=False, blanding=0.3, interp="Linear"):
        n = self.ny("ShaderNodeTexImage", interpolation=interp)
        n.image = bilde(sti, farge)
        if boks:
            n.projection = "BOX"
            n.projection_blend = blanding
        self.kobl(vektor, n.inputs["Vector"])
        return n.outputs["Color"]

    def gra(self, farge):
        n = self.ny("ShaderNodeRGBToBW")
        self.kobl(farge, n.inputs[0])
        return n.outputs[0]

    def fsm(self, farge, fargetone=0.5, metning=1.0, verdi=1.0, fak=1.0):
        n = self.ny("ShaderNodeHueSaturation")
        self.sett(n.inputs["Hue"], fargetone)
        self.sett(n.inputs["Saturation"], metning)
        self.sett(n.inputs["Value"], verdi)
        self.sett(n.inputs["Fac"], fak)
        self.sett(n.inputs["Color"], farge)
        return n.outputs[0]

    def normal_ovenfra(self, normalfarge, styrke):
        """Bøyer flatenormalen med et tangentnormalkart lagt ovenfra (x øst, y nord). Trenger ingen UV."""
        d = self.vmath("SUBTRACT", normalfarge, (0.5, 0.5, 0.5))
        d = self.vmath("MULTIPLY", d, self.vek(self.math("MULTIPLY", styrke, 2.0), self.math("MULTIPLY", styrke, 2.0), 0.0))
        return self.vmath("NORMALIZE", self.vmath("ADD", self.geo.outputs["Normal"], d))

    def bump(self, hoyde, styrke=1.0, avstand=0.01, normal=None):
        n = self.ny("ShaderNodeBump")
        self.sett(n.inputs["Strength"], styrke)
        self.sett(n.inputs["Distance"], avstand)
        self.sett(n.inputs["Height"], hoyde)
        if normal is not None:
            self.sett(n.inputs["Normal"], normal)
        return n.outputs[0]

    def prinsipiell(self, farge, ruhet=0.5, normal=None, **inn):
        pb = self.ny("ShaderNodeBsdfPrincipled")
        self.sett(pb.inputs["Base Color"], farge)
        self.sett(pb.inputs["Roughness"], ruhet)
        if normal is not None:
            self.sett(pb.inputs["Normal"], normal)
        for k, v in inn.items():
            self.sett(pb.inputs[k.replace("_", " ")], v)
        return pb

    def ferdig(self, flate, forskyvning=None):
        self.kobl(flate if isinstance(flate, bpy.types.NodeSocket) else flate.outputs[0], self.ut.inputs["Surface"])
        if forskyvning is not None:
            self.kobl(forskyvning, self.ut.inputs["Displacement"])
        return self.m


def sett_gn(modifikator, ident, verdi):
    """Setter en inngang på en geometrinode-modifikator. Blender 5 har egne egenskaper, eldre versjoner ID-egenskaper."""
    try:
        getattr(modifikator.properties.inputs, ident).value = verdi
    except AttributeError:
        modifikator[ident] = verdi
