#!/usr/bin/env python3
"""Fremkaller 360-bildene: fra lineær EXR til WebP i tre størrelser, pluss manifest.

Leser det rendre_360.py skriver (<id>.exr og <id>.json), og gjør dette med hvert bilde:

 1. Setter sammen strimler, hvis bildet er rendret i loddrette strimler, og skjærer bort
    overlappen på hver side. Overlappen er rendret med for at støyfjerneren skal se forbi
    sømmen ved 0 og 360 grader, og de to versjonene tones over i hverandre nærmest sømmen.
 2. Jevner ut lysforskjellen mellom inne og ute der kameraet står innendørs. Det gjøres
    i lineært lys før fargeomformingen: en kantbevarende, glattet lyshet deler bildet i
    «rom» og «vindu», og de mørke delene løftes mot nivået ute. Kantene i bildet røres
    ikke, så vinduet blir stående lesbart uten glorie rundt karmen.
 3. Bruker scenens visningsinnstillinger (AgX, eksponering) gjennom Blender, så
    360-bildene får samme fargeomforming som stillbildene og filmen.
 4. Skalerer til 4096, 2048 og 1024 piksler i bredden, og lagrer WebP med kvaliteten
    som akkurat holder vektgrensen for hver størrelse. Er bildet rendret 8192 piksler bredt,
    lagres det i tillegg som et detaljnivå i 4 x 2 fliser.
 5. Skriver assets/3d/360/360.json, som viseren (assets/3d/viser-360.js) leser først
    når besøkende velger et ståsted.

Bruk:
  python3 fremkall_360.py fremkall --inn <mappe med exr> [--punkt id ...] [--test]
  python3 fremkall_360.py liste --inn <mappe med exr>

Kontrollbildene (hele bildet flatt, og utsnitt slik visningen viser dem) skrives av «fremkall».

Se docs/3d-geitevikja/FASE-D-360.md.
"""
import argparse
import datetime
import io
import json
import math
import os
import re
import sys
import tempfile

import numpy as np

HER = os.path.dirname(os.path.abspath(__file__))
ROT = os.path.abspath(os.path.join(HER, "..", "..", "..", ".."))
MODELL = os.path.join(ROT, "data", "geitevikja.modell.json")
UT = os.path.join(ROT, "assets", "3d", "360")
KONTROLL = os.path.join(ROT, "docs", "3d-geitevikja", "kontroll")
RESSURSER = "/home/user/mcty-ressurser"
EXR = os.path.join(RESSURSER, "360", "exr")

# Bredde i piksler, største tillatte filstørrelse i byte, og kvalitetsområdet det søkes i.
NIVAER = [
    {"bredde": 4096, "maks": 980_000, "q": (55, 92)},
    {"bredde": 2048, "maks": 390_000, "q": (55, 90)},
    {"bredde": 1024, "maks": 70_000, "q": (40, 80)},
]
# Detaljnivået, for bilder som er rendret minst så brede: bildet deles i fliser, så ingen fil blir stor, og
# visningen henter det først når skjermen viser flere piksler enn 4096-bildet har. Grensene gjelder én flis og summen.
FLISNIVA = {"bredde": 8192, "kolonner": 4, "rader": 2, "maks_flis": 760_000, "maks_samlet": 3_000_000, "q": (55, 90)}
LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
# Ståstedene inne: hvor mye av avstanden opp til mellomgrått de mørke delene løftes, og hvor mye av
# fargestikket fra kveldssola som tas bort i de løftede delene. Valgt ved å se på fire kombinasjoner.
UTJEVNING = 0.8
HVITBALANSE = 0.8


# ---------------------------------------------------------------- lesing og fargeomforming

def les_exr(sti):
    """Lineære piksler som (h, b, 3) float32, første rad øverst."""
    import bpy
    img = bpy.data.images.load(sti, check_existing=False)
    b, h = img.size
    a = np.empty(b * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, b, 4)[::-1, :, :3].copy()


