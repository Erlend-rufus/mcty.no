#!/usr/bin/env python3
"""Laster ned modellvektene i modeller.json og dokumenterer lisensen for hver av dem.

    python3 hent_modeller.py --ut /workspace/mcty-cn/modeller [--gruppe hoved] [--bare-lisens]

For hver modell hentes modellkortet fra Hugging Face. Lisensen som står der, sammenlignes med
listen over tillatte lisenser i modeller.json. Står det noe annet, eller ingenting, lastes modellen
IKKE ned, og den kan ikke brukes av kjor_controlnet.py. Resultatet skrives til <ut>/lisenser.json:
repo, versjon (commit), lisens, filer med størrelse, og lisensfeltene fra modellkortet ordrett.
LICENSE- og README-filene lagres ved siden av vektene.

Kjøres på den leide maskinen. Hugging Face er sperret fra byggemaskinen.
"""
import argparse
import fnmatch
import json
import os
import shutil
import time
from concurrent.futures import ThreadPoolExecutor

HER = os.path.dirname(os.path.abspath(__file__))
ALLTID = ("README.md", "LICENSE", "LICENSE.md", "LICENSE.txt", "LICENSE-MODEL", "LICENSE-CODE")


def velg_sdxl(filer):
    """Filene et SDXL-rør trenger. Halv presisjon der alle tre vektfilene finnes slik, ellers hel.
    Finnes ikke diffusers-oppsettet, velges den minste samlefilen."""
    if "model_index.json" not in filer:
        samle = sorted((f for f in filer if f.endswith(".safetensors") and "/" not in f), key=lambda f: ("fp16" not in f, f))
        return samle[:1]
    ut = ["model_index.json"]
    for mappe in ("scheduler", "tokenizer", "tokenizer_2"):
        ut += [f for f in filer if f.startswith(mappe + "/")]
    vekter = (("text_encoder", "model"), ("text_encoder_2", "model"), ("unet", "diffusion_pytorch_model"))
    halv = all(f"{m}/{s}.fp16.safetensors" in filer for m, s in vekter)
    for m, s in vekter:
        ut += [f"{m}/config.json", f"{m}/{s}.fp16.safetensors" if halv else f"{m}/{s}.safetensors"]
    return ut


def hent(m, a, tillatt):
    from huggingface_hub import HfApi, snapshot_download
    t0 = time.time()
    info = HfApi().model_info(m["repo"], files_metadata=True)
    kort = info.card_data.to_dict() if getattr(info, "card_data", None) is not None else {}
    lisens = kort.get("license")
    if isinstance(lisens, list):
        lisens = lisens[0] if len(lisens) == 1 else ",".join(lisens)
    filer = {s.rfilename: (s.size or 0) for s in info.siblings}
    rad = {"navn": m["navn"], "repo": m["repo"], "rolle": m.get("rolle", ""), "gruppe": m.get("gruppe"),
           "versjon": info.sha, "lisens": lisens, "forventet_lisens": m.get("forventet_lisens"),
           "lisensfelt_i_modellkortet": {k: kort[k] for k in ("license", "license_name", "license_link", "base_model") if k in kort},
           "merker": [t for t in (info.tags or []) if t.startswith(("license:", "base_model:"))],
           "sperret": bool(getattr(info, "gated", False)), "kontrollert": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    rad["tillatt"] = lisens in tillatt
    rad["lisens_som_forventet"] = lisens == m.get("forventet_lisens")
    if not rad["tillatt"]:
        rad["status"] = f"IKKE HENTET: lisensen {lisens!r} står ikke på listen over tillatte lisenser"
        return rad
    rad["lisensvilkar"] = tillatt[lisens]
    valgt = velg_sdxl(filer) if m.get("valg") == "sdxl" else [f for f in filer if any(fnmatch.fnmatch(f, p) for p in m["filer"])]
    valgt += [f for f in filer if f in ALLTID and f not in valgt]
    rad["filer"] = {f: filer[f] for f in sorted(valgt)}
    rad["gb"] = round(sum(rad["filer"].values()) / 2 ** 30, 2)
    if a.bare_lisens:
        rad["status"] = "bare lisensen er kontrollert"
        return rad
    mappe = os.path.join(a.ut, m["navn"])
    snapshot_download(m["repo"], revision=info.sha, allow_patterns=valgt, local_dir=mappe)
    mangler = [f for f in valgt if not os.path.exists(os.path.join(mappe, f))]
    if m.get("etter") == "promax":
        # diffusers leser config.json og diffusion_pytorch_model.safetensors. ProMax-vektene får sin egen mappe
        pm = os.path.join(mappe, "promax")
        os.makedirs(pm, exist_ok=True)
        if os.path.exists(os.path.join(mappe, "config_promax.json")):
            shutil.copy(os.path.join(mappe, "config_promax.json"), os.path.join(pm, "config.json"))
        else:
            k = json.load(open(os.path.join(mappe, "config.json")))
            k["num_control_type"] = 8
            json.dump(k, open(os.path.join(pm, "config.json"), "w"), indent=1)
        mal = os.path.join(pm, "diffusion_pytorch_model.safetensors")
        if not os.path.exists(mal):
            os.link(os.path.join(mappe, "diffusion_pytorch_model_promax.safetensors"), mal)
    rad["sekunder"] = round(time.time() - t0, 1)
    rad["status"] = "hentet" if not mangler else f"MANGLER {mangler}"
    return rad


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--ut", required=True)
    p.add_argument("--liste", default=os.path.join(HER, "modeller.json"))
    p.add_argument("--gruppe", help="bare denne gruppen (hoved eller reserve)")
    p.add_argument("--bare-lisens", action="store_true", help="kontroller lisensene uten å laste ned")
    p.add_argument("--samtidig", type=int, default=3)
    a = p.parse_args()
    spes = json.load(open(a.liste))
    tillatt = spes["tillatte_lisenser"]
    modeller = [m for m in spes["modeller"] if not a.gruppe or m.get("gruppe") == a.gruppe]
    os.makedirs(a.ut, exist_ok=True)
    sti = os.path.join(a.ut, "lisenser.json")
    samlet = {r["navn"]: r for r in json.load(open(sti))["modeller"]} if os.path.exists(sti) else {}

    def en(m):
        try:
            r = hent(m, a, tillatt)
        except Exception as e:
            r = {"navn": m["navn"], "repo": m["repo"], "tillatt": False, "status": f"FEIL: {type(e).__name__}: {e}"}
        print(f"[modell] {r['navn']:9s} {r['repo']:45s} lisens {r.get('lisens')!s:12s} {r.get('gb', '')} GB  {r['status']}", flush=True)
        return r

    with ThreadPoolExecutor(a.samtidig) as pool:
        for r in pool.map(en, modeller):
            if a.bare_lisens and samlet.get(r["navn"], {}).get("status") == "hentet":
                continue
            samlet[r["navn"]] = r
    json.dump({"kilde": "Hugging Face, modellkortenes lisensfelt", "tillatte_lisenser": tillatt,
               "modeller": [samlet[m["navn"]] for m in spes["modeller"] if m["navn"] in samlet]},
              open(sti, "w"), indent=1, ensure_ascii=False)
    feil = [r["navn"] for r in samlet.values() if r["status"] != "hentet" and not a.bare_lisens]
    print(f"[modell] lisenser skrevet til {sti}" + (f". Ikke på plass: {feil}" if feil else ""), flush=True)


if __name__ == "__main__":
    main()
