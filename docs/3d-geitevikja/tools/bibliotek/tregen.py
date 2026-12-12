"""Prosedyriske trær for norsk kystlandskap: furu, gran, bjørk, einer og kratt.

Ren numpy, ingen Blender. Hvert tre bygges i virkelige meter og skaleres til slutt til
1 m høyde med origo ved stammefoten (z opp). Resultatet er:

  ror     liste av (punkter (n,3), radier (n,), bark_t (n,))   stamme og greiner
  fester  liste av 4x4-matriser: hvor en «grein» (kvistklase) står, med skala
  grein   funksjon som bygger én grein i lokale akser: x framover, z opp

Cycles-utgaven setter inn hele greinen som geometri (kvistkort med alfa) i hvert feste.
Web-utgaven setter inn to kryssede kort med et bilde av greinen.
"""
import numpy as np

GYLLEN = 2.39996323


def enhet(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.where(n > 1e-9, n, 1)


def ramme(d, opp=(0, 0, 1)):
    """Ortonormal ramme (x=d, y=side, z=opp) som 3x3 med aksene som kolonner."""
    d = enhet(d)
    opp = np.asarray(opp, float)
    if abs(d @ enhet(opp)) > 0.98:
        opp = np.array([1.0, 0, 0]) if abs(d[0]) < 0.9 else np.array([0, 1.0, 0])
    s = enhet(np.cross(opp, d))
    u = np.cross(d, s)
    return np.stack([d, s, u], 1)


def matrise(pos, d, skala=1.0, opp=(0, 0, 1), rull=0.0):
    R = ramme(d, opp)
    if rull:
        c, s = np.cos(rull), np.sin(rull)
        R = R @ np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    M = np.eye(4)
    M[:3, :3] = R * skala
    M[:3, 3] = pos
    return M


def voks(rng, p0, d0, lengde, n, trekk=(0, 0, 0), trekk_styrke=0.0, uro=0.0, trekk_slutt=None):
    """Polylinje som vokser fra p0 i retning d0. trekk drar retningen (tyngde, lys)."""
    p = [np.asarray(p0, float)]
    d = enhet(d0)
    steg = lengde / n
    for i in range(n):
        t = (i + 1) / n
        tv = np.asarray(trekk, float) if trekk_slutt is None else (1 - t) * np.asarray(trekk, float) + t * np.asarray(trekk_slutt, float)
        d = enhet(d + tv * trekk_styrke / n + rng.normal(0, uro, 3) / np.sqrt(n))
        p.append(p[-1] + d * steg)
    return np.array(p)


def retning_langs(pts, i):
    i = min(max(i, 0), len(pts) - 2)
    return enhet(pts[i + 1] - pts[i])


# ---------------------------------------------------------------- greiner (kvistklaser)
# Hver grein returnerer (ror, kort). kort: dict(p, d, n, l, b, rute, kryss)
#   p fot, d lengderetning, n flatenormal, l lengde, b bredde, rute = indeks i kvistatlaset

def _kort(p, d, n, l, b, rute, kryss=False, farge=1.0):
    return dict(p=np.asarray(p, float), d=enhet(d), n=enhet(n), l=float(l), b=float(b), rute=int(rute), kryss=kryss, farge=float(farge))


def grein_furu(rng):
    """Enden av en furugrein, 1 m lang: skudd med nåledusker som peker opp og ut."""
    ror, kort = [], []
    akse = voks(rng, (0, 0, 0), (1, 0, 0.12), 0.95, 8, trekk=(0, 0, 1), trekk_styrke=0.5, uro=0.10)
    ror.append((akse, np.linspace(0.016, 0.005, len(akse)), np.full(len(akse), 0.9)))
    ender = [(akse[-1], retning_langs(akse, 99))]
    for i in range(2, 8):
        side = 1 if i % 2 else -1
        d = enhet(retning_langs(akse, i) * 0.9 + np.array([0, side * rng.uniform(0.55, 0.95), rng.uniform(0.1, 0.5)]))
        sk = voks(rng, akse[i], d, rng.uniform(0.28, 0.5) * (1.15 - i / 12), 4, trekk=(0, 0, 1), trekk_styrke=0.7, uro=0.12)
        ror.append((sk, np.linspace(0.008, 0.004, len(sk)), np.full(len(sk), 0.9)))
        ender.append((sk[-1], retning_langs(sk, 99)))
        if rng.random() < 0.6:
            ender.append((sk[2], enhet(retning_langs(sk, 2) + np.array([0, -side * 0.5, 0.6]))))
    for p, d in ender:
        nd = rng.integers(9, 13)
        for j in range(nd):
            # dusk: en vifte rundt skuddretningen, trukket oppover
            v = enhet(d * rng.uniform(0.6, 1.3) + rng.normal(0, 0.55, 3) + np.array([0, 0, 0.35]))
            l = rng.uniform(0.20, 0.30)
            kort.append(_kort(p - d * rng.uniform(0, 0.10), v, np.cross(v, rng.normal(0, 1, 3)), l, l * 0.46, rng.integers(0, 2), kryss=True,
                              farge=rng.uniform(0.85, 1.05)))
    return ror, kort


def grein_gran(rng):
    """En grangrein, 1 enhet lang: flat vifte med sidegreiner og hengende kvister."""
    ror, kort = [], []
    n = 14
    x = np.linspace(0, 1, n + 1)
    z = -0.16 * np.sin(np.pi * x ** 0.9) + 0.10 * x ** 3
    akse = np.stack([x, rng.normal(0, 0.008, n + 1), z], 1)
    ror.append((akse, np.linspace(0.016, 0.003, n + 1), np.full(n + 1, 0.5)))
    for i in range(2, n + 1):
        t = i / n
        for side in (-1, 1):
            if rng.random() < 0.12:
                continue
            l = (0.10 + 0.42 * np.sin(np.pi * min(1, t * 1.15)) ** 0.7 * (1 - 0.55 * t)) * rng.uniform(0.75, 1.15)
            d = enhet([rng.uniform(0.45, 0.75), side, rng.uniform(-0.25, -0.05)])
            sk = voks(rng, akse[i], d, l, 4, trekk=(0, 0, -1), trekk_styrke=0.35, uro=0.08)
            ror.append((sk, np.linspace(0.005, 0.002, len(sk)), np.full(len(sk), 0.5)))
            m = max(3, int(l / 0.045))
            for j in range(m):
                s = (j + 0.5) / m
                p = sk[min(int(s * 4), 3)] * (1 - (s * 4) % 1) + sk[min(int(s * 4) + 1, 4)] * ((s * 4) % 1)
                dd = retning_langs(sk, int(s * 4))
                for ks in (-1, 1):
                    heng = rng.random() < 0.45
                    v = enhet(dd * rng.uniform(0.5, 0.9) + np.cross(dd, [0, 0, 1]) * ks * rng.uniform(0.5, 0.9) + np.array([0, 0, -0.9 if heng else rng.uniform(-0.25, 0.05)]))
                    nn = np.cross(v, dd) if heng else np.array([0, 0, 1.0]) + rng.normal(0, 0.25, 3)
                    kl = rng.uniform(0.085, 0.14)
                    kort.append(_kort(p, v, nn, kl, kl * 0.9, rng.integers(0, 5), farge=rng.uniform(0.85, 1.05)))
    # tuppen
    for k in range(3):
        v = enhet([1, rng.normal(0, 0.4), rng.normal(0.1, 0.2)])
        kort.append(_kort(akse[-1] - [0.03, 0, 0], v, [0, 0, 1], 0.14, 0.12, rng.integers(0, 5)))
    return ror, kort


def grein_bjork(rng):
    """En bjørkegrein, 1 m: tynn akse, hengende småkvister, blad på 4 til 6 cm."""
    ror, kort = [], []
    akse = voks(rng, (0, 0, 0), (1, 0, 0.25), 1.0, 10, trekk=(0, 0, -1), trekk_styrke=0.9, uro=0.12)
    ror.append((akse, np.linspace(0.007, 0.002, len(akse)), np.full(len(akse), 1.0)))
    kvister = [(akse, 3)]
    for i in range(1, 10):
        side = 1 if i % 2 else -1
        d = enhet(retning_langs(akse, i) + np.array([0, side * rng.uniform(0.6, 1.0), rng.uniform(-0.2, 0.3)]))
        sk = voks(rng, akse[i], d, rng.uniform(0.22, 0.45) * (1.1 - i / 14), 6, trekk=(0, 0, -1), trekk_styrke=1.1, uro=0.15)
        ror.append((sk, np.linspace(0.003, 0.0012, len(sk)), np.full(len(sk), 1.0)))
        kvister.append((sk, 0))
    for sk, start in kvister:
        for i in range(start, len(sk)):
            for rep in range(5):
                side = 1 if (i + rep) % 2 else -1
                dd = retning_langs(sk, i)
                p = sk[i] + dd * rng.uniform(-0.02, 0.02)
                v = enhet(dd * rng.uniform(0.2, 0.8) + np.cross(dd, [0, 0, 1]) * side * rng.uniform(0.5, 1) + np.array([0, 0, rng.uniform(-0.8, 0.1)]))
                nn = enhet(np.array([0, 0, 1.0]) + rng.normal(0, 0.6, 3))
                l = rng.uniform(0.038, 0.055)
                kort.append(_kort(p, v, nn, l, l * 0.88, rng.integers(0, 4), farge=rng.uniform(0.8, 1.1)))
    return ror, kort


def grein_einer(rng):
    """Et einerskudd, 0,5 m: tette, korte kvister rundt aksen."""
    ror, kort = [], []
    akse = voks(rng, (0, 0, 0), (1, 0, 0), 0.5, 8, trekk=(0, 0, 1), trekk_styrke=0.25, uro=0.12)
    ror.append((akse, np.linspace(0.006, 0.002, len(akse)), np.full(len(akse), 0.3)))
    m = 26
    for j in range(m):
        s = (j + 1) / (m + 1)
        i = int(s * 8)
        dd = retning_langs(akse, i)
        p = akse[i] + (akse[min(i + 1, 8)] - akse[i]) * ((s * 8) % 1)
        R = ramme(dd)
        for k in range(2):
            a = j * GYLLEN + k * np.pi + rng.normal(0, 0.3)
            ut = R[:, 1] * np.cos(a) + R[:, 2] * np.sin(a)
            v = enhet(dd * rng.uniform(0.6, 1.2) + ut * rng.uniform(0.5, 0.9))
            l = rng.uniform(0.09, 0.15) * (1.1 - 0.4 * s)
            kort.append(_kort(p, v, np.cross(v, ut) + rng.normal(0, 0.3, 3), l, l * 0.8, rng.integers(0, 5), farge=rng.uniform(0.85, 1.05)))
    return ror, kort


# ------------------------------------------------------------------------------ trær

def tre_furu(rng):
    H = 9.0
    ror, fester = [], []
    lut = rng.uniform(0, 2 * np.pi)
    d0 = enhet([np.cos(lut) * 0.07, np.sin(lut) * 0.07, 1])
    n = 16
    st = voks(rng, (0, 0, 0), d0, H * 0.80, n, trekk=(-d0[0] * 2, -d0[1] * 2, 1), trekk_styrke=0.6, uro=0.16)
    r = 0.15 * (1 - np.linspace(0, 1, n + 1)) ** 0.75 + 0.035
    r[0] *= 1.35
    r[1] *= 1.1
    ror.append((st, r, np.linspace(0, 0.75, n + 1)))

    def lem(p, d, L, r0, dyp, opp):
        m = 6
        pts = voks(rng, p, d, L, m, trekk=(0, 0, 1), trekk_styrke=opp, uro=0.22)
        rr = np.linspace(r0, max(0.012, r0 * 0.35), m + 1)
        ror.append((pts, rr, np.full(m + 1, 0.95)))
        if dyp == 0 or L < 0.9:
            fester.append(matrise(pts[-1] - retning_langs(pts, 99) * 0.3, enhet(retning_langs(pts, 99) + [0, 0, 0.25]), rng.uniform(1.25, 1.7), rull=rng.normal(0, 0.3)))
            fester.append(matrise(pts[-2], enhet(retning_langs(pts, 99) * 0.3 + rng.normal(0, 0.3, 3) + [0, 0, 1.0]), rng.uniform(0.9, 1.3), rull=rng.normal(0, 0.5)))
            if L > 0.7:
                i = m // 2
                s = enhet(np.cross(retning_langs(pts, i), [0, 0, 1])) * rng.choice([-1, 1])
                fester.append(matrise(pts[i], enhet(retning_langs(pts, i) * 0.5 + s + [0, 0, 0.4]), rng.uniform(1.0, 1.4), rull=rng.normal(0, 0.3)))
            return
        for k, i in enumerate(range(2, m + 1)):
            if i == m:
                dd = enhet(retning_langs(pts, 99) + rng.normal(0, 0.15, 3))
                lem(pts[-1], dd, L * 0.5, rr[-1], dyp - 1, opp * 0.9)
                continue
            side = (1 if k % 2 else -1)
            f = retning_langs(pts, i)
            s = enhet(np.cross(f, [0, 0, 1])) * side
            dd = enhet(f * rng.uniform(0.6, 0.9) + s * rng.uniform(0.6, 1.0) + [0, 0, rng.uniform(0.0, 0.5)])
            lem(pts[i], dd, L * rng.uniform(0.42, 0.62) * (1.15 - i / (m + 2)), rr[i] * 0.6, dyp - 1, opp * 0.9)

    nl = 9
    for k in range(nl):
        t = k / (nl - 1)
        z = 0.40 + 0.5 * t ** 0.9 + rng.normal(0, 0.015)
        i = z * H / (H * 0.80) * n
        i0 = int(min(i, n - 1))
        p = st[i0] + (st[i0 + 1] - st[i0]) * min(1, i - i0)
        az = lut + k * GYLLEN + rng.normal(0, 0.35)
        hev = np.radians(rng.uniform(5, 30) + 40 * t)
        d = np.array([np.cos(az) * np.cos(hev), np.sin(az) * np.cos(hev), np.sin(hev)])
        L = H * (0.34 - 0.10 * t) * rng.uniform(0.8, 1.15)
        lem(p, d, L, r[i0] * rng.uniform(0.42, 0.6), 2 if t < 0.8 else 1, 0.55 + 0.3 * t)
    # toppen: to til tre lemmer
    for k in range(3):
        az = rng.uniform(0, 2 * np.pi)
        d = enhet([np.cos(az) * 0.7, np.sin(az) * 0.7, 1.0])
        lem(st[-1], d, H * rng.uniform(0.16, 0.22), r[-1] * 0.9, 1, 0.5)
    # tørrkvister nede på stammen
    for k in range(4):
        i = rng.integers(4, 8)
        az = rng.uniform(0, 2 * np.pi)
        pts = voks(rng, st[i], [np.cos(az), np.sin(az), rng.uniform(-0.2, 0.2)], rng.uniform(0.4, 1.1), 4, uro=0.25)
        ror.append((pts, np.linspace(0.03, 0.008, 5), np.full(5, 0.2)))
    return H, ror, fester, grein_furu


def tre_gran(rng):
    H = 13.0
    ror, fester = [], []
    n = 12
    st = voks(rng, (0, 0, 0), (0, 0, 1), H * 0.985, n, trekk=(0, 0, 1), trekk_styrke=1.0, uro=0.03)
    r = 0.17 * (1 - np.linspace(0, 1, n + 1)) ** 0.9 + 0.012
    r[0] *= 1.3
    ror.append((st, r, np.linspace(0, 1, n + 1)))
    z0, R = 0.11 * H, 0.215 * H
    z = z0
    faz = rng.uniform(0, 6.28)
    while z < H * 0.955:
        t = (z - z0) / (H - z0)
        L = (0.035 * H + R * (1 - t) ** 0.8) * (0.55 + 0.45 * min(1, t / 0.12))
        nb = 5 if t < 0.8 else 4
        faz += rng.uniform(0.4, 1.0)
        for k in range(nb):
            az = faz + k * 2 * np.pi / nb + rng.normal(0, 0.15)
            hev = np.radians(-14 + 42 * t ** 1.3 + rng.normal(0, 4))
            d = np.array([np.cos(az) * np.cos(hev), np.sin(az) * np.cos(hev), np.sin(hev)])
            p = np.array([0, 0, z + rng.normal(0, 0.04)]) + np.interp(z, st[:, 2], st[:, 0]) * np.array([1, 0, 0]) + np.interp(z, st[:, 2], st[:, 1]) * np.array([0, 1, 0])
            fester.append(matrise(p, d, L * rng.uniform(0.85, 1.12), rull=rng.normal(0, 0.12)))
        z += (0.30 + 0.34 * (1 - t)) * rng.uniform(0.85, 1.15)
    # toppskudd
    for k in range(4):
        az = k * np.pi / 2 + rng.uniform(0, 1)
        fester.append(matrise(st[-1] - [0, 0, 0.25], [np.cos(az) * 0.6, np.sin(az) * 0.6, 1], 0.45))
    fester.append(matrise(st[-1] - [0, 0, 0.1], [0, 0, 1], 0.5))
    return H, ror, fester, grein_gran


def tre_bjork(rng):
    H = 8.0
    ror, fester = [], []
    lut = rng.uniform(0, 2 * np.pi)

    def stamme(p0, d0, L, r0, t0):
        n = 12
        st = voks(rng, p0, d0, L, n, trekk=(0, 0, 1), trekk_styrke=0.9, uro=0.20)
        r = r0 * (1 - np.linspace(0, 1, n + 1)) ** 0.8 + 0.012
        ror.append((st, r, np.linspace(t0, 1, n + 1)))
        nb = 22
        for k in range(nb):
            t = 0.22 + 0.76 * k / (nb - 1)
            i = int(t * n)
            f = retning_langs(st, i)
            az = lut + k * GYLLEN + rng.normal(0, 0.3)
            ut = np.array([np.cos(az), np.sin(az), 0])
            d = enhet(f * rng.uniform(0.7, 1.1) + ut * rng.uniform(0.7, 1.0))
            Lg = L * (0.36 - 0.2 * t) * rng.uniform(0.8, 1.2) + 0.4
            m = 7
            g = voks(rng, st[i], d, Lg, m, trekk=(0, 0, 1), trekk_slutt=(0, 0, -1), trekk_styrke=0.6, uro=0.2)
            ror.append((g, np.linspace(r[i] * 0.45, 0.006, m + 1), np.full(m + 1, 0.9)))
            for j in range(1, m + 1):
                ff = retning_langs(g, j)
                s = enhet(np.cross(ff, [0, 0, 1])) * (1 if j % 2 else -1)
                fester.append(matrise(g[j] - ff * 0.1, enhet(ff + s * rng.uniform(0.3, 0.9) + [0, 0, rng.uniform(-0.3, 0.2)]), rng.uniform(1.1, 1.6), rull=rng.normal(0, 0.5)))
                if j == m:
                    fester.append(matrise(g[j] - ff * 0.2, enhet(ff + [0, 0, -0.3]), rng.uniform(0.8, 1.0), rull=rng.normal(0, 0.5)))
        fester.append(matrise(st[-1] - [0, 0, 0.4], retning_langs(st, 99), 0.9))

    d0 = enhet([np.cos(lut) * 0.12, np.sin(lut) * 0.12, 1])
    if rng.random() < 0.5:
        stamme((0, 0, 0), d0, H * 1.0, 0.11, 0.0)
    else:
        fot = voks(rng, (0, 0, 0), d0, H * 0.22, 4, trekk=(0, 0, 1), trekk_styrke=0.5, uro=0.1)
        ror.append((fot, np.array([0.15, 0.125, 0.115, 0.11, 0.105]), np.linspace(0, 0.2, 5)))
        for s_ in (-1, 1):
            dd = enhet([np.cos(lut + 1.57) * 0.33 * s_, np.sin(lut + 1.57) * 0.33 * s_, 1])
            stamme(fot[-1], dd, H * rng.uniform(0.7, 0.8), 0.085, 0.2)
    return H, ror, fester, grein_bjork


def _busk(rng, H, nst, grein, hev=(35, 80), tett=0.2, skala=(0.9, 1.25), lengde=(0.9, 1.25), r0=0.02, fot=0.12):
    ror, fester = [], []
    for k in range(nst):
        az = k * GYLLEN + rng.normal(0, 0.3)
        e = np.radians(rng.uniform(*hev))
        d = np.array([np.cos(az) * np.cos(e), np.sin(az) * np.cos(e), np.sin(e)])
        L = H * rng.uniform(*lengde)
        m = 8
        p0 = np.array([np.cos(az), np.sin(az), 0]) * rng.uniform(0, fot)
        st = voks(rng, p0, d, L, m, trekk=(0, 0, 1), trekk_styrke=0.9, uro=0.2)
        ror.append((st, np.linspace(r0, r0 * 0.25, m + 1), np.full(m + 1, 0.3)))
        nf = max(4, int(L / tett))
        for j in range(nf):
            s = 0.18 + 0.82 * (j + 0.5) / nf
            i = int(s * m)
            p = st[i] + (st[min(i + 1, m)] - st[i]) * ((s * m) % 1)
            f = retning_langs(st, i)
            a = j * GYLLEN
            R = ramme(f)
            ut = R[:, 1] * np.cos(a) + R[:, 2] * np.sin(a)
            fester.append(matrise(p, enhet(f * 0.8 + ut * 0.75 + [0, 0, 0.45]), rng.uniform(*skala) * (1.15 - 0.4 * s), rull=rng.uniform(0, 6.28)))
        fester.append(matrise(st[-1] - retning_langs(st, 99) * 0.15, retning_langs(st, 99), rng.uniform(*skala)))
    return H, ror, fester, grein


def tre_einer(rng):
    return _busk(rng, 2.0, 9, grein_einer, hev=(30, 78), tett=0.13, skala=(0.95, 1.3), lengde=(0.75, 1.1), r0=0.025)


def tre_kratt(rng):
    return _busk(rng, 2.5, 7, grein_bjork, hev=(45, 82), tett=0.22, skala=(0.7, 0.95), lengde=(0.8, 1.1), r0=0.022)


def tre_lyng(rng):
    """Lyngtue (røsslyng, krekling): lav, bred matte av korte skudd. 0,4 m høy, rundt 1 m bred."""
    return _busk(rng, 0.4, 26, grein_einer, hev=(12, 75), tett=0.075, skala=(0.26, 0.38), lengde=(0.7, 1.15), r0=0.004, fot=0.32)


ARTER = {
    # navn: (generator, antall varianter i Cycles-biblioteket, norsk navn, latinsk)
    "furu": (tre_furu, 3, "Furu", "Pinus sylvestris"),
    "gran": (tre_gran, 2, "Gran", "Picea abies"),
    "bjork": (tre_bjork, 2, "Bjørk", "Betula pubescens"),
    "einer": (tre_einer, 2, "Einer", "Juniperus communis"),
    "kratt": (tre_kratt, 2, "Løvkratt (vier, ung bjørk)", "Salix spp., Betula pubescens"),
    "lyng": (tre_lyng, 3, "Lyngtue (røsslyng, krekling)", "Calluna vulgaris, Empetrum nigrum"),
}


# ------------------------------------------------------------------------------ nett

def ror_nett(pts, radier, sider, uv_flis=None, t=None):
    """Rør langs en polylinje. Gir (verts, normaler, uv, flater(tri), t per hjørne).
    uv_flis: meter per teksturflis (Cycles). None gir u,v i 0..1 langs hele røret (web)."""
    n = len(pts)
    T = np.array([retning_langs(pts, i) if i < n - 1 else retning_langs(pts, n - 2) for i in range(n)])
    R0 = ramme(T[0])
    s, u = R0[:, 1], R0[:, 2]
    V, N, UV, TT = [], [], [], []
    lengde = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    omk = 2 * np.pi * float(np.mean(radier))
    rep = max(1, round(omk / uv_flis)) if uv_flis else 1
    for i in range(n):
        s = enhet(s - T[i] * (s @ T[i]))
        u = np.cross(T[i], s)
        for j in range(sider + 1):
            a = 2 * np.pi * j / sider
            nn = s * np.cos(a) + u * np.sin(a)
            V.append(pts[i] + nn * radier[i])
            N.append(nn)
            UV.append((rep * j / sider, lengde[i] / uv_flis if uv_flis else lengde[i] / max(lengde[-1], 1e-9)))
            TT.append(0.0 if t is None else t[i])
    F = []
    k = sider + 1
    for i in range(n - 1):
        for j in range(sider):
            a, b, c, d = i * k + j, i * k + j + 1, (i + 1) * k + j + 1, (i + 1) * k + j
            F += [(a, b, c), (a, c, d)]
    return np.array(V), np.array(N), np.array(UV), np.array(F), np.array(TT)


def kort_nett(kort, ruter):
    """Kvistkort som firkanter. ruter: liste av fire uv-hjørner per rute i kvistatlaset:
    (fot venstre, fot høyre, topp høyre, topp venstre)."""
    V, N, UV, F, C = [], [], [], [], []
    for k in kort:
        d, n = k["d"], k["n"]
        s = enhet(np.cross(n, d))
        n = np.cross(d, s)
        varianter = [(s, n)] + ([(n, -s)] if k["kryss"] else [])
        hj = ruter[k["rute"] % len(ruter)]
        for ss, nn in varianter:
            i = len(V)
            h = k["b"] / 2
            V += [k["p"] - ss * h, k["p"] + ss * h, k["p"] + ss * h + d * k["l"], k["p"] - ss * h + d * k["l"]]
            N += [nn] * 4
            UV += list(hj)
            C += [k["farge"]] * 4
            F += [(i, i + 1, i + 2), (i, i + 2, i + 3)]
    return np.array(V), np.array(N), np.array(UV), np.array(F), np.array(C)


def transformer(M, V, N=None):
    V2 = V @ M[:3, :3].T + M[:3, 3]
    if N is None:
        return V2
    R = M[:3, :3] / np.linalg.norm(M[:3, 0])
    return V2, N @ R.T
