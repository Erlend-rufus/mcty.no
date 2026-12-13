"""Forenklede møbler til interiørmodellen i nettleseren (assets/3d/geitevikja-interior.glb).

Erstatter klossene fra fase 7. Grunnflatene kommer fortsatt fra seksjonen "mobler" i modelldataene
(lest av symbolene på A20-02 og A20-03), og er de samme som webviseren bruker som hindre i «Gå inn».
Formene er lette utgaver av møblene i renderscenen (scene/interior_f.py): bokser, sylindre og noen
kuler. Stoler, nattbord, lamper, tepper og planter står ikke på tegningene. Alt er illustrasjon.

Farger er arbeidsfarger, ikke materialvalg.
"""
import math

import numpy as np

# materialnavn i GLB-filen: farge (lineær, som i modelldataenes "materialer")
MATERIALER = {
    "mobel_eik": {"farge": [0.60, 0.45, 0.30], "kilde": "Arbeidsfarge, illustrasjon"},
    "mobel_stoff": {"farge": [0.66, 0.63, 0.57], "kilde": "Arbeidsfarge, illustrasjon"},
    "mobel_sengetoy": {"farge": [0.88, 0.87, 0.84], "kilde": "Arbeidsfarge, illustrasjon"},
    "mobel_pledd": {"farge": [0.42, 0.36, 0.29], "kilde": "Arbeidsfarge, illustrasjon"},
    "mobel_skinn": {"farge": [0.10, 0.09, 0.09], "kilde": "Arbeidsfarge, illustrasjon"},
    "mobel_stol": {"farge": [0.26, 0.17, 0.11], "kilde": "Arbeidsfarge, illustrasjon"},
    "mobel_front": {"farge": [0.56, 0.54, 0.49], "kilde": "Arbeidsfarge, illustrasjon"},
    "mobel_hvit": {"farge": [0.86, 0.85, 0.82], "kilde": "Arbeidsfarge, illustrasjon"},
    "mobel_plate": {"farge": [0.80, 0.79, 0.75], "kilde": "Arbeidsfarge, illustrasjon"},
    "mobel_mork": {"farge": [0.05, 0.05, 0.05], "kilde": "Arbeidsfarge, illustrasjon"},
    "mobel_teppe": {"farge": [0.70, 0.67, 0.60], "kilde": "Arbeidsfarge, illustrasjon"},
    "mobel_plante": {"farge": [0.16, 0.28, 0.13], "kilde": "Arbeidsfarge, illustrasjon"},
    "mobel_potte": {"farge": [0.52, 0.30, 0.20], "kilde": "Arbeidsfarge, illustrasjon"},
    "mobel_lampe": {"farge": [1.0, 0.93, 0.80], "kilde": "Arbeidsfarge, illustrasjon"},
}


def _kule(cx, cy, cz, r, n=8, m=5):
    v, f = [], []
    for i in range(m + 1):
        t = math.pi * i / m
        for j in range(n):
            p = 2 * math.pi * j / n
            v.append([cx + r * math.sin(t) * math.cos(p), cy + r * math.sin(t) * math.sin(p), cz + r * math.cos(t)])
    for i in range(m):
        for j in range(n):
            a, b, c, d = i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j
            f += [[a, d, c], [a, c, b]]
    return np.array(v, float), np.array(f)


