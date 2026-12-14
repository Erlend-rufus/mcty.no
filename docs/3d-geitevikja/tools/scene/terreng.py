"""Terreng, sjø og kartene som styrer materialer og bunnvegetasjon.

Høydene er målte: Kartverkets terrengmodell (1 m) rundt tomta, tomtas eget terreng fra tegningene
(bygg_modell.terreng) og høydedata ut til 3 km. Alt annet her (relieff i berget, sprekker, lav, tang,
tuer) er illustrasjon som legges oppå de målte flatene i materialet, og flytter ikke på dem med mer
enn noen desimeter.
"""
import os

import bpy
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd
from scipy.interpolate import RegularGridInterpolator

import bygg_modell
import terrengoppskrift as oppskrift
from felles import DATA, FRO, Mat, Tre, bilde, glb_til_blender, les_json, nett, samling

SJO_UNDER_M = 0.3       # som i bygg_omgivelser.py
MIN_SJO_M2 = 500
SJOBUNN_MAKS = -0.5
OVERGANG_M = 12.0
KART_RUTE = 0.5         # meter per bildepunkt i kartene
BERG_LYSHET = 0.54      # fase G: grå gneis med lav, mørkere enn det lyse svaberget i fase C til F (var 1,2)
BERG_TONE = (1.03, 1.0, 0.98)           # nøytral grå med et svakt varmt drag (var 1,2 / 1,0 / 0,8)
BERG_ROSA = (0.34, 0.215, 0.19)         # rosa årer (feltspat) i gneisen
BERG_LYS_ARE = (0.46, 0.44, 0.41)       # lyse årer (kvarts)
BERG_MOSE = 0.5                         # mose og mørk lav på flate partier av berget
BLOKK_TRINN = (0.42, 0.30)              # høydeforskjell mellom blokkene i de to sleppesettene, meter (var 0,26 og 0,18)
BLOKK_MYKHET = 0.14                     # avrunding av blokkantene. Lavt tall gir kantete, sprengt preg (var 0,3)
ENG_AV_LYNG = 0.72                      # fase G: andelen av kartets lyng som er gress og eng der det ikke er bratt
MATTE_LYSHET = 0.65     # lyng og gress i forhold til fargene som var stilt inn før lyset ble lagt om
LYNG_KLUMP = (0.40, 0.60, 0.72)     # terskler i støyen og styrke for de mørke tuene i lyngflaten
GRESS_TUE = 0.42                    # hvor mye mørkere det er mellom tuene i gresset
KNAUS_SKALA = 0.3       # knauser i lyngen: størrelsen på flekkene (om lag 3 m)
KNAUS_TERSKEL = 0.63    # høyere tall gir færre knauser
# Kystlynghei: gresset i kartet ligger i sammenhengende flater (søkk, og hager ved nabohusene). På avstand leses
# det som plen. En del av gressvekten flyttes derfor til lyng og mose i flekker på noen meter. Illustrasjon:
# kartene sier hvor det er flatt og fuktig nok til gress, ikke hva som faktisk vokser der.
HEI_FLEKK = (0.34, 0.54, 0.22)      # terskler i støyen, og andelen av gresset som blir lyng midt i en flekk
HEI_MOSE = 0.30                     # andelen av det gjenværende gresset som blir mose i moseflekkene
PLEN_VED_HUS = 0.3                  # andelen av lyngen som blir gress innenfor 9 m fra et nabohus (var 0,6)
FUKT = (0.60, 0.75, 0.38)           # fuktige flekker i lyng, gress og mose: terskler, og hvor mye mørkere de er
# Slepper i berget. Bredden måles i det strukne rommet til blokkene: 0,01 svarer til 5 til 20 cm.
SLEPPE_BREDDE = (0.003, 0.030)      # fra hårfin til en bred, gjengrodd renne, etter en støy langs sleppa
SLEPPE_BOLGE_M = 0.22               # hvor mye kantene bølger på nært hold, så sleppene ikke er rette streker
# Dybden i meter for de to settene. Grunne slepper: i lavt sollys kaster en dyp renne en skarp, svart skygge,
# og det er skyggen som får sleppa til å se tegnet ut. De brede er fylt med jord og er ikke dypere enn de smale.
SLEPPE_DYBDE = (0.05, 0.04)
SLEPPE_STYRKE = (0.15, 0.62)        # hvor mye av fargen i sleppa som vises, minst og mest langs sleppa


