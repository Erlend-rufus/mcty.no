#!/usr/bin/env python3
"""Kjør kontrollen på mange KI-varianter av samme rendering og skriv en sammenligningstabell.

    python3 maal_flere.py --render r.jpg --kart r-kart.npz --ut ut/ variant1.jpg variant2.jpg ...

Skriver <ut>/<variant>.json og <ut>/<variant>-kontroll.jpg for hver variant, og
<ut>/oversikt.md med hovedtallene. Brukes til å velge modell, ledetekst og styrke.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kifelles as kf  # noqa: E402
import kontroll  # noqa: E402

KOLONNER = [
    ("dom", lambda r: "ok" if r["dom"]["godkjent"] else f"NEI {len(r['dom']['brudd'])}"),
    ("reg px", lambda r: r["registrering"]["storste_forskyvning_i_bildet_px"]),
    ("rest", lambda r: r["registrering"]["rest_px"]),
    ("him-terr", lambda r: g(r, "himmel-terreng")),
    ("him-nabo", lambda r: g(r, "himmel-nabobygg")),
    ("nabo-terr", lambda r: g(r, "nabobygg-terreng")),
    ("him-tre", lambda r: g(r, "himmel-tre")),
    ("tre-bakgr", lambda r: g(r, "tre-bakgrunn")),
    ("stamme", lambda r: g(r, "stamme")),
    ("strand", lambda r: g(r, "strandlinje")),
    ("hus", lambda r: g(r, "hus-omgivelser")),
    ("tre fl/borte/malt", lambda r: o(r, "tre")),
    ("nabo fl/borte/malt", lambda r: o(r, "nabobygg")),
    ("nytt him", lambda r: (r.get("nytt_mot_himmel") or {}).get("antall", "-")),
    ("hus maks px", lambda r: r["objekter"].get("hus", {}).get("maks_px")),
    ("struktur terr", lambda r: r["flater"].get("terreng", {}).get("struktur_korrelasjon")),
    ("berg iou", lambda r: r.get("berg", {}).get("iou")),
    ("blå land", lambda r: f"{r['blaa_paa_land']['render']}>{r['blaa_paa_land']['ki']}"),
    ("detalj terr", lambda r: r["flater"].get("terreng", {}).get("detalj_forhold")),
    ("dE terr", lambda r: r["flater"].get("terreng", {}).get("fargeforskjell_dE")),
]


def g(r, navn):
    x = r["grenser"].get(navn)
    return "-" if not x or x["gyldige"] < 150 else f"{x['median_px']}/{round(100 * x['andel_flyttet'])}%"


def o(r, slag):
    x = r["objekter"].get(slag)
    return "-" if not x else f"{x['flyttet']}/{x['borte']}/{x['malt']}"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--render")
    p.add_argument("--kart")
    p.add_argument("--ut", required=True)
    p.add_argument("--fra-json", action="store_true", help="bygg tabellen på nytt fra rapportene (<variant>.json) i stedet for å måle")
    p.add_argument("--terskler")
    p.add_argument("--uten-overlegg", action="store_true")
    p.add_argument("bilder", nargs="+")
    a = p.parse_args()
    os.makedirs(a.ut, exist_ok=True)
    if not a.fra_json:
        if not (a.render and a.kart):
            p.error("--render og --kart må oppgis")
        render = kf.les_bilde(a.render)
        kart = kf.Kart(a.kart, (render.shape[1], render.shape[0]))
    terskler = json.load(open(a.terskler)) if a.terskler else None
    rader = []
    for sti in a.bilder:
        navn = os.path.splitext(os.path.basename(sti))[0]
        if a.fra_json:
            rap = json.load(open(os.path.join(a.ut, navn + ".json")))
        else:
            rap, justert, punkter = kontroll.mal(render, kf.les_bilde(sti), kart, terskler)
            rap["render"], rap["ki"], rap["kart"] = a.render, sti, a.kart
            json.dump(rap, open(os.path.join(a.ut, navn + ".json"), "w"), indent=1, ensure_ascii=False)
            if not a.uten_overlegg:
                kf.skriv_jpg(os.path.join(a.ut, navn + "-kontroll.jpg"), kontroll.overlegg(justert, punkter, rap, navn), 82)
        rader.append([navn] + [str(f(rap)) for _, f in KOLONNER])
        print(navn, "GODKJENT" if rap["dom"]["godkjent"] else "FORKASTET: " + "; ".join(rap["dom"]["brudd"]), flush=True)
    hode = ["variant"] + [k for k, _ in KOLONNER]
    linjer = ["| " + " | ".join(hode) + " |", "|" + "---|" * len(hode)] + ["| " + " | ".join(r) + " |" for r in rader]
    forklaring = ("\nGrensekolonnene er median forskyvning i piksler / andel punkter flyttet over 2 px eller uten kant. "
                  "Objektkolonnene er flyttet / borte / målt.\n")
    open(os.path.join(a.ut, "oversikt.md"), "w").write("\n".join(linjer) + "\n" + forklaring)
    print("\n".join(linjer))


if __name__ == "__main__":
    main()
