#!/usr/bin/env python3
"""
Henter Kartverkets overflatemodell (DOM, med bygg og trær) og terrengmodell (DTM) for
et kvadrat rundt tomta, og lagrer dem kompakt som 16-bits PNG. Brukes av
bygg_omgivelser.py, som lager omgivelsene til webviseren.

Bruk:
    pip install numpy pillow
    python3 hent_omgivelser.py ../../../data/geitevikja.modell.json -o ../data

Kilde: Kartverket, Nasjonal høydemodell (NHM), WCS-tjenestene nhm_dom_topo_25832 og
nhm_dtm_topo_25832 på wcs.geonorge.no, 1 m rutenett. Lisens CC BY 4.0.
Dataene viser området slik det var da det ble laserskannet, ikke slik det er i dag.
"""
from __future__ import annotations

import argparse
import io
import json
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image

WCS = "https://wcs.geonorge.no/skwms1/wcs.hoyde-{lag}-nhm-25832"
HALV_M = 200          # halv sidekant på kvadratet
NULL_CM = 1000        # legges til før lagring, så høyder under kote 0 får plass i uint16


def hent(lag: str, vest: int, sor: int, side: int, epsg: int) -> np.ndarray:
    q = urllib.parse.urlencode({
        "service": "WCS", "version": "1.0.0", "request": "GetCoverage",
        "coverage": f"nhm_{lag}_topo_{epsg}", "crs": f"EPSG:{epsg}",
        "bbox": f"{vest},{sor},{vest + side},{sor + side}", "width": side, "height": side, "format": "GeoTIFF"})
    url = f"{WCS.format(lag=lag)}?{q}"
    for forsok in range(5):
        try:
            with urllib.request.urlopen(url, timeout=120) as svar:
                data = svar.read()
            break
        except OSError:
            time.sleep(3 * (forsok + 1))
    else:
        raise SystemExit(f"Fikk ikke svar fra {url}")
    if not data[:4] in (b"II*\x00", b"MM\x00*"):
        raise SystemExit(f"{lag}: svaret er ikke en GeoTIFF:\n{data[:400].decode('utf-8', 'replace')}")
    bilde = Image.open(io.BytesIO(data))
    # Georeferansen i svaret skal være den vi ba om: 1 m ruter med hjørne i nordvest.
    skala, anker = bilde.tag_v2.get(33550), bilde.tag_v2.get(33922)
    if skala is None or anker is None or abs(skala[0] - 1) > 1e-6 or abs(anker[3] - vest) > 1e-6 or abs(anker[4] - (sor + side)) > 1e-6:
        raise SystemExit(f"{lag}: uventet georeferanse i svaret: skala {skala}, anker {anker}")
    z = np.array(bilde, dtype=np.float32)
    if z.shape != (side, side) or not np.isfinite(z).all() or z.min() < -50 or z.max() > 2500:
        raise SystemExit(f"{lag}: uventet innhold, form {z.shape}, {np.nanmin(z)} til {np.nanmax(z)}")
    return z


def main() -> int:
    ap = argparse.ArgumentParser(description="Hent DOM og DTM rundt tomta fra Kartverket")
    ap.add_argument("modell", type=Path)
    ap.add_argument("-o", "--ut", type=Path, required=True, help="mappe for omgivelser.json og PNG-filene")
    a = ap.parse_args()
    modell = json.loads(a.modell.read_text(encoding="utf-8"))
    epsg = int(modell["tomt"]["koordinatsystem"].split(":")[1])
    ce, cn = (int(round(v)) for v in modell["modellorigo"]["utm"])
    vest, sor, side = ce - HALV_M, cn - HALV_M, 2 * HALV_M
    a.ut.mkdir(parents=True, exist_ok=True)
    for lag in ("dtm", "dom"):
        z = hent(lag, vest, sor, side, epsg)
        cm = np.round(z * 100).astype(np.int32) + NULL_CM
        if cm.min() < 0 or cm.max() > 65535:
            raise SystemExit(f"{lag}: høydene får ikke plass i 16 bit")
        fil = a.ut / f"omgivelser-{lag}.png"
        Image.fromarray(cm.astype(np.uint16)).save(fil, optimize=True)
        print(f"{lag}: {side} x {side} ruter, {z.min():.2f} til {z.max():.2f} m, {fil.stat().st_size / 1024:.0f} kB")
    (a.ut / "omgivelser.json").write_text(json.dumps({
        "_merknad": "Skrevet av tools/hent_omgivelser.py. PNG-filene er 16-bits gråtoner: høyde i cm pluss null_cm. Første rad er lengst nord, første kolonne lengst vest. Hver rute er 1 x 1 m, og verdien gjelder ruta, ikke hjørnet.",
        "kilde": "Kartverket, Nasjonal høydemodell: nhm_dom_topo og nhm_dtm_topo, 1 m, via wcs.geonorge.no. CC BY 4.0",
        "hentet": date.today().isoformat(),
        "koordinatsystem": f"EPSG:{epsg}",
        "vest": vest, "sor": sor, "side_m": side, "rute_m": 1, "null_cm": NULL_CM,
        "dtm": "omgivelser-dtm.png", "dom": "omgivelser-dom.png",
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
