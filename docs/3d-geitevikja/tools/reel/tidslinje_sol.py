"""Tidslinjen til sol-versjonen av Instagram-filmen om Geitevikja (FASE-I2). Ren Python, uten Blender.

Sol-versjonen er filmen fra fase I med ett opptak til: et fast kamera på husene og terrassene mens sola
går over himmelen 21. juni. Opptakene fra fase I (ute, stue, terrasse) brukes som de er, bare klippet
litt kortere. tidslinje.py og filmen fra fase I røres ikke.

Solas plass for hvert bilde står i soltabell.json. Den lages av sol_tabell.mjs med nettsidens eget
regnestykke (assets/3d/viser-sol.js), så sola i filmen står der den står i 3D-modellen på nettsiden.
"""
import json
import math
import os

import tidslinje as tl

FPS, BREDDE, HOYDE = tl.FPS, tl.BREDDE, tl.HOYDE
HER = os.path.dirname(os.path.abspath(__file__))

# ------------------------------------------------------------------ sola

DATO = "2027-06-21"             # 21. juni: datoen sol og skygge på nettsiden åpner med, og årets lengste dag
SOL_FRA, SOL_TIL = 7 * 60, 22 * 60          # norsk tid, minutter etter midnatt
SOL_ANTALL = 151                # filmbilder i sol-opptaket: 6 minutter mellom hvert
SOL_DELBILDER = 3               # hvert filmbilde er et veid snitt av rendringer med 2 minutters mellomrom (sol_snitt.py)
SOL_TIDER = (SOL_ANTALL - 1) * SOL_DELBILDER + 1        # 451 rendrede tidspunkter, nummerert 0000 (kl. 07.00) til 0450 (kl. 22.00)
SNITT_VEKTER = (1, 2, 3, 2, 1)  # vektene til tidspunktene t-2 til t+2 rundt filmbildets eget tidspunkt
_tabell = None


def soltabell():
    """Tabellen fra sol_tabell.mjs. Stopper hvis den ikke er laget for tallene over."""
    global _tabell
    if _tabell is None:
        t = json.load(open(os.path.join(HER, "soltabell.json"), encoding="utf-8"))
        if (t["dato"], t["fra_minutter"], t["til_minutter"], t["antall"]) != (DATO, SOL_FRA, SOL_TIL, SOL_TIDER):
            raise SystemExit("soltabell.json passer ikke med tidslinje_sol.py. Kjør node sol_tabell.mjs --dato %s --fra %d --til %d --antall %d"
                             % (DATO, SOL_FRA, SOL_TIL, SOL_TIDER))
        _tabell = t
    return _tabell


def soltid(t):
    """Sola på rendret tidspunkt t (0 er kl. 07.00, 450 er kl. 22.00): minutter, klokke, asimut, hoyde, asimut_rutenett."""
    return soltabell()["bilder"][t]


def sol(k):
    """Sola i filmens solbilde k (0 er kl. 07.00, 150 er kl. 22.00). Det er tidspunktet midt i snittet."""
    return soltid(k * SOL_DELBILDER)


def snitt(k):
    """Tidspunktene og vektene filmens solbilde k er satt sammen av. Utenfor dagen brukes første og siste tidspunkt."""
    n = len(SNITT_VEKTER) // 2
    return [(min(SOL_TIDER - 1, max(0, k * SOL_DELBILDER + j - n)), v) for j, v in enumerate(SNITT_VEKTER)]