def glatt(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def fraktal(n, forste, oktaver, rng, demping=0.5):
    """Fraktal støy, n x n, omtrent -1 til 1. forste: antall bølger over bildet i første oktav."""
    ut, amp, tot = np.zeros((n, n)), 1.0, 0.0
    for o in range(oktaver):
        k = max(2, int(round(forste * 2 ** o)) + 3)
        g = rng.standard_normal((k, k))
        z = nd.zoom(g, n / (k - 3), order=3)[: n + 8, : n + 8]
        z = z[4: n + 4, 4: n + 4] if z.shape[0] >= n + 8 else np.pad(z, ((0, n), (0, n)), mode="reflect")[:n, :n]
        ut += amp * z
        tot += amp
        amp *= demping
    return np.clip(ut / tot * 1.6, -1, 1)


class Felt:
    """Alle rutenettene scenen trenger. Rad 0 er lengst sør, kolonne 0 lengst vest. Koordinater i modellens
    akser (meter fra modellorigo, x øst, y nord)."""

    def __init__(self, mod):
        self.mod = mod
        meta, dtm, dom = oppskrift.les_omgivelser()
        dtm, dom = dtm[::-1].copy(), dom[::-1].copy()
        self.ox, self.oy = mod["modellorigo"]["utm"]
        self.kote0 = mod["modellorigo"]["kote"]
        self.side = int(meta["side_m"])
        self.vest, self.sor = meta["vest"] - self.ox, meta["sor"] - self.oy
        s = self.side
        # rutesentre i 1 m-nettet
        self.x1 = self.vest + 0.5 + np.arange(s)
        self.y1 = self.sor + 0.5 + np.arange(s)
        X, Y = np.meshgrid(self.x1, self.y1)

        # tomtas eget terreng, slik det står i geitevikja.glb
        tt = bygg_modell.terreng(mod)
        te, tn = np.unique(tt["p"][:, 0]) - self.ox, np.unique(tt["p"][:, 1]) - self.oy
        tz = tt["ny"].reshape(len(tn), len(te)) - self.kote0
        self.tomt = tt
        self.tomt_z = RegularGridInterpolator((tn, te), tz)
        self.rekt = (te[0], tn[0], te[-1], tn[-1])
        self.tomt_akser = (te, tn)

        # sjø: sammenhengende flater under 0,3 m i terrengmodellen, sjøbunn fra høydedataene
        hd = les_json(os.path.join(DATA, "hoyde.json"))
        self.hd = hd
        merke, antall = nd.label(dtm < SJO_UNDER_M)
        areal = nd.sum(np.ones_like(dtm), merke, np.arange(1, antall + 1))
        sjo = np.isin(merke, 1 + np.flatnonzero(areal >= MIN_SJO_M2))
        fin = next(g for g in hd["rutenett"] if g["steg_m"] == 5)
        akse = lambda g, c: c - g["halv_m"] + g["steg_m"] * np.arange(len(g["z_dm"]))
        self.sx, self.sy = hd["senter_utm"][0] - self.ox, hd["senter_utm"][1] - self.oy
        dyp = RegularGridInterpolator((akse(fin, self.sy), akse(fin, self.sx)), np.array(fin["z_dm"]) / 10.0,
                                      bounds_error=False, fill_value=None)
        bunn = np.minimum(dyp(np.column_stack([Y.ravel(), X.ravel()])).reshape(X.shape), SJOBUNN_MAKS)
        # strandlinja glattes, ellers følger den rutekantene i trapper på 1 m
        andel = nd.gaussian_filter(sjo.astype(float), 1.1)
        t = glatt((andel - 0.25) / 0.5)
        bakke = dtm * (1 - t) + bunn * t
        self.sjo = sjo
        self.avstand_sjo = nd.distance_transform_edt(~sjo)          # meter fra land til nærmeste sjørute
        self.avstand_land = nd.distance_transform_edt(sjo)

        # overgang mot tomtas terreng
        r = self.rekt
        d_ut = np.hypot(np.maximum(np.maximum(r[0] - X, X - r[2]), 0), np.maximum(np.maximum(r[1] - Y, Y - r[3]), 0))
        kant = self.tomt_z(np.column_stack([np.clip(Y, r[1], r[3]).ravel(), np.clip(X, r[0], r[2]).ravel()])).reshape(X.shape)
        w = glatt(d_ut / OVERGANG_M)
        self.h1 = kant * (1 - w) + bakke * w                         # scenens bakke i 1 m-nettet
        self.d_inn = np.minimum(np.minimum(X - r[0], r[2] - X), np.minimum(Y - r[1], r[3] - Y))
        self.dtm, self.dom = dtm, dom
        self._h1 = RegularGridInterpolator((self.y1, self.x1), self.h1, bounds_error=False, fill_value=None)

    # -- oppslag
    def bakke(self, x, y):
        """Scenens bakkehøyde (kote) i punktene x, y."""
        x, y = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float))
        r = self.rekt
        inne = (x >= r[0]) & (x <= r[2]) & (y >= r[1]) & (y <= r[3])
        z = self._h1(np.column_stack([np.clip(y, self.y1[0], self.y1[-1]), np.clip(x, self.x1[0], self.x1[-1])]))
        if inne.any():
            z[inne] = self.tomt_z(np.column_stack([y[inne], x[inne]]))
        return z

    def kartpunkt(self, x, y):
        """Bildepunkt (kolonne, rad) i kartene for modellkoordinater."""
        return (np.asarray(x) - self.vest) / KART_RUTE, (np.asarray(y) - self.sor) / KART_RUTE

    # -- kart
    def lag_kart(self, mappe, nabobygg, husflater, murlinjer, plata_flater=None):
        """Regner ut vektene i terrengoppskriften og maskene, i 0,5 m ruter, og lagrer dem som bilder.
        plata_flater: flatene i den planerte flaten slik de står i scenen (liste av omriss i modellens akser).
        Brukes når platåkanten er rettet mot muren (kant_mot_mur.py), ellers leses flaten fra rutenettet."""
        os.makedirs(mappe, exist_ok=True)
        K = int(self.side / KART_RUTE)
        xk = self.vest + (np.arange(K) + 0.5) * KART_RUTE
        yk = self.sor + (np.arange(K) + 0.5) * KART_RUTE
        X, Y = np.meshgrid(xk, yk)
        H = self.bakke(X.ravel(), Y.ravel()).reshape(K, K)
        helning, kurv, _ = oppskrift.terrengkart(H, None, KART_RUTE)
        opp = lambda a, orden=1: nd.map_coordinates(a, [(Y - self.y1[0]).ravel(), (X - self.x1[0]).ravel()], order=orden, mode="nearest").reshape(K, K)
        tre = opp(np.clip(nd.median_filter(self.dom - self.dtm, 3), 0, None))

        def tegn(polygoner=(), linjer=(), bredde=1):
            im = Image.new("L", (K, K), 0)
            d = ImageDraw.Draw(im)
            for p in polygoner:
                d.polygon([tuple(q) for q in np.column_stack(self.kartpunkt(*np.asarray(p).T))], fill=255)
            for l in linjer:
                d.line([tuple(q) for q in np.column_stack(self.kartpunkt(*np.asarray(l).T))], fill=255, width=bredde)
            return np.asarray(im) > 0

        grense = np.array(self.mod["tomt"]["grense"]) - [self.ox, self.oy]
        i_tomt = tegn([grense])
        tt = self.tomt
        te, tn = self.tomt_akser
        plata_r = RegularGridInterpolator((tn, te), tt["plata"].reshape(len(tn), len(te)).astype(float), bounds_error=False, fill_value=0.0)
        plata = plata_r(np.column_stack([Y.ravel(), X.ravel()])).reshape(K, K) > 0.5
        if plata_flater is not None:
            plata = tegn(plata_flater)
        hus = tegn(husflater)
        nabo = tegn([b["fot"] for b in nabobygg])
        mur = tegn(linjer=murlinjer, bredde=2)
        tre[nd.binary_dilation(i_tomt, iterations=2)] = 0.0          # tomta bygges ut

        rng = np.random.default_rng(FRO)
        stoy = np.clip(0.75 * fraktal(K, 9, 4, rng) + 0.35 * fraktal(K, 60, 3, rng), -1, 1)
        w = oppskrift.vekter(H + self.kote0, helning, kurv, stoy, tre)
        berg, lyng, gress, mose, fj = (w[k] for k in ("berg", "lyng", "gress", "mose", "fjaere"))
        # rundt nabohusene er det oftere plen enn lyng der det er flatt
        naer = glatt(1 - nd.distance_transform_edt(~nabo) * KART_RUTE / 9.0) * (1 - oppskrift.ss(8, 18, helning))
        flytt = PLEN_VED_HUS * naer * lyng
        gress, lyng = gress + flytt, lyng - flytt
        # fase G: stedet har mest gress og eng mellom berget. Lyngen blir igjen i bratte og skrinne partier
        eng = ENG_AV_LYNG * lyng * (1 - oppskrift.ss(16, 30, helning))
        gress, lyng = gress + eng, lyng - eng
        land = np.maximum(1 - fj, 1e-3)
        rgb = np.stack([berg / land, gress / land, mose / land], -1)
        Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)[::-1]).save(os.path.join(mappe, "vekter.png"))

        sperret = plata | hus | nabo | mur
        vekst = 1.0 - sperret
        relieff = np.minimum(vekst, 1 - glatt(nd.gaussian_filter(sperret.astype(float), 2.0) * 2.2))
        skog = oppskrift.ss(2, 6, tre)
        sjo_k = opp(self.sjo.astype(float)) > 0.5
        grunt = 1 - glatt(opp(self.avstand_land) / 9.0)             # 1 ved strandlinja, 0 fra 9 m ut i sjøen
        masker = np.stack([vekst, skog, grunt], -1)
        Image.fromarray((np.clip(masker, 0, 1) * 255 + 0.5).astype(np.uint8)[::-1]).save(os.path.join(mappe, "masker.png"))
        rel = np.stack([relieff, relieff, relieff], -1)
        Image.fromarray((np.clip(rel, 0, 1) * 255 + 0.5).astype(np.uint8)[::-1]).save(os.path.join(mappe, "relieff.png"))
        self.kart = {"H": H, "helning": helning, "kurv": kurv, "tre": tre, "vekst": vekst, "berg": berg, "lyng": lyng,
                     "gress": gress, "mose": mose, "fjaere": fj, "xk": xk, "yk": yk, "nabo": nabo, "i_tomt": i_tomt,
                     "sperret": sperret, "plata": plata, "sjo": sjo_k}
        landmaske = (fj < 0.5) & ~sperret
        return {k: round(float(v[landmaske].mean()), 3) for k, v in (("berg", berg), ("lyng", lyng), ("gress", gress), ("mose", mose))}

    def kartverdi(self, navn, x, y):
        k = self.kart[navn]
        c, r = self.kartpunkt(x, y)
        K = k.shape[0]
        return k[np.clip(np.asarray(r).astype(int), 0, K - 1), np.clip(np.asarray(c).astype(int), 0, K - 1)]