def agx(lin, visning):
    """Scenens visningsomforming, gjort av Blender. Gir (h, b, 3) float32 i 0..1, sRGB-kodet."""
    import bpy
    import cv2
    h, b = lin.shape[:2]
    img = bpy.data.images.new("fremkall-360", b, h, alpha=False, float_buffer=True)
    buf = np.ones((h, b, 4), dtype=np.float32)
    buf[..., :3] = lin[::-1]
    img.pixels.foreach_set(buf.ravel())
    sc = bpy.context.scene
    vs = sc.view_settings
    vs.view_transform = visning.get("transform", "AgX")
    try:
        vs.look = visning.get("look", "None")
    except TypeError:
        vs.look = "None"
    vs.exposure = float(visning.get("eksponering", 0.0))
    vs.gamma = 1.0
    sc.display_settings.display_device = "sRGB"
    ims = sc.render.image_settings
    ims.file_format = "PNG"
    ims.color_mode = "RGB"
    ims.color_depth = "16"
    ims.compression = 0
    with tempfile.TemporaryDirectory() as tmp:
        sti = os.path.join(tmp, "f.png")
        img.save_render(sti, scene=sc)
        bgr = cv2.imread(sti, cv2.IMREAD_UNCHANGED)
    bpy.data.images.remove(img)
    if bgr is None or bgr.dtype != np.uint16:
        raise RuntimeError("fargeomformingen ga ikke et 16-bits bilde")
    return (bgr[..., 2::-1].astype(np.float32) / 65535.0)


# ---------------------------------------------------------------- lys inne og ute

def _middel(a, r):
    """Middelverdi i et kvadrat med halv side r. Bildet henger sammen vannrett."""
    from scipy.ndimage import uniform_filter
    return uniform_filter(a, size=2 * r + 1, mode=["nearest", "wrap"])


def glatt_kantbevarende(l, r, eps):
    """Guided filter (He, Sun og Tang 2010) med bildet selv som veileder."""
    m = _middel(l, r)
    v = _middel(l * l, r) - m * m
    a = v / (v + eps)
    b = m - a * m
    return _middel(a, r) * l + _middel(b, r)