def soltid_iso(t):
    m = soltid(t)["minutter"]
    return "%sT%02d:%02d+02:00" % (DATO, int(m) // 60, int(round(m)) % 60)


def eksponering(hoyde):
    """Tillegg til scenens eksponering etter solhøyden i grader, i blendertrinn.

    Scenen er stilt inn for kveldssol (7 til 20 grader over horisonten). Midt på dagen er lyset flere
    ganger sterkere, og et kamera ville blendet ned. Her blendes det ned mindre enn lyset øker, så
    dagen blir lysest midt på og morgen og kveld litt mørkere, men ingenting brenner ut eller går i svart.
    Punktene er målt i prøvebilder (FASE-I2.md) og bundet sammen med rette linjer."""
    punkter = EKSPONERING
    if hoyde <= punkter[0][0]:
        return punkter[0][1]
    for (h0, e0), (h1, e1) in zip(punkter, punkter[1:]):
        if hoyde <= h1:
            return e0 + (e1 - e0) * (hoyde - h0) / (h1 - h0)
    return punkter[-1][1]


EKSPONERING = [(4.0, 0.55), (14.0, 0.45), (30.0, 0.0), (53.0, 0.0)]       # (solhøyde, tillegg)


# ------------------------------------------------------------------ kameraet

# Fast kamera i vestsørvest, høyt nok til å se terrassene, plassen foran dem og takene på begge husene.
SOL_MAAL = (-3.2, -2.3, 21.0)
SOL_RETNING, SOL_HELNING, SOL_AVSTAND = 234.0, 38.0, 105.0       # kompassretning fra målet til kameraet, grader over vannrett, meter
SOL_VINKEL = 40.0               # loddrett bildevinkel


def kamera_sol():
    a, h = math.radians(SOL_RETNING), math.radians(SOL_HELNING)
    sted = (SOL_MAAL[0] + SOL_AVSTAND * math.sin(a) * math.cos(h), SOL_MAAL[1] + SOL_AVSTAND * math.cos(a) * math.cos(h),
            SOL_MAAL[2] + SOL_AVSTAND * math.sin(h))
    return sted, SOL_MAAL, SOL_VINKEL


RENDER_SOL = dict(straler=64, sprett="ute")       # per tidspunkt. Fem tidspunkter veies sammen i hvert filmbilde
BLENDERBILDE = 800              # tidspunkt t ligger på bilde 800 + t i geitevikja-reel-sol.blend (etter opptakene fra fase I)

# ------------------------------------------------------------------ klippet

# Hver del: navn, antall filmbilder, og for opptakene første kildebilde (nummeret bildet har i mappa).
# Opptakene fra fase I beholder numrene sine fra tidslinje.py. Solbildene (etter sol_snitt.py) heter 0000 til 0150.
SOL_STILLE_FOR, SOL_STILLE_ETTER = 12, 17       # filmbilder der sola står stille først og sist i sol-delen
KLIPP = [
    ("ute", 350, 12),           # innflyging og etasjene. Fase I: bilde 0 til 365
    ("skjerm", 122, 0),         # skjermopptaket av 360-omvisningen
    ("stue", 70, 494),
    ("terrasse", 66, 566),
    ("sol", SOL_STILLE_FOR + SOL_ANTALL + SOL_STILLE_ETTER, 0),
    ("slutt", 112, 0),
]
ANTALL = sum(d[1] for d in KLIPP)
OVERGANG = tl.OVERGANG


def deler():
    """{navn: (første filmbilde, første filmbilde i neste del, første kildebilde)}"""
    ut, i = {}, 0
    for navn, antall, kilde in KLIPP:
        ut[navn] = (i, i + antall, kilde)
        i += antall
    return ut


def solbilde(i):
    """Hvilket solbilde (0 til SOL_ANTALL - 1) filmbilde i viser. Sola står stille litt først og sist."""
    fra = deler()["sol"][0]
    return int(min(SOL_ANTALL - 1, max(0, i - fra - SOL_STILLE_FOR)))


if __name__ == "__main__":
    print("%d bilder, %.2f s" % (ANTALL, ANTALL / FPS))
    for navn, (a, b, k) in deler().items():
        print("  %-9s %4d til %4d  (%5.2f til %5.2f s, %.2f s)" % (navn, a, b - 1, a / FPS, b / FPS, (b - a) / FPS))
    print("kamera", [round(v, 2) for v in kamera_sol()[0]], kamera_sol()[1])
