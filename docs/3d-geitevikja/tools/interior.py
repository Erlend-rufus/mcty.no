#!/usr/bin/env python3
"""
Uttrekk av rom, innervegger, innerdører og trapp fra plantegningene til Geitevikja.

Plantegningene A20-02 og A20-03 er vektoreksport fra ArchiCAD. Rommene ligger som
fargede soneflater, veggene som grå fyllflater og trappa som streker. Skriptet leser
dem ut i millimeter i husets lokale aksesystem og skriver seksjonen "interior" i
data/geitevikja.modell.json. Ingenting her er tegnet for hånd.

Bruk:
    pip install pymupdf shapely
    python3 interior.py <mappe-med-pdf-er> data/geitevikja.modell.json

Skriptet avbryter hvis ytterveggene ikke gir 14 400 x 8 400, hvis et rom mangler
påskrift, eller hvis arealet av en soneflate avviker mer enn 0,06 m2 fra påskriften.
"""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

try:
    import pymupdf
    from shapely import affinity
    from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
    from shapely.ops import polygonize, unary_union
except ImportError as e:
    sys.exit(f"Mangler bibliotek ({e.name}). Installer med: pip install pymupdf shapely")

K = 100 / 72.0 * 25.4  # mm per PDF-punkt i 1:100
L, D = 14400, 8400
VEGG_INN = 209  # innside yttervegg, innenfor mållinja (typologi.vegg.tykkelse_innover)

# Fyllfargene ArchiCAD har gitt sonene. Typen styrer gulvfargen i modellen.
SONEFARGER = {
    (1.0, 0.98, 0.86): "soverom",
    (0.9, 0.95, 1.0): "vatrom",
    (0.91, 0.91, 0.87): "gang",
    (0.79, 0.79, 0.79): "bod",
    (1.0, 1.0, 0.94): "stue",
}
VEGGFARGE = (0.71, 0.71, 0.71)

ETASJER = [
    {"id": "e1", "navn": "1. etasje", "fil": "A20-02", "tegning": "A20-02", "takhoyde": 2414},
    {"id": "e2", "navn": "2. etasje", "fil": "A20-03", "tegning": "A20-03", "takhoyde": 2700},
]
DOR_HOYDE = 2100  # alle innerdører er påskrevet BxH 9x21
AREALTOLERANSE = 0.06


def finn(mappe: Path, del_: str) -> Path:
    treff = sorted(p for p in mappe.glob("*.pdf") if del_ in p.name.replace(" ", "-").replace("_", "-"))
    if not treff:
        sys.exit(f"Fant ikke tegning {del_} i {mappe}")
    return treff[0]


def flater(bane) -> list[Polygon]:
    """Lukkede flater i en PDF-bane, i millimeter på arket."""
    ut, pkt = [], []

    def ferdig():
        nonlocal pkt
        if len(pkt) >= 3:
            g = Polygon(pkt).buffer(0)
            if not g.is_empty:
                ut.append(g)
        pkt = []

    for post in bane["items"]:
        if post[0] == "re":
            ferdig()
            r = post[1]
            ut.append(box(r.x0 * K, r.y0 * K, r.x1 * K, r.y1 * K))
        elif post[0] == "qu":
            ferdig()
            q = post[1]
            ut.append(Polygon([(p.x * K, p.y * K) for p in (q.ul, q.ur, q.lr, q.ll)]).buffer(0))
        else:
            a = (post[1].x * K, post[1].y * K)
            b = (post[-1].x * K, post[-1].y * K)
            if pkt and math.dist(pkt[-1], a) > 0.5:
                ferdig()
            if not pkt:
                pkt.append(a)
            pkt.append(b)
    ferdig()
    return ut


def ring(koord) -> list[list[int]]:
    ut = []
    for x, y in koord:
        p = [round(x), round(y)]
        if not ut or p != ut[-1]:
            ut.append(p)
    if len(ut) > 1 and ut[0] == ut[-1]:
        ut.pop()
    return ut


def som_liste(g) -> list[Polygon]:
    if g.is_empty:
        return []
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon"]


def polygon_json(p: Polygon) -> dict:
    p = p.simplify(1.0)
    d = {"ytre": ring(p.exterior.coords)}
    if p.interiors:
        d["hull"] = [ring(i.coords) for i in p.interiors]
    return d


