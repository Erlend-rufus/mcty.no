#!/usr/bin/env python3
"""Lager PBR-materialene i ressursbiblioteket: farge, normal og ruhet.

To utgaver av hvert materiale, laget med samme regnestykke så de ser like ut:
  web     assets/3d/bibliotek/materialer/<navn>_{farge,normal,ruhet}.webp   (512 px, flislagt)
  Cycles  <ressurser>/materialer/mcty/<navn>_{farge,normal,ruhet}_2k.jpg    (2048 px)

Kildene er CC0-teksturer fra Poly Haven (hentet av ../hent_ressurser.py) og egne,
prosedyriske mønstre. Fargetonen styres av oss: teksturen gir bare struktur.

    ut = tone * (tekstur / teksturens snitt) ** styrke        (lineært lys)

og snittet av resultatet settes til tonen. For husets flater er tonen arbeidsfargen fra
data/geitevikja.modell.json (godkjent av MCTY), så tonen står urørt og bare strukturen er ny.

    python3 docs/3d-geitevikja/tools/bibliotek/lag_materialer.py
"""
import argparse
import json
import os

import numpy as np
from PIL import Image

ROT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
LUM = np.array([0.2126, 0.7152, 0.0722])


def lin(a):
    a = a.astype(np.float64) / 255.0
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def srgb(a):
    a = np.clip(a, 0, 1)
    return (np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055) * 255 + 0.5).astype(np.uint8)


def les(mappe, rid, kart, n):
    d = os.path.join(mappe, "materialer", rid)
    for f in sorted(os.listdir(d)):
        if f"_{kart}_2k" in f:
            return np.asarray(Image.open(os.path.join(d, f)).convert("RGB").resize((n, n), Image.LANCZOS))
    raise FileNotFoundError(f"{rid} {kart}. Kjør hent_ressurser.py.")


def stoy(n, sx, sy, frø, potens=1.0):
    """Flislagt støy med valgfri strekk: filtrert hvit støy i frekvensrommet. Snitt 0, standardavvik 1."""
    rng = np.random.default_rng(frø)
    f = np.fft.fft2(rng.normal(size=(n, n)))
    fy = np.fft.fftfreq(n)[:, None] * n
    fx = np.fft.fftfreq(n)[None, :] * n
    r = np.sqrt((fx / sx) ** 2 + (fy / sy) ** 2)
    filt = np.exp(-r * r) if potens == 1.0 else 1.0 / (1.0 + r) ** potens
    filt[0, 0] = 0
    a = np.real(np.fft.ifft2(f * filt))
    return a / a.std()


