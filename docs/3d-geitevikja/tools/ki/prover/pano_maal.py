"""360-prøven i FASE-C-ki.md: søm, poler, rulling og blanding, og sprik mellom flere bilder fra samme sted.

    python3 prover/pano_maal.py <arbeidsmappe>

Arbeidsmappen må ha pano/pano.png og pano/pano-kart.npz (fra hjelpekart.py), de bearbeidede
bildene i hf/b5/ og hf/b6/ med filnavnene som står under, og en tom mappe pano/test/ til resultatet
(pano-test.json). Bildene ligger utenfor git. Skriptet viser hvordan tallene er regnet ut.
"""
import sys, os, json, numpy as np, cv2
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import pano, kifelles as kf, kontroll
S = sys.argv[1]  # arbeidsmappe med pano/, hf/b5/ og hf/b6/, se toppen av fila
B5, B6, UT = S + "/hf/b5/", S + "/hf/b6/", S + "/pano/test/"
e = kf.les_bilde(S + "/pano/pano.png"); W, H = e.shape[1], e.shape[0]
kart = kf.Kart(S + "/pano/pano-kart.npz", (W, H))
land = kart.dekning(["terreng", "tue", "plata", "tre", "nabobygg", "sjo", "himmel"])
bakke = kart.dekning(["terreng", "tue", "plata"]) > 0.9
def rader(k):
    return np.minimum(land[:, k % W], land[:, (k - 1) % W])
def justert(f, ref=e):
    """KI-bildet lagt oppå renderingen (samme registrering som i kontrollen)."""
    k = kf.les_bilde(f)
    reg = kf.registrer(ref, kf.til_storrelse(k, (ref.shape[1], ref.shape[0])))
    return kf.juster(k, reg, (ref.shape[1], ref.shape[0]))
def dom(f):
    rap, _, _ = kontroll.mal(e, kf.les_bilde(f), kart)
    return rap["dom"]["godkjent"], rap["dom"]["brudd"][:3]
def som(b):
    return {"0_360": round(pano.som_maal(b)[0], 2), "midt_i_landskapet": round(pano.som_maal(b, W // 2, rader(W // 2))[0], 2)}
ut = {"landskap_andel": round(float((land > 0.5).mean()), 3)}
a = justert(B5 + "61-pano-nb3-b.jpg")
ut["A_nb3_hele"] = {"som": som(a), "poler_dE": [round(v, 2) for v in pano.polsprik(a)]}
ut["render"] = {"som": som(e), "poler_dE": [round(v, 2) for v in pano.polsprik(e)]}
if os.path.exists(B6 + "67-pano180-nb3-21.jpg"):
    # B er bearbeidet 180 grader rullet, så bildekanten (sømmen) havner midt i landskapet når det rulles tilbake
    r180 = pano.rull(e, 180)
    b_r = justert(B6 + "67-pano180-nb3-21.jpg", r180)
    b = pano.rull(b_r, -180)
    kf.skriv_jpg(UT + "67-rullet-tilbake.jpg", b, 92)
    ut["B_nb3_rullet_tilbake"] = {"som": som(b), "godkjent": dom(UT + "67-rullet-tilbake.jpg")}
    bl = pano.flerbaand(a, b, pano.retningsmaske((W, H), 0, 180))
    kf.skriv_jpg(UT + "blandet-A-B.jpg", bl, 92)
    ut["blandet_A_foran_B_bak"] = {"som": som(bl), "godkjent": dom(UT + "blandet-A-B.jpg")}
    ut["sprik_A_mot_B_bakke"] = [round(v, 2) for v in pano.sprik(a, b, bakke)]
if os.path.exists(B6 + "68-pano-nb3-c.jpg"):
    c = justert(B6 + "68-pano-nb3-c.jpg")
    ut["C_nb3_hele_ny_kjoring"] = {"som": som(c), "godkjent": dom(B6 + "68-pano-nb3-c.jpg")}
    ut["sprik_A_mot_C_bakke"] = [round(v, 2) for v in pano.sprik(a, c, bakke)]
if os.path.exists(B6 + "70-pano-nb3-4k.jpg"):
    ut["D_nb3_4k"] = {"godkjent": dom(B6 + "70-pano-nb3-4k.jpg"), "px": list(kf.les_bilde(B6 + "70-pano-nb3-4k.jpg").shape[1::-1])}
# to flater mot hver sin side, 40 graders overlapp
def flate(f, retning):
    ref = pano.utsnitt(e, retning, -4, 90, (1600, 900))
    k = justert(f, ref)
    return pano.tilbake(k, (W, H), retning, -4, 90)
fm, vm = flate(B5 + "64-flate-m25-nb3.jpg", -25)
fp, vp = flate(B5 + "65-flate-p25-nb3.jpg", 25)
felles = (vm > 0.99) & (vp > 0.99)
fb = felles & bakke
ut["overlapp_andel_av_panorama"] = round(float(felles.mean()), 4)
ut["sprik_to_flater_uavhengig"] = {"alt": [round(v, 2) for v in pano.sprik(fm, fp, felles)], "bakke": [round(v, 2) for v in pano.sprik(fm, fp, fb)]}
ut["sprik_flate_mot_helt_panorama"] = {"bakke": [round(v, 2) for v in pano.sprik(fm, a, (vm > 0.99) & bakke)]}
ut["sprik_render_mot_render"] = [round(v, 2) for v in pano.sprik(pano.tilbake(pano.utsnitt(e, -25, -4, 90, (1600, 900)), (W, H), -25, -4, 90)[0], e, fb)]
for navn, f in (("71", "71-flate-p25-ref-a.jpg"), ("72", "72-flate-p25-ref-b.jpg")):
    if os.path.exists(B6 + f):
        fr, vr = flate(B6 + f, 25)
        ut["sprik_flate_med_referansebilde_" + navn] = {"alt": [round(v, 2) for v in pano.sprik(fm, fr, felles)], "bakke": [round(v, 2) for v in pano.sprik(fm, fr, fb)]}
# to utsnitt av samme bearbeidede panorama er like per konstruksjon; tallet viser bare omsamplingen
u1 = pano.tilbake(pano.utsnitt(a, -25, -4, 90, (1600, 900)), (W, H), -25, -4, 90)[0]
u2 = pano.tilbake(pano.utsnitt(a, 25, -4, 90, (1600, 900)), (W, H), 25, -4, 90)[0]
ut["sprik_to_utsnitt_av_samme_panorama"] = [round(v, 2) for v in pano.sprik(u1, u2, fb)]
json.dump(ut, open(UT + "pano-test.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(ut, indent=1, ensure_ascii=False))