def les_plan(pdf: Path, forste: bool) -> dict:
    side = pymupdf.open(pdf)[0]
    soner, grå, streker = [], [], []
    for bane in side.get_drawings():
        fyll = bane.get("fill")
        if fyll:
            fyll = tuple(round(v, 2) for v in fyll)
            for g in flater(bane):
                if fyll in SONEFARGER and g.area > 1e6:
                    soner.append((g, SONEFARGER[fyll], fyll))
                elif fyll == VEGGFARGE:
                    grå.append(g)
        if bane.get("color") is not None:
            for post in bane["items"]:
                if post[0] == "l":
                    streker.append(((post[1].x * K, post[1].y * K), (post[2].x * K, post[2].y * K)))

    # Origo: innsiden av ytterveggen ligger 209 innenfor mållinja. Soneflatene går helt
    # ut til innsiden, så ytterkanten av sonene gir mållinja. Kontrolleres mot 14 400.
    alle = unary_union([s[0] for s in soner])
    x0, _, x1, y1 = alle.bounds
    ox, oy = x0 - VEGG_INN, y1 + VEGG_INN
    if abs((x1 + VEGG_INN - ox) - L) > 2:
        sys.exit(f"{pdf.name}: lengden mellom mållinjene er {x1 + VEGG_INN - ox:.0f}, ikke {L}")
    lokal = lambda g: affinity.affine_transform(g, [1, 0, 0, -1, -ox, oy])
    til = lambda p: (p[0] - ox, oy - p[1])

    if forste:
        blokker = [box(0, 0, L, 3687), box(3000, 3687, L - 3000, D)]
        inne = unary_union(blokker).buffer(-VEGG_INN, join_style=2)
    else:
        inne = box(0, 0, L, D).buffer(-VEGG_INN, join_style=2)

    # Rom: soneflatene, med navn og areal fra påskriften som står inni flaten.
    ord_ = [(Point(*til(((w[0] + w[2]) / 2 * K, (w[1] + w[3]) / 2 * K))), w[4], w[5], w[6], w[7])
            for w in side.get_text("words")]
    rom = []
    for g, type_, fyll in soner:
        p = lokal(g).buffer(-2, join_style=2).buffer(2, join_style=2)  # fjerner nullbrede utstikk
        inni = sorted((w for w in ord_ if p.contains(w[0])), key=lambda w: (w[2], w[3], w[4]))
        tekst = [w[1] for w in inni]
        if "A:" not in tekst:
            sys.exit(f"{pdf.name}: sone ved {p.centroid.x:.0f}, {p.centroid.y:.0f} mangler påskrift")
        i = tekst.index("A:")
        navn = " ".join(t for t in tekst[:i] if re.fullmatch(r"[A-Za-zÆØÅæøå/]+", t))  # ikke S.SK., Vent. og BxH
        areal = float(tekst[i + 1].replace(",", "."))
        malt = p.area / 1e6
        if abs(malt - areal) > AREALTOLERANSE:
            sys.exit(f"{pdf.name}: {navn} er {malt:.2f} m2 i geometrien, påskrevet {areal}")
        rom.append({"navn": navn, "type": type_, "bolig": "A" if p.centroid.x < L / 2 else "B",
                    "areal_tegning": areal, "areal_polygon": round(malt, 2),
                    "farge": list(fyll), "_p": p})

    # Innervegger: de grå fyllflatene innenfor innsiden av ytterveggene.
    vegger = unary_union(grå)
    vegger = lokal(vegger).intersection(inne).buffer(0)
    vegger = unary_union([v for v in som_liste(vegger) if v.area > 2e4])  # håndløperstolper faller ut

    # Innerdører: det som verken er vegg eller rom, er åpningene i veggene.
    rest = inne.difference(vegger.buffer(1)).difference(unary_union([r["_p"] for r in rom]).buffer(1))
    rest = rest.buffer(-30, join_style=2).buffer(30, join_style=2)
    dorer = [d for d in som_liste(rest) if 4e4 < d.area < 4e5]

    return {"rom": rom, "vegger": vegger, "dorer": dorer, "streker": [(til(a), til(b)) for a, b in streker],
            "ark": (ox, oy), "side": side}


