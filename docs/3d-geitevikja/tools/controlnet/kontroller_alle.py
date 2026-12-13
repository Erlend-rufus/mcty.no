#!/usr/bin/env python3
"""Kjører den eksisterende kontrollen (tools/ki/kontroll.py, uendret) på alle bildene fra bildemodellen.

    python3 kontroller_alle.py --kart <mappe med <kamera>.png og <kamera>-kart.npz> \
        --bilder <ut-mappe fra kjor_controlnet.py> [<flere>] --ut <mappe> [--las hus,nabobygg]

For hvert bilde <bilder>/<kamera>/<jobb>.jpg kjøres tools/ki/sett_sammen.py: bildet legges oppå
renderingen, kontrollen måler, og hus, murer og nabobygg limes inn fra renderingen. Forkastede bilder
settes også sammen (--ogsa-forkastet), slik at de kan ses på, men de står som forkastet i tabellen.

Skriver <ut>/<kamera>/<jobb>.jpg (sammensatt), <jobb>.json (kontrollrapporten), <jobb>-kontroll.jpg
(overlegg) og <ut>/oversikt.md og oversikt.json med hovedtallene per kjøring.
Kjøres hjemme på prosessoren. Det trengs ingen leid maskin til dette.
"""
import argparse
import concurrent.futures as cf
import glob
import json
import os
import subprocess
import sys

HER = os.path.dirname(os.path.abspath(__file__))
KI = os.path.join(HER, "..", "ki")
sys.path.insert(0, KI)


def en(arg):
    kamera, jobb, bilde, a = arg
    ut = os.path.join(a.ut, kamera, jobb + ".jpg")
    rap = os.path.splitext(ut)[0] + ".json"
    if not (os.path.exists(rap) and not a.tving):
        os.makedirs(os.path.dirname(ut), exist_ok=True)
        r = subprocess.run([sys.executable, os.path.join(KI, "sett_sammen.py"), "--render", os.path.join(a.kart, kamera + ".png"),
                            "--ki", bilde, "--kart", os.path.join(a.kart, kamera + "-kart.npz"), "--ut", ut,
                            "--las", a.las, "--ogsa-forkastet"], capture_output=True, text=True)
        if r.returncode not in (0, 2):
            return kamera, jobb, None, r.stdout[-600:] + r.stderr[-600:]
    return kamera, jobb, json.load(open(rap)), None


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--kart", required=True)
    p.add_argument("--bilder", required=True, nargs="+")
    p.add_argument("--ut", required=True)
    p.add_argument("--las", default="hus,nabobygg")
    p.add_argument("--samtidig", type=int, default=2)
    p.add_argument("--tving", action="store_true")
    a = p.parse_args()
    import maal_flere as mf

    oppgaver = []
    for mappe in a.bilder:
        for bilde in sorted(glob.glob(os.path.join(mappe, "*", "*.jpg"))):
            kamera = os.path.basename(os.path.dirname(bilde))
            if os.path.exists(os.path.join(a.kart, kamera + "-kart.npz")):
                oppgaver.append((kamera, os.path.splitext(os.path.basename(bilde))[0], bilde, a))
    rader, feil = [], []
    with cf.ThreadPoolExecutor(a.samtidig) as ex:
        for kamera, jobb, rap, f in ex.map(en, oppgaver):
            if rap is None:
                feil.append((kamera, jobb, f))
                print(f"FEIL {kamera}/{jobb}: {f}", flush=True)
                continue
            d = rap["dom"]
            print(f"{kamera}/{jobb}: " + ("GODKJENT" if d["godkjent"] else "FORKASTET: " + "; ".join(d["brudd"])), flush=True)
            innst = {}
            sti = [os.path.join(m, kamera, jobb + ".json") for m in a.bilder]
            for s in sti:
                if os.path.exists(s):
                    innst = json.load(open(s))
            rader.append({"kamera": kamera, "jobb": jobb, "godkjent": d["godkjent"], "brudd": d["brudd"],
                          "merknader": d["merknader"], "innstillinger": innst,
                          "tall": {navn: f(rap) for navn, f in mf.KOLONNER}})
    rader.sort(key=lambda r: (r["kamera"], r["jobb"]))
    os.makedirs(a.ut, exist_ok=True)
    json.dump(rader, open(os.path.join(a.ut, "oversikt.json"), "w"), indent=1, ensure_ascii=False)
    kol = [n for n, _ in mf.KOLONNER]
    with open(os.path.join(a.ut, "oversikt.md"), "w") as f:
        f.write("| kamera | kjøring | " + " | ".join(kol) + " | brudd |\n|" + " --- |" * (len(kol) + 3) + "\n")
        for r in rader:
            f.write(f"| {r['kamera']} | {r['jobb']} | " + " | ".join(str(r["tall"][k]) for k in kol)
                    + " | " + "; ".join(r["brudd"]) + " |\n")
    ok = sum(r["godkjent"] for r in rader)
    print(f"{ok} av {len(rader)} godkjent, {len(feil)} feil. Tabell: {os.path.join(a.ut, 'oversikt.md')}")
    per = {}
    for r in rader:
        per.setdefault(r["jobb"], []).append("ja" if r["godkjent"] else "nei")
    for j, v in sorted(per.items()):
        print(f"  {j}: {v.count('ja')} av {len(v)}")


if __name__ == "__main__":
    main()
