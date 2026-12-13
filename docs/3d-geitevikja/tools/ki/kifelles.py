"""Felles funksjoner for KI-bearbeidingen: innlesing, registrering og måling mot hjelpekartene.

Brukes av kontroll.py, sett_sammen.py, sammenlign.py og pano.py. Krever numpy og
opencv-python-headless. Ingen av funksjonene trenger Blender.

Alle piksel-mål er i renderingens oppløsning (standard 1600 x 900).
"""
import cv2
import numpy as np

KLASSER = ["himmel", "hus", "mur", "nabobygg", "tre", "tue", "terreng", "plata", "sjo"]
KID = {n: i for i, n in enumerate(KLASSER)}
STAMME, KRONE = 1, 2


# ---------------------------------------------------------------- innlesing

def les_bilde(sti):
    b = cv2.imread(str(sti), cv2.IMREAD_COLOR)
    if b is None:
        raise SystemExit(f"Kan ikke lese bildet {sti}")
    return b


def skriv_jpg(sti, bgr, kvalitet=90):
    cv2.imwrite(str(sti), bgr, [cv2.IMWRITE_JPEG_QUALITY, int(kvalitet)])


def lab(bgr):
    """CIE Lab med L i 0..100. Avstand i dette rommet er omtrent synlig fargeforskjell."""
    return cv2.cvtColor(bgr.astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)