class Tegner:
    """Tegner hver form to ganger: for bolig A og speilet om skilleveggen for bolig B."""

    def __init__(self, d, speil, gulv):
        self.d, self.sp, self.g = d, speil, gulv

    def boks(self, mat, x, y, z):
        zz = (self.g + z[0], self.g + z[1])
        self.d.boks(mat, x, y, zz)
        self.d.boks(mat, (2 * self.sp - x[0], 2 * self.sp - x[1]), y, zz)

    def syl(self, mat, cx, cy, r, z, n=10):
        self.d.sylinder(mat, cx, cy, r, self.g + z[0], self.g + z[1], n)
        self.d.sylinder(mat, 2 * self.sp - cx, cy, r, self.g + z[0], self.g + z[1], n)

    def kule(self, mat, cx, cy, cz, r):
        v, f = _kule(cx, cy, self.g + cz, r)
        self.d.legg_til(mat, v, f)
        v2 = v.copy()
        v2[:, 0] = 2 * self.sp - v2[:, 0]
        self.d.legg_til(mat, v2, f[:, ::-1])

    # ---------------------------------------------------------------- former
    def stol(self, cx, cy, retning, mat="mobel_stol"):
        """Spisestol. retning: (dx, dy) dit stolen vender."""
        dx, dy = retning
        s = 215
        self.boks(mat, (cx - s, cx + s), (cy - s, cy + s), (430, 480))
        bx, by = cx - dx * (s - 25), cy - dy * (s - 25)
        self.boks(mat, (bx - (s if dy else 25), bx + (s if dy else 25)), (by - (s if dx else 25), by + (s if dx else 25)), (480, 960))
        for ix in (-1, 1):
            for iy in (-1, 1):
                self.boks("mobel_mork", (cx + ix * (s - 30) - 15, cx + ix * (s - 30) + 15), (cy + iy * (s - 30) - 15, cy + iy * (s - 30) + 15), (0, 430))

    def lenestol(self, x, y):
        """Lenestol med ryggen mot vest (lav x), som i modellen."""
        self.boks("mobel_eik", (x[0], x[0] + 40), y, (0, 620))
        self.boks("mobel_eik", x, (y[0], y[0] + 40), (0, 560))
        self.boks("mobel_eik", x, (y[1] - 40, y[1]), (0, 560))
        self.boks("mobel_skinn", (x[0] + 60, x[1]), (y[0] + 50, y[1] - 50), (260, 430))
        self.boks("mobel_skinn", (x[0] + 40, x[0] + 220), (y[0] + 50, y[1] - 50), (430, 1000))

    def sofa(self, x, y):
        """Sofa med ryggen mot skilleveggen (høy x)."""
        m = "mobel_stoff"
        self.boks(m, (x[0] + 30, x[1]), y, (110, 250))
        self.boks(m, (x[1] - 150, x[1]), y, (250, 700))
        self.boks(m, (x[0] + 20, x[1]), (y[0], y[0] + 170), (250, 600))
        self.boks(m, (x[0] + 20, x[1]), (y[1] - 170, y[1]), (250, 600))
        lo, hi = y[0] + 175, y[1] - 175
        w = (hi - lo) / 3
        for k in range(3):
            self.boks(m, (x[0], x[1] - 170), (lo + k * w + 8, lo + (k + 1) * w - 8), (250, 430))
            self.boks(m, (x[1] - 330, x[1] - 150), (lo + k * w + 14, lo + (k + 1) * w - 14), (430, 800))
        self.boks("mobel_pledd", (x[1] - 540, x[1] - 420), (y[0] + 210, y[0] + 640), (440, 840))

    def seng(self, x, y):
        """Seng. Hodeenden ligger mot veggen: høy x for dobbeltsenga, lav y for enkeltsengene."""
        langs_x = (x[1] - x[0]) > (y[1] - y[0])
        self.boks("mobel_eik", x, y, (120, 300))
        self.boks("mobel_sengetoy", (x[0] + 25, x[1] - 25), (y[0] + 15, y[1] - 15), (300, 560))
        if langs_x:
            self.boks("mobel_eik", (x[1] - 50, x[1]), (y[0] - 60, y[1] + 60), (0, 1020))
            n = 2
            w = (y[1] - y[0] - 60) / n
            for k in range(n):
                self.boks("mobel_hvit", (x[1] - 480, x[1] - 90), (y[0] + 50 + k * w, y[0] + 10 + (k + 1) * w), (560, 680))
            self.boks("mobel_pledd", (x[0] + 220, x[0] + 760), (y[0] - 30, y[1] + 30), (470, 590))
        else:
            self.boks("mobel_eik", (x[0] - 60, x[1] + 60), (y[0], y[0] + 50), (0, 1020))
            self.boks("mobel_hvit", (x[0] + 50, x[1] - 50), (y[0] + 90, y[0] + 480), (560, 680))
            self.boks("mobel_pledd", (x[0] - 30, x[1] + 30), (y[1] - 760, y[1] - 220), (470, 590))

    def skap(self, x, y, h, front, mat="mobel_front"):
        """Skap med sokkel og fuger mellom frontene."""
        self.boks("mobel_mork", (x[0] + 30, x[1] - 30), (y[0] + 30, y[1] - 30), (0, 100))
        self.boks(mat, x, y, (100, h))

    def bord(self, x, y, h, mat="mobel_eik", plate=35, bein=60, inn=100):
        self.boks(mat, x, y, (h - plate, h))
        for cx in (x[0] + inn, x[1] - inn):
            for cy in (y[0] + inn, y[1] - inn):
                self.boks(mat, (cx - bein / 2, cx + bein / 2), (cy - bein / 2, cy + bein / 2), (0, h - plate))

    def pendel(self, cx, cy, tak):
        self.syl("mobel_mork", cx, cy, 8, (tak - 640, tak), 6)
        self.kule("mobel_lampe", cx, cy, tak - 780, 150)

    def plante(self, cx, cy, h=1200):
        self.syl("mobel_potte", cx, cy, 170, (0, 330), 10)
        self.kule("mobel_plante", cx, cy, h * 0.62, h * 0.33)

    def nattbord(self, cx, cy):
        self.boks("mobel_eik", (cx - 245, cx + 245), (cy - 200, cy + 200), (440, 494))
        self.boks("mobel_eik", (cx - 245, cx + 245), (cy - 200, cy + 200), (120, 150))
        for ix in (-1, 1):
            for iy in (-1, 1):
                self.boks("mobel_eik", (cx + ix * 225 - 20, cx + ix * 225 + 20), (cy + iy * 180 - 20, cy + iy * 180 + 20), (0, 440))
        self.syl("mobel_hvit", cx, cy, 45, (494, 720), 8)
        self.syl("mobel_lampe", cx, cy, 110, (720, 890), 10)