# ------------------------------------------------------------------ nett

def rutenett_firkanter(nx, ny):
    idx = np.arange(nx * ny).reshape(ny, nx)
    return np.column_stack([idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()])


def underdel(o, type_="CATMULL_CLARK", px=1.0):
    """Adaptiv underdeling i Cycles: flatene deles til omtrent px bildepunkter, sett fra kameraet."""
    m = o.modifiers.new("underdeling", "SUBSURF")
    m.subdivision_type = type_
    m.levels = m.render_levels = 0
    m.use_adaptive_subdivision = True
    m.adaptive_space = "PIXEL"
    m.adaptive_pixel_size = px
    return m


def bygg_terreng(felt, mats):
    saml = samling("terreng")
    s = felt.side
    X, Y = np.meshgrid(felt.x1, felt.y1)
    # ---- nært terreng: 1 m-nettet, målte høyder i rutesentrene. Innenfor tomteutsnittet ligger tomtas eget
    # terreng, så nettet senkes litt under det og kuttes lenger inn.
    z = felt.h1.copy()
    inn = felt.d_inn
    z -= np.where(inn > 0, 0.04 + 0.5 * np.clip(inn / 1.0, 0, 1), 0.0)
    f = rutenett_firkanter(s, s)
    behold = ~(inn.ravel()[f] > 1.6).all(axis=1)
    naer = nett("terreng-naer", np.column_stack([X.ravel(), Y.ravel(), z.ravel()]), f[behold], saml, [mats["terreng"]], glatt=True)
    underdel(naer, "CATMULL_CLARK")
    # ---- tomtas terreng og planert flate, nøyaktig som i geitevikja.glb
    tt = felt.tomt
    v = glb_til_blender(bygg_modell.til_modell(felt.mod, tt["p"][:, 0], tt["p"][:, 1], tt["ny"]))
    pf = tt["plata"][tt["flater"]].all(axis=1)
    fl = tt["flater"]                                                # GLB til Blender er en dreining, omløpsretningen står
    tomt = nett("terreng-tomt", v, np.ascontiguousarray(fl[~pf]), saml, [mats["terreng"]], glatt=True)
    plata = nett("plata", v, np.ascontiguousarray(fl[pf]), saml, [mats["plata"]], glatt=True)
    for o in (tomt, plata):
        underdel(o, "SIMPLE")
    # ---- fjernt terreng: 5 m ut til 350 m og 50 m ut til 3 km
    hd = felt.hd
    deler_v, deler_f, n0 = [], [], 0
    indre = (felt.vest, felt.sor, felt.vest + s, felt.sor + s)
    for steg, kant, senk in ((5, 10.0, 0.4), (50, 60.0, 2.0)):
        g = next(q for q in hd["rutenett"] if q["steg_m"] == steg)
        zz = np.maximum(np.array(g["z_dm"]) / 10.0, -6.0) - felt.kote0
        n = zz.shape[0]
        ax = felt.sx - g["halv_m"] + steg * np.arange(n)
        ay = felt.sy - g["halv_m"] + steg * np.arange(n)
        GX, GY = np.meshgrid(ax, ay)
        d = np.minimum(np.minimum(GX - indre[0], indre[2] - GX), np.minimum(GY - indre[1], indre[3] - GY))   # positiv innenfor
        zz = zz - np.where(d > 0, senk * np.clip(d / kant, 0, 1), 0.0)
        ff = rutenett_firkanter(n, n)
        behold = ~(d.ravel()[ff] > kant).all(axis=1)
        deler_v.append(np.column_stack([GX.ravel(), GY.ravel(), zz.ravel()]))
        deler_f.append(ff[behold] + n0)
        n0 += n * n
        indre = (ax[0], ay[0], ax[-1], ay[-1])
    fjern = nett("terreng-fjern", np.vstack(deler_v), np.vstack(deler_f), saml, [mats["fjernterreng"]], glatt=True)
    for o in (naer, tomt, plata, fjern):
        o["mcty_kilde"] = {"terreng-naer": "Kartverket NHM DTM 1 m", "terreng-tomt": "tegningene, bygg_modell.terreng",
                           "plata": "tegningene, bygg_modell.terreng", "terreng-fjern": "Kartverket høydedata 5 m og 50 m"}[o.name]
    return naer, tomt, plata, fjern


def bygg_sjo(mat):
    saml = samling("sjo")
    ringer = [0.0, 60, 150, 300, 600, 1200, 2500, 5000, 10000, 20000]
    n = 96
    v, f = [(0.0, 0.0, 0.0)], []
    for r in ringer[1:]:
        v += [(r * np.cos(a), r * np.sin(a), 0.0) for a in np.linspace(0, 2 * np.pi, n, endpoint=False)]
    for i in range(n):
        f.append((0, 1 + i, 1 + (i + 1) % n))
    for k in range(len(ringer) - 2):
        a0, b0 = 1 + k * n, 1 + (k + 1) * n
        for i in range(n):
            j = (i + 1) % n
            f.append((a0 + i, b0 + i, b0 + j, a0 + j))
    o = nett("sjo", np.array(v), f, saml, [mat], glatt=True)
    o["mcty_kilde"] = "havflaten på kote 0"
    return o


# ------------------------------------------------------------------ vekter i noder (materiale og geometrinoder)