def les_trapp(streker, speil: bool) -> dict:
    """Trinnene i én bolig, lest av plan 2. etasje. Bolig B leses speilet om skilleveggen."""
    if speil:
        streker = [((L - a[0], a[1]), (L - b[0], b[1])) for a, b in streker]
    ramme = box(4900, 3400, 7100, 5800)
    s = set()  # ArchiCAD tegner flere av linjene to ganger
    for a, b in streker:
        if ramme.contains(LineString([a, b])) and math.dist(a, b) > 250:
            a, b = (round(a[0]), round(a[1])), (round(b[0]), round(b[1]))
            s.add((a, b) if a <= b else (b, a))
    s = sorted(s)
    nær = lambda u, v, t=3: abs(u - v) <= t
    loddrette = [(a, b) for a, b in s if nær(a[0], b[0]) and nær(abs(b[1] - a[1]), 900)]
    if len(loddrette) < 10:
        sys.exit("Trapp: fant ikke trinnlinjene på A20-03")
    ys = sorted({round(min(a[1], b[1])) for a, b in loddrette})
    y_s, y_n = ys[0], ys[-1]                       # underkant av søndre og nordre løp
    xs = sorted({round(a[0]) for a, _ in loddrette})
    xs = [x for i, x in enumerate(xs) if i == 0 or x - xs[i - 1] > 5]
    x_ut = max(round(b[0]) for a, b in s if nær(a[1], b[1]) and nær(a[1], y_s))  # ytterkant mot skilleveggen
    stråler = [(a, b) for a, b in s if xs[-1] < a[0] < xs[-1] + 80 and y_s + 880 < a[1] < y_n + 20
               and (nær(b[0], x_ut) or nær(b[1], y_s) or nær(b[1], y_n + 900)) and math.dist(a, b) > 800]
    if len(stråler) != 5:
        sys.exit(f"Trapp: ventet 5 svingtrinnlinjer, fant {len(stråler)}")

    trinn = [box(xs[i], y_n, xs[i + 1], y_n + 900) for i in range(len(xs) - 1)]          # nordre løp, opp mot øst
    spindel = box(xs[-1], y_s + 900, max(a[0] for a, _ in stråler), y_n)
    sving = box(xs[-1], y_s, x_ut, y_n + 900).difference(spindel)
    linjer = [sving.boundary] + [LineString([a, b]) for a, b in stråler]
    biter = [f for f in polygonize(unary_union(linjer)) if f.area > 1e4 and sving.buffer(1).contains(f)]
    if len(biter) != 6:
        sys.exit(f"Trapp: ventet 6 svingtrinn, fant {len(biter)}")
    c = spindel.centroid
    biter.sort(key=lambda f: -math.atan2(f.centroid.y - c.y, f.centroid.x - c.x))        # med klokka fra nord
    trinn += biter
    trinn += [box(xs[i], y_s, xs[i + 1], y_s + 900) for i in range(len(xs) - 2, -1, -1)]  # søndre løp, opp mot vest
    if speil:
        trinn = [affinity.affine_transform(t, [-1, 0, 0, 1, L, 0]) for t in trinn]
    # Hullet i etasjeskilleren: hele trapperommet unntatt første trinn i nordre løp, som
    # ligger under gulvet i 2. etasje (A20-03 viser vegg over det).
    hull = [xs[1], y_s, x_ut, y_n + 900]
    if speil:
        hull = [L - hull[2], hull[1], L - hull[0], hull[3]]
    return {"trinn": [ring(t.exterior.coords) for t in trinn], "hull": [round(v) for v in hull]}


def uterom(plan1: dict, plan2: dict, typologi: dict) -> list[dict]:
    """Carport og terrasse. Carporten er en grå fyllflate på A20-02, terrassen er målsatt."""
    ut = []
    side, (ox, oy) = plan1["side"], plan1["ark"]
    for bane in side.get_drawings():
        fyll = bane.get("fill")
        if not fyll or tuple(round(v, 2) for v in fyll) != VEGGFARGE:
            continue
        for g in flater(bane):
            if 1.75e7 < g.area < 1.85e7:
                p = affinity.affine_transform(g, [1, 0, 0, -1, -ox, oy])
                ut.append({"etasje": "e1", "navn": "Carport", "type": "ute", "bolig": "A" if p.centroid.x < L / 2 else "B",
                           "areal_tegning": 18.0, "areal_polygon": round(p.area / 1e6, 2), "_p": p,
                           "kilde": "A20-02: grå fyllflate, påskrevet Park Carport 18,0 m2"})
    te = typologi["terrasse"]
    sk = te["skillevegg"]["x"]
    for bolig, (xa, xb) in (("A", (te["x"][0], sk[0])), ("B", (sk[1], te["x"][1]))):
        p = box(xa, -te["dybde"], xb, 0)
        ut.append({"etasje": "e2", "navn": "Terrasse", "type": "ute", "bolig": bolig, "areal_tegning": 8.6,
                   "areal_polygon": round(p.area / 1e6, 2), "_p": p,
                   "kilde": "A20-03: påskrevet Terrasse 8,6 m2. Flaten er hele dekket mellom skillevegg og gavl, "
                            "tegningens areal er målt innenfor rekkverket"})
    return ut


