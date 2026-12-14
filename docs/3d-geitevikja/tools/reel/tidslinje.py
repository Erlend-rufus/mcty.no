"""Tidslinjen til Instagram-filmen om Geitevikja (FASE-I). Ren Python, uten Blender.

Alt som har med tid å gjøre står her: bildefrekvens, hvilke bilder hvert opptak dekker, kamerabanene og
løftet av tak og 2. etasje. bygg_reel.py legger det inn i scenen som nøkkelbilder, og sett_sammen.py
bruker de samme tallene når filmen klippes. Filmbilde 0 er første bilde. I Blender heter det bilde 1.
"""
import math

FPS = 30
ANTALL = 750                    # 25,0 sekunder
BREDDE, HOYDE = 1080, 1920

# Opptakene som rendres i scenen: første og siste filmbilde (begge med). Noen bilder ekstra i hver ende
# brukes til overgangene.
OPPTAK = {
    "ute": (0, 373),            # innflyging, senking og etasjene som løftes av
    "stue": (492, 569),         # stue og kjøkken i bolig A
    "terrasse": (562, 643),     # utsikten fra terrassen i bolig A
}
# Klippet, i filmbilder: [fra, til) for hver del
DELER = {
    "ute": (0, 366),
    "skjerm": (366, 492),       # skjermopptaket av 360-omvisningen
    "stue": (492, 566),
    "terrasse": (566, 636),
    "slutt": (636, 750),
}
OVERGANG = 8                    # bilder i en overtoning

HUS = (-9.0, -3.75, 26.2)       # midt i nedre hus
SIKTE = (-9.0, -3.75, 28.6)     # dit kameraet ser over huset: litt over midten, så huset står lavt nok for teksten
BEGGE = (-25.0, -6.0, 14.0)     # dit kameraet ser i starten: mot husene, med vika nederst i bildet
FJERN = (-228.0, -30.0, 86.0)   # der innflygingen starter, over vika
UTE_VINKEL = 40.0               # loddrett bildevinkel i grader (bildet står på høykant)
INNFLYGING_S = 6.6
SVING_S = 7.0                   # så lenge varer svingen rundt til sørsiden

LOFT_TAK = dict(start=6.3, varighet=1.9, hoyde=26.0)
LOFT_E2 = dict(start=8.9, varighet=1.9, hoyde=26.0)


def _pluss(a, b, k=1.0):
    return tuple(x + y * k for x, y in zip(a, b))


def _mellom(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def glatt(s):
    s = min(1.0, max(0.0, s))
    return s * s * (3.0 - 2.0 * s)


def _plan(t):
    """Ståstedet over nedre hus. Kameraet svinger fra sørvest til rett sør for huset, så langsiden står
    loddrett i bildet og planløsningen fyller høydeformatet. Etterpå en langsom bue som nærmer seg litt."""
    sving = 1.0 - glatt(t / SVING_S)
    k = t / 12.5
    asimut = math.radians(180.0 + 55.0 * sving - 3.0 * k)      # 180 er rett sør for huset, 270 rett vest
    hoyde = math.radians(57.0 + 2.0 * k)
    r = 39.0 - 5.5 * glatt((t - 7.0) / 3.0) - 3.5 * glatt((t - 9.5) / 2.5)      # nærmere for hver etasje som løftes av
    return _pluss(HUS, (math.sin(asimut) * math.cos(hoyde), math.cos(asimut) * math.cos(hoyde), math.sin(hoyde)), r)


def kamera_ute(i):
    """Sted, siktepunkt og loddrett bildevinkel for filmbilde i."""
    t = i / FPS
    g = max(0.0, 1.0 - t / INNFLYGING_S) ** 2.4
    sted = _pluss(_plan(t), _pluss(FJERN, _plan(0.0), -1.0), g)
    gm = max(0.0, 1.0 - t / 5.0) ** 2.0
    # Siktepunktet senkes når taket og 2. etasje er borte, så etasjen som vises står midt i bildet
    sikte = (SIKTE[0], SIKTE[1], SIKTE[2] - 1.3 * glatt((t - 6.6) / 2.0) - 3.3 * glatt((t - 9.2) / 2.2))
    maal = _mellom(sikte, BEGGE, gm)
    return sted, maal, UTE_VINKEL


def loft(i, hva):
    """Hvor mange meter taket («tak») eller 2. etasje («e2») er løftet i filmbilde i."""
    if i > OPPTAK["ute"][1]:
        return 0.0                                  # huset er helt igjen i opptakene inne
    p = LOFT_TAK if hva == "tak" else LOFT_E2
    s = min(1.0, max(0.0, (i / FPS - p["start"]) / p["varighet"]))
    return p["hoyde"] * s ** 2.5


def _retning(asimut, helning):
    a, h = math.radians(asimut), math.radians(helning)
    return (math.sin(a) * math.cos(h), math.cos(a) * math.cos(h), math.sin(h))


INNE = {
    # sted fra og til, kompassretning fra og til, helning, loddrett bildevinkel
    "stue": dict(sted=((-8.55, 1.86, 27.98), (-8.95, 1.72, 27.98)), asimut=(236.0, 262.0), helning=(-4.0, -4.0), vinkel=78.0),
    "terrasse": dict(sted=((-12.75, 0.35, 28.04), (-12.95, 0.55, 28.04)), asimut=(232.0, 258.0), helning=(-8.0, -8.0), vinkel=72.0),
}


def kamera_inne(navn, i):
    fra, til = OPPTAK[navn]
    p = INNE[navn]
    k = (i - fra) / float(til - fra)
    k = 0.15 * glatt(k) + 0.85 * k                   # nesten jevn fart, litt mykere i endene
    sted = _mellom(p["sted"][0], p["sted"][1], k)
    r = _retning(p["asimut"][0] + (p["asimut"][1] - p["asimut"][0]) * k, p["helning"][0] + (p["helning"][1] - p["helning"][0]) * k)
    return sted, _pluss(sted, r, 10.0), p["vinkel"]


def kamera(navn, i):
    return kamera_ute(i) if navn == "ute" else kamera_inne(navn, i)


# Slik rendres hvert opptak. Sola står stille i ett opptak, og ett opptak rendres i én prosess om gangen
# per soltid: Cycles tåler ikke at sola flyttes mer enn én gang i samme prosess (FASE-E).
RENDER = {
    "ute": dict(soltid="2027-06-15T19:30+02:00", eksponering=0.0, sprett="ute", straler=128),
    "stue": dict(soltid="2027-06-15T21:00+02:00", eksponering=3.2, sprett="scene", straler=384),
    "terrasse": dict(soltid="2027-06-15T21:00+02:00", eksponering=0.0, sprett="ute", straler=160),
}
