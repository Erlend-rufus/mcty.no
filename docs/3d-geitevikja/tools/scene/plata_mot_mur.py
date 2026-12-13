"""Retter kanten mellom de to platåene inn mot støttemuren (fase E).

Platåflaten i scenen er et rutenett på 0,5 m. Muren mellom nedre og øvre platå går på skrå
gjennom rutene. Der går flatene i trapp mellom kote 23,30 og 24,30, og de skrå trekantene
stikker ut foran muren som sagtenner i grus. Det syntes i stillbildene fra sørvest.

Her flyttes hjørnene i disse trekantene vannrett inn til midten av muren. Da ligger spranget
skjult inne i muren, og platåene er flate helt inn til den, slik tegningene viser. Ingen høyder
endres, og muren røres ikke. Samme flytting gjøres i terreng-tomt, som har de samme punktene.

    python3 plata_mot_mur.py --inn geitevikja-v3.blend --ut geitevikja-v4.blend

Skriver aldri over innfilen og aldri den låste geitevikja.blend.
"""
import argparse
import os
import sys

PLATA = "plata"
TOMT = "terreng-tomt"
MUR = "murer__ute__mur__mur"
SPRANG = 0.5            # flater med større høydeforskjell enn dette regnes som spranget mellom platåene
LENGST = 1.0            # punkter lenger fra muren enn dette flyttes ikke
INN = 0.075             # halve murtykkelsen: punktene havner midt i muren


def _nermest(p, a, b):
    """Nærmeste punkt på linjestykket a-b i planet."""
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / l2))
    return ax + t * dx, ay + t * dy


def murstykker(mur, nede, oppe):
    """Loddrette murflater som går fra nedre til øvre platå, som linjestykker med normal i planet."""
    me = mur.data
    ut = []
    for f in me.polygons:
        if abs(f.normal.z) > 0.2:
            continue
        vs = [mur.matrix_world @ me.vertices[i].co for i in f.vertices]
        if max(v.z for v in vs) < oppe - 0.05 or min(v.z for v in vs) > nede + 0.05:
            continue
        xy = sorted({(round(v.x, 4), round(v.y, 4)) for v in vs})
        if len(xy) != 2:
            continue
        n = (mur.matrix_world.to_3x3() @ f.normal)
        ut.append((xy[0], xy[1], (n.x, n.y)))
    return ut


def rett(bpy):
    """Flytter punktene. Gir antall flyttet, antall hoppet over og lengste flytting i meter."""
    plata, tomt, mur = (bpy.data.objects[n] for n in (PLATA, TOMT, MUR))
    me = plata.data
    hjorner = set()
    nede, oppe = 1e9, -1e9
    for f in me.polygons:
        z = [me.vertices[i].co.z for i in f.vertices]
        if max(z) - min(z) > SPRANG:
            hjorner.update(f.vertices)
            nede, oppe = min(nede, min(z)), max(oppe, max(z))
    if not hjorner:
        return 0, 0, 0.0
    stykker = murstykker(mur, nede, oppe)
    if not stykker:
        raise SystemExit("fant ingen mur mellom platåene")
    like = all((me.vertices[i].co - tomt.data.vertices[i].co).length < 1e-4 for i in hjorner)
    flyttet = hoppet = 0
    lengst = 0.0
    for i in sorted(hjorner):
        v = me.vertices[i].co
        best = None
        for a, b, n in stykker:
            q = _nermest((v.x, v.y), a, b)
            d = ((q[0] - v.x) ** 2 + (q[1] - v.y) ** 2) ** 0.5
            if best is None or d < best[0]:
                best = (d, q, n)
        d, q, n = best
        if d > LENGST:
            hoppet += 1
            continue
        nx, ny = q[0] - n[0] * INN, q[1] - n[1] * INN
        lengst = max(lengst, ((nx - v.x) ** 2 + (ny - v.y) ** 2) ** 0.5)
        for m in ((me, tomt.data) if like else (me,)):
            m.vertices[i].co.x = nx
            m.vertices[i].co.y = ny
        flyttet += 1
    me.update()
    tomt.data.update()
    return flyttet, hoppet, lengst


def main():
    arg = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--inn", required=True)
    p.add_argument("--ut", required=True)
    a = p.parse_args(arg)
    inn, ut = os.path.abspath(a.inn), os.path.abspath(a.ut)
    if inn == ut or os.path.basename(ut) == "geitevikja.blend":
        raise SystemExit("skriver ikke over innfilen eller den låste scenen")
    import bpy
    bpy.ops.wm.open_mainfile(filepath=inn)
    flyttet, hoppet, lengst = rett(bpy)
    print(f"plata_mot_mur: {flyttet} punkter flyttet inn i muren, {hoppet} hoppet over, lengste flytting {lengst:.2f} m")
    bpy.ops.wm.save_as_mainfile(filepath=ut)
    print(f"skrev {ut}: {os.path.getsize(ut)} byte")


if __name__ == "__main__":
    main()