def vekter_noder(t, pos, les, felt):
    """Leser kartene og gjør overgangene skarpe med fin støy. Samme noder brukes i terrengmaterialet og i
    geometrinodene som strør bunnvegetasjon, så tuene står der materialet viser jord.
    t: Tre. pos: verdensposisjon. les(navn, uv) gir fargen i et kart."""
    p = t.xyz(pos)
    u = t.math("DIVIDE", t.math("SUBTRACT", p[0], felt.vest), float(felt.side))
    v = t.math("DIVIDE", t.math("SUBTRACT", p[1], felt.sor), float(felt.side))
    uv = t.vek(u, v, 0.0)
    vk = t.xyz(les("vekter", uv))
    mk = t.xyz(les("masker", uv))
    rl = t.xyz(les("relieff", uv))
    # støyen leses i grunnrisset. Da er den lik før og etter forskyvningen, som bare går loddrett
    flat = t.vek(p[0], p[1], 0.0)
    n1 = t.xyz(t.stoy(flat, 1.7, 3.0, 0.55, farge=True))
    n2 = t.stoy(t.vmath("ADD", flat, (31.7, 11.3, 5.1)), 2.3, 2.0, 0.5)
    k = 0.42
    # kystlynghei: flekker av lyng og mose i det kartet har som gress (se HEI_FLEKK)
    hei = t.trapp(HEI_FLEKK[0], HEI_FLEKK[1], t.stoy(t.vmath("ADD", flat, (13.0, 57.0, 0.0)), 0.13, 3.0, 0.55, forvrengning=0.4))
    g_rest = t.math("MULTIPLY", vk[1], t.math("SUBTRACT", 1.0, t.math("MULTIPLY", hei, HEI_FLEKK[2])))
    moseflekk = t.trapp(0.54, 0.70, t.stoy(t.vmath("ADD", flat, (91.0, 23.0, 0.0)), 0.21, 2.0, 0.5))
    g_mose = t.math("MULTIPLY", g_rest, t.math("MULTIPLY", moseflekk, HEI_MOSE))
    vk_gress = t.math("SUBTRACT", g_rest, g_mose)
    vk_mose = t.math("ADD", vk[2], g_mose)
    rest = t.math("SUBTRACT", 1.0, t.math("ADD", t.math("ADD", vk[0], vk_gress), vk_mose), klem=True)
    # knauser: berg i dagen som småflekker i lyngen, flere der kartet har berg i nærheten. Illustrasjon
    kn = t.stoy(t.vmath("ADD", flat, (71.3, 18.9, 0.0)), KNAUS_SKALA, 3.0, 0.55, forvrengning=0.6)
    terskel = t.math("SUBTRACT", KNAUS_TERSKEL, t.math("MULTIPLY", vk[0], 0.22))
    knaus = t.math("MULTIPLY", t.trapp(0.0, 0.07, t.math("SUBTRACT", kn, terskel)), t.math("MULTIPLY", mk[0], t.trapp(0.15, 0.5, rest)))
    raa = {
        "berg": t.math("ADD", t.math("ADD", vk[0], t.math("MULTIPLY", knaus, 0.95)), t.math("MULTIPLY", t.math("SUBTRACT", n1[0], 0.5), k)),
        "gress": t.math("ADD", vk_gress, t.math("MULTIPLY", t.math("SUBTRACT", n1[1], 0.5), k)),
        "mose": t.math("ADD", vk_mose, t.math("MULTIPLY", t.math("SUBTRACT", n1[2], 0.5), k * 0.7)),
        "lyng": t.math("ADD", rest, t.math("MULTIPLY", t.math("SUBTRACT", n2, 0.5), k)),
    }
    skarp = {n: t.math("POWER", t.math("MAXIMUM", s, 0.0), 4.0) for n, s in raa.items()}
    tot = t.math("ADD", t.math("ADD", skarp["berg"], skarp["gress"]), t.math("ADD", skarp["mose"], t.math("ADD", skarp["lyng"], 1e-5)))
    hoyde = t.math("ADD", p[2], felt.kote0)
    fj = t.math("SUBTRACT", 1.0, t.trapp(0.35, 1.25, t.math("ADD", hoyde, t.math("MULTIPLY", t.math("SUBTRACT", n2, 0.5), 0.5))))
    land = t.math("SUBTRACT", 1.0, fj)
    ut = {n: t.math("MULTIPLY", t.math("DIVIDE", s, tot), land) for n, s in skarp.items()}
    ut.update({"fjaere": fj, "vekst": mk[0], "skog": mk[1], "grunt": mk[2], "relieff": rl[0], "hoyde": hoyde, "uv": uv,
               "stoy": n2, "stoy3": n1, "flat": flat})
    return ut


def _blokker(t, vektor, skala, mykhet=BLOKK_MYKHET):
    """Avlange blokker mellom slepper: (høyde per blokk 0 til 1 med avrundede kanter, avstand til nærmeste sleppe)."""
    n = t.ny("ShaderNodeTexVoronoi", feature="SMOOTH_F1")
    t.sett(n.inputs["Vector"], vektor)
    t.sett(n.inputs["Scale"], skala)
    t.sett(n.inputs["Smoothness"], mykhet)
    kant = t.voronoi(vektor, skala, "DISTANCE_TO_EDGE")
    return t.xyz(n.outputs["Color"])[0], kant


