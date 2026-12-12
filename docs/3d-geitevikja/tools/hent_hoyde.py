#!/usr/bin/env python3
"""
Henter terrenghøyder rundt tomta fra Kartverkets høydedata-API (ws.geonorge.no) og
skriver dem som rutenett til en JSON-fil. Brukes av render_film.py --omgivelser, så
stillbildene får terrenget og strandlinjen der de faktisk ligger.

Bruk:
    python3 hent_hoyde.py ../../../data/geitevikja.modell.json -o ../data/hoyde.json

Kilde: Kartverket, høydemodell DTM1 på land og dybdekurver i sjø. Lisens CC BY 4.0.
Høydene viser terrenget slik det var da det ble skannet, ikke terrenget etter utbygging.
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

API = "https://ws.geonorge.no/hoydedata/v1/punkt"
RUTENETT = [(50, 3000), (5, 350), (2, 150)]      # (steg, halv utstrekning) i meter, grovt til fint


def hent(punkter: list[list[float]], epsg: int) -> list[float]:
    ut = []
    for i in range(0, len(punkter), 50):                      # API-et tar 50 punkter per kall
        q = urllib.parse.urlencode({"koordsys": epsg, "punkter": json.dumps(punkter[i:i + 50]), "geojson": "false"})
        for forsok in range(5):
            try:
                with urllib.request.urlopen(f"{API}?{q}", timeout=40) as svar:
                    d = json.load(svar)
                break
            except OSError:
                time.sleep(2 * (forsok + 1))
        else:
            raise SystemExit(f"Fikk ikke svar fra {API}")
        ut += [p["z"] for p in d["punkter"]]
    return ut


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("modell", type=Path)
    ap.add_argument("-o", "--ut", type=Path, required=True)
    a = ap.parse_args()
    modell = json.loads(a.modell.read_text(encoding="utf-8"))
    epsg = int(modell["tomt"]["koordinatsystem"].split(":")[1])
    ce, cn = (float(round(v / 50) * 50) for v in modell["modellorigo"]["utm"])   # felles senter for alle rutenett
    ruter = []
    for steg, halv in RUTENETT:
        n = 2 * halv // steg + 1
        pkt = [[ce - halv + j * steg, cn - halv + i * steg] for i in range(n) for j in range(n)]
        z = hent(pkt, epsg)
        if any(v is None for v in z):
            raise SystemExit(f"Rutenettet på {steg} m mangler høyder")
        ruter.append({"steg_m": steg, "halv_m": halv,
                      "z_dm": [[round(z[i * n + j] * 10) for j in range(n)] for i in range(n)]})
        print(f"{steg} m: {n} x {n} punkter, {min(z):.1f} til {max(z):.1f} m")
    a.ut.write_text(json.dumps({
        "_merknad": "Skrevet av tools/hent_hoyde.py. Rader fra sør mot nord, kolonner fra vest mot øst. Høyder i desimeter over havet, negative tall er sjøbunn.",
        "kilde": "Kartverket, høydedata (DTM1 og dybdekurver), CC BY 4.0",
        "hentet": date.today().isoformat(),
        "koordinatsystem": f"EPSG:{epsg}",
        "senter_utm": [ce, cn],
        "rutenett": ruter,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
