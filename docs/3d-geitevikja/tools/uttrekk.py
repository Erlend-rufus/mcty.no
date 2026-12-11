#!/usr/bin/env python3
"""
Uttrekk av vektorgeometri fra tegningene til Geitevikja.

Tegningene fra Aasebø Sag AS er ekte vektoreksport fra ArchiCAD, ikke skannede bilder.
Linjene kan derfor måles direkte, og målene faller eksakt på de påskrevne dimensjonene.
Dette skriptet leser dem ut i millimeter og skriver en rå datafil som
data/geitevikja.modell.json bygges videre fra.

Bruk:
    pip install pymupdf
    python3 uttrekk.py <mappe-med-pdf-er> [-o geitevikja.raa.json]

Skriptet avbryter dersom kontrollmålene ikke gjenfinnes. Det er med vilje: hvis en ny
tegningsrevisjon endrer forutsetningene, skal det stoppe her og ikke forplante seg
stille inn i 3D-modellen.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

try:
    import pymupdf
except ImportError:
    sys.exit("Mangler PyMuPDF. Installer med: pip install pymupdf")


# Ett punkt i PDF tilsvarer (målestokk / 72 * 25.4) mm i virkeligheten.
def mm_per_punkt(malestokk: int) -> float:
    return malestokk / 72.0 * 25.4


# Tegningssettet. Målestokk er lest fra tittelfeltet på hver tegning.
TEGNINGER = {
    "situasjonsplan": {"fil": "A10-01_Situasjonsplan", "malestokk": 500, "nr": "A10-01"},
    "plan1": {"fil": "A20-02_Plan_1._Etasje", "malestokk": 100, "nr": "A20-02"},
    "plan2": {"fil": "A20-03_Plan_2._Etasje", "malestokk": 100, "nr": "A20-03"},
    "snitt": {"fil": "A30_Snitt", "malestokk": 100, "nr": "A30-01"},
    "terrengprofiler": {"fil": "A30-02_Terrengprofiler", "malestokk": 100, "nr": "A30-02"},
    "murer": {"fil": "A30-03_Murer", "malestokk": 100, "nr": "A30-03"},
    "fasade_nv": {"fil": "A40-01_Fasade_Nord_og_Vest", "malestokk": 100, "nr": "A40-01"},
    "fasade_so": {"fil": "A40-02_Fasade", "malestokk": 100, "nr": "A40-02"},
}

# Mål som står påskrevet på plantegningene. Finner vi dem ikke igjen i geometrien,
# er enten målestokken feil eller tegningen byttet ut.
KONTROLLMAL = {
    "plan1": [14400, 8400, 3000, 4713, 3687],
    "plan2": [14400, 8400, 1257],
}
TOLERANSE_MM = 1.0


def finn_pdf(mappe: Path, delnavn: str) -> Path | None:
    """Filene er lastet opp med en tilfeldig prefiks foran navnet."""
    treff = sorted(mappe.glob(f"*{delnavn}*.pdf"))
    return treff[0] if treff else None


def les_segmenter(side, skala: float) -> list[dict]:
    """Alle rette linjestykker på siden, omregnet til millimeter."""
    segmenter = []
    for bane in side.get_drawings():
        fyll = bane.get("fill")
        strek = bane.get("color")
        bredde = bane.get("width") or 0.0
        for post in bane["items"]:
            if post[0] == "l":
                par = [(post[1], post[2])]
            elif post[0] == "re":
                r = post[1]
                par = [(r.tl, r.tr), (r.tr, r.br), (r.br, r.bl), (r.bl, r.tl)]
            else:
                continue  # kurver og kvadratiske segmenter hoppes over
            for a, b in par:
                dx, dy = (b.x - a.x) * skala, (b.y - a.y) * skala
                lengde = math.hypot(dx, dy)
                if lengde < 1.0:
                    continue
                segmenter.append(
                    {
                        "a": [round(a.x * skala, 1), round(a.y * skala, 1)],
                        "b": [round(b.x * skala, 1), round(b.y * skala, 1)],
                        "lengde": round(lengde, 1),
                        "retning": "h" if abs(dy) < 0.5 else ("v" if abs(dx) < 0.5 else "s"),
                        "fyll": [round(c, 3) for c in fyll] if fyll else None,
                        "strek": [round(c, 3) for c in strek] if strek else None,
                        "strekbredde": round(bredde * skala, 1),
                    }
                )
    return segmenter


def les_tekst(side, skala: float) -> list[dict]:
    return [
        {"tekst": o[4], "pos": [round(o[0] * skala, 1), round(o[1] * skala, 1)]}
        for o in side.get_text("words")
    ]


def les_raster(dok, side, skala: float) -> list[dict]:
    """Innebygde bilder. Basiskartet på situasjonsplanen ligger her."""
    ut = []
    for bilde in side.get_images(full=True):
        xref = bilde[0]
        info = dok.extract_image(xref)
        for rect in side.get_image_rects(xref):
            ut.append(
                {
                    "xref": xref,
                    "piksler": [info["width"], info["height"]],
                    "format": info["ext"],
                    "dekker_mm": [round(rect.width * skala), round(rect.height * skala)],
                    "mm_per_piksel": round(rect.width * skala / info["width"], 2),
                }
            )
    return ut


def kontroller(navn: str, segmenter: list[dict]) -> list[str]:
    forventet = KONTROLLMAL.get(navn)
    if not forventet:
        return []
    funnet = {s["lengde"] for s in segmenter}
    mangler = []
    for mal in forventet:
        if not any(abs(f - mal) <= TOLERANSE_MM for f in funnet):
            mangler.append(str(mal))
    return mangler


def main() -> int:
    ap = argparse.ArgumentParser(description="Uttrekk av geometri fra Geitevikja-tegningene")
    ap.add_argument("mappe", type=Path, help="mappe med PDF-tegningene")
    ap.add_argument("-o", "--ut", type=Path, default=Path("geitevikja.raa.json"))
    args = ap.parse_args()

    if not args.mappe.is_dir():
        sys.exit(f"Fant ikke mappen {args.mappe}")

    resultat: dict = {"enhet": "mm", "tegninger": {}}
    feil: list[str] = []

    for navn, meta in TEGNINGER.items():
        pdf = finn_pdf(args.mappe, meta["fil"])
        if pdf is None:
            feil.append(f"{navn}: fant ingen PDF som matcher '{meta['fil']}'")
            continue

        skala = mm_per_punkt(meta["malestokk"])
        dok = pymupdf.open(pdf)
        side = dok[0]
        segmenter = les_segmenter(side, skala)

        mangler = kontroller(navn, segmenter)
        if mangler:
            feil.append(f"{navn}: fant ikke kontrollmålene {', '.join(mangler)} mm")

        resultat["tegninger"][navn] = {
            "tegningsnr": meta["nr"],
            "kilde": pdf.name,
            "malestokk": meta["malestokk"],
            "mm_per_punkt": round(skala, 4),
            "antall_segmenter": len(segmenter),
            "segmenter": segmenter,
            "tekst": les_tekst(side, skala),
            "raster": les_raster(dok, side, skala),
        }
        dok.close()

        lengste = sorted({s["lengde"] for s in segmenter}, reverse=True)[:6]
        status = "AVVIK" if mangler else "ok"
        print(f"  {navn:16s} {meta['nr']:8s} {len(segmenter):5d} segmenter  "
              f"lengste: {', '.join(f'{m:.0f}' for m in lengste)}  [{status}]")

    args.ut.write_text(json.dumps(resultat, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nSkrev {args.ut} ({args.ut.stat().st_size // 1024} kB)")

    if feil:
        print("\nKontrollen feilet:", file=sys.stderr)
        for f in feil:
            print(f"  - {f}", file=sys.stderr)
        print("\nTegningene er endret, eller målestokken i TEGNINGER stemmer ikke.\n"
              "Ikke bygg 3D-modellen videre før dette er avklart.", file=sys.stderr)
        return 1

    print("Kontrollmålene stemmer. Geometrien kan brukes som grunnlag for modellen.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
