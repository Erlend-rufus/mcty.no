#!/usr/bin/env python3
"""Strukturstyrt diffusjon: SDXL med ControlNet, styrt av kartene fra den kanoniske scenen.

    python3 kjor_controlnet.py --jobber jobber-runde1.json --styr styr --modeller /workspace/mcty-cn/modeller --ut ut

Startbildet er Cycles-renderingen (bilde-til-bilde). ControlNet får dybde, kanter, normaler og en
uskarp utgave av renderingen fra kontrollkart.py. Bildemodellen lager bare overflater og lys:
geometrien ligger fast i styrekartene, og hus, murer og nabobygg limes inn fra renderingen etterpå
(sett_sammen.py) eller holdes låst allerede under genereringen (valget las).

Jobblisten:

    {"felles": {"steg": 30, "cfg": 5.0, "negativ": "...", "ledetekst": {"fra-sjosiden": "...", "*": "..."}},
     "jobber": [{"navn": "u55", "grunn": "realvis", "modus": "union", "styrke": 0.55,
                 "kart": {"dybde": 0.8, "kant": 0.6, "normal": 0.0, "flis": 0.4},
                 "slutt": {"flis": 0.7}, "dybdekart": "invers", "las": false,
                 "ip": 0.0, "fro": 1, "kameraer": ["fra-sjosiden"]}]}

  grunn    mappenavn under --modeller (sdxl eller realvis)
  modus    union: én ControlNet-modell for alle kartene (xinsir union promax)
           multi: én ControlNet-modell per kart (xinsir depth, canny og tile). Normalkart finnes bare i union
           ingen: bilde-til-bilde uten ControlNet, til sammenligning
  styrke   hvor mye av startbildet som males om (0 til 1)
  kart     vekt per styrekart. 0 eller utelatt: kartet brukes ikke
  slutt    andel av stegene kartet virker i (standard 1.0)
  las      true eller "bygg": hus, murer og nabobygg holdes fra renderingen under genereringen (maske fra
           kontrollkart.py). "bygg+tre": trærne også. De låste bildepunktene er renderingens egne, også i
           det ferdige bildet. Bildemodellen maler altså ikke disse flatene
  sett     navnet på et sett styrekart i en annen arbeidsstørrelse, mappen <styr>-<sett> (for eksempel 4k)
  ned      forminsk resultatet med denne faktoren (2 når settet er dobbelt så stort som renderingen).
           Bildet i full størrelse lagres i ut/<kamera>/full/
  ip       vekt for IP-Adapter (stilbilde i stil/<kamera>.jpg). 0: ikke i bruk
  fro      frø. Samme frø, modeller og innstillinger gir samme bilde på samme maskin

Skriver ut/<kamera>/<jobb>.jpg og ut/<kamera>/<jobb>.json (alle innstillinger, tid, modeller).
Jobber som alt har et bilde, hoppes over. Kjøres på skjermkortet, i halv presisjon.
"""
import argparse
import gc
import inspect
import json
import os
import sys
import time

import torch
from PIL import Image

UNION_MODUS = {"dybde": 1, "kant": 3, "normal": 4, "flis": 6}
MULTI_MAPPE = {"dybde": "cn-dybde", "kant": "cn-kant", "flis": "cn-flis"}
KARTFIL = {"dybde": {"invers": "-cn-dybde.png", "log": "-cn-dybde-log.png"}, "kant": "-cn-kant.png",
           "normal": "-cn-normal.png", "flis": "-cn-flis.png"}
REKKEFOLGE = ("dybde", "kant", "normal", "flis")
DT = torch.float16
ENHET = "cuda"


def logg(*a):
    print("[cn]", *a, flush=True)