def jevn_ut(lin, styrke, eksponering=0.0, maks_trinn=3.5, mal=0.18):
    """Løfter de mørke delene av bildet mot mellomgrått. styrke 0 gjør ingenting, 1 jevner helt ut.

    Bildet deles i et glattet lysnivå (kantbevarende, sammenhengende over sømmen) og detaljer.
    Der lysnivået etter eksponering ligger under «mal», løftes det med styrke ganger avstanden,
    høyst maks_trinn blendertrinn. Utsikten og solflekkene ligger over målet og står urørt, så
    vinduet beholder eksponeringen fra scenen mens rommet blir lesbart.

    Gir det nye bildet og løftet i blendertrinn per piksel.
    """
    lum = np.maximum(lin @ LUMA, 1e-5)
    logg = np.log2(lum)
    r = max(8, lin.shape[1] // 50)
    grunn = glatt_kantbevarende(logg, r, 0.35)
    grunn = glatt_kantbevarende(grunn, max(2, r // 6), 0.05)
    niva = math.log2(mal) - float(eksponering)          # lineær verdi som vises som mellomgrått
    loft = np.clip((niva - grunn) * styrke, 0.0, maks_trinn).astype(np.float32)
    return lin * np.exp2(loft)[..., None], loft


def hvitbalanse(lin, loft, styrke):
    """Tar ned fargestikket i de løftede delene av bildet. styrke 0 gjør ingenting, 1 gjør hvite flater helt nøytrale.

    Rommet får lyset sitt fra lav kveldssol og fra gulvet, og blir gulbrunt når det løftes. Et kamera
    ville vært hvitbalansert for rommet. Lysfargen anslås fra de minst fargede av de løftede flatene
    (vegger, tak og innredning), og rettes bare der bildet er løftet, så utsikten og solflekkene
    beholder fargen fra scenen. Gir det nye bildet og den anslåtte lysfargen (R/G, 1, B/G).
    """
    inne = loft > 1.0
    if styrke <= 0 or inne.mean() < 0.02:
        return lin, None
    px = lin[inne]
    px = px[px.min(axis=1) > 1e-4]
    stikk = px[:, 0] / px[:, 2]
    noytrale = px[stikk <= np.percentile(stikk, 25)]
    lys = np.median(noytrale / noytrale[:, 1:2], axis=0)
    rett = (1.0 / lys) ** styrke
    rett = rett / float((lys * rett) @ LUMA) * float(lys @ LUMA)      # samme lyshet på en hvit flate
    vekt = np.clip(loft / 2.0, 0.0, 1.0)[..., None]
    return lin * np.exp(vekt * np.log(rett)[None, None, :]).astype(np.float32), [round(float(v), 3) for v in lys]


def glod(lin, eksponering=0.0, styrke=0.12, terskel=3.0, storrelse=0.6, tak=40.0):
    """Svak glød rundt det lyseste i bildet: sola og blanke reflekser.

    Scenens egen glød regnes i bildeplanet og henger ikke sammen over sømmen. Denne gjør det.
    Terskel, styrke og størrelse er scenens (MCTY_etterbehandling, noden «glod»), slik de sto da
    bildet ble rendret, og terskelen gjelder lysheten etter eksponering, som i scenen. Taket hindrer
    at ett lite, svært sterkt punkt (sola, eller speilbildet av den i et vindu) bestemmer hele gløden.
    """
    from scipy.ndimage import gaussian_filter
    f = 2.0 ** (-float(eksponering))
    lum = lin @ LUMA
    over = np.clip(lum - terskel * f, 0.0, tak * f)
    kilde = lin * (over / np.maximum(lum, 1e-6))[..., None]
    b = lin.shape[1] * storrelse / 0.6
    sum_ = np.zeros_like(lin)
    for sigma, vekt in ((b / 512.0, 0.5), (b / 170.0, 0.3), (b / 57.0, 0.2)):
        for k in range(3):
            sum_[..., k] += vekt * gaussian_filter(kilde[..., k], sigma, mode=["nearest", "wrap"])
    return lin + styrke * sum_


# ---------------------------------------------------------------- skalering og lagring

def skaler(bilde, bredde):
    import cv2
    h, b = bilde.shape[:2]
    if b == bredde:
        return bilde
    # Kanten skal henge sammen: legg på en stripe fra motsatt side før skaleringen.
    k = 16
    med = np.concatenate([bilde[:, -k:], bilde, bilde[:, :k]], axis=1)
    f = bredde / b
    ut = cv2.resize(med, (int(round(med.shape[1] * f)), int(round(h * f))), interpolation=cv2.INTER_AREA)
    kk = int(round(k * f))
    return ut[:, kk:kk + bredde]


def til_byte(bilde, fro=7):
    """Fra 0..1 til 8 bit, med litt trekantfordelt støy så himmelen ikke får striper."""
    rng = np.random.default_rng(fro)
    stoy = (rng.random(bilde.shape, dtype=np.float32) + rng.random(bilde.shape, dtype=np.float32) - 1.0) * 0.5
    return np.clip(np.rint(bilde * 255.0 + stoy), 0, 255).astype(np.uint8)


def webp_data(byte, q):
    from PIL import Image
    ut = io.BytesIO()
    Image.fromarray(byte, "RGB").save(ut, "WEBP", quality=q, method=6)
    return ut.getvalue()


def fliser(byte, n=FLISNIVA):
    """Deler bildet i fliser og koder alle med samme kvalitet, den høyeste som holder grensene. Gir (liste av data, kvalitet)."""
    kol, rad = n["kolonner"], n["rader"]
    fb, fh = byte.shape[1] // kol, byte.shape[0] // rad
    deler = [np.ascontiguousarray(byte[y * fh:(y + 1) * fh, x * fb:(x + 1) * fb]) for y in range(rad) for x in range(kol)]

    def kod(q):
        data = [webp_data(d, q) for d in deler]
        return data, (max(len(d) for d in data) <= n["maks_flis"] and sum(len(d) for d in data) <= n["maks_samlet"])

    lav, hoy = n["q"]
    data, holder = kod(hoy)
    if holder:
        return data, hoy
    beste = None
    while lav <= hoy:
        q = (lav + hoy) // 2
        data, holder = kod(q)
        if holder:
            beste = (data, q)
            lav = q + 1
        else:
            hoy = q - 1
    if beste is None:
        data, _ = kod(n["q"][0])
        print(f"  ADVARSEL: flisene er {sum(len(d) for d in data)} byte ved laveste kvalitet {n['q'][0]}, over grensen", file=sys.stderr)
        return data, n["q"][0]
    return beste


def webp(byte, maks, q_omrade):
    """WebP-data med høyeste kvalitet som holder vektgrensen. Gir (data, kvalitet)."""
    def kod(q):
        return webp_data(byte, q)

    lav, hoy = q_omrade
    beste = None
    data = kod(hoy)
    if len(data) <= maks:
        return data, hoy
    while lav <= hoy:
        q = (lav + hoy) // 2
        data = kod(q)
        if len(data) <= maks:
            beste = (data, q)
            lav = q + 1
        else:
            hoy = q - 1
    if beste is None:
        data = kod(q_omrade[0])
        print(f"  ADVARSEL: {len(data)} byte ved laveste kvalitet {q_omrade[0]}, over grensen {maks}", file=sys.stderr)
        return data, q_omrade[0]
    return beste


# ---------------------------------------------------------------- kontroll av bildet

def somkontroll(lin):
    """Sammenligner spranget over sømmen med spranget mellom vanlige nabokolonner.

    Gir spranget over sømmen, medianen mellom nabokolonner, og hvor stor del av nabokolonnene
    som har et større sprang enn sømmen. En synlig søm gir en andel nær null.
    """
    lum = np.log2(np.maximum(lin @ LUMA, 1e-4))
    som = float(np.mean(np.abs(lum[:, 0] - lum[:, -1])))
    naboer = np.mean(np.abs(lum[:, 1:] - lum[:, :-1]), axis=0)
    return som, float(np.median(naboer)), float(np.mean(naboer > som))


def utsnitt(bilde, midt_retning, retning, helning, synsfelt, b=800, h=600):
    """Et vanlig perspektivbilde ut av 360-bildet, slik viseren viser det."""
    import cv2
    H, B = bilde.shape[:2]
    f = (h / 2) / math.tan(math.radians(synsfelt) / 2)
    x, y = np.meshgrid(np.arange(b) - b / 2 + 0.5, h / 2 - 0.5 - np.arange(h))
    r, p = math.radians(retning), math.radians(helning)
    # kamerabasis: øst, nord, opp
    fram = np.array([math.sin(r) * math.cos(p), math.cos(r) * math.cos(p), math.sin(p)])
    hoyre = np.array([math.cos(r), -math.sin(r), 0.0])
    opp = np.cross(hoyre, fram)
    d = x[..., None] * hoyre + y[..., None] * opp + f * fram
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    peiling = np.degrees(np.arctan2(d[..., 0], d[..., 1]))
    hoyde = np.degrees(np.arcsin(np.clip(d[..., 2], -1, 1)))
    u = ((0.5 + (peiling - midt_retning) / 360.0) % 1.0) * B - 0.5
    v = (0.5 - hoyde / 180.0) * H - 0.5
    return cv2.remap(bilde, u.astype(np.float32), v.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


def _skrift(storrelse):
    from PIL import ImageFont
    for sti in ("/usr/share/fonts/opentype/inter/Inter-Medium.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(sti):
            return ImageFont.truetype(sti, storrelse)
    return ImageFont.load_default()


def _tekst(bilde, tekst, xy, storrelse=20, bunn=None):
    """Skriver hvit tekst med mørk kant i et RGB-bilde (numpy). Gir bildet tilbake."""
    from PIL import Image, ImageDraw
    im = Image.fromarray(bilde)
    d = ImageDraw.Draw(im)
    if bunn:
        d.rectangle(bunn, fill=(11, 10, 9))
    d.text(xy, tekst, font=_skrift(storrelse), fill=(242, 240, 234), stroke_width=0 if bunn else 2, stroke_fill=(0, 0, 0))
    return np.array(im)


def kontrollbilder(byte, meta, navn, mappe=KONTROLL):
    """Flatt bilde med himmelretninger, og seks utsnitt: fire retninger, opp og ned."""
    import cv2
    from PIL import Image
    os.makedirs(mappe, exist_ok=True)
    midt = meta["midt_retning"]
    flat = np.ascontiguousarray(cv2.resize(byte, (1600, 800), interpolation=cv2.INTER_AREA))
    for peiling, tekst in [(0, "N"), (90, "Ø"), (180, "S"), (270, "V")]:
        x = int(((0.5 + (peiling - midt) / 360.0) % 1.0) * 1600)
        flat[0:26, max(0, x - 1):x + 1] = 255
        flat = _tekst(flat, tekst, (min(x + 6, 1570), 2), 20)
    flat = _tekst(flat, "Illustrasjon", (12, 774), 16, bunn=(0, 768, 150, 800))
    sti_flat = os.path.join(mappe, f"faseD-{navn}-flat.jpg")
    Image.fromarray(flat).save(sti_flat, quality=82)
    ruter = []
    for tekst, retning, helning in [("mot vest", 270, 0), ("mot nord", 0, 0), ("mot øst", 90, 0), ("mot sør", 180, 0),
                                    ("opp", meta.get("start_retning", midt), 80), ("ned", meta.get("start_retning", midt), -80)]:
        u = np.ascontiguousarray(utsnitt(byte, midt, retning, helning, 75, 640, 480))
        ruter.append(_tekst(u, tekst, (10, 6), 20))
    ark = np.concatenate([np.concatenate(ruter[:3], axis=1), np.concatenate(ruter[3:], axis=1)], axis=0)
    sti_ark = os.path.join(mappe, f"faseD-{navn}-utsnitt.jpg")
    Image.fromarray(ark).save(sti_ark, quality=80)
    return sti_flat, sti_ark


# ---------------------------------------------------------------- hovedløp

def les_meta(inn, pid):
    with open(os.path.join(inn, pid + ".json"), encoding="utf-8") as f:
        return json.load(f)


STRIMMEL = re.compile(r"^(.+)\.s(\d+)av(\d+)\.json$")


def strimler(inn, pid):
    """Strimlene et bilde er rendret i: liste av (meta, sti til EXR) fra venstre mot høyre. Tom hvis de ikke er komplette."""
    funnet = {}
    for f in os.listdir(inn):
        m = STRIMMEL.match(f)
        if m and m.group(1) == pid and os.path.exists(os.path.join(inn, f[:-5] + ".exr")):
            funnet.setdefault(int(m.group(3)), {})[int(m.group(2))] = f
    for n in sorted(funnet, reverse=True):
        if len(funnet[n]) == n:
            deler = []
            for k in range(n):
                with open(os.path.join(inn, funnet[n][k]), encoding="utf-8") as f:
                    deler.append((json.load(f), os.path.join(inn, funnet[n][k][:-5] + ".exr")))
            return deler
    return []


def ferdige(inn):
    """Punktene som er ferdig rendret, som ett bilde eller som et komplett sett strimler."""
    ut = set()
    for f in os.listdir(inn):
        m = STRIMMEL.match(f)
        if m:
            if strimler(inn, m.group(1)):
                ut.add(m.group(1))
        elif f.endswith(".json") and not f.endswith(".kanon.json") and os.path.exists(os.path.join(inn, f[:-5] + ".exr")):
            ut.add(f[:-5])
    return sorted(ut)


def les_bilde(inn, pid):
    """Gir (meta, lineært bilde med overlappet på). Strimler settes sammen, med overtoning der de overlapper."""
    deler = strimler(inn, pid)
    hel_fil = os.path.join(inn, pid + ".json")
    if os.path.exists(hel_fil) and os.path.exists(os.path.join(inn, pid + ".exr")):
        hel_meta = les_meta(inn, pid)
        if not deler or hel_meta.get("rendret", "") >= max(m.get("rendret", "") for m, _ in deler):
            return hel_meta, les_exr(os.path.join(inn, pid + ".exr"))
    if not deler:
        raise RuntimeError(f"{pid}: fant verken bildet eller et komplett sett strimler i {inn}")
    meta = dict(deler[0][0])
    for nokkel in ("scene_bygget", "kvalitet", "px", "kant", "midt_retning", "straler"):
        if any(m.get(nokkel) != meta.get(nokkel) for m, _ in deler):
            raise RuntimeError(f"{pid}: strimlene er ikke rendret likt ({nokkel})")
    (b, h), kant, n = meta["px"], int(meta["kant"]), len(deler)
    hel = np.zeros((h, b, 3), dtype=np.float32)
    vekt = np.zeros(b, dtype=np.float32)
    # Naboer overlapper med 2 * kant kolonner. Midt i overlappet tones den ene over i den andre.
    rampe = np.clip((np.arange(2 * kant) + 0.5 - kant / 2) / max(kant, 1), 0.0, 1.0).astype(np.float32)
    for k, (m, sti) in enumerate(deler):
        x0, x1 = m["strimmel_px"]
        d = les_exr(sti)
        if d.shape[:2] != (h, x1 - x0):
            raise RuntimeError(f"{pid}: strimmel {k} er {d.shape[1]} x {d.shape[0]}, ventet {x1 - x0} x {h}")
        v = np.ones(x1 - x0, dtype=np.float32)
        if kant and k > 0:
            v[:2 * kant] = rampe
        if kant and k < n - 1:
            v[-2 * kant:] = rampe[::-1]
        hel[:, x0:x1] += d * v[None, :, None]
        vekt[x0:x1] += v
    hel /= np.maximum(vekt, 1e-6)[None, :, None]
    meta["sekunder"] = round(sum(float(m.get("sekunder", 0.0)) for m, _ in deler), 1)
    meta["rendret"] = max(m.get("rendret", "") for m, _ in deler)
    meta["strimler"] = n
    meta.pop("strimmel", None)
    meta.pop("strimmel_px", None)
    return meta, hel


def skjaer_overlapp(hel, kant):
    """Skjærer bort overlappet på hver side, og toner de to versjonene av kolonnene nærmest sømmen over i hverandre.

    Kolonnene i overlappet er rendret to ganger: én gang innenfor bildet, og én gang som overlapp på motsatt side.
    Støyfjerneren har sett litt ulike omgivelser i de to, så de er ikke helt like. Nærmest sømmen veier begge
    versjonene likt, og lenger inn overtar kolonnen innenfor bildet. Da henger bildet sammen over sømmen.
    """
    if not kant:
        return hel
    b = hel.shape[1] - 2 * kant
    ut = hel[:, kant:kant + b].copy()
    m = kant // 2
    if m:
        w = (0.5 * (1.0 - (np.arange(m) + 0.5) / m)).astype(np.float32)[None, :, None]   # vekten til den andre versjonen
        ut[:, :m] = ut[:, :m] * (1.0 - w) + hel[:, kant + b:kant + b + m] * w
        ut[:, b - m:] = ut[:, b - m:] * (1.0 - w[:, ::-1]) + hel[:, kant - m:kant] * w[:, ::-1]
    return ut


def fremkall_ett(inn, pid, a):
    meta, lin = les_bilde(inn, pid)
    lin = skjaer_overlapp(lin, int(meta.get("kant", 0)))
    h, b = lin.shape[:2]
    if b != 2 * h:
        raise RuntimeError(f"{pid}: {b} x {h} er ikke 2:1 etter at overlappen er skåret bort")
    lin = np.nan_to_num(lin, nan=0.0, posinf=1e4, neginf=0.0)
    som, nabo, storre = somkontroll(lin)
    visning = dict(meta.get("visning") or {})
    scene_eksponering = float(visning.get("eksponering", 0.0))
    if a.eksponering is not None:
        visning["eksponering"] = a.eksponering
    styrke = a.utjevning if a.utjevning is not None else (meta.get("utjevning", UTJEVNING) if meta.get("inne") else 0.0)
    loft, hb, lysfarge = 0.0, 0.0, None
    if styrke > 0:
        lin, l = jevn_ut(lin, styrke, scene_eksponering)
        loft = float(np.percentile(l, 50))
        hb = a.hvitbalanse if a.hvitbalanse is not None else meta.get("hvitbalanse", HVITBALANSE)
        lin, lysfarge = hvitbalanse(lin, l, hb)
        del l
    if meta.get("glod") == "egen":
        # etter utjevningen, så gløden rundt et vindu ikke løftes sammen med det mørke rommet
        gs = meta.get("glod_scene") or {}
        lin = glod(lin, scene_eksponering, styrke=gs.get("styrke", 0.12), terskel=gs.get("terskel", 3.0),
                   storrelse=gs.get("storrelse", 0.6))
    visning["eksponering"] = float(visning.get("eksponering", 0.0)) + float(meta.get("ekstra_eksponering", 0.0))
    bilde = agx(lin, visning)
    del lin
    os.makedirs(a.ut, exist_ok=True)
    nivaer = []
    skrevet = set()
    if b >= FLISNIVA["bredde"] and not a.uten_fliser:
        fn = FLISNIVA
        data, q = fliser(til_byte(skaler(bilde, fn["bredde"])), fn)
        filer = []
        for i, d in enumerate(data):
            fil = f"{pid}-{fn['bredde']}-{i // fn['kolonner']}-{i % fn['kolonner']}.webp"
            with open(os.path.join(a.ut, fil), "wb") as f:
                f.write(d)
            filer.append(fil)
        skrevet.update(filer)
        nivaer.append({"bredde": fn["bredde"], "hoyde": fn["bredde"] // 2, "byte": sum(len(d) for d in data), "kvalitet": q,
                       "fliser": {"kolonner": fn["kolonner"], "rader": fn["rader"], "filer": filer}})
        print(f"  {pid}-{fn['bredde']}: {len(data)} fliser, {sum(len(d) for d in data) / 1000:.0f} kB til sammen, "
              f"største {max(len(d) for d in data) / 1000:.0f} kB, kvalitet {q}")
    for n in NIVAER:
        if n["bredde"] > b:
            continue
        byte = til_byte(skaler(bilde, n["bredde"]))
        data, q = webp(byte, n["maks"], n["q"])
        fil = f"{pid}-{n['bredde']}.webp"
        with open(os.path.join(a.ut, fil), "wb") as f:
            f.write(data)
        skrevet.add(fil)
        nivaer.append({"fil": fil, "bredde": n["bredde"], "hoyde": n["bredde"] // 2, "byte": len(data), "kvalitet": q})
        print(f"  {fil}: {len(data) / 1000:.0f} kB, kvalitet {q}")
        if n["bredde"] == min(2048, b):
            kontroll = byte
    for f in os.listdir(a.ut):      # filer fra en tidligere fremkalling av samme bilde som ikke lenger er i bruk
        if re.fullmatch(re.escape(pid) + r"-\d+(-\d+-\d+)?\.webp", f) and f not in skrevet:
            os.remove(os.path.join(a.ut, f))
    stier = kontrollbilder(kontroll, meta, pid + ("-test" if a.test else ""), a.kontroll)
    x, y, z = meta["pos_scene"]
    return {
        "id": pid,
        "navn": meta["navn"],
        "gruppe": meta["gruppe"],
        "utsiktspunkt": meta.get("utsiktspunkt"),
        "inne": bool(meta.get("inne")),
        "pos": [round(x, 3), round(y, 3), round(z, 3)],
        "midt_retning": meta["midt_retning"],
        "start_retning": meta.get("start_retning", meta["midt_retning"]),
        "start_helning": meta.get("start_helning", 0),
        "nivaer": sorted(nivaer, key=lambda n: n["bredde"]),
        "test": bool(a.test),
        "rendret": meta.get("rendret", "")[:10],
        "kvalitet": meta.get("kvalitet"),
        "straler": meta.get("straler"),
        "sekunder": meta.get("sekunder"),
        "strimler": meta.get("strimler", 1),
        "eksponering": round(visning["eksponering"], 2),
        "utjevning": round(styrke, 2),
        "loft_median_trinn": round(loft, 2),
        "hvitbalanse": round(hb, 2) if lysfarge else 0.0,
        "lysfarge_inne": lysfarge,
        "som": {"sprang": round(som, 4), "nabokolonner": round(nabo, 4), "andel_storre": round(storre, 3)},
    }, stier


def rekkefolge(modell):
    v = modell["viser"]
    ids = [u["id"] for u in v["utsiktspunkt"] if u.get("oyehoyde") and u.get("type") == "bygg"]
    ids += [u["id"] for u in (v.get("panorama") or {}).get("ute", [])]
    return ids


def fremkall(a):
    with open(MODELL, encoding="utf-8") as f:
        modell = json.load(f)
    manifest_sti = os.path.join(a.ut, "360.json")
    manifest = {"bilder": []}
    if os.path.exists(manifest_sti):
        with open(manifest_sti, encoding="utf-8") as f:
            manifest = json.load(f)
    bilder = {b["id"]: b for b in manifest.get("bilder", [])}
    for pid in (a.punkt or ferdige(a.inn)):
        print(pid)
        post, stier = fremkall_ett(a.inn, pid, a)
        bilder[pid] = post
        s = post["som"]
        print(f"  søm: sprang {s['sprang']:.4f} mot {s['nabokolonner']:.4f} mellom vanlige nabokolonner, "
              f"{100 * s['andel_storre']:.0f} % av dem har større sprang" + ("" if s["andel_storre"] >= 0.01 else "  SE PÅ SØMMEN"))
        print("  kontroll: " + ", ".join(os.path.relpath(p, ROT) for p in stier))
    orden = rekkefolge(modell)
    ut = sorted(bilder.values(), key=lambda b: orden.index(b["id"]) if b["id"] in orden else len(orden))
    manifest = {
        "_merknad": "360-bilder til assets/3d/viser-360.js. Skrives av docs/3d-geitevikja/tools/scene/fremkall_360.py. "
                    "pos er x øst, y nord og kote i meter fra modellorigo. midt_retning er kompassretningen i rutenettet "
                    "midt i bildet, og retningen øker mot høyre. Bildene er illustrasjoner.",
        "versjon": 1,
        "oppdatert": datetime.date.today().isoformat(),
        "bilder": ut,
    }
    os.makedirs(a.ut, exist_ok=True)
    with open(manifest_sti, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"manifest: {os.path.relpath(manifest_sti, ROT)}, {len(ut)} bilder")


def liste(a):
    for pid in ferdige(a.inn):
        deler = strimler(a.inn, pid)
        m = les_meta(a.inn, pid) if os.path.exists(os.path.join(a.inn, pid + ".json")) else dict(
            deler[0][0], sekunder=sum(d.get("sekunder", 0) for d, _ in deler))
        print(f"{pid:26s} {m.get('kvalitet', ''):8s} {m['px'][0]}x{m['px'][1]} {m.get('sekunder', 0) / 60:6.1f} min  {m.get('rendret', '')}")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    s = p.add_subparsers(dest="kommando", required=True)
    f = s.add_parser("fremkall", help="fra EXR til WebP og manifest")
    f.add_argument("--inn", default=EXR)
    f.add_argument("--ut", default=UT)
    f.add_argument("--punkt", nargs="*")
    f.add_argument("--test", action="store_true", help="merk bildene som foreløpige testbilder")
    f.add_argument("--eksponering", type=float, help="overstyr eksponeringen i blendertrinn")
    f.add_argument("--utjevning", type=float, help="overstyr utjevningen mellom inne og ute, 0 til 1")
    f.add_argument("--hvitbalanse", type=float, help="overstyr hvitbalansen i de løftede delene, 0 til 1")
    f.add_argument("--kontroll", default=KONTROLL, help="mappe for kontrollbildene")
    f.add_argument("--uten-fliser", action="store_true", help="ikke lag detaljnivået i fliser, selv om bildet er bredt nok")
    f.set_defaults(kjor=fremkall)
    l = s.add_parser("liste", help="vis hva som er rendret")
    l.add_argument("--inn", default=EXR)
    l.set_defaults(kjor=liste)
    a = p.parse_args()
    a.kjor(a)


if __name__ == "__main__":
    main()