def relieff_noder(t, pos, w):
    """Høyden (meter, loddrett) som legges oppå det målte terrenget: sva, blokker og slepper i berget, tuer i lyng
    og gress. Avhenger bare av posisjonen og kartene, så tilstøtende nett får samme forskyvning, og
    bunnvegetasjonen (geometrinoder) står på den samme flaten."""
    pos = w["flat"]
    # berg: runde sva på 3 til 6 m, former på en meter, og blokker som står litt høyere og lavere enn naboen
    b0 = t.math("SUBTRACT", t.stoy(pos, 0.2, 2.0, 0.5), 0.5)
    b1 = t.math("SUBTRACT", t.stoy(pos, 0.75, 3.0, 0.55), 0.5)
    b2 = t.math("SUBTRACT", t.stoy(pos, 3.1, 3.0, 0.6), 0.5)
    forst = t.vmath("SCALE", t.vmath("SUBTRACT", t.stoy(pos, 0.3, 2.0, 0.5, farge=True), (0.5, 0.5, 0.5)), skala=1.4)
    # Kantene mellom blokkene er rette linjestykker. En fin forvrengning får dem til å bølge, så de ikke ser tegnet ut.
    bolge = t.vmath("SCALE", t.vmath("SUBTRACT", t.stoy(t.vmath("ADD", pos, (5.0, 61.0, 0.0)), 1.9, 2.0, 0.5, farge=True), (0.5, 0.5, 0.5)),
                    skala=SLEPPE_BOLGE_M)
    q = t.vmath("ADD", t.vmath("ADD", pos, forst), bolge)
    # to sett slepper, som i gneis: det ene langs strøket (omtrent nord-sør), det andre på tvers og sjeldnere
    blokk1, s1 = _blokker(t, t.vmath("MULTIPLY", q, (1.0, 0.26, 0.6)), 0.36)
    blokk2, s2 = _blokker(t, t.vmath("ADD", t.vmath("MULTIPLY", q, (0.3, 1.0, 0.6)), (7.0, 3.0, 1.0)), 0.21)
    felt1 = t.trapp(0.3, 0.55, t.stoy(pos, 0.06, 2.0, 0.5))
    felt2 = t.trapp(0.42, 0.66, t.stoy(t.vmath("ADD", pos, (40.0, 13.0, 0.0)), 0.08, 2.0, 0.5))
    # Bredden varierer langs sleppa, fra hårfin til en bred renne med jord og vekst, og sleppa er borte i partier.
    # Kanten er en myk overgang over hele bredden, ikke en strek med fast tykkelse.
    bred1 = t.trapp(0.3, 0.78, t.stoy(t.vmath("ADD", pos, (17.0, 5.0, 0.0)), 0.42, 2.0, 0.5))
    bred2 = t.trapp(0.3, 0.78, t.stoy(t.vmath("ADD", pos, (63.0, 29.0, 0.0)), 0.42, 2.0, 0.5))
    stykke1 = t.trapp(0.34, 0.54, t.stoy(t.vmath("ADD", pos, (3.0, 29.0, 0.0)), 0.21, 3.0, 0.55))
    stykke2 = t.trapp(0.38, 0.58, t.stoy(t.vmath("ADD", pos, (47.0, 81.0, 0.0)), 0.21, 3.0, 0.55))
    b_lo, b_hi = SLEPPE_BREDDE
    w1 = t.math("ADD", b_lo, t.math("MULTIPLY", bred1, b_hi - b_lo))
    w2 = t.math("ADD", b_lo, t.math("MULTIPLY", bred2, (b_hi - b_lo) * 0.75))
    sprekk1 = t.math("MULTIPLY", t.math("SUBTRACT", 1.0, t.trapp(0.0, w1, s1)), t.math("MULTIPLY", felt1, stykke1))
    sprekk2 = t.math("MULTIPLY", t.math("SUBTRACT", 1.0, t.trapp(0.0, w2, s2)), t.math("MULTIPLY", felt2, stykke2))
    trinn = t.math("ADD", t.math("MULTIPLY", t.math("MULTIPLY", t.math("SUBTRACT", blokk1, 0.5), felt1), BLOKK_TRINN[0]),
                   t.math("MULTIPLY", t.math("MULTIPLY", t.math("SUBTRACT", blokk2, 0.5), felt2), BLOKK_TRINN[1]))
    berg = t.math("ADD", t.math("ADD", t.math("MULTIPLY", b0, 0.55), t.math("MULTIPLY", b1, 0.16)), t.math("ADD", t.math("MULTIPLY", b2, 0.03), trinn))
    berg = t.math("SUBTRACT", berg, t.math("ADD", t.math("MULTIPLY", sprekk1, SLEPPE_DYBDE[0]), t.math("MULTIPLY", sprekk2, SLEPPE_DYBDE[1])))
    berg = t.math("ADD", berg, 0.12)                                  # berget stikker opp av jorda rundt
    # lyng: tuer. gress: lavere tuer. mose: puter
    l1 = t.stoy(pos, 1.25, 3.0, 0.6)
    lyng = t.math("ADD", 0.0, t.math("MULTIPLY", t.math("POWER", t.math("MAXIMUM", l1, 0.0), 1.6), 0.36))
    g1 = t.stoy(t.vmath("ADD", pos, (3.0, 9.0, 0.0)), 2.2, 2.0, 0.5)
    gress = t.math("ADD", 0.0, t.math("MULTIPLY", g1, 0.12))
    mose = t.math("ADD", 0.02, t.math("MULTIPLY", l1, 0.08))
    tang = t.math("ADD", t.math("MULTIPLY", t.stoy(pos, 3.0, 3.0, 0.6), 0.10),
                  t.math("MULTIPLY", t.math("ADD", t.math("MULTIPLY", b0, 0.5), t.math("MULTIPLY", b1, 0.2)), 0.8))
    h = t.math("MULTIPLY", berg, w["berg"])
    for n, v in (("lyng", lyng), ("gress", gress), ("mose", mose), ("fjaere", tang)):
        h = t.math("ADD", h, t.math("MULTIPLY", v, w[n]))
    return t.math("MULTIPLY", h, w["relieff"]), {"sprekk1": sprekk1, "sprekk2": sprekk2, "b1": b1, "l1": l1, "b0": b0,
                                                 "blokk1": blokk1, "blokk2": blokk2, "bred1": bred1, "bred2": bred2}


# ------------------------------------------------------------------ materialer

