#!/usr/bin/env python3
"""Rendrer bildet og hjelpekartene som ControlNet styres av, med hjelpekart.py og render_scene.py uendret.

På den leide maskinen, under Blender og på skjermkortet:

    blender -b --python rendr_kart.py -- --pylib /workspace/mcty-cn/blpy --enhet gpu \
        --blend scene.blend --ut kart --px 1920x1080 --kvalitet full \
        --kamera fra-sjosiden=objekt:film.fra-sjosiden \
        --kamera fugleperspektiv=objekt:film.fugleperspektiv \
        --kamera viser-fugl=objekt:viser.fugl

Lokalt (bpy som Python-modul, prosessoren, lav oppløsning), under renderlåsen:

    flock /home/user/mcty-ressurser/render.lock python3 rendr_kart.py --enhet cpu \
        --blend <pakket scene> --ut <mappe> --px 640x360 --kvalitet prove --kamera ...

Skriptet gjør bare tre ting selv: legger ekstra Python-pakker på søkestien (--pylib), velger enhet
(OptiX, så CUDA, ellers prosessoren) hver gang en fil åpnes, og kaller hjelpekart.main() med resten av
argumentene. Bildet og kartene kommer derfor fra samme kjøring og samme strøing av bunnvegetasjonen,
slik hjelpekart.py krever. Valgene --render og --render-modul settes her.
Den låste scenen åpnes bare for lesing. Ingenting lagres tilbake til .blend-filen.
"""
import os
import sys
import time

HER = os.path.dirname(os.path.abspath(__file__))
KI = os.path.abspath(os.path.join(HER, "..", "ki"))
SCENE = os.path.abspath(os.path.join(HER, "..", "scene"))


def egne_argumenter(argv):
    """Plukker ut --pylib og --enhet. Resten går uendret til hjelpekart.py."""
    egne = {"pylib": None, "enhet": "gpu"}
    rest = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--pylib", "--enhet"):
            egne[a[2:]] = argv[i + 1]
            i += 2
        else:
            rest.append(a)
            i += 1
    return egne, rest


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    egne, rest = egne_argumenter(argv)
    if egne["pylib"]:
        sys.path.insert(0, os.path.abspath(egne["pylib"]))
    import bpy
    from bpy.app.handlers import persistent

    onske = {"gpu": ("OPTIX", "CUDA"), "optix": ("OPTIX",), "cuda": ("CUDA",), "cpu": ()}[egne["enhet"].lower()]
    valgt = {}

    @persistent
    def velg_enhet(*_):
        """Kjøres etter hver åpning av en fil: innstillingen i filen er prosessoren."""
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
        except KeyError:
            prefs = None
        typ, navn = "CPU", [f"{os.cpu_count()} kjerner"]
        for t in onske if prefs else ():
            try:
                prefs.compute_device_type = t
            except TypeError:
                continue
            prefs.refresh_devices() if hasattr(prefs, "refresh_devices") else prefs.get_devices()
            kort = [d for d in prefs.devices if d.type == t]
            if kort:
                for d in prefs.devices:
                    d.use = d.type == t
                typ, navn = t, [d.name for d in kort]
                break
        for sc in bpy.data.scenes:
            sc.cycles.device = "GPU" if typ != "CPU" else "CPU"
        valgt.update(type=typ, enheter=navn)
        print(f"[rendr_kart] enhet: {typ} {navn}  Blender {bpy.app.version_string}", flush=True)

    bpy.app.handlers.load_post.append(velg_enhet)
    if onske and egne["enhet"].lower() != "cpu":
        velg_enhet()
        if valgt.get("type") == "CPU":
            raise SystemExit("[rendr_kart] FEIL: fant ikke skjermkortet. Bruk --enhet cpu for å rendre på prosessoren.")

    for p in (KI, SCENE):
        if p not in sys.path:
            sys.path.insert(0, p)
    import hjelpekart

    if "--render" not in rest:
        rest.append("--render")
    if "--render-modul" not in rest:
        rest += ["--render-modul", SCENE]
    sys.argv = [os.path.join(KI, "hjelpekart.py")] + rest
    t0 = time.time()
    hjelpekart.main()
    print(f"[rendr_kart] ferdig på {time.time() - t0:.0f} s med {valgt.get('type')} {valgt.get('enheter')}", flush=True)
    ut = rest[rest.index("--ut") + 1]
    with open(os.path.join(ut, "enhet.txt"), "w") as f:
        f.write(f"{valgt.get('type')} {valgt.get('enheter')} {time.time() - t0:.0f} s\n")


if __name__ == "__main__":
    main()