def normal_fra_hoyde(h, styrke):
    """Tangentnormal (OpenGL, +Y opp) fra et flislagt høydekart."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * styrke
    dy = (np.roll(h, 1, 0) - np.roll(h, -1, 0)) * 0.5 * styrke
    nz = np.ones_like(h)
    l = np.sqrt(dx * dx + dy * dy + 1)
    return np.stack([-dx / l, -dy / l, nz / l], -1)


def pakk_normal(n):
    return ((n * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)


def ton(tex_lin, tone, styrke=1.0, fargevar=0.0):
    """Legger teksturens struktur på en fast tone. Snittet av resultatet er tonen."""
    tone = np.asarray(tone, float)
    l = tex_lin @ LUM
    rl = (l / l.mean())[..., None]
    rc = tex_lin / tex_lin.reshape(-1, 3).mean(0)
    r = np.maximum(rl * (1 - fargevar) + rc * fargevar, 1e-4) ** styrke
    ut = tone * r
    for _ in range(3):  # klipping flytter snittet litt: juster tilbake
        ut = np.clip(ut, 0, 1)
        ut *= tone / np.maximum(ut.reshape(-1, 3).mean(0), 1e-6)
    return np.clip(ut, 0, 1)


# ---------------------------------------------------------------- prosedyriske mønstre

def kledning(n, tone):
    """Stående kledning: 8 bord à 148 mm per flis (1,184 m), malt, med not mellom bordene."""
    x = (np.arange(n) + 0.5) / n * 8
    bord = np.floor(x).astype(int)
    u = x - bord
    rng = np.random.default_rng(7)
    not_b = 0.035
    kant = np.minimum(u, 1 - u)
    profil = np.clip(kant / not_b, 0, 1) ** 0.5            # 0 i nota, 1 på bordflata
    profil = np.tile(profil[None, :], (n, 1))
    aarer = stoy(n, n / 3, 6, 11) * 0.7 + stoy(n, n / 10, 2.5, 12) * 0.3
    for b in range(8):                                      # hvert bord får sin egen bit av årene
        k = bord == b
        aarer[:, k] = np.roll(aarer[:, k], rng.integers(0, n), 0)
    bordtone = np.tile((1 + rng.normal(0, 0.025, 8))[bord][None, :], (n, 1))
    flekk = stoy(n, 3, 3, 13)
    f = bordtone * (1 + 0.035 * aarer + 0.02 * flekk) * (0.45 + 0.55 * profil)
    farge = np.asarray(tone)[None, None, :] * f[..., None]
    farge *= np.asarray(tone) / farge.reshape(-1, 3).mean(0)
    h = profil * 1.0 + aarer * 0.05
    ruhet = np.clip(0.62 + 0.05 * aarer + 0.15 * (1 - profil), 0, 1)
    return np.clip(farge, 0, 1), normal_fra_hoyde(h, n / 512 * 3.0), ruhet


def mork(n, tone):
    """Mørke bånd, gesims, søyler og dører: malt eller lakkert flate med svak struktur."""
    s = stoy(n, 40, 40, 21) * 0.6 + stoy(n, 4, 4, 22) * 0.4
    farge = np.asarray(tone)[None, None, :] * (1 + 0.05 * s)[..., None]
    farge *= np.asarray(tone) / farge.reshape(-1, 3).mean(0)
    return np.clip(farge, 0, 1), normal_fra_hoyde(s, n / 512 * 0.25), np.clip(0.45 + 0.05 * s, 0, 1)


def sjo_normal(n, frø=5):
    """Flislagt bølgenormal: sum av sinusbølger med heltallige bølgetall og vindretning."""
    rng = np.random.default_rng(frø)
    y, x = np.mgrid[0:n, 0:n] / n * 2 * np.pi
    h = np.zeros((n, n))
    for _ in range(60):
        k = rng.uniform(1.5, 26)
        v = rng.normal(0.4, 0.75)
        kx, ky = int(round(k * np.cos(v))), int(round(k * np.sin(v)))
        if kx == 0 and ky == 0:
            continue
        a = 1.0 / (kx * kx + ky * ky) ** 0.85
        h += a * np.sin(kx * x + ky * y + rng.uniform(0, 6.28))
    h /= h.std()
    return normal_fra_hoyde(h, n / 512 * 1.4)


def lav(n, frø=31):
    """Maske for lav på berg: lyse grågrønne flekker og noen få okergule."""
    a = stoy(n, 5, 5, frø) + 0.5 * stoy(n, 14, 14, frø + 1) + 0.35 * stoy(n, 40, 40, frø + 2)
    graa = np.clip((a - 1.0) * 2.5, 0, 1)
    b = stoy(n, 9, 9, frø + 3) + 0.4 * stoy(n, 30, 30, frø + 4)
    gul = np.clip((b - 2.0) * 3.5, 0, 1)
    return graa, gul


# ---------------------------------------------------------------- oppskrifter

# Toner i lineært lys. Terrengtonene er valgt mot stillbildene i assets/3d/stills/ og
# mot norsk kystlynghei i juni. Hustonene leses fra modellen og står urørt.
TERRENG = {
    # navn: (Poly Haven-id, tone, styrke, fargevariasjon, flis i meter, ruhet-snitt, normalstyrke, merknad)
    "berg": ("rock_boulder_dry", (0.170, 0.165, 0.155), 0.85, 0.35, 4.0, 0.86, 1.0, "Grå gneis, med lav lagt på prosedyrisk"),
    "lyng": ("sparse_grass", (0.098, 0.088, 0.042), 0.9, 0.6, 2.5, 0.92, 1.0, "Røsslyng og krekling, tørr og mørk"),
    "gress": ("forrest_ground_01", (0.115, 0.150, 0.048), 0.8, 0.5, 2.5, 0.90, 1.0, "Gress og urter i slake søkk"),
    "mose": ("aerial_grass_rock", (0.075, 0.110, 0.030), 0.75, 0.5, 2.0, 0.95, 0.8, "Mose i fuktige sprekker og skygge"),
    "grus": ("gravel_floor_02", (0.270, 0.262, 0.245), 0.8, 0.4, 1.5, 0.88, 1.0, "Pukk og grus på den planerte tomta"),
    "fjaere": ("coast_land_rocks_01", (0.055, 0.047, 0.032), 0.9, 0.5, 3.0, 0.55, 1.0, "Tang og vått berg i fjæra"),
}
HUS = {
    # navn: (kilde, nøkkel i modellens materialer, styrke, flis i meter, ruhet-snitt, normalstyrke, merknad)
    "kledning": ("prosedyrisk", "kledning", None, 1.184, 0.65, 1.0, "Stående kledning, 148 mm bord"),
    "mork": ("prosedyrisk", "mork", None, 1.0, 0.45, 1.0, "Mørke bånd, gesims, søyler, dører"),
    "tak": ("bitumen", "mork", 0.5, 2.0, 0.85, 0.7, "Takbelegg i samme tone som de mørke båndene"),
    "betong": ("concrete_wall_008", "betong", 0.35, 2.5, 0.80, 0.7, "Betong, søylefot"),
    "mur": ("rough_concrete", "mur", 0.45, 2.0, 0.88, 0.9, "Støttemurer"),
    "dekke": ("brushed_concrete", "dekke", 0.25, 2.0, 0.75, 0.6, "Terrassedekke"),
    "sokkel": ("rough_concrete", "sokkel", 0.2, 2.0, 0.85, 0.5, "Lyst felt mellom kledning og terreng"),
}


def lag(navn, n, mappe, toner):
    """Gir (farge lineær, normal -1..1, ruhet 0..1) for ett materiale i n x n piksler."""
    if navn in TERRENG:
        rid, tone, styrke, cv, _, rsnitt, ns, _ = TERRENG[navn]
        farge = ton(lin(les(mappe, rid, "diff", n)), tone, styrke, cv)
        nor = les(mappe, rid, "nor_gl", n).astype(float) / 127.5 - 1
        ru = les(mappe, rid, "rough", n)[..., 0].astype(float) / 255
        if navn == "berg":
            graa, gul = lav(n)
            farge = farge * (1 - 0.75 * graa[..., None]) + np.array([0.30, 0.32, 0.26]) * 0.75 * graa[..., None]
            farge = farge * (1 - 0.8 * gul[..., None]) + np.array([0.42, 0.26, 0.03]) * 0.8 * gul[..., None]
            ru = np.clip(ru + 0.1 * graa, 0, 1)
    else:
        kilde, nokkel, styrke, _, rsnitt, ns, _ = HUS[navn]
        tone = toner[nokkel]
        if navn == "kledning":
            return kledning(n, tone)
        if navn == "mork":
            return mork(n, tone)
        farge = ton(lin(les(mappe, kilde, "diff", n)), tone, styrke, 0.0)
        nor = les(mappe, kilde, "nor_gl", n).astype(float) / 127.5 - 1
        ru = les(mappe, kilde, "rough", n)[..., 0].astype(float) / 255
    nor[..., :2] *= ns
    nor /= np.linalg.norm(nor, axis=-1, keepdims=True)
    ru = np.clip(ru - ru.mean() + rsnitt, 0.05, 1)
    return farge, nor, ru


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ressurser", default="/home/user/mcty-ressurser")
    p.add_argument("--web", default=os.path.join(ROT, "assets/3d/bibliotek/materialer"))
    p.add_argument("--px", type=int, default=512)
    p.add_argument("--uten-cycles", action="store_true")
    a = p.parse_args()
    os.makedirs(a.web, exist_ok=True)
    cyc = os.path.join(a.ressurser, "materialer", "mcty")
    os.makedirs(cyc, exist_ok=True)
    modell = json.load(open(os.path.join(ROT, "data/geitevikja.modell.json")))["materialer"]
    toner = {k: v["farge"] for k, v in modell.items() if isinstance(v, dict) and "farge" in v}
    oversikt = {"_merknad": "Laget av docs/3d-geitevikja/tools/bibliotek/lag_materialer.py. Toner i lineært lys. "
                            "flis_m er sidelengden én flis dekker i terrenget eller på fasaden.",
                "materialer": {}}
    sum_b = 0
    for navn in list(TERRENG) + list(HUS):
        terreng = navn in TERRENG
        info = TERRENG[navn] if terreng else HUS[navn]
        for n, web in ((a.px, True), (2048, False)):
            if not web and a.uten_cycles:
                continue
            farge, nor, ru = lag(navn, n, a.ressurser, toner)
            if web:
                filer = {}
                for kart, bilde, kv in (("farge", Image.fromarray(srgb(farge)), 74),
                                        ("normal", Image.fromarray(pakk_normal(nor)), 70),
                                        ("ruhet", Image.fromarray((ru * 255 + 0.5).astype(np.uint8)).resize((n // 2, n // 2), Image.LANCZOS), 60)):
                    sti = os.path.join(a.web, f"{navn}_{kart}.webp")
                    bilde.save(sti, "WEBP", quality=kv, method=6)
                    filer[kart] = os.path.basename(sti)
                    sum_b += os.path.getsize(sti)
                snitt = farge.reshape(-1, 3).mean(0)
                oversikt["materialer"][navn] = {
                    "gruppe": "terreng" if terreng else "hus",
                    "beskrivelse": info[-1],
                    "kilde": ("Poly Haven: " + info[0] + " (CC0)") if info[0] != "prosedyrisk" else "Prosedyrisk (egen)",
                    "tone_lin": [round(float(v), 3) for v in snitt],
                    "flis_m": info[4] if terreng else info[3],
                    "ruhet": info[5] if terreng else info[4],
                    "metall": 0.0,
                    "filer": filer,
                }
                if not terreng:
                    oversikt["materialer"][navn]["tone_fra"] = f"data/geitevikja.modell.json materialer.{info[1]}"
            else:
                Image.fromarray(srgb(farge)).save(os.path.join(cyc, f"{navn}_farge_2k.jpg"), quality=92)
                Image.fromarray(pakk_normal(nor)).save(os.path.join(cyc, f"{navn}_normal_2k.png"))
                Image.fromarray((ru * 255 + 0.5).astype(np.uint8)).save(os.path.join(cyc, f"{navn}_ruhet_2k.jpg"), quality=92)
        print(navn, oversikt["materialer"][navn]["tone_lin"], flush=True)
    # Sjø: bare normalkart, resten er tall
    sti = os.path.join(a.web, "sjo_normal.webp")
    Image.fromarray(pakk_normal(sjo_normal(a.px))).save(sti, "WEBP", quality=70, method=6)
    sum_b += os.path.getsize(sti)
    if not a.uten_cycles:
        Image.fromarray(pakk_normal(sjo_normal(2048))).save(os.path.join(cyc, "sjo_normal_2k.png"))
    oversikt["materialer"]["sjo"] = {
        "gruppe": "sjo", "beskrivelse": "Sjø: mørk blågrønn flate, blank, to lag bølgenormaler som glir i hver sin retning",
        "kilde": "Prosedyrisk (egen)", "tone_lin": [0.012, 0.035, 0.045], "grunt_lin": [0.035, 0.085, 0.075],
        "ruhet": 0.08, "metall": 0.0, "ior": 1.33, "flis_m": 18.0, "flis2_m": 5.5, "normalstyrke": 0.6,
        "filer": {"normal": "sjo_normal.webp"},
    }
    oversikt["materialer"]["glass"] = {
        "gruppe": "hus", "beskrivelse": "Vindusglass. Ingen tekstur: tone og gjennomsikt fra modellen, blank flate",
        "kilde": "Tall", "tone_lin": toner["glass"], "alfa": modell["glass"].get("alfa", 0.55), "ruhet": 0.04,
        "metall": 0.0, "ior": 1.5, "tone_fra": "data/geitevikja.modell.json materialer.glass",
        "cycles": "Principled: transmission 1, ruhet 0,02, tone lysnet mot hvitt så rommene bak synes",
    }
    oversikt["materialer"]["rekkverk"] = {
        "gruppe": "hus", "beskrivelse": "Glassrekkverk. Ingen tekstur", "kilde": "Tall", "tone_lin": toner["rekkverk"],
        "alfa": modell["rekkverk"].get("alfa", 0.45), "ruhet": 0.04, "metall": 0.0, "ior": 1.5,
        "tone_fra": "data/geitevikja.modell.json materialer.rekkverk",
    }
    with open(os.path.join(a.web, "materialer.json"), "w") as f:
        json.dump(oversikt, f, indent=1, ensure_ascii=False)
    print(f"web: {sum_b / 1e3:.0f} kB i {a.web}")


if __name__ == "__main__":
    main()