def mat_terreng(felt, kartmappe, res):
    m = Mat("MCTY_terreng")
    cyc = os.path.join(res, "materialer", "mcty")
    ekstra = os.path.join(res, "materialer")
    pos = m.posisjon()

    def les(navn, uv):
        n = m.ny("ShaderNodeTexImage", extension="EXTEND", interpolation="Cubic")
        n.image = bilde(os.path.join(kartmappe, navn + ".png"), False)
        m.kobl(uv, n.inputs["Vector"])
        return n.outputs["Color"]

    w = vekter_noder(m, pos, les, felt)
    hoyde_rel, d = relieff_noder(m, pos, w)
    hz = w["hoyde"]
    nz = m.xyz(m.geo.outputs["Normal"])[2]
    bratt = m.trapp(0.85, 0.55, nz)                                   # 1 på bratte flater

    # ---------- berg
    p3 = m.vmath("SCALE", pos, skala=1.0 / 3.0)
    lav = m.tekstur(f"{ekstra}/mossy_rock/mossy_rock_diff_2k.jpg", p3, True, boks=True)
    lav_n = m.tekstur(f"{ekstra}/mossy_rock/mossy_rock_nor_gl_2k.jpg", p3, False, boks=True)
    gra = m.tekstur(f"{cyc}/berg_farge_2k.jpg", m.vmath("SCALE", pos, skala=1.0 / 5.3), True)
    stor = m.tekstur(f"{ekstra}/aerial_rocks_02/aerial_rocks_02_diff_2k.jpg", m.vmath("SCALE", pos, skala=1.0 / 46.0), True)
    flekk = m.trapp(0.38, 0.62, m.stoy(pos, 0.11, 4.0, 0.6))
    berg = m.bland(m.math("MULTIPLY", flekk, 0.55), m.fsm(gra, metning=0.45, verdi=1.0), m.fsm(lav, metning=0.5, verdi=0.95))
    # teksturene er flate i tonen. Kontrasten økes, så årer, korn og flekker står fram i lavt lys
    snitt = (0.17, 0.165, 0.155)
    berg = m.vmath("ADD", m.vmath("SCALE", m.vmath("SUBTRACT", berg, snitt), skala=1.7), snitt)
    berg = m.vmath("SCALE", m.vmath("MAXIMUM", berg, (0.02, 0.02, 0.02)), skala=BERG_LYSHET)
    tone = m.math("ADD", 0.62, m.math("MULTIPLY", m.gra(stor), 2.2))
    berg = m.vmath("SCALE", berg, skala=m.math("MINIMUM", tone, 1.3))
    # blokkene mellom sleppene har litt ulik tone, og gneisen er varm og lys i bunnen
    berg = m.vmath("SCALE", berg, skala=m.math("ADD", 0.74, m.math("MULTIPLY", d["blokk1"], 0.34)))
    berg = m.vmath("SCALE", berg, skala=m.math("ADD", 0.84, m.math("MULTIPLY", d["blokk2"], 0.30)))
    berg = m.vmath("MULTIPLY", berg, BERG_TONE)
    # Årer i gneisen: smale bånd langs strøket, rosa (feltspat) og lyse (kvarts), brutt opp i stykker.
    # Båndene er støy som er strukket i tre akser, så de følger berget også i loddrette skjæringer.
    pa = m.vmath("ADD", m.vmath("MULTIPLY", pos, (0.22, 1.9, 1.5)), m.vmath("SCALE", m.stoy(pos, 0.35, 2.0, 0.5, farge=True), skala=1.6))
    a1 = m.stoy(pa, 1.0, 3.0, 0.55)
    a2 = m.stoy(m.vmath("ADD", pa, (19.0, 7.0, 3.0)), 1.7, 3.0, 0.55)
    felt_a = m.trapp(0.38, 0.6, m.stoy(m.vmath("ADD", pos, (11.0, 43.0, 0.0)), 0.09, 3.0, 0.55))
    rosa = m.math("MULTIPLY", m.math("MULTIPLY", m.trapp(0.44, 0.48, a1), m.trapp(0.6, 0.56, a1)), felt_a)
    # brede rosa og beige soner, som i skjæringene langs veien: store flekker der feltspaten dominerer
    sone = m.trapp(0.5, 0.66, m.stoy(m.vmath("ADD", m.vmath("MULTIPLY", pos, (0.5, 1.0, 1.0)), (77.0, 5.0, 31.0)), 0.16, 4.0, 0.6, forvrengning=0.8))
    berg = m.bland(m.math("MULTIPLY", sone, 0.3), berg, m.vmath("MULTIPLY", berg, (1.42, 1.1, 0.98)))
    lys_are = m.math("MULTIPLY", m.trapp(0.485, 0.5, a2), m.trapp(0.53, 0.515, a2))
    berg = m.bland(m.math("MULTIPLY", rosa, 0.7), berg, (*BERG_ROSA, 1.0))
    berg = m.bland(m.math("MULTIPLY", lys_are, 0.55), berg, (*BERG_LYS_ARE, 1.0))
    # skorpelav: mørke grå flekker og enkelte bleke, tettest der berget er gammelt og urørt
    lavstoy = m.stoy(pos, 2.2, 5.0, 0.7)
    mork_lav = m.math("MULTIPLY", m.trapp(0.44, 0.6, lavstoy), m.trapp(0.26, 0.56, m.stoy(pos, 0.17, 3.0, 0.5)))
    berg = m.bland(m.math("MULTIPLY", mork_lav, 0.72), berg, (0.055, 0.057, 0.055, 1.0))
    blek_lav = m.trapp(0.66, 0.74, m.stoy(m.vmath("ADD", pos, (9.0, 2.0, 5.0)), 3.4, 4.0, 0.7))
    berg = m.bland(m.math("MULTIPLY", blek_lav, 0.5), berg, (0.52, 0.54, 0.47, 1.0))
    # mose og mørkegrønn lav i flekker der berget ligger flatt nok til at det samler seg jord og fukt
    bergmose = m.math("MULTIPLY", m.trapp(0.52, 0.68, m.stoy(m.vmath("ADD", pos, (41.0, 3.0, 17.0)), 0.9, 4.0, 0.65)), m.trapp(0.7, 0.93, nz))
    berg = m.bland(m.math("MULTIPLY", bergmose, BERG_MOSE), berg, (0.035, 0.055, 0.02, 1.0))
    # Slepper: de smale er en svak, mørk skygge. De brede er fylt med jord, mose og lyng, som i virkelige svaberg.
    # Fargen skifter langs sleppa, og styrken varierer, så de ikke står som streker med én farge.
    ujevn = m.trapp(0.3, 0.75, m.stoy(w["flat"], 0.8, 2.0, 0.5), ut=SLEPPE_STYRKE)
    vekst_i = m.rampe(m.stoy(m.vmath("ADD", w["flat"], (23.0, 9.0, 0.0)), 1.1, 3.0, 0.6),
                      [(0.32, (0.046, 0.041, 0.031, 1)), (0.5, (0.058, 0.08, 0.028, 1)), (0.7, (0.105, 0.068, 0.03, 1))])
    for sp, br in ((d["sprekk1"], d["bred1"]), (d["sprekk2"], d["bred2"])):
        fyll = m.bland(br, (0.05, 0.047, 0.04, 1.0), vekst_i)
        berg = m.bland(m.math("MULTIPLY", sp, ujevn), berg, fyll)
    # vannsig på bratte flater
    sig = m.stoy(m.vmath("MULTIPLY", pos, (1.3, 1.3, 0.12)), 1.0, 3.0, 0.6)
    berg = m.vmath("SCALE", berg, skala=m.math("SUBTRACT", 1.0, m.math("MULTIPLY", m.math("MULTIPLY", bratt, m.trapp(0.45, 0.7, sig)), 0.45)))
    # soner ved sjøen: gul lav øverst, svart belte, rur
    gul = m.math("MULTIPLY", m.trapp(0.56, 0.7, m.stoy(pos, 1.4, 4.0, 0.7)),
                 m.math("MULTIPLY", m.trapp(2.0, 3.5, hz), m.trapp(11.0, 6.0, hz)))
    berg = m.bland(m.math("MULTIPLY", gul, 0.75), berg, (0.42, 0.25, 0.035, 1.0))
    svart = m.math("MULTIPLY", m.trapp(0.9, 1.5, hz), m.trapp(3.4, 2.2, m.math("ADD", hz, m.math("MULTIPLY", w["stoy"], 1.2))))
    berg = m.bland(m.math("MULTIPLY", svart, 0.8), berg, (0.022, 0.022, 0.02, 1.0))
    berg_ruhet = m.math("SUBTRACT", 0.88, m.math("MULTIPLY", svart, 0.25))

    # ---------- fjære: rur over, tang under
    pf = m.vmath("SCALE", pos, skala=1.0 / 3.0)
    fj_t = m.tekstur(f"{cyc}/fjaere_farge_2k.jpg", pf, True, boks=True)
    tang_stoy = m.stoy(pos, 2.4, 4.0, 0.65)
    tang = m.rampe(tang_stoy, [(0.25, (0.02, 0.016, 0.006, 1)), (0.55, (0.085, 0.06, 0.012, 1)), (0.8, (0.16, 0.12, 0.03, 1))])
    rur = m.math("MULTIPLY", m.trapp(0.45, 0.8, hz), m.trapp(0.35, 0.6, m.stoy(pos, 5.0, 3.0, 0.6)))
    fjaere = m.bland(m.trapp(0.75, 0.25, hz), m.vmath("SCALE", fj_t, skala=0.8), tang)
    fjaere = m.bland(m.math("MULTIPLY", rur, 0.35), fjaere, (0.2, 0.19, 0.16, 1.0))
    fjaere_ruhet = m.trapp(0.2, 0.9, hz, ut=(0.22, 0.6))

    # ---------- lyng, gress, mose
    def flate(navn, flis):
        vek = m.vmath("SCALE", pos, skala=1.0 / flis)
        return (m.tekstur(f"{cyc}/{navn}_farge_2k.jpg", vek, True), m.tekstur(f"{cyc}/{navn}_normal_2k.png", vek, False),
                m.tekstur(f"{cyc}/{navn}_ruhet_2k.jpg", vek, False))

    lyng_c, lyng_n, lyng_r = flate("lyng", 2.5)
    gress_c, gress_n, gress_r = flate("gress", 2.5)
    mose_c, mose_n, mose_r = flate("mose", 2.0)
    strå = m.tekstur(f"{ekstra}/forrest_ground_01/forrest_ground_01_diff_2k.jpg", m.vmath("SCALE", pos, skala=1.0 / 2.7), True)
    # lyng: brun og olivengrønn bunn, med lilla slør der den blomstrer og gult gress imellom
    lv = m.stoy(pos, 0.45, 3.0, 0.6)
    lyng = m.vmath("MULTIPLY", lyng_c, m.rampe(lv, [(0.25, (2.4, 1.5, 1.0, 1)), (0.5, (2.1, 1.6, 0.95, 1)), (0.75, (2.7, 1.4, 1.5, 1))]))
    lyng = m.vmath("SCALE", lyng, skala=m.math("MULTIPLY", m.math("ADD", 0.55, m.math("MULTIPLY", d["l1"], 0.9)), MATTE_LYSHET))
    # Lyngen står i tuer med mørke skygger imellom. Uten dem er flaten jevn på avstand, og de strødde plantene
    # står som mørke prikker på lys bunn. Tuene er mørke og litt grønnere enn bunnen.
    klump = m.trapp(LYNG_KLUMP[0], LYNG_KLUMP[1], m.stoy(m.vmath("ADD", pos, (3.0, 17.0, 0.0)), 1.7, 3.0, 0.62))
    lyng = m.bland(m.math("MULTIPLY", klump, LYNG_KLUMP[2]), lyng, m.vmath("MULTIPLY", lyng, (0.30, 0.36, 0.34)))
    # gress: gulgrønt og tørt på toppene, grønnere i søkk
    gv = m.stoy(pos, 0.3, 3.0, 0.6)
    gress = m.bland(m.trapp(0.3, 0.68, gv), m.fsm(gress_c, fargetone=0.5, metning=0.9, verdi=1.4), m.vmath("MULTIPLY", strå, (0.72, 1.08, 0.42)))
    gress = m.vmath("SCALE", gress, skala=MATTE_LYSHET)
    # Gresset er ikke en plen: store flekker fra mørkt olivengrønt til tørt og gulbrunt, og tuer med skygge imellom
    gv2 = m.stoy(m.vmath("ADD", pos, (31.0, 7.0, 0.0)), 0.09, 3.0, 0.55)
    gress = m.vmath("MULTIPLY", gress, m.rampe(gv2, [(0.27, (0.62, 0.78, 0.5, 1)), (0.5, (0.9, 1.0, 0.68, 1)), (0.73, (1.18, 1.14, 0.66, 1))]))
    # visne tuer: flekker på et par meter med lyst, gulbrunt fjorårsgress
    vissen = m.trapp(0.58, 0.76, m.stoy(m.vmath("ADD", pos, (7.0, 71.0, 0.0)), 0.5, 3.0, 0.6))
    gress = m.bland(m.math("MULTIPLY", vissen, 0.14), gress, m.vmath("SCALE", m.vmath("MULTIPLY", strå, (1.6, 1.3, 0.78)), skala=MATTE_LYSHET))
    tue = m.trapp(0.38, 0.60, m.stoy(m.vmath("ADD", pos, (11.0, 5.0, 0.0)), 2.3, 3.0, 0.62))
    gress = m.vmath("SCALE", gress, skala=m.math("SUBTRACT", 1.0, m.math("MULTIPLY", tue, GRESS_TUE)))
    mose = m.fsm(mose_c, fargetone=0.485, metning=0.62, verdi=0.9)
    # skogbunn: mørkere, med strø
    skogbunn = m.vmath("MULTIPLY", strå, (0.42, 0.34, 0.2))
    lyng = m.bland(m.math("MULTIPLY", w["skog"], 0.6), lyng, skogbunn)
    gress = m.bland(m.math("MULTIPLY", w["skog"], 0.5), gress, skogbunn)

    # ---------- blanding
    lag = [("berg", berg, lav_n, berg_ruhet), ("lyng", lyng, lyng_n, lyng_r), ("gress", gress, gress_n, gress_r),
           ("mose", mose, mose_n, mose_r), ("fjaere", fjaere, lav_n, fjaere_ruhet)]
    farge = normal = ruhet = None
    for navn, c, n, r in lag:
        c = m.vmath("SCALE", c, skala=w[navn])
        n = m.vmath("SCALE", n, skala=w[navn])
        r = m.math("MULTIPLY", r, w[navn])
        farge = c if farge is None else m.vmath("ADD", farge, c)
        normal = n if normal is None else m.vmath("ADD", normal, n)
        ruhet = r if ruhet is None else m.math("ADD", ruhet, r)
    # store flekker i tonen, og vått og mørkt helt nede ved sjøen
    stor_tone = m.math("ADD", 0.8, m.math("MULTIPLY", m.stoy(pos, 0.03, 3.0, 0.5), 0.42))
    farge = m.vmath("SCALE", farge, skala=stor_tone)
    vaat = m.trapp(0.55, 0.05, hz)
    farge = m.vmath("SCALE", farge, skala=m.math("SUBTRACT", 1.0, m.math("MULTIPLY", vaat, 0.55)))
    ruhet = m.math("SUBTRACT", ruhet, m.math("MULTIPLY", vaat, 0.3), klem=True)
    # fuktige flekker i lyng, gress og mose: mørkere, litt grønnere og blankere. Store, uregelmessige flekker
    matte = m.math("ADD", m.math("ADD", w["lyng"], w["gress"]), w["mose"])
    fukt = m.math("MULTIPLY", m.trapp(FUKT[0], FUKT[1], m.stoy(m.vmath("ADD", pos, (57.0, 3.0, 0.0)), 0.075, 3.0, 0.55, forvrengning=0.5)), matte)
    farge = m.bland(m.math("MULTIPLY", fukt, 0.85), farge, m.vmath("MULTIPLY", farge, (1.0 - FUKT[2] * 1.15, 1.0 - FUKT[2] * 0.85, 1.0 - FUKT[2] * 1.2)))
    ruhet = m.math("SUBTRACT", ruhet, m.math("MULTIPLY", fukt, 0.18), klem=True)
    nrm = m.normal_ovenfra(normal, 1.0)
    # sleppene hører til berget. Uten vekten ga de rette folder i gress og lyng
    sprekk_i_berg = m.math("MULTIPLY", d["sprekk1"], m.trapp(0.3, 0.7, w["berg"]))
    fin = m.math("ADD", m.math("MULTIPLY", sprekk_i_berg, -0.025), m.math("MULTIPLY", m.stoy(pos, 14.0, 3.0, 0.6), 0.012))
    nrm = m.bump(fin, 0.8, 1.0, nrm)
    pb = m.prinsipiell(farge, ruhet, nrm)
    pb.inputs["Specular IOR Level"].default_value = 0.35
    vd = m.ny("ShaderNodeVectorDisplacement", space="WORLD")
    vd.inputs["Midlevel"].default_value = 0.0
    vd.inputs["Scale"].default_value = 1.0
    m.kobl(m.vek(0.0, 0.0, hoyde_rel), vd.inputs["Vector"])
    m.m.displacement_method = "BOTH"
    return m.ferdig(pb, vd.outputs[0])