class Verksted:
    """Holder én grunnmodell og ControlNet-modellene i minnet, og setter sammen rørene."""

    def __init__(self, rot):
        self.rot = rot
        self.grunn_navn = None
        self.deler = None
        self.cn = {}
        self.ror = {}
        self.ip = False

    def sti(self, navn):
        return os.path.join(self.rot, navn)

    def last_grunn(self, navn):
        if navn == self.grunn_navn:
            return
        from diffusers import AutoencoderKL, StableDiffusionXLImg2ImgPipeline
        self.deler, self.ror, self.ip = None, {}, False
        gc.collect()
        if ENHET == "cuda":
            torch.cuda.empty_cache()
        t0 = time.time()
        vae = AutoencoderKL.from_pretrained(self.sti("vae"), torch_dtype=DT)
        mappe = self.sti(navn)
        variant = "fp16" if os.path.exists(os.path.join(mappe, "unet", "diffusion_pytorch_model.fp16.safetensors")) else None
        if os.path.exists(os.path.join(mappe, "model_index.json")):
            p = StableDiffusionXLImg2ImgPipeline.from_pretrained(mappe, vae=vae, torch_dtype=DT, variant=variant,
                                                                 use_safetensors=True, add_watermarker=False)
        else:
            fil = sorted(f for f in os.listdir(mappe) if f.endswith(".safetensors"))[0]
            p = StableDiffusionXLImg2ImgPipeline.from_single_file(os.path.join(mappe, fil), config=self.sti("sdxl"), vae=vae,
                                                                  torch_dtype=DT, local_files_only=True, add_watermarker=False)
        p.to(ENHET)
        self.deler = dict(vae=p.vae, text_encoder=p.text_encoder, text_encoder_2=p.text_encoder_2, tokenizer=p.tokenizer,
                          tokenizer_2=p.tokenizer_2, unet=p.unet, scheduler=p.scheduler)
        self.grunn_navn = navn
        logg(f"grunnmodell {navn} lastet på {time.time() - t0:.0f} s, variant {variant}")

    def controlnet(self, mappe):
        if mappe not in self.cn:
            t0 = time.time()
            if mappe == "cn-union":
                from diffusers import ControlNetUnionModel
                m = ControlNetUnionModel.from_pretrained(self.sti("cn-union/promax"), torch_dtype=DT)
            else:
                from diffusers import ControlNetModel
                m = ControlNetModel.from_pretrained(self.sti(mappe), torch_dtype=DT)
            self.cn[mappe] = m.to(ENHET)
            logg(f"ControlNet {mappe} lastet på {time.time() - t0:.0f} s")
        return self.cn[mappe]

    def last_ip(self):
        """IP-Adapter legges på U-Net, som alle rørene deler. Etterpå må hvert kall ha et stilbilde."""
        if self.ip:
            return
        from diffusers import StableDiffusionXLImg2ImgPipeline
        t0 = time.time()
        p = StableDiffusionXLImg2ImgPipeline(**self.deler, add_watermarker=False)
        p.load_ip_adapter(self.sti("ip"), subfolder="sdxl_models", weight_name="ip-adapter_sdxl_vit-h.safetensors",
                          image_encoder_folder="models/image_encoder", local_files_only=True)
        p.image_encoder.to(ENHET, dtype=DT)
        self.deler["image_encoder"], self.deler["feature_extractor"] = p.image_encoder, p.feature_extractor
        self.ror, self.ip = {}, True
        logg(f"IP-Adapter lastet på {time.time() - t0:.0f} s")

    def lag_ror(self, modus, kart, las):
        nokkel = (modus, tuple(kart), bool(las))
        if nokkel in self.ror:
            return self.ror[nokkel]
        import diffusers as D
        d = dict(self.deler)
        d["scheduler"] = d["scheduler"].from_config(d["scheduler"].config)
        if modus == "ingen" or not kart:
            cls = D.StableDiffusionXLInpaintPipeline if las else D.StableDiffusionXLImg2ImgPipeline
            ror = cls(**d, add_watermarker=False)
        elif modus == "union":
            cls = D.StableDiffusionXLControlNetUnionInpaintPipeline if las else D.StableDiffusionXLControlNetUnionImg2ImgPipeline
            ror = cls(**d, controlnet=self.controlnet("cn-union"), add_watermarker=False)
        elif modus == "multi":
            cls = D.StableDiffusionXLControlNetInpaintPipeline if las else D.StableDiffusionXLControlNetImg2ImgPipeline
            ror = cls(**d, controlnet=D.MultiControlNetModel([self.controlnet(MULTI_MAPPE[k]) for k in kart]), add_watermarker=False)
        else:
            raise SystemExit(f"Ukjent modus {modus!r}")
        ror.set_progress_bar_config(disable=True)
        self.ror[nokkel] = ror
        return ror


def les_rgb(sti, wh=None):
    im = Image.open(sti).convert("RGB")
    if wh and im.size != tuple(wh):
        im = im.resize(tuple(wh), Image.LANCZOS)
    return im


