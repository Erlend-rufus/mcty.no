"""
Uavhengig fasit for solregningen i assets/3d/viser-sol.js.

Regner bredde, lengde og meridiankonvergens med pyproj (PROJ), og solas posisjon med
PyEphem (libastro, VSOP87). Ingen av dem deler kode eller metode med viser-sol.js, som
bruker Krügers rekker og NOAAs solkalkulator. Skriver fasiten som JSON. Tallene ligger
innlimt i test_sol.mjs, så testen kan kjøres uten Python.

    pip install pyproj ephem
    python3 docs/3d-geitevikja/tools/kontroll_sol.py data/geitevikja.modell.json
"""
import json
import math
import sys

import ephem
from pyproj import Geod, Proj, Transformer

modell = json.load(open(sys.argv[1], encoding="utf8"))
ost, nord = modell["modellorigo"]["utm"]

til_geo = Transformer.from_crs("EPSG:25832", "EPSG:4258", always_xy=True)
lengde, bredde = til_geo.transform(ost, nord)
# Konvergens på to måter: PROJ sin egen faktor, og retningen på ellipsoiden til et punkt 1 km rett nord i rutenettet.
faktor = Proj("EPSG:25832").get_factors(lengde, bredde).meridian_convergence
l2, b2 = til_geo.transform(ost, nord + 1000)
asimut, _, avstand = Geod(ellps="GRS80").inv(lengde, bredde, l2, b2)

tider = [
    "2026/3/20 06:00:00", "2026/3/20 11:40:00", "2026/3/20 17:00:00",
    "2026/6/21 03:00:00", "2026/6/21 05:00:00", "2026/6/21 11:40:00", "2026/6/21 13:00:00", "2026/6/21 18:00:00", "2026/6/21 20:30:00",
    "2026/9/21 07:00:00", "2026/9/21 15:30:00",
    "2026/12/21 09:00:00", "2026/12/21 11:40:00", "2026/12/21 14:00:00",
    "2031/7/10 16:00:00",
]
sted = ephem.Observer()
sted.lat, sted.lon, sted.elevation = str(bredde), str(lengde), 0
sted.pressure = 0  # geometrisk høyde, uten lysbrytning
rader = []
for t in tider:
    sted.date = t
    sol = ephem.Sun(sted)
    ms = int(round((ephem.Date(t) - ephem.Date("1970/1/1 00:00:00")) * 86400000))
    rader.append({"utc": t, "ms": ms, "asimut": round(math.degrees(sol.az), 4), "hoyde": round(math.degrees(sol.alt), 4)})

# Vanlig mål for soloppgang: solas øvre rand i horisonten, med 34 bueminutter lysbrytning.
sted.horizon = "-0:34"
opp_ned = []
for dag in ("2026/3/21", "2026/6/21", "2026/9/21", "2026/12/21"):
    sted.date = dag + " 00:00:00"
    opp = sted.next_rising(ephem.Sun()).datetime()
    ned = sted.next_setting(ephem.Sun()).datetime()
    opp_ned.append({"dag": dag, "opp_utc": opp.strftime("%H:%M:%S"), "ned_utc": ned.strftime("%H:%M:%S")})

print(json.dumps({
    "bredde": round(bredde, 7), "lengde": round(lengde, 7),
    "konvergens_proj": round(faktor, 5), "konvergens_geodet": round(asimut, 5),
    "sol": rader, "opp_ned": opp_ned,
}, indent=1))