def mat_fjernterreng(res):
    """Terrenget utenfor kartene: berg, lyng og gress etter helning og høyde, uten kart."""
    m = Mat("MCTY_fjernterreng")
    ekstra = os.path.join(res, "materialer")
    pos = m.posisjon()
    hz = m.xyz(pos)[2]
    nz = m.xyz(m.geo.outputs["Normal"])[2]
    stor = m.tekstur(f"{ekstra}/aerial_rocks_02/aerial_rocks_02_diff_2k.jpg", m.vmath("SCALE", pos, skala=1.0 / 46.0), True)
    luft = m.tekstur(f"{ekstra}/rocky_terrain_02/rocky_terrain_02_diff_2k.jpg", m.vmath("SCALE", pos, skala=1.0 / 170.0), True)
    n1 = m.stoy(pos, 0.02, 5.0, 0.6)
    n2 = m.stoy(pos, 0.12, 4.0, 0.6)
    berg_w = m.math("MAXIMUM", m.trapp(0.95, 0.8, nz), m.trapp(0.5, 0.68, m.math("ADD", m.math("MULTIPLY", n1, 0.6), m.math("MULTIPLY", n2, 0.4))))
    berg_w = m.math("MAXIMUM", berg_w, m.trapp(4.0, 1.5, hz))
    berg = m.vmath("SCALE", m.fsm(stor, metning=0.3, verdi=1.0), skala=0.95)                # fase G: grå gneis, mørkere enn før
    berg = m.bland(0.5, berg, (0.115, 0.112, 0.108, 1.0))
    gront = m.bland(m.trapp(0.35, 0.65, n2), (0.045, 0.075, 0.026, 1.0), (0.075, 0.11, 0.036, 1.0))
    gront = m.bland(0.25, gront, m.vmath("MULTIPLY", luft, (0.7, 0.8, 0.42)))
    farge = m.bland(berg_w, gront, berg)
    fj = m.trapp(1.2, 0.3, hz)
    farge = m.bland(fj, farge, (0.03, 0.026, 0.015, 1.0))
    nrm = m.bump(m.math("ADD", m.math("MULTIPLY", n2, 0.6), m.math("MULTIPLY", m.gra(stor), 0.8)), 0.6, 2.0)
    pb = m.prinsipiell(farge, 0.9, nrm)
    pb.inputs["Specular IOR Level"].default_value = 0.3
    return m.ferdig(pb)


