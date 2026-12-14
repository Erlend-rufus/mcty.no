#!/usr/bin/env python3
"""Veier de rendrede tidspunktene sammen til filmens solbilder (FASE-I2).

    python3 sol_snitt.py <mappe med 0000.jpg ... 0450.jpg> <ut-mappe> [--prove]

rendre_sol.py rendrer sola hvert 2. minutt. Filmen viser ett bilde per 6. minutt. Hvert filmbilde er et
veid snitt av fem tidspunkter (vekt 1, 2, 3, 2, 1, se tidslinje_sol.snitt), altså 8 minutter rundt
klokkeslettet. Det virker som lukkertid: skyggekantene glir i stedet for å hoppe, og de små skyggene i
gress og grus, som skifter fra bilde til bilde, jevnes ut i stedet for å flimre. Snittet regnes i
lineært lys (gamma 2,2), som en lang eksponering ville gitt.

Gir 0000.jpg (kl. 07.00) til 0150.jpg (kl. 22.00) i ut-mappa. --prove tåler at tidspunkter mangler
(nærmeste brukes), til gjennomsyn av prøver.
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tidslinje_sol as tls  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inn")
    ap.add_argument("ut")
    ap.add_argument("--prove", action="store_true")
    ap.add_argument("--kvalitet", type=int, default=95)
    a = ap.parse_args()
    finnes = sorted(int(f[:4]) for f in os.listdir(a.inn) if f[:4].isdigit() and f.endswith(".jpg"))
    mangler = [t for t in range(tls.SOL_TIDER) if t not in finnes]
    if mangler and not a.prove:
        sys.exit("mangler %d tidspunkter i %s, første er %04d" % (len(mangler), a.inn, mangler[0]))
    os.makedirs(a.ut, exist_ok=True)
    lager = {}

    def les(t):
        if t not in finnes:
            t = min(finnes, key=lambda x: abs(x - t))
        if t not in lager:
            lager[t] = (np.asarray(Image.open(os.path.join(a.inn, "%04d.jpg" % t)).convert("RGB"), np.float32) / 255.0) ** 2.2
        return lager[t]

    for k in range(tls.SOL_ANTALL):
        deler = tls.snitt(k)
        sum_, vekt = 0.0, 0.0
        for t, v in deler:
            sum_ = sum_ + les(t) * v
            vekt += v
        im = np.clip((sum_ / vekt) ** (1 / 2.2) * 255.0 + 0.5, 0, 255).astype(np.uint8)
        Image.fromarray(im, "RGB").save(os.path.join(a.ut, "%04d.jpg" % k), quality=a.kvalitet, subsampling=0)
        for t in [x for x in lager if x < deler[0][0]]:
            del lager[t]
    print("skrev %d solbilder til %s" % (tls.SOL_ANTALL, a.ut))


if __name__ == "__main__":
    main()