def legg_mobler(d, modell, etasje):
    """Tegner møblene i én etasje inn i d (en Deler fra bygg_modell). Mål i husets akser, millimeter."""
    mob = modell.get("mobler")
    if not mob:
        return
    t = Tegner(d, mob["speil_om_x"], etasje["gulv"])
    tak = etasje["takhoyde"]
    for o in mob.get(etasje["id"], []):
        n, x, y, z = o["navn"], o["x"], o["y"], o["z"]
        if n.endswith(", rygg") or n == "Bordbein":
            continue                                  # tegnes sammen med hovedformen
        if n == "Seng":
            t.seng(x, y)
        elif n == "Sofa":
            t.sofa(x, y)
        elif n == "Lenestol":
            t.lenestol((x[0] - 150, x[1] + 40), y)
        elif n == "Sofabord":
            t.boks("mobel_plate", x, y, (340, 390))
            t.boks("mobel_eik", (x[0] + 40, x[1] - 40), (y[0] + 40, y[1] - 40), (0, 340))
        elif n == "Spisebord":
            t.bord(x, y, 740)
        elif n == "Kjøkkenøy":
            t.boks("mobel_mork", (x[0] + 50, x[1] - 50), (y[0] + 60, y[1] - 60), (0, 100))
            t.boks("mobel_eik", (x[0] + 20, x[1] - 20), (y[0] + 20, y[1] - 40), (100, 880))
            t.boks("mobel_front", (x[0] + 20, x[1] - 20), (y[1] - 40, y[1] - 20), (100, 880))
            t.boks("mobel_plate", x, y, (880, 900))
            t.boks("mobel_mork", (1380, 2160), (2900, 3420), (900, 906))
        elif n == "Benk":
            # benken langs vestveggen med hjørne og vask, som i renderscenen
            t.skap((209, 809), (4544, 6227), 880, "+x")
            t.skap((809, 1281), (5627, 6227), 880, "-y")
            t.boks("mobel_plate", (209, 811), (4544, 6227), (880, 900))
            t.boks("mobel_plate", (811, 1281), (5625, 6227), (880, 900))
            t.boks("mobel_mork", (330, 690), (4850, 5350), (900, 903))
        elif n == "Garderobe":
            t.skap(x, y, z[1], "+x", "mobel_hvit")
        elif n == "Servant":
            t.boks("mobel_eik", x, (y[0], y[1] - 20), (330, 790))
            t.boks("mobel_plate", (x[0] - 5, x[1] + 5), (y[0], y[1] + 8), (790, 808))
            t.syl("mobel_hvit", (x[0] + x[1]) / 2, (y[0] + y[1]) / 2 + 20, 200, (808, 930), 12)
            t.boks("mobel_plate", ((x[0] + x[1]) / 2 - 450, (x[0] + x[1]) / 2 + 450), (y[0], y[0] + 8), (1080, 1880))
        else:                                         # høyskap, kjøleskap
            t.skap(x, y, z[1], "")
    # Det som ikke står på tegningene: stoler, tepper, nattbord, lamper, planter
    if etasje["id"] == "e2":
        for cx, cy, r in ((1400, 880, (0, 1)), (2410, 870, (0, 1)), (1250, 1985, (0, -1)), (1790, 2000, (0, -1)),
                          (790, 1422, (1, 0)), (3030, 1422, (-1, 0))):
            t.stol(cx, cy, r)
        t.boks("mobel_teppe", (4250, 6700), (480, 2610), (0, 14))
        t.boks("mobel_teppe", (4300, 6200), (5880, 7990), (0, 14))
        for cx, cy in ((1430, 1422), (2380, 1422), (1300, 3161), (2210, 3161)):
            t.pendel(cx, cy, tak)
        t.plante(3560, 520, 1300)
        t.plante(430, 3560, 800)
        t.bord((6455, 7005), (2775, 3225), 548, plate=30, bein=30, inn=30)
        for cy in (5918, 7964):
            t.nattbord(6790, cy)
        # gulvlampe
        t.syl("mobel_mork", 4330, 300, 140, (0, 14), 10)
        t.syl("mobel_mork", 4330, 300, 9, (14, 1340), 6)
        t.syl("mobel_lampe", 4330, 300, 190, (1340, 1620), 10)
    else:
        for x0 in (3506, 6166):
            t.nattbord(x0 - 300, 470)
            t.boks("mobel_teppe", (x0 - 900, x0 + 500), (900, 2700), (0, 14))