def main() -> int:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    mappe, sti = Path(sys.argv[1]), Path(sys.argv[2])
    modell = json.loads(sti.read_text(encoding="utf-8"))
    gulv2 = modell["typologi"]["hoyder"]["gulv2"]

    planer = {e["id"]: les_plan(finn(mappe, e["fil"]), e["id"] == "e1") for e in ETASJER}
    ute = uterom(planer["e1"], planer["e2"], modell["typologi"])

    etasjer = []
    for e in ETASJER:
        pl = planer[e["id"]]
        rom = pl["rom"] + [u for u in ute if u["etasje"] == e["id"]]
        rom.sort(key=lambda r: (r["bolig"], r["type"] == "ute", -r["_p"].centroid.y, r["_p"].centroid.x))
        teller: dict[str, int] = {}
        ut_rom = []
        for r in rom:
            slag = re.sub(r"[^a-z]", "", r["navn"].lower().replace("ø", "o").replace("å", "a").replace("æ", "ae"))
            n = teller[(r["bolig"], slag)] = teller.get((r["bolig"], slag), 0) + 1
            flere = sum(1 for q in rom if q["bolig"] == r["bolig"] and q["navn"] == r["navn"]) > 1
            d = {"id": f"{e['id']}-{r['bolig'].lower()}-{slag}" + (f"-{n}" if flere else ""),
                 "navn": r["navn"] + (f" {n}" if flere else ""), "bolig": r["bolig"], "type": r["type"],
                 "areal_tegning": r["areal_tegning"], "areal_polygon": r["areal_polygon"]}
            if r["type"] != "ute":
                d["takhoyde"] = e["takhoyde"]
                d["farge"] = r["farge"]
            d["kilde"] = r.get("kilde", f"{e['tegning']}: soneflate og påskrift")
            d["polygon"] = ring(r["_p"].simplify(1.0).exterior.coords)
            ut_rom.append(d)
        etasjer.append({
            "id": e["id"], "navn": e["navn"], "gulv": 0 if e["id"] == "e1" else gulv2, "takhoyde": e["takhoyde"],
            "kilde": f"{e['tegning']} for planløsning, A30-01 for takhøyde {e['takhoyde']}",
            "rom": ut_rom,
            "vegger": [polygon_json(v) for v in som_liste(pl["vegger"])],
            "dorer": [ring(d.simplify(1.0).exterior.coords) for d in pl["dorer"]],
        })

    trapper = {"A": les_trapp(planer["e2"]["streker"], False), "B": les_trapp(planer["e2"]["streker"], True)}
    n = len(trapper["A"]["trinn"])
    interior = {
        "_merknad": "Maskinlest av tools/interior.py fra A20-02 og A20-03. Ikke rediger for hånd, kjør skriptet "
                    "på nytt. Polygoner i millimeter i husets lokale aksesystem, se typologi. Arealene i "
                    "'areal_tegning' er arkitektens påskrift og er ikke kontrollert mot NS 3940:2023.",
        "dor_hoyde": DOR_HOYDE,
        "dor_kilde": "A20-02 og A20-03: alle innerdører er påskrevet BxH 9x21",
        "etasjer": etasjer,
        "trapp": {
            "opptrinn": n,
            "opptrinn_hoyde": round(gulv2 / n, 1),
            "kilde": "A20-03: trinnlinjer og svingtrinn. A20-02 viser gangretningen, opp fra vest i nordre løp.",
            "antakelse": f"Antall opptrinn er ikke målsatt. Trappa er bygget med {n} opptrinn, der det siste "
                         "inntrinnet i søndre løp ligger i plan med gulvet i 2. etasje. Snittene skjærer ikke "
                         "gjennom trappa, så stigningen er ikke kontrollert.",
            "boliger": trapper,
        },
    }

    ny = {}
    for k, v in modell.items():
        if k == "interior":
            continue
        if k == "viser":
            ny["interior"] = interior
        ny[k] = v
    ny.setdefault("interior", interior)
    sti.write_text(json.dumps(ny, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    for e in etasjer:
        print(f"{e['navn']}: {len(e['rom'])} rom, {len(e['vegger'])} veggflater, {len(e['dorer'])} innerdører")
        for r in e["rom"]:
            print(f"  {r['id']:<22} {r['navn']:<14} tegning {r['areal_tegning']:>5}  polygon {r['areal_polygon']:>6}")
    print(f"Trapp: {n} opptrinn à {interior['trapp']['opptrinn_hoyde']} mm per bolig")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
