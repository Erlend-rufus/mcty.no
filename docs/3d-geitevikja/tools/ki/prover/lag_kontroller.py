"""Prøvebilder med kjent fasit til kalibrering av kontrollen: tre som skal godkjennes (p1 til p3)
og fire som skal forkastes (n1, n2, n3, n5). n4 er dagens KI-stillbilde, som kopieres inn for hånd.

    python3 prover/lag_kontroller.py <rendering> <rendering-kart.npz> <utmappe>
    python3 maal_flere.py --render <rendering> --kart <rendering-kart.npz> --ut <rapport>/ <utmappe>/*.jpg
"""
import os, sys, cv2, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import kifelles as kf
render, kartsti, ut = sys.argv[1:4]
R = kf.les_bilde(render); h, w = R.shape[:2]
kart = kf.Kart(kartsti, (w, h))
rng = np.random.default_rng(3)
def gradert(b):
    f = (b.astype(np.float32) / 255) ** 0.85
    f *= np.array([0.92, 1.0, 1.08], np.float32)            # varmere
    f = f + rng.normal(0, 4 / 255, f.shape).astype(np.float32)
    f = np.clip(f, 0, 1)
    u = cv2.GaussianBlur(f, (0, 0), 1.0); f = np.clip(f + 0.6 * (f - u), 0, 1)
    return (f * 255).astype(np.uint8)
G = gradert(R)
kf.skriv_jpg(f"{ut}/p1-identisk.jpg", R, 95)
kf.skriv_jpg(f"{ut}/p2-gradert-2752.jpg", cv2.resize(G, (2752, 1536), interpolation=cv2.INTER_CUBIC), 80)
M = np.array([[1.012, 0, 5.0 - 0.012 * w / 2], [0, 0.994, -3.0 + 0.006 * h / 2]])
kf.skriv_jpg(f"{ut}/p3-gradert-skalert-flyttet.jpg", cv2.warpAffine(cv2.resize(G, (2720, 1536), interpolation=cv2.INTER_CUBIC), M * [[1,1,1.7],[1,1,1.7]], (2720, 1536), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT), 85)
# negativ 1: myk lokal fortegning, 5 px
yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
mx = xx + 5 * np.sin(2 * np.pi * yy / 420) * np.cos(2 * np.pi * xx / 520); my = yy + 5 * np.sin(2 * np.pi * xx / 380)
kf.skriv_jpg(f"{ut}/n1-lokal-fortegning-5px.jpg", cv2.remap(G, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT), 90)
# negativ 2: ett nabobygg flyttet 6 px, og de tre største trærne mot himmel fjernet
B = G.copy()
nabo = (kart.dekning(["nabobygg"]) > 0.5).astype(np.uint8)
n, merke, stat, _ = cv2.connectedComponentsWithStats(nabo, connectivity=8)
i = 1 + int(np.argsort(-stat[1:, cv2.CC_STAT_AREA])[2]); m = cv2.dilate((merke == i).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0   # tredje største: bygget på ryggen bak husene
Mf = np.float32([[1, 0, 6], [0, 1, 0]])
flyttet = cv2.warpAffine(G, Mf, (w, h)); mf = cv2.warpAffine(m.astype(np.uint8), Mf, (w, h)) > 0
B = cv2.inpaint(B, cv2.dilate(m.astype(np.uint8), np.ones((5, 5), np.uint8)), 5, cv2.INPAINT_TELEA); B[mf] = flyttet[mf]
kf.skriv_jpg(f"{ut}/n2-nabobygg-flyttet-6px.jpg", B, 90)
B = G.copy()
tre = cv2.resize((kart.klasse2 == kf.KID["tre"]).astype(np.float32), (w, h), interpolation=cv2.INTER_AREA) > 0.2
inst = kart.instans2[::kart.s, ::kart.s]
ids, ant = np.unique(inst[tre], return_counts=True)
fjern = np.isin(inst, ids[np.argsort(-ant)[:3]]) & tre
B = cv2.inpaint(B, cv2.dilate(fjern.astype(np.uint8), np.ones((9, 9), np.uint8)), 7, cv2.INPAINT_TELEA)
kf.skriv_jpg(f"{ut}/n3-tre-fjernet.jpg", B, 90)
# n5: en pipe på 10 x 16 px på et nabotak mot himmelen (prøver målingen «nytt mot himmelen»)
nabo, him = kart.dekning(["nabobygg"]) > 0.5, kart.dekning(["himmel"]) > 0.98
naer_tre = cv2.dilate((kart.dekning(["tre"]) > 0.02).astype(np.uint8), np.ones((81, 81), np.uint8)) > 0
for x in range(20, w - 20):
    ys = np.where(nabo[:, x])[0]
    if len(ys) and ys[0] > 30 and him[ys[0] - 20, x] and not naer_tre[ys[0] - 10, x]:
        B = R.copy()
        cv2.rectangle(B, (x + 4, int(ys[0]) - 16), (x + 13, int(ys[0])), (38, 36, 34), -1)
        kf.skriv_jpg(f"{ut}/n5-pipe-paa-nabotak.jpg", B, 95)
        break
print("ok")