def mat_grus(res):
    """Planert flate: grus."""
    m = Mat("MCTY_plata")
    cyc = os.path.join(res, "materialer", "mcty")
    pos = m.posisjon()
    vek = m.vmath("SCALE", pos, skala=1.0 / 1.5)
    c = m.tekstur(f"{cyc}/grus_farge_2k.jpg", vek, True)
    c2 = m.tekstur(f"{cyc}/grus_farge_2k.jpg", m.vmath("SCALE", pos, skala=1.0 / 6.7), True)
    c = m.bland(0.35, c, c2)
    tone = m.math("ADD", 0.72, m.math("MULTIPLY", m.stoy(pos, 0.35, 3.0, 0.6), 0.45))
    c = m.vmath("SCALE", m.fsm(c, metning=0.8, verdi=0.8), skala=tone)
    r = m.tekstur(f"{cyc}/grus_ruhet_2k.jpg", vek, False)
    nrm = m.normal_ovenfra(m.tekstur(f"{cyc}/grus_normal_2k.png", vek, False), 1.3)
    return m.ferdig(m.prinsipiell(c, r, nrm))


def mat_sjo(felt, kartmappe):
    """Sjø: mørk vannmasse som speiler himmelen, med krusninger i to størrelser og vindflak."""
    m = Mat("MCTY_sjo")
    pos = m.posisjon()
    p = m.xyz(pos)
    uv = m.vek(m.math("DIVIDE", m.math("SUBTRACT", p[0], felt.vest), float(felt.side)),
               m.math("DIVIDE", m.math("SUBTRACT", p[1], felt.sor), float(felt.side)), 0.0)
    mk = m.ny("ShaderNodeTexImage", extension="EXTEND", interpolation="Cubic")
    mk.image = bilde(os.path.join(kartmappe, "masker.png"), False)
    m.kobl(uv, mk.inputs["Vector"])
    # utenfor kartet finnes ingen strandlinje i masken
    inne = m.math("MULTIPLY", m.math("MULTIPLY", m.trapp(0.0, 0.02, m.xyz(uv)[0]), m.trapp(1.0, 0.98, m.xyz(uv)[0])),
                  m.math("MULTIPLY", m.trapp(0.0, 0.02, m.xyz(uv)[1]), m.trapp(1.0, 0.98, m.xyz(uv)[1])))
    grunt = m.math("MULTIPLY", m.xyz(mk.outputs["Color"])[2], inne)
    kam = m.ny("ShaderNodeCameraData")
    avst = kam.outputs["View Distance"]
    vind = m.vmath("MULTIPLY", pos, (1.0, 0.55, 1.0))                # bølgekammene ligger på tvers av vinden
    flak = m.trapp(0.3, 0.7, m.stoy(pos, 0.012, 3.0, 0.55))           # vindflak: felt med mer og mindre krusning
    le = m.math("SUBTRACT", 1.0, m.math("MULTIPLY", grunt, 0.7))      # roligere inn mot land
    b1 = m.stoy(vind, 0.55, 3.0, 0.55, forvrengning=0.6)
    b2 = m.stoy(vind, 3.3, 3.0, 0.6, forvrengning=0.3)
    b3 = m.stoy(pos, 0.09, 2.0, 0.5)
    naer = m.trapp(350.0, 40.0, avst)
    h = m.math("ADD", m.math("MULTIPLY", b1, 0.07), m.math("MULTIPLY", m.math("MULTIPLY", b2, 0.018), naer))
    h = m.math("ADD", m.math("MULTIPLY", h, m.math("MULTIPLY", m.math("ADD", 0.35, m.math("MULTIPLY", flak, 0.65)), le)), m.math("MULTIPLY", b3, 0.10))
    nrm = m.bump(h, 1.0, 1.0)
    dyp = (0.006, 0.02, 0.028, 1.0)
    grunn = (0.03, 0.045, 0.03, 1.0)
    farge = m.bland(m.math("POWER", grunt, 2.0), dyp, grunn)
    skum = m.math("MULTIPLY", m.trapp(0.95, 0.995, grunt), m.trapp(0.55, 0.72, m.stoy(pos, 1.8, 3.0, 0.6)))
    farge = m.bland(m.math("MULTIPLY", skum, 0.3), farge, (0.4, 0.42, 0.4, 1.0))
    ruhet = m.math("ADD", 0.03, m.math("ADD", m.math("MULTIPLY", m.trapp(120.0, 2500.0, avst), 0.16), m.math("MULTIPLY", skum, 0.3)))
    pb = m.prinsipiell(farge, ruhet, nrm, IOR=1.33)
    return m.ferdig(pb)