class Kart:
    """Hjelpekartene fra hjelpekart.py (<navn>-kart.npz), i renderingens oppløsning."""

    def __init__(self, sti, wh=None):
        z = np.load(str(sti), allow_pickle=True)
        self.s = int(z["skala"])
        self.klasse2 = z["klasse"]
        self.instans2 = z["instans"]
        self.tredel2 = z["tredel"]
        self.dybde2 = z["dybde"]
        h2, w2 = self.klasse2.shape
        self.wh = (w2 // self.s, h2 // self.s)
        if wh is not None and tuple(wh) != self.wh:
            raise SystemExit(f"Kartet er {self.wh}, bildet er {tuple(wh)}. Kart og rendering må ha samme kamera og størrelse.")
        self.klasse = self.klasse2[::self.s, ::self.s]

    def ids(self, navn):
        return [KID[n] for n in navn]

    def maske2(self, navn):
        return np.isin(self.klasse2, self.ids(navn))

    def dekning(self, navn):
        """Dekningsgrad 0..1 per piksel for et sett klasser (myk kant)."""
        m = self.maske2(navn).astype(np.float32)
        return cv2.resize(m, self.wh, interpolation=cv2.INTER_AREA)

    def stamme_dekning(self):
        m = ((self.klasse2 == KID["tre"]) & (self.tredel2 == STAMME)).astype(np.float32)
        return cv2.resize(m, self.wh, interpolation=cv2.INTER_AREA)


# ---------------------------------------------------------------- registrering

def trekk(bgr, sigma=2.5):
    """Kantstyrke i glattet lyshet. Tåler at farger og finstruktur er byttet ut."""
    L = cv2.GaussianBlur(lab(bgr)[..., 0], (0, 0), sigma)
    gx = cv2.Sobel(L, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(L, cv2.CV_32F, 0, 1, ksize=3)
    return np.sqrt(np.hypot(gx, gy) + 1e-6)


def blokkflytt(fr, fk, blokk, steg, sok, min_std=0.25):
    """Forskyvning per blokk: hvor i KI-bildet ligger innholdet i renderingens blokk?

    Returnerer rader (x, y, dx, dy, topp, null): blokkens midte, forskyvningen i piksler,
    korrelasjonen i beste treff og korrelasjonen uten forskyvning.
    """
    h, w = fr.shape
    rader = []
    for y0 in range(sok, h - blokk - sok + 1, steg):
        for x0 in range(sok, w - blokk - sok + 1, steg):
            t = fr[y0:y0 + blokk, x0:x0 + blokk]
            if float(t.std()) < min_std:
                continue
            s = fk[y0 - sok:y0 + blokk + sok, x0 - sok:x0 + blokk + sok]
            r = cv2.matchTemplate(s, t, cv2.TM_CCOEFF_NORMED)
            _, topp, _, (px, py) = cv2.minMaxLoc(r)
            dx, dy = float(px - sok), float(py - sok)
            if 0 < px < 2 * sok and 0 < py < 2 * sok:          # delpiksel med parabel
                a, b, c = r[py, px - 1], r[py, px], r[py, px + 1]
                if a - 2 * b + c < -1e-6:
                    dx += 0.5 * (a - c) / (a - 2 * b + c)
                a, c = r[py - 1, px], r[py + 1, px]
                if a - 2 * b + c < -1e-6:
                    dy += 0.5 * (a - c) / (a - 2 * b + c)
            rader.append((x0 + blokk / 2, y0 + blokk / 2, dx, dy, float(topp), float(r[sok, sok])))
    return np.array(rader, np.float64).reshape(-1, 6)


def _robust_linje(x, d, w, c=3.0, runder=25):
    """d = a + b*x med Tukey-vekter. Starter fra medianen, så et mindretall treff kan ikke dra løsningen."""
    a, b = float(np.median(d[w > 0])), 0.0
    A = np.stack([np.ones_like(x), x], 1)
    s = 2.0
    vv = w.copy()
    for _ in range(runder):
        r = d - (a + b * x)
        u = r / (c * s)
        vv = w * np.where(np.abs(u) < 1, (1 - u ** 2) ** 2, 0.0)
        if vv.sum() < 1e-6:
            break
        sw = np.sqrt(vv)
        (a, b), *_ = np.linalg.lstsq(A * sw[:, None], d * sw, rcond=None)
        inn = vv > 0.2 * w.max()
        if inn.sum() >= 4:
            s = float(np.clip(1.4826 * np.median(np.abs((d - (a + b * x))[inn])), 0.25, 2.0))
    return float(a), float(b), vv


def registrer(render, ki, blokk=128, steg=64, sok=24):
    """Global tilpasning av KI-bildet til renderingen: forskyvning og målestokk per akse.

    Bildemodellene leverer ofte et litt annet sideforhold (f.eks. 2752 x 1536 mot 16:9) og
    kan ha strukket eller flyttet bildet noen piksler. Det er en ren geometrisk feil som
    rettes før liming og kontroll. Lokale avvik rettes ikke, de måles i kontrollen.
    """
    h, w = render.shape[:2]
    p = blokkflytt(trekk(render), trekk(ki), blokk, steg, sok)
    if len(p) < 12:
        return {"ok": False, "arsak": "for få blokker med struktur", "ax": 0.0, "bx": 0.0, "ay": 0.0, "by": 0.0,
                "cx": w / 2, "cy": h / 2, "rest_px": None, "andel_inne": 0.0, "blokker": int(len(p))}
    cx, cy = w / 2.0, h / 2.0
    vekt = np.clip(p[:, 4] - 0.15, 0, None)
    ax, bx, vx = _robust_linje(p[:, 0] - cx, p[:, 2], vekt)
    ay, by, vy = _robust_linje(p[:, 1] - cy, p[:, 3], vekt)
    rx = p[:, 2] - (ax + bx * (p[:, 0] - cx))
    ry = p[:, 3] - (ay + by * (p[:, 1] - cy))
    inne = (np.abs(rx) < 2.0) & (np.abs(ry) < 2.0) & (vekt > 0)
    rest = float(np.median(np.hypot(rx, ry)[inne])) if inne.sum() else None
    return {"ok": bool(inne.sum() >= 12), "ax": ax, "bx": bx, "ay": ay, "by": by, "cx": cx, "cy": cy,
            "rest_px": rest, "andel_inne": float(inne.mean()), "blokker": int(len(p))}


def juster(ki_original, reg, wh, oversampling=2):
    """Legg KI-bildet oppå renderingen med tilpasningen fra registrer(). Én omsampling fra originalen."""
    w, h = wh
    hk, wk = ki_original.shape[:2]
    f = float(oversampling)
    # mål (xo, yo) i oversamplet rutenett -> renderkoordinat -> forskjøvet -> original KI-piksel
    sx, sy = wk / w, hk / h
    bx, by = 1.0 + reg["bx"], 1.0 + reg["by"]
    tx = reg["ax"] - reg["bx"] * reg["cx"]
    ty = reg["ay"] - reg["by"] * reg["cy"]
    # renderkoordinat xr = (xo + 0.5)/f - 0.5 ; kilde xs = (bx*xr + tx + 0.5)*sx - 0.5
    M = np.array([[sx * bx / f, 0, sx * (bx * (0.5 / f - 0.5) + tx + 0.5) - 0.5],
                  [0, sy * by / f, sy * (by * (0.5 / f - 0.5) + ty + 0.5) - 0.5]], np.float64)
    stor = cv2.warpAffine(ki_original, M, (int(w * f), int(h * f)),
                          flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
    return cv2.resize(stor, (w, h), interpolation=cv2.INTER_AREA) if f != 1 else stor


def til_storrelse(b, wh):
    w, h = wh
    if (b.shape[1], b.shape[0]) == (w, h):
        return b
    return cv2.resize(b, (w, h), interpolation=cv2.INTER_AREA if b.shape[1] > w else cv2.INTER_CUBIC)


# ---------------------------------------------------------------- grenser og profiler

T = np.arange(-10.0, 10.01, 0.5)          # prøvepunkter langs normalen, piksler
SPENN = 3                                 # derivert over 1,5 piksler
POS = T[:-SPENN] + 0.25 * SPENN           # posisjonen til hver derivert


def grensepunkter(kart, a2, b2, rng, maks=20000, kantmarg=12):
    """Punkter på grensen mellom maske A og maske B (begge i kartets oppløsning).

    Returnerer x, y i renderkoordinater, enhetsnormalen ut av A og kartindeksene (ys, xs).
    """
    kjerne = np.ones((3, 3), np.uint8)
    g = a2 & (cv2.dilate(b2.astype(np.uint8), kjerne) > 0)
    s = kart.s
    w, h = kart.wh
    g[:kantmarg * s] = False
    g[-kantmarg * s:] = False
    g[:, :kantmarg * s] = False
    g[:, -kantmarg * s:] = False
    ys, xs = np.nonzero(g)
    if len(ys) == 0:
        z = np.zeros(0, np.float32)
        return z, z, z, z, (ys, xs)
    if len(ys) > maks:
        valg = rng.choice(len(ys), maks, replace=False)
        ys, xs = ys[valg], xs[valg]
    ind = cv2.GaussianBlur(a2.astype(np.float32), (0, 0), 2.0 * s)
    gx = cv2.Sobel(ind, cv2.CV_32F, 1, 0, ksize=3)[ys, xs]
    gy = cv2.Sobel(ind, cv2.CV_32F, 0, 1, ksize=3)[ys, xs]
    n = np.hypot(gx, gy) + 1e-9
    x = (xs + 0.5) / s - 0.5
    y = (ys + 0.5) / s - 0.5
    return x.astype(np.float32), y.astype(np.float32), (-gx / n).astype(np.float32), (-gy / n).astype(np.float32), (ys, xs)


def profiler(lab_glatt, x, y, nx, ny):
    """Fargeprofil tvers over grensen i hvert punkt: (N, len(T), 3)."""
    ut = []
    for i in range(0, len(x), 30000):                       # cv2.remap tåler ikke over 32767 rader
        sl = slice(i, i + 30000)
        mx = (x[sl, None] + T[None, :] * nx[sl, None]).astype(np.float32)
        my = (y[sl, None] + T[None, :] * ny[sl, None]).astype(np.float32)
        ut.append(cv2.remap(lab_glatt, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE))
    return np.concatenate(ut, 0) if ut else np.zeros((0, len(T), 3), np.float32)


def kantstyrke(P):
    d = P[:, SPENN:, :] - P[:, :-SPENN, :]
    return np.sqrt((d ** 2).sum(-1))


def mal_grense(lab_r, lab_k, x, y, nx, ny, min_styrke=5.0):
    """Sammenlign kantens plass i KI-bildet med plassen i renderingen, punkt for punkt.

    Returnerer en ordbok med:
      gyldig  punktet har en synlig kant i renderingen der kartet sier grensen går
      tapt    KI-bildet har ingen kant av betydning i nærheten (innenfor 10 piksler)
      flytt   kantens plass i KI minus plassen i renderingen, langs normalen ut av A (piksler)
    """
    n = len(x)
    if n == 0:
        z = np.zeros(0)
        return {"gyldig": z.astype(bool), "tapt": z.astype(bool), "flytt": z, "styrke_r": z, "styrke_k": z}
    gr = kantstyrke(profiler(lab_r, x, y, nx, ny))
    gk = kantstyrke(profiler(lab_k, x, y, nx, ny))
    naer = np.abs(POS) <= 3.0
    ir = np.argmax(np.where(naer[None, :], gr, -1), 1)
    tr = POS[ir]
    sr = gr[np.arange(n), ir]
    gyldig = (sr >= min_styrke) & (np.abs(tr) <= 1.5)
    kmaks = gk.max(1)
    tapt = kmaks < np.maximum(0.3 * sr, 0.6 * min_styrke)
    # nærmeste tydelige lokale maksimum i KI-profilen
    lok = np.zeros_like(gk, bool)
    lok[:, 1:-1] = (gk[:, 1:-1] >= gk[:, :-2]) & (gk[:, 1:-1] > gk[:, 2:])
    lok[:, 0] = gk[:, 0] > gk[:, 1]
    lok[:, -1] = gk[:, -1] > gk[:, -2]
    lok &= gk >= 0.5 * np.minimum(sr, kmaks)[:, None]      # minst halvparten så tydelig som i renderingen
    avst = np.where(lok, np.abs(POS[None, :] - tr[:, None]), 1e9)
    ik = np.argmin(avst, 1)
    flytt = POS[ik] - tr
    return {"gyldig": gyldig, "tapt": tapt & gyldig, "flytt": flytt, "styrke_r": sr, "styrke_k": gk[np.arange(n), ik]}


def objektflytt(nx, ny, flytt, min_punkter=25):
    """Forskyvning (dx, dy) av et helt objekt, fra normalforskyvningene langs omrisset. Robust minste kvadrat."""
    if len(flytt) < min_punkter:
        return None
    A = np.stack([nx, ny], 1).astype(np.float64)
    b = flytt.astype(np.float64)
    egen = np.linalg.eigvalsh(A.T @ A / len(b))
    if egen[0] < 0.04:                                     # omrisset peker nesten bare én vei
        return None
    v = np.ones(len(b))
    tt = np.zeros(2)
    for _ in range(12):
        sw = np.sqrt(v)
        tt, *_ = np.linalg.lstsq(A * sw[:, None], b * sw, rcond=None)
        r = b - A @ tt
        s = max(1.4826 * np.median(np.abs(r)), 0.5)
        u = r / (3.0 * s)
        v = np.where(np.abs(u) < 1, (1 - u ** 2) ** 2, 0.0)
        if v.sum() < 3:
            return None
    return float(tt[0]), float(tt[1])


# ---------------------------------------------------------------- flatemål

def lokal_korrelasjon(a, b, sigma=4.0, vindu=65):
    """Korrelasjon mellom grovstrukturen i to lyshetsbilder, per piksel. Returnerer (korrelasjon, varians i a)."""
    a = cv2.GaussianBlur(a, (0, 0), sigma)
    b = cv2.GaussianBlur(b, (0, 0), sigma)
    k = (vindu, vindu)
    ma, mb = cv2.blur(a, k), cv2.blur(b, k)
    va = cv2.blur(a * a, k) - ma * ma
    vb = cv2.blur(b * b, k) - mb * mb
    kab = cv2.blur(a * b, k) - ma * mb
    return kab / np.sqrt(np.maximum(va, 1e-6) * np.maximum(vb, 1e-6)), va


def otsu(verdier):
    """Otsu-terskel på en vektor med flyttall."""
    v = verdier[np.isfinite(verdier)]
    if len(v) < 100:
        return float("nan")
    lo, hi = np.percentile(v, [0.5, 99.5])
    if hi - lo < 1e-6:
        return float(lo)
    q = np.clip(((v - lo) / (hi - lo) * 255), 0, 255).astype(np.uint8)
    t, _ = cv2.threshold(q, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return float(lo + t / 255.0 * (hi - lo))


def fargeoverforing(lab_r, lab_k, vekt, sigma=8.0):
    """Den globale fargegraderingen KI-en har lagt på: en tonekurve for lyshet og en forskyvning i fargetone.

    Kurven finnes ved å sammenligne fordelingen av lyshet i renderingen og i KI-bildet der
    vekt er 1 (det som ikke er låst), på grovt nivå. Utenfor det målte området fortsetter
    kurven med stigning 1 og flater ut mot svart og hvitt, så lyse flater ikke brenner ut.
    """
    v = cv2.GaussianBlur(vekt.astype(np.float32), (0, 0), sigma)
    velg = v > 0.95
    q = np.linspace(2, 98, 25)
    r = cv2.GaussianBlur(lab_r[..., 0], (0, 0), sigma)[velg][::5]
    k = cv2.GaussianBlur(lab_k[..., 0], (0, 0), sigma)[velg][::5]
    kurve = {"l_inn": [float(x) for x in np.percentile(r, q)], "l_ut": [float(x) for x in np.percentile(k, q)]}
    for c, navn in ((1, "da"), (2, "db")):
        kurve[navn] = float(np.median(cv2.GaussianBlur(lab_k[..., c], (0, 0), sigma)[velg][::5])
                            - np.median(cv2.GaussianBlur(lab_r[..., c], (0, 0), sigma)[velg][::5]))
    return kurve


def bruk_fargekurve(lab_inn, kurve, styrke=1.0):
    """Legg tonekurven fra fargeoverforing() på et Lab-bilde, piksel for piksel. styrke 0 gir bildet uendret."""
    x, y = np.array(kurve["l_inn"]), np.array(kurve["l_ut"])
    L = lab_inn[..., 0]
    ut = np.interp(L, x, y).astype(np.float32)
    topp, bunn = 95.0, 2.0
    over = L > x[-1]
    if over.any():
        rom = max(topp - y[-1], 1.0)
        ut[over] = y[-1] + rom * (1 - np.exp(-(L[over] - x[-1]) / rom))
    under = L < x[0]
    if under.any():
        rom = max(y[0] - bunn, 1.0)
        ut[under] = y[0] - rom * (1 - np.exp(-(x[0] - L[under]) / rom))
    res = lab_inn.copy()
    res[..., 0] = (1 - styrke) * L + styrke * ut
    res[..., 1] += styrke * kurve["da"]
    res[..., 2] += styrke * kurve["db"]
    return res