def kjor_jobb(v, jobb, felles, kamera, a):
    mappe = os.path.join(a.ut, kamera)
    os.makedirs(mappe, exist_ok=True)
    mal = os.path.join(mappe, jobb["navn"] + ".jpg")
    if os.path.exists(mal) and not a.tving:
        logg(f"{kamera}/{jobb['navn']}: finnes, hopper over")
        return None
    j = dict(felles)
    j.update(jobb)
    pre = os.path.join(a.styr + ("-" + j["sett"] if j.get("sett") else ""), kamera)
    start = les_rgb(pre + "-cn-start.png")
    W, H = start.size
    modus = j.get("modus", "union")
    vekter = {k: float(x) for k, x in (j.get("kart") or {}).items() if float(x) > 0}
    kart = [k for k in REKKEFOLGE if k in vekter] if modus != "ingen" else []
    if modus == "multi" and "normal" in kart:
        raise SystemExit("Normalkart finnes bare i modus union")
    slutt = j.get("slutt") or {}
    las = j.get("las") or False
    las = "bygg" if las is True else las
    if las not in (False, "bygg", "bygg+tre"):
        raise SystemExit(f"Ukjent las {las!r}")
    maskefil = {"bygg": "-cn-fri.png", "bygg+tre": "-cn-fri-tre.png"}.get(las)
    ip = float(j.get("ip", 0.0))

    v.last_grunn(j.get("grunn", "sdxl"))
    if ip > 0:
        v.last_ip()
    ror = v.lag_ror(modus, kart, bool(las))
    stort = W * H > 4.5e6               # over dette dekodes bildet i fliser, ellers går minnet
    ror.vae.use_tiling = stort
    if stort and hasattr(ror.vae, "tile_sample_min_size"):
        ror.vae.tile_sample_min_size, ror.vae.tile_latent_min_size = 1536, 192

    tekster = j["ledetekst"]
    ledetekst = tekster.get(kamera) or tekster["*"]
    kw = dict(prompt=ledetekst, negative_prompt=j.get("negativ", ""), image=start, strength=float(j["styrke"]),
              num_inference_steps=int(j.get("steg", 30)), guidance_scale=float(j.get("cfg", 5.0)), width=W, height=H,
              generator=torch.Generator(ENHET).manual_seed(int(j.get("fro", 1))))
    if kart:
        bilder = []
        for k in kart:
            fil = KARTFIL[k][j.get("dybdekart", "invers")] if k == "dybde" else KARTFIL[k]
            bilder.append(les_rgb(pre + fil, (W, H)))
        kw["control_image"] = bilder
        kw["controlnet_conditioning_scale"] = [vekter[k] for k in kart]
        kw["control_guidance_start"] = [0.0] * len(kart)
        kw["control_guidance_end"] = [float(slutt.get(k, 1.0)) for k in kart]
        if modus == "union":
            kw["control_mode"] = [UNION_MODUS[k] for k in kart]
    if las:
        maske = Image.open(pre + maskefil).convert("L")
        kw["mask_image"] = maske
    if v.ip:
        stil = os.path.join(a.stil, kamera + ".jpg")
        kw["ip_adapter_image"] = les_rgb(stil) if os.path.exists(stil) else start
        ror.set_ip_adapter_scale(ip)
    kjenner = inspect.signature(ror.__call__).parameters
    ukjent = [k for k in kw if k not in kjenner]
    if ukjent:
        logg(f"advarsel: røret {type(ror).__name__} tar ikke {ukjent}")
        kw = {k: x for k, x in kw.items() if k in kjenner}

    if ENHET == "cuda":
        torch.cuda.reset_peak_memory_stats()
    t0 = time.time()
    try:
        with torch.inference_mode():
            ut = ror(**kw).images[0]
    except torch.OutOfMemoryError:
        if not stort:
            raise
        # store bilder: del opp oppmerksomheten og prøv én gang til. Tregere, men bruker langt mindre minne
        logg(f"{kamera}/{jobb['navn']}: minnet gikk, prøver igjen med oppdelt oppmerksomhet")
        gc.collect()
        torch.cuda.empty_cache()
        ror.enable_attention_slicing("max")
        kw["generator"] = torch.Generator(ENHET).manual_seed(int(j.get("fro", 1)))
        try:
            with torch.inference_mode():
                ut = ror(**kw).images[0]
        finally:
            ror.disable_attention_slicing()
    sek = time.time() - t0
    if las:
        # de låste bildepunktene er renderingens egne. Myk overgang på under ett bildepunkt i renderingens størrelse
        from PIL import ImageFilter
        ut = Image.composite(ut, start, maske.filter(ImageFilter.GaussianBlur(0.6 * max(1.0, float(j.get("ned", 1))))))
    ned = float(j.get("ned", 1))
    if ned != 1:
        os.makedirs(os.path.join(mappe, "full"), exist_ok=True)
        ut.save(os.path.join(mappe, "full", jobb["navn"] + ".jpg"), quality=90)
        ut = ut.resize((int(round(W / ned)), int(round(H / ned))), Image.LANCZOS)
    ut.save(mal, quality=95, subsampling=0)
    rapport = {"kamera": kamera, "jobb": jobb["navn"], "ror": type(ror).__name__, "grunn": v.grunn_navn, "modus": modus,
               "px": [W, H], "ut_px": list(ut.size), "sett": j.get("sett"), "ned": ned, "styrke": kw["strength"], "steg": kw["num_inference_steps"], "cfg": kw["guidance_scale"],
               "kart": {k: vekter[k] for k in kart}, "slutt": {k: float(slutt.get(k, 1.0)) for k in kart},
               "dybdekart": j.get("dybdekart", "invers"), "las": las, "ip": ip if v.ip else 0.0, "fro": int(j.get("fro", 1)),
               "ledetekst": ledetekst, "negativ": j.get("negativ", ""), "sekunder": round(sek, 1),
               "minne_gb": round(torch.cuda.max_memory_allocated() / 2 ** 30, 1) if ENHET == "cuda" else None,
               "merknad": "Illustrasjon"}
    json.dump(rapport, open(os.path.join(mappe, jobb["navn"] + ".json"), "w"), indent=1, ensure_ascii=False)
    logg(f"{kamera}/{jobb['navn']}: {sek:.1f} s, {rapport['minne_gb']} GB, {rapport['ror']}")
    return sek


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--jobber", required=True)
    p.add_argument("--styr", required=True, help="mappen med styrekart fra kontrollkart.py (<kamera>-cn-*.png)")
    p.add_argument("--modeller", required=True, help="mappen hent_modeller.py lastet ned til")
    p.add_argument("--ut", required=True)
    p.add_argument("--stil", default="stil", help="mappe med stilbilder til IP-Adapter, <kamera>.jpg")
    p.add_argument("--kun", help="kommaliste med jobbnavn")
    p.add_argument("--kameraer", help="kommaliste som overstyrer jobblisten")
    p.add_argument("--tving", action="store_true")
    p.add_argument("--tidsgrense-min", type=float, default=0, help="begynn ikke på et nytt bilde etter så lang tid")
    p.add_argument("--enhet", default="cuda", help="cuda, eller cpu for å prøve røret med små prøvemodeller")
    a = p.parse_args()
    global ENHET, DT
    ENHET = a.enhet
    if ENHET == "cpu":
        DT = torch.float32

    liste = json.load(open(a.jobber))
    felles = liste.get("felles", {})
    jobber = [j for j in liste["jobber"] if not a.kun or j["navn"] in a.kun.split(",")]
    # IP-Adapter endrer U-Net for alle rør. Jobber med ip kjøres derfor sist for hver grunnmodell
    jobber.sort(key=lambda j: (j.get("grunn", felles.get("grunn", "sdxl")), float(j.get("ip", 0)) > 0))
    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True
    import diffusers
    kort = torch.cuda.get_device_name(0) if ENHET == "cuda" else "prosessoren"
    logg(f"torch {torch.__version__}, diffusers {diffusers.__version__}, {kort}, {len(jobber)} jobber")
    v = Verksted(a.modeller)
    t0 = time.time()
    antall = feil = 0
    for j in jobber:
        for kamera in (a.kameraer.split(",") if a.kameraer else j.get("kameraer") or felles["kameraer"]):
            if a.tidsgrense_min and time.time() - t0 > a.tidsgrense_min * 60:
                logg("tidsgrensen er nådd, stopper")
                sys.exit(3)
            try:
                if kjor_jobb(v, j, felles, kamera, a) is not None:
                    antall += 1
            except SystemExit:
                raise
            except Exception as e:            # én jobb som feiler, skal ikke stoppe resten
                feil += 1
                import traceback
                traceback.print_exc()
                logg(f"FEIL i {kamera}/{j['navn']}: {type(e).__name__}: {e}")
    logg(f"ferdig: {antall} bilder, {feil} feil, {time.time() - t0:.0f} s")
    sys.exit(1 if feil and not antall else 0)


if __name__ == "__main__":
    main()
