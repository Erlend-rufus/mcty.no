#!/usr/bin/env python3
"""
AR-filer for Geitevikja: USDZ til iPhone og iPad (AR Quick Look) og GLB til Android
(Scene Viewer).

Leser de samme modelldataene som bygg_modell.py og bruker geometrien derfra, slik at
AR-filene alltid følger nettmodellen. Kjør skriptet på nytt når modelldataene eller
bygg_modell.py er endret. Ingen prosjekttall står her.

To varianter skrives, hver i begge formater:

  bord   Bordmodell i målestokk 1:100. Husene, murene og terrenget innenfor
         tomtegrensen, på en sokkel. Underkant sokkel er y = 0.
  full   Full størrelse, 1:1. Husene, murene og terrenget, kuttet i nivå med det nedre
         platået, som er y = 0. Det som ligger lavere er utelatt, slik at modellen står
         på bakken der brukeren setter den.

Felles: 1 enhet = 1 m, y opp, x øst, z sør, origo midt i modellen. Målestokken er regnet
inn i hjørnene, ikke lagt som en transformasjon. GLB-filen er ukomprimert, uten Draco og
uten utvidelser, og har normaler. Fargene er arbeidsfargene i "materialer".

Bruk:
    pip install numpy scipy trimesh matplotlib mapbox_earcut usd-core
    python3 lag_ar.py <modell.json> [-o assets/3d/ar] [--navn geitevikja]

Skriptet avbryter hvis målene i de ferdige filene ikke stemmer med modelldataene.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bygg_modell as bm  # noqa: E402

VARIANTER = {
    "bord": {"malestokk": 100, "sokkel_m": 0.3},
    "full": {"malestokk": 1},
}
GLATT = {"terreng", "plata"}          # materialer som får myke normaler
BLANK = {"glass", "rekkverk"}         # samme ruhet som i bygg_modell.skriv_glb
TERRENG_UTENFOR_GRENSE_M = 1.0        # murene står på grensen, terrenget går litt forbi


# ---------------------------------------------------------------------------------
# Geometri
# ---------------------------------------------------------------------------------
def hent_deler(modell: dict) -> dict:
    """{(objekt, materiale): (hjørner i meter, flater)} for husene, murene og terrenget
    innenfor tomtegrensen. Samme geometri som nettmodellen, slått sammen per materiale."""
    samlet: dict[tuple, list] = {}
    for navn, (v, f, mat) in bm.bygg(modell, med_terreng=False).items():
        samlet.setdefault((navn.split("__")[0], mat), []).append((v, f))

    # Kanten ligger inn mot støttemurene, som i nettmodellen. Punkter utenfor en mur regnes da som
    # terrenget utenfor, så utsnittet tas fra tomtegrensen og ikke fra t["inne"].
    t = bm.terreng(modell, kant_mot_mur=True)
    grense = np.array(modell["tomt"]["grense"])
    kanter = [(grense[i], grense[(i + 1) % len(grense)]) for i in range(len(grense))]
    inne = bm.Polygon(grense).contains_points(t["p"]) | (bm.avstand_til_segmenter(t["p"], kanter) < TERRENG_UTENFOR_GRENSE_M)
    v = bm.til_modell(modell, t["p"][:, 0], t["p"][:, 1], t["ny"])
    med = inne[t["flater"]].all(axis=1)
    plata = t["plata"][t["flater"]].all(axis=1)
    samlet[("terreng", "plata")] = [(v, t["flater"][med & plata])]
    samlet[("terreng", "terreng")] = [(v, t["flater"][med & ~plata])]

    ut = {}
    for k, biter in samlet.items():
        vs, fs, off = [], [], 0
        for bv, bf in biter:
            vs.append(bv); fs.append(bf + off); off += len(bv)
        ut[k] = (np.vstack(vs), np.vstack(fs))
    return ut


def kutt_under(v: np.ndarray, f: np.ndarray, y0: float):
    """Beholder den delen av trekantnettet som ligger på eller over y = y0."""
    over = v[:, 1] >= y0 - 1e-6
    nye_v, nye_f = [v], []
    neste = len(v)

    def snitt(a, b):
        nonlocal neste
        t = (y0 - v[a, 1]) / (v[b, 1] - v[a, 1])
        p = v[a] + t * (v[b] - v[a])
        p[1] = y0
        nye_v.append(p[None, :])
        neste += 1
        return neste - 1

    for tri in f:
        o = over[tri]
        n = int(o.sum())
        if n == 3:
            nye_f.append(tri)
        elif n == 0:
            continue
        else:
            # roter slik at hjørnet som står alene kommer først, vindingen beholdes
            alene = int(np.argmax(o if n == 1 else ~o))
            a, b, c = tri[alene], tri[(alene + 1) % 3], tri[(alene + 2) % 3]
            ab, ac = snitt(a, b), snitt(a, c)
            if n == 1:
                nye_f.append([a, ab, ac])
            else:
                nye_f += [[ab, b, c], [ab, c, ac]]
    if not nye_f:
        return np.zeros((0, 3)), np.zeros((0, 3), dtype=int)
    return np.vstack(nye_v), np.asarray(nye_f, dtype=int)


def skjort(v: np.ndarray, f: np.ndarray, y_bunn: float):
    """Loddrette sider fra ytterkanten av et trekantnett ned til y_bunn."""
    kant = {}
    for a, b, c in f:
        for p, q in ((a, b), (b, c), (c, a)):
            if (q, p) in kant:
                del kant[(q, p)]
            else:
                kant[(p, q)] = True
    nye_v, nye_f = [], []
    for n, (p, q) in enumerate(kant):
        i = 4 * n
        nye_v += [v[p], v[q], [v[q][0], y_bunn, v[q][2]], [v[p][0], y_bunn, v[p][2]]]
        nye_f += [[i + 1, i, i + 3], [i + 1, i + 3, i + 2]]
    return np.asarray(nye_v, dtype=float), np.asarray(nye_f, dtype=int)


def med_normaler(v: np.ndarray, f: np.ndarray, glatt: bool):
    """Returnerer (hjørner, normaler, flater) der hvert hjørne har én normal. Kantete
    deler får flatenormaler, og hjørner med samme posisjon og normal slås sammen."""
    t = v[f]
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    lengde = np.linalg.norm(fn, axis=1)
    ok = lengde > 1e-12
    f, fn, lengde = f[ok], fn[ok], lengde[ok]
    if glatt:
        brukt, inv = np.unique(f.ravel(), return_inverse=True)
        vn = np.zeros((len(brukt), 3))
        np.add.at(vn, inv, np.repeat(fn, 3, axis=0))    # arealvektet
        vn /= np.maximum(np.linalg.norm(vn, axis=1), 1e-12)[:, None]
        return v[brukt], vn, inv.reshape(-1, 3)
    pos = v[f].reshape(-1, 3)
    nor = np.repeat(fn / lengde[:, None], 3, axis=0)
    nokkel = np.round(np.hstack([pos * 1e4, nor * 1e3])).astype(np.int64)
    _, forste, inv = np.unique(nokkel, axis=0, return_index=True, return_inverse=True)
    fl = inv.reshape(-1, 3)
    hel = (fl[:, 0] != fl[:, 1]) & (fl[:, 1] != fl[:, 2]) & (fl[:, 0] != fl[:, 2])
    _, unik = np.unique(np.sort(fl, axis=1), axis=0, return_index=True)   # like flater skrives én gang
    behold = np.zeros(len(fl), dtype=bool)
    behold[unik] = True
    return pos[forste], nor[forste], fl[hel & behold]


def bygg_variant(modell: dict, deler: dict, variant: str) -> tuple[dict, dict]:
    """Returnerer ({navn: (hjørner, normaler, flater, materiale)}, opplysninger)."""
    spes = VARIANTER[variant]
    deler = dict(deler)
    if variant == "bord":
        alle = np.vstack([v[np.unique(f)] for v, f in deler.values()])
        y0 = float(alle[:, 1].min()) - spes["sokkel_m"]
        tv = np.vstack([deler[("terreng", m)][0] for m in ("plata", "terreng")])
        n_plata = len(deler[("terreng", "plata")][0])
        tf = np.vstack([deler[("terreng", "plata")][1], deler[("terreng", "terreng")][1] + n_plata])
        deler[("sokkel", "terreng")] = skjort(tv, tf, y0)
    else:
        y0 = float(modell["terreng"]["plata_nedre"])
        deler = {k: kutt_under(v, f, y0) for k, (v, f) in deler.items()}
        deler = {k: d for k, d in deler.items() if len(d[1])}

    alle = np.vstack([v[np.unique(f)] for v, f in deler.values()])
    midt = (alle.min(axis=0) + alle.max(axis=0)) / 2
    flytt = np.array([midt[0], y0, midt[2]])
    skala = 1.0 / spes["malestokk"]
    ut = {}
    for (objekt, mat), (v, f) in deler.items():
        # Sammenslåingen gjøres i full størrelse, så toleransen er den samme i begge varianter.
        p, n, fl = med_normaler(v - flytt, f, mat in GLATT and objekt != "sokkel")
        ut[f"{objekt}__{mat}"] = ((p * skala).astype(np.float32), n.astype(np.float32), fl.astype(np.uint32), mat)
    return ut, {"skala": skala, "flytt": flytt, "y0_kote": y0}


# ---------------------------------------------------------------------------------
# GLB, skrevet direkte: ingen komprimering og ingen utvidelser
# ---------------------------------------------------------------------------------
def skriv_glb(nett: dict, materialer: dict, sti: Path):
    bin_ = bytearray()
    views, accessors, meshes, nodes, mats, mat_idx = [], [], [], [], [], {}

    def legg(data: bytes, target: int) -> int:
        while len(bin_) % 4:
            bin_.append(0)
        views.append({"buffer": 0, "byteOffset": len(bin_), "byteLength": len(data), "target": target})
        bin_.extend(data)
        return len(views) - 1

    for navn, (p, n, f, mat) in nett.items():
        if mat not in mat_idx:
            m = materialer[mat]
            alfa = m.get("alfa", 1.0)
            mat_idx[mat] = len(mats)
            mats.append({"name": mat, "doubleSided": True,
                         "alphaMode": "BLEND" if alfa < 1 else "OPAQUE",
                         "pbrMetallicRoughness": {"baseColorFactor": [*m["farge"], alfa], "metallicFactor": 0.0,
                                                  "roughnessFactor": 0.15 if mat in BLANK else 0.9}})
        liten = len(p) < 65536
        idx = f.astype(np.uint16 if liten else np.uint32).ravel()
        a0 = len(accessors)
        accessors += [
            {"bufferView": legg(p.tobytes(), 34962), "componentType": 5126, "count": len(p), "type": "VEC3",
             "min": p.min(axis=0).tolist(), "max": p.max(axis=0).tolist()},
            {"bufferView": legg(n.tobytes(), 34962), "componentType": 5126, "count": len(n), "type": "VEC3"},
            {"bufferView": legg(idx.tobytes(), 34963), "componentType": 5123 if liten else 5125,
             "count": len(idx), "type": "SCALAR"},
        ]
        meshes.append({"name": navn, "primitives": [{"attributes": {"POSITION": a0, "NORMAL": a0 + 1},
                                                      "indices": a0 + 2, "material": mat_idx[mat], "mode": 4}]})
        nodes.append({"name": navn, "mesh": len(meshes) - 1})
    while len(bin_) % 4:
        bin_.append(0)
    gltf = {"asset": {"version": "2.0", "generator": "lag_ar.py"}, "scene": 0,
            "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes,
            "materials": mats, "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(bin_)}]}
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(bin_)
    sti.write_bytes(struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(js), b"JSON") + js
                    + struct.pack("<I4s", len(bin_), b"BIN\0") + bytes(bin_))


# ---------------------------------------------------------------------------------
# USDZ
# ---------------------------------------------------------------------------------
def skriv_usdz(nett: dict, materialer: dict, sti: Path):
    from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade, UsdUtils, Vt

    def ident(s: str) -> str:
        return "".join(c if c.isalnum() else "_" for c in s)

    with tempfile.TemporaryDirectory() as tmp:
        usdc = Path(tmp) / (sti.stem + ".usdc")
        stage = Usd.Stage.CreateNew(str(usdc))
        UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.y)
        UsdGeom.SetStageMetersPerUnit(stage, 1.0)
        rot = UsdGeom.Xform.Define(stage, "/Modell")
        stage.SetDefaultPrim(rot.GetPrim())
        laget = {}
        for navn, (p, n, f, mat) in nett.items():
            if mat not in laget:
                m = materialer[mat]
                usd_mat = UsdShade.Material.Define(stage, f"/Modell/Materialer/{ident(mat)}")
                sh = UsdShade.Shader.Define(stage, f"/Modell/Materialer/{ident(mat)}/Flate")
                sh.CreateIdAttr("UsdPreviewSurface")
                sh.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*m["farge"]))
                sh.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(0.15 if mat in BLANK else 0.9)
                sh.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(0.0)
                sh.CreateInput("opacity", Sdf.ValueTypeNames.Float).Set(float(m.get("alfa", 1.0)))
                usd_mat.CreateSurfaceOutput().ConnectToSource(sh.ConnectableAPI(), "surface")
                laget[mat] = usd_mat
            mesh = UsdGeom.Mesh.Define(stage, f"/Modell/{ident(navn)}")
            mesh.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(p))
            mesh.CreateFaceVertexCountsAttr(Vt.IntArray([3] * len(f)))
            mesh.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(f.astype(np.int32).ravel()))
            mesh.CreateNormalsAttr(Vt.Vec3fArray.FromNumpy(n))
            mesh.SetNormalsInterpolation(UsdGeom.Tokens.vertex)
            mesh.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
            mesh.CreateDoubleSidedAttr(True)
            mesh.CreateExtentAttr(Vt.Vec3fArray.FromNumpy(np.array([p.min(axis=0), p.max(axis=0)], dtype=np.float32)))
            UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(laget[mat])
        stage.GetRootLayer().Save()
        del stage
        if sti.exists():
            sti.unlink()
        if not UsdUtils.CreateNewARKitUsdzPackage(Sdf.AssetPath(str(usdc)), str(sti)):
            sys.exit(f"AVBRUTT: kunne ikke pakke {sti}")


# ---------------------------------------------------------------------------------
# Kontroll av de ferdige filene. Filene leses inn igjen, ingenting hentes fra minnet.
# ---------------------------------------------------------------------------------
def les_glb(sti: Path) -> dict:
    """{navn: hjørner}. Leser også at filen er uten utvidelser og har normaler."""
    r = sti.read_bytes()
    magi, versjon, lengde = struct.unpack_from("<4sII", r, 0)
    if magi != b"glTF" or versjon != 2 or lengde != len(r):
        raise ValueError("GLB-hodet stemmer ikke")
    jl = struct.unpack_from("<I", r, 12)[0]
    g = json.loads(r[20:20 + jl])
    bin_ = r[20 + jl + 8:]
    if g.get("extensionsUsed") or g.get("extensionsRequired"):
        raise ValueError("GLB-filen bruker utvidelser")
    ut = {}
    for node in g["nodes"]:
        if node.get("scale") or node.get("matrix") or node.get("rotation") or node.get("translation"):
            raise ValueError("GLB-filen har transformasjoner på nodene")
        pr = g["meshes"][node["mesh"]]["primitives"][0]
        if "NORMAL" not in pr["attributes"]:
            raise ValueError(f'{node["name"]} mangler normaler')
        a = g["accessors"][pr["attributes"]["POSITION"]]
        bv = g["bufferViews"][a["bufferView"]]
        ut[node["name"]] = np.frombuffer(bin_, dtype="<f4", count=a["count"] * 3, offset=bv["byteOffset"]).reshape(-1, 3)
    return ut


def les_usdz(sti: Path) -> tuple[dict, list[str]]:
    """{navn: hjørner} og en liste over feil i pakken."""
    from pxr import Usd, UsdGeom
    feil = []
    with zipfile.ZipFile(sti) as z:
        info = z.infolist()
        if not info or not info[0].filename.endswith((".usdc", ".usd", ".usda")):
            feil.append("første fil i pakken er ikke en USD-fil")
        for i in info:
            if i.compress_type != zipfile.ZIP_STORED:
                feil.append(f"{i.filename} er komprimert")
            if i.flag_bits & 1:
                feil.append(f"{i.filename} er kryptert")
            with open(sti, "rb") as fh:                       # data skal starte på et multiplum av 64
                fh.seek(i.header_offset + 26)
                nl, el = struct.unpack("<HH", fh.read(4))
            start = i.header_offset + 30 + nl + el
            if start % 64:
                feil.append(f"{i.filename} starter på byte {start}, ikke justert til 64")
    stage = Usd.Stage.Open(str(sti))
    if UsdGeom.GetStageUpAxis(stage) != UsdGeom.Tokens.y:
        feil.append("upAxis er ikke Y")
    if abs(UsdGeom.GetStageMetersPerUnit(stage) - 1.0) > 1e-9:
        feil.append("metersPerUnit er ikke 1")
    if not stage.GetDefaultPrim():
        feil.append("defaultPrim mangler")
    # Pixars egne valideringsregler (det usdchecker kjører), blant annet at pakken er
    # ukomprimert og justert, at upAxis og metersPerUnit er satt, og at materialene er
    # bundet riktig. Dette er ikke Apples kontroll, den finnes bare på Mac.
    from pxr import UsdValidation
    regler = UsdValidation.ValidationRegistry().GetOrLoadAllValidators()
    for e in UsdValidation.ValidationContext(regler).Validate(stage):
        feil.append(f"{e.GetName()}: {e.GetMessage()}")
    antall_regler = len(regler)
    ut = {}
    cache = UsdGeom.XformCache()
    for prim in stage.Traverse():
        if prim.IsA(UsdGeom.Mesh):
            if not np.allclose(np.array(cache.GetLocalToWorldTransform(prim)), np.eye(4)):
                feil.append(f"{prim.GetName()} har en transformasjon")
            ut[prim.GetName()] = np.array(UsdGeom.Mesh(prim).GetPointsAttr().Get(), dtype=np.float64)
    print(f"    USDZ: {len(info)} fil i pakken, ukomprimert, justert til 64 byte, {antall_regler} valideringsregler kjørt")
    return ut, feil


def kontroller_fil(modell: dict, punkter: dict, variant: str, opp: dict) -> tuple[list[str], dict]:
    """Måler husene i den ferdige filen og sammenligner med modelldataene."""
    feil, mal = [], {}
    skala = opp["skala"]
    t = modell["typologi"]
    kl = t["vegg"]["kledning_utenfor_mallinje"] / 1000
    L, D = t["ytre_mal"]["lengde"] / 1000, t["ytre_mal"]["dybde"] / 1000
    alle = np.vstack(list(punkter.values()))
    mal["utstrekning_m"] = [round(float(x), 3) for x in alle.max(axis=0) - alle.min(axis=0)]
    mal["laveste_y_m"] = round(float(alle[:, 1].min()), 4)
    if abs(alle[:, 1].min()) > 1e-4:
        feil.append(f"laveste punkt ligger på y = {alle[:, 1].min():.4f}, ikke 0")
    for b in modell["bygg"]:
        navn = next(k for k in punkter if k.replace("_", "-").startswith(b["id"]) and k.endswith("kledning"))
        p = punkter[navn] / skala
        tb = next(x for x in modell["tomt"]["bygg"] if x["id"] == b["id"])
        # x øst, z sør: retningene i UTM (øst, nord) blir (øst, -nord) i modellen
        xr = np.array([tb["x_retning"][0], -tb["x_retning"][1]])
        yr = np.array([tb["y_retning"][0], -tb["y_retning"][1]])
        # Løser punktene ut i husets egne akser. Retningsvektorene i modelldataene er
        # avrundet og ikke helt vinkelrette (hus-ovre: 0,02 grader), så en ren projeksjon
        # ville gitt opptil 5 mm for mye. Nettmodellen har samme avrunding.
        lokal = p[:, [0, 2]] @ np.linalg.inv(np.column_stack([xr, yr])).T
        lengde = np.ptp(lokal[:, 0]) - 2 * kl
        dybde = np.ptp(lokal[:, 1]) - 2 * kl
        topp = p[:, 1].max() + opp["y0_kote"]
        ventet_topp = b["gulv_kote"] + t["hoyder"]["topp_vegg2"] / 1000
        mal[b["id"]] = {"lengde_m": round(float(lengde), 3), "dybde_m": round(float(dybde), 3),
                        "topp_kledning_kote": round(float(topp), 3)}
        if abs(lengde - L) > 0.002 or abs(dybde - D) > 0.002:
            feil.append(f"{b['id']}: huskroppen måler {lengde:.3f} x {dybde:.3f} m, ventet {L} x {D}")
        if abs(topp - ventet_topp) > 0.002:
            feil.append(f"{b['id']}: topp kledning på kote {topp:.3f}, ventet {ventet_topp:.3f}")
    if mal["utstrekning_m"][1] >= min(mal["utstrekning_m"][0], mal["utstrekning_m"][2]):
        feil.append("modellen er høyere enn den er bred: feil akse opp")
    return feil, mal


def main() -> int:
    ap = argparse.ArgumentParser(description="Lag AR-filer (USDZ og GLB) fra modelldataene")
    ap.add_argument("modell", type=Path)
    ap.add_argument("-o", "--ut", type=Path, default=Path("assets/3d/ar"))
    ap.add_argument("--navn", default="geitevikja")
    args = ap.parse_args()
    modell = json.loads(args.modell.read_text(encoding="utf-8"))

    print("Kontroll mot tegningene:")
    feil = bm.kontroller(modell)
    if feil:
        sys.exit("AVBRUTT:\n  " + "\n  ".join(feil))
    deler = hent_deler(modell)
    args.ut.mkdir(parents=True, exist_ok=True)

    for variant, spes in VARIANTER.items():
        nett, opp = bygg_variant(modell, deler, variant)
        trekanter = sum(len(f) for _, _, f, _ in nett.values())
        print(f"\n{variant}: målestokk 1:{spes['malestokk']}, {len(nett)} deler, {trekanter} trekanter, "
              f"y = 0 er kote {opp['y0_kote']:.2f}")
        glb = args.ut / f"{args.navn}-{variant}.glb"
        usdz = args.ut / f"{args.navn}-{variant}.usdz"
        skriv_glb(nett, modell["materialer"], glb)
        skriv_usdz(nett, modell["materialer"], usdz)
        pg = les_glb(glb)
        pu, feil_u = les_usdz(usdz)
        for sti, punkter, ekstra in ((glb, pg, []), (usdz, pu, feil_u)):
            feil, mal = kontroller_fil(modell, punkter, variant, opp)
            feil = ekstra + feil
            print(f"  {sti} ({sti.stat().st_size / 1024:.0f} kB)")
            print(f"    utstrekning x, y, z: {mal['utstrekning_m']} m, laveste y: {mal['laveste_y_m']}")
            for b in modell["bygg"]:
                m = mal[b["id"]]
                print(f"    {b['id']}: huskropp {m['lengde_m']:.3f} x {m['dybde_m']:.3f} m i full størrelse, "
                      f"topp kledning kote {m['topp_kledning_kote']:.3f}")
            if feil:
                sys.exit("AVBRUTT:\n  " + "\n  ".join(feil))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
