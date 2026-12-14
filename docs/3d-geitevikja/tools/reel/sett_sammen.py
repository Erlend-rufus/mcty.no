#!/usr/bin/env python3
"""Setter sammen Instagram-filmen om Geitevikja (FASE-I): klipp, tekst, skjermopptak og sluttbilde.

    python3 sett_sammen.py --bilder <mappe> --skjerm <mappe> --logo <logo.png> --ut <mappe>
        [--format 9x16|4x5|begge] [--prove] [--bare-ark]

--bilder  mappe med undermappene ute/, stue/ og terrasse/ fra rendre_reel.py (0000.jpg er filmbilde 0)
--skjerm  mappe fra opptak_360.js (s0000.png ... og finger.json)
--logo    MCTY-merket som PNG, fra lag_logo.js
--prove   tåler at bilder mangler (bruker nærmeste) og at de er små. Til gjennomsyn før full rendering

Lager geitevikja-reel.mp4 (1080 x 1920), geitevikja-reel-4x5.mp4 (1080 x 1350), forsidebildet og
kontaktarket. Filmene er H.264, yuv420p, 30 bilder per sekund, uten lydspor.
All tekst står i TEKSTER nedenfor og kontrolleres mot husreglene og den sikre sonen før noe kodes.
"""
import argparse
import json
import os
import subprocess
import sys
import urllib.request

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HER)
import tidslinje as tl  # noqa: E402

BAKGRUNN = (11, 10, 9)          # #0B0A09
TEKST = (242, 240, 234)         # #F2F0EA
DUS = (203, 197, 184)           # #CBC5B8
SAND = (199, 178, 135)          # #C7B287

FONTER = {
    "Playfair-500.ttf": "https://fonts.gstatic.com/s/playfairdisplay/v40/nuFvD-vYSZviVYUb_rj3ij__anPXJzDwcbmjWBN2PKd3vUDQ.ttf",
    "Inter-400.ttf": "https://fonts.gstatic.com/s/inter/v21/UcCO3FwrK3iLTeHuS_nVMrMxCp50SjIw2boKoduKmMEVuLyfMZg.ttf",
    "Inter-500.ttf": "https://fonts.gstatic.com/s/inter/v21/UcCO3FwrK3iLTeHuS_nVMrMxCp50SjIw2boKoduKmMEVuI6fMZg.ttf",
    "Inter-600.ttf": "https://fonts.gstatic.com/s/inter/v21/UcCO3FwrK3iLTeHuS_nVMrMxCp50SjIw2boKoduKmMEVuGKYMZg.ttf",
}

# Den sikre sonen: så langt fra hver kant må teksten holde seg. I 9:16 legger Instagram egne knapper og
# tekst over kantene. 4:5 vises i feeden uten noe oppå.
FORMAT = {
    "9x16": dict(b=1080, h=1920, topp=250, bunn=400, venstre=72, hoyre=120, skjermbredde=800, fil="geitevikja-reel.mp4"),
    "4x5": dict(b=1080, h=1350, topp=64, bunn=64, venstre=64, hoyre=64, skjermbredde=770, fil="geitevikja-reel-4x5.mp4"),
}

# Overskriftene: tekst, første og siste filmbilde
TEKSTER = [
    ("Geitevikja, Øygarden", 4, 100),
    ("Se hver etasje", 196, 356),
    ("Gå rundt selv", 370, 484),
    ("Fire boliger i Øygarden", 500, 628),
]
MERKE = "Illustrasjon"
ADRESSE = "mcty.no/prosjekter/geitevikja"
SLUTTLINJE = "Bildene i filmen er illustrasjoner"
FORBUDT = ("!", "—", "unik", "drøm", "fantastisk", "perfekt", "eksklusiv", "best")


def klem(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def mykt(x):
    x = klem(x)
    return x * x * (3 - 2 * x)


def kurve(i, fra, til, inn=10, ut=8):
    """Synlighet 0 til 1 for noe som vises fra og med bilde fra til og med bilde til."""
    return klem(min((i - fra + 1) / float(inn), (til - i + 1) / float(ut)))


def font(mappe, navn, storrelse):
    sti = os.path.join(mappe, navn)
    if not os.path.exists(sti):
        os.makedirs(mappe, exist_ok=True)
        print("henter", navn, flush=True)
        urllib.request.urlretrieve(FONTER[navn], sti)
    return ImageFont.truetype(sti, storrelse)


def tekstbredde(f, tekst, sperring=0.0):
    return sum(f.getlength(c) for c in tekst) + sperring * (len(tekst) - 1) if sperring else f.getlength(tekst)


def skriv(d, xy, tekst, f, farge, sperring=0.0):
    if not sperring:
        d.text(xy, tekst, font=f, fill=farge)
        return
    x, y = xy
    for c in tekst:
        d.text((x, y), c, font=f, fill=farge)
        x += f.getlength(c) + sperring


class Lag:
    """Et ferdig tegnet gjennomsiktig lag med plass i bildet."""

    def __init__(self, bilde, x, y, navn=""):
        self.bilde, self.x, self.y, self.navn = bilde, int(round(x)), int(round(y)), navn

    def boks(self):
        b = self.bilde.getchannel("A").point(lambda a: 255 if a > 40 else 0).getbbox()
        return (self.x + b[0], self.y + b[1], self.x + b[2], self.y + b[3])

    def legg(self, pa, styrke=1.0, dy=0):
        if styrke <= 0.003:
            return
        b = self.bilde
        if styrke < 0.997:
            b = b.copy()
            b.putalpha(b.getchannel("A").point(lambda a: int(a * styrke)))
        pa.alpha_composite(b, (self.x, self.y + int(round(dy))))


def overskrift(tekst, F, fonter):
    """Overskrift i Playfair Display med en kort sandfarget strek over og myk skygge bak."""
    f = font(fonter, "Playfair-500.ttf", 74)
    b = int(f.getlength(tekst)) + 60
    im = Image.new("RGBA", (b, 190), (0, 0, 0, 0))
    skygge = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ds = ImageDraw.Draw(skygge)
    ds.text((30, 52), tekst, font=f, fill=(0, 0, 0, 210))
    ds.rectangle((30, 30, 30 + 64, 33), fill=(0, 0, 0, 160))
    im.alpha_composite(skygge.filter(ImageFilter.GaussianBlur(9)))
    d = ImageDraw.Draw(im)
    d.rectangle((30, 28, 30 + 64, 31), fill=SAND + (255,))
    d.text((30, 50), tekst, font=f, fill=TEKST + (255,))
    return Lag(im, F["venstre"] - 30, F["topp"] - 18, tekst)


def merke(F, fonter):
    """«Illustrasjon» som på nettsiden: små sperrede versaler i en mørk boks."""
    f = font(fonter, "Inter-600.ttf", 22)
    t = MERKE.upper()
    sp = 3.2
    bredde = int(tekstbredde(f, t, sp)) + 36
    hoyde = 46
    im = Image.new("RGBA", (bredde, hoyde), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, bredde - 1, hoyde - 1), fill=BAKGRUNN + (205,), outline=TEKST + (60,))
    skriv(d, (18, 10), t, f, DUS + (255,), sp)
    return Lag(im, F["venstre"], F["h"] - F["bunn"] - hoyde, MERKE)


def slor(F):
    """Mørkt slør øverst, så overskriften kan leses mot lys himmel og lyse flater."""
    hoyde = F["topp"] + 380
    t = np.clip((np.arange(hoyde) - (F["topp"] + 20)) / 360.0, 0.0, 1.0)      # fullt ned til overskriften, så mykt ut
    a = (1.0 - t * t * (3 - 2 * t)) * 165
    arr = np.zeros((hoyde, F["b"], 4), np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = BAKGRUNN
    arr[..., 3] = a[:, None].astype(np.uint8)
    return Lag(Image.fromarray(arr, "RGBA"), 0, 0, "slør")


class Kilde:
    """Leser de rendrede bildene og skalerer og beskjærer dem til formatet."""

    def __init__(self, mappe, prove):
        self.mappe, self.prove, self.finnes = mappe, prove, {}
        for navn in tl.OPPTAK:
            m = os.path.join(mappe, navn)
            self.finnes[navn] = sorted(int(f[:4]) for f in os.listdir(m) if f[:4].isdigit() and f.endswith((".jpg", ".png"))) if os.path.isdir(m) else []

    def les(self, navn, i, F):
        har = self.finnes[navn]
        if i not in har:
            if not self.prove or not har:
                raise SystemExit("mangler bilde %d i %s" % (i, navn))
            i = min(har, key=lambda n: abs(n - i))
        for ende in (".jpg", ".png"):
            sti = os.path.join(self.mappe, navn, "%04d%s" % (i, ende))
            if os.path.exists(sti):
                break
        im = Image.open(sti).convert("RGB")
        if im.size != (tl.BREDDE, tl.HOYDE):
            if not self.prove:
                raise SystemExit("%s er %d x %d, ventet %d x %d" % (sti, im.size[0], im.size[1], tl.BREDDE, tl.HOYDE))
            im = im.resize((tl.BREDDE, tl.HOYDE), Image.LANCZOS)
        topp = (tl.HOYDE - F["h"]) // 2
        return im.crop((0, topp, F["b"], topp + F["h"])) if topp else im


class Skjerm:
    """Skjermopptaket av 360-omvisningen, vist som en skjerm med tynn kant og avrundede hjørner."""

    def __init__(self, mappe, F, y_topp, maks_hoyde):
        self.mappe = mappe
        self.data = json.load(open(os.path.join(mappe, "finger.json"), encoding="utf-8"))
        fl, self.tetthet = self.data["flate"], self.data["tetthet"]
        self.css = (0, 14, self.data["bredde"], int(fl["y"] + fl["h"] + 14))      # utsnittet av siden
        cb, ch = self.css[2] - self.css[0], self.css[3] - self.css[1]
        self.b = F["skjermbredde"]
        self.h = int(round(self.b * ch / cb))
        if self.h > maks_hoyde:
            self.h = maks_hoyde
            self.b = int(round(self.h * cb / ch))
        self.skala = self.b / float(cb)
        self.x = (F["b"] - F["hoyre"] + F["venstre"] - self.b) // 2 if F["hoyre"] != F["venstre"] else (F["b"] - self.b) // 2
        self.x = max(F["venstre"], min(self.x, F["b"] - F["hoyre"] - self.b))
        self.y = y_topp
        r = 34
        self.maske = Image.new("L", (self.b, self.h), 0)
        ImageDraw.Draw(self.maske).rounded_rectangle((0, 0, self.b - 1, self.h - 1), r, fill=255)
        self.kant = Image.new("RGBA", (self.b + 40, self.h + 40), (0, 0, 0, 0))
        glod = Image.new("RGBA", self.kant.size, (0, 0, 0, 0))
        ImageDraw.Draw(glod).rounded_rectangle((16, 16, self.b + 23, self.h + 23), r + 4, outline=SAND + (70,), width=6)
        self.kant.alpha_composite(glod.filter(ImageFilter.GaussianBlur(10)))
        ImageDraw.Draw(self.kant).rounded_rectangle((19, 19, self.b + 20, self.h + 20), r + 1, outline=DUS + (150,), width=2)
        self.antall = len(self.data["bilder"])

    def lag(self, j):
        j = int(klem(j, 0, self.antall - 1))
        t = self.tetthet
        im = Image.open(os.path.join(self.mappe, "s%04d.png" % j)).convert("RGB")
        im = im.crop((self.css[0] * t, self.css[1] * t, self.css[2] * t, self.css[3] * t)).resize((self.b, self.h), Image.LANCZOS)
        im = im.convert("RGBA")
        p = self.data["bilder"][j]
        if p["synlig"] > 0.01:
            # Fingeren: en diskret ring som blir litt mindre og tettere når den trykker
            s = 4
            rad = (30 - 5 * p["trykk"]) * s
            ring = Image.new("RGBA", (160 * s, 160 * s), (0, 0, 0, 0))
            d = ImageDraw.Draw(ring)
            c = 80 * s
            d.ellipse((c - rad - 3 * s, c - rad - 3 * s, c + rad + 3 * s, c + rad + 3 * s), fill=(0, 0, 0, 40))
            d.ellipse((c - rad, c - rad, c + rad, c + rad), fill=(255, 255, 255, int(46 + 60 * p["trykk"])), outline=(255, 255, 255, 235), width=int(3 * s))
            ring = ring.resize((160, 160), Image.LANCZOS)
            ring.putalpha(ring.getchannel("A").point(lambda a: int(a * p["synlig"])))
            fx = (p["x"] - self.css[0]) * self.skala
            fy = (p["y"] - self.css[1]) * self.skala
            im.alpha_composite(ring, (int(round(fx - 80)), int(round(fy - 80)))) if -80 < fx - 80 < self.b - 80 and -80 < fy - 80 < self.h - 80 else None
        im.putalpha(self.maske)
        return im

    def legg(self, pa, j, styrke, dy):
        if styrke <= 0.003:
            return
        im = self.lag(j)
        ramme = self.kant
        if styrke < 0.997:
            im.putalpha(im.getchannel("A").point(lambda a: int(a * styrke)))
            ramme = ramme.copy()
            ramme.putalpha(ramme.getchannel("A").point(lambda a: int(a * styrke)))
        y = self.y + int(round(dy))
        pa.alpha_composite(im, (self.x, y))
        pa.alpha_composite(ramme, (self.x - 20, y - 20))


class Film:
    def __init__(self, a, navn):
        self.F = F = dict(FORMAT[navn])
        self.navn = navn
        self.kilde = Kilde(a.bilder, a.prove)
        fm = a.fonter
        self.overskrifter = [(overskrift(t, F, fm), fra, til) for t, fra, til in TEKSTER]
        self.merke = merke(F, fm)
        self.slor = slor(F)
        o = self.overskrifter[2][0]
        topp = o.boks()[3] + 34
        self.skjerm = Skjerm(a.skjerm, F, topp, self.merke.y - 22 - topp)
        # sluttbildet
        logo = Image.open(a.logo).convert("RGBA")
        s = 400 if navn == "9x16" else 360
        self.logo = logo.resize((s, s), Image.LANCZOS)
        midt = (F["venstre"] + F["b"] - F["hoyre"]) // 2 if navn == "9x16" else F["b"] // 2
        hoyde_midt = (F["topp"] + F["h"] - F["bunn"]) // 2
        self.logo_xy = (midt - s // 2, hoyde_midt - s // 2 - 90)
        fa = font(fm, "Inter-500.ttf", 40)
        fs = font(fm, "Inter-400.ttf", 25)
        ba = int(fa.getlength(ADRESSE)) + 8
        im = Image.new("RGBA", (max(ba, 700), 170), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rectangle((im.size[0] // 2 - 32, 0, im.size[0] // 2 + 32, 2), fill=SAND + (255,))
        d.text((im.size[0] // 2, 62), ADRESSE, font=fa, fill=TEKST + (255,), anchor="mm")
        d.text((im.size[0] // 2, 128), SLUTTLINJE, font=fs, fill=DUS + (255,), anchor="mm")
        self.adresse = Lag(im, midt - im.size[0] // 2, self.logo_xy[1] + s + 56, ADRESSE)
        self.kontroll()

    def kontroll(self):
        F = self.F
        feil = []
        for t in [x[0] for x in TEKSTER] + [MERKE, ADRESSE, SLUTTLINJE]:
            for f in FORBUDT:
                if f in t.lower():
                    feil.append("«%s» inneholder «%s»" % (t, f))
        sone = (F["venstre"], F["topp"], F["b"] - F["hoyre"], F["h"] - F["bunn"])
        for lag in [o[0] for o in self.overskrifter] + [self.merke, self.adresse]:
            b = lag.boks()
            if lag in [o[0] for o in self.overskrifter]:
                b = (b[0] + 20, b[1] + 20, b[2] - 20, b[3] - 20)       # skyggen rundt teller ikke
            inne = b[0] >= sone[0] - 1 and b[1] >= sone[1] - 1 and b[2] <= sone[2] + 1 and b[3] <= sone[3] + 1
            print("  %-5s %-34s %s  %s" % (self.navn, lag.navn, b, "i sikker sone" if inne else "UTENFOR SIKKER SONE"), flush=True)
            if not inne:
                feil.append("%s: «%s» står utenfor den sikre sonen %s" % (self.navn, lag.navn, sone))
        sk = self.skjerm
        print("  %-5s skjerm %d x %d på (%d, %d)" % (self.navn, sk.b, sk.h, sk.x, sk.y), flush=True)
        if feil:
            raise SystemExit("\n".join(feil))

    def bilde(self, i):
        F = self.F
        pa = Image.new("RGBA", (F["b"], F["h"]), BAKGRUNN + (255,))
        O = tl.OVERGANG

        def video(navn, styrke):
            if styrke <= 0.003:
                return
            im = self.kilde.les(navn, i, F).convert("RGBA")
            if styrke < 0.997:
                im.putalpha(int(round(255 * styrke)))
            pa.alpha_composite(im)

        d = tl.DELER
        if i < d["ute"][1] + O:
            video("ute", klem((d["ute"][1] + O - i) / float(O)))
        if d["stue"][0] <= i <= tl.OPPTAK["stue"][1]:
            video("stue", klem((i - d["stue"][0] + 1) / 6.0))
        if tl.OPPTAK["terrasse"][0] <= i <= tl.OPPTAK["terrasse"][1]:
            inn = klem((i - tl.OPPTAK["terrasse"][0] + 1) / float(O))
            ut = klem((d["terrasse"][1] + O - i) / float(O))
            video("terrasse", mykt(inn) * ut if ut < 1 else mykt(inn))
            if ut < 1:                                      # toner ut mot bakgrunnsfargen
                slor_ut = Image.new("RGBA", pa.size, BAKGRUNN + (int(255 * (1 - ut)),))
                pa.alpha_composite(slor_ut)
        fra, til = d["skjerm"]
        if fra <= i < til:
            inn = mykt((i - fra + 1) / 11.0)
            ut = klem((til - i) / 7.0)
            self.skjerm.legg(pa, i - fra + 2, inn * ut, 46 * (1 - inn))
        for lag, fra, til in self.overskrifter:
            k = kurve(i, fra, til)
            if k > 0:
                if not (d["skjerm"][0] <= fra < d["skjerm"][1]):
                    self.slor.legg(pa, k)
                lag.legg(pa, k, 14 * (1 - mykt(klem((i - fra + 1) / 10.0))))
        fra = d["slutt"][0]
        if i >= fra + 4:
            k = mykt((i - fra - 3) / 16.0)
            s = self.logo.size[0]
            ny = int(round(s * (0.965 + 0.035 * k)))
            logo = self.logo.resize((ny, ny), Image.LANCZOS) if ny != s else self.logo.copy()
            if k < 0.997:
                logo.putalpha(int(round(255 * k)))
            pa.alpha_composite(logo, (self.logo_xy[0] + (s - ny) // 2, self.logo_xy[1] + (s - ny) // 2))
            k2 = mykt((i - fra - 14) / 16.0)
            self.adresse.legg(pa, k2, 12 * (1 - k2))
        self.merke.legg(pa)
        return pa.convert("RGB")

    def kod(self, ut, crf):
        F = self.F
        sti = os.path.join(ut, F["fil"])
        kommando = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (F["b"], F["h"]),
                    "-r", str(tl.FPS), "-i", "-", "-an", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                    "-c:v", "libx264", "-preset", "slow", "-crf", str(crf), "-maxrate", "16M", "-bufsize", "32M", "-profile:v", "high",
                    "-level", "4.2", "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    "-color_range", "tv", "-movflags", "+faststart", "-r", str(tl.FPS), sti]
        p = subprocess.Popen(kommando, stdin=subprocess.PIPE)
        for i in range(tl.ANTALL):
            p.stdin.write(self.bilde(i).tobytes())
            if i % 100 == 0:
                print("  %s: bilde %d av %d" % (self.navn, i, tl.ANTALL), flush=True)
        p.stdin.close()
        if p.wait():
            raise SystemExit("ffmpeg feilet")
        print("skrev %s (%.1f MB)" % (sti, os.path.getsize(sti) / 1e6), flush=True)
        return sti

    def forside(self, ut, a):
        """Forsidebildet: et bilde fra innflygingen med prosjektnavnet, lagt så det tåler beskjæring til 4:5 og 1:1."""
        F = self.F
        pa = self.kilde.les("ute", a.forsidebilde, F).convert("RGBA")
        hoyde = 620
        arr = np.zeros((hoyde, F["b"], 4), np.uint8)
        arr[..., 0], arr[..., 1], arr[..., 2] = BAKGRUNN
        k = np.concatenate([np.linspace(0, 1, 200) ** 1.5, np.ones(220), np.linspace(1, 0, 200) ** 1.5])
        arr[..., 3] = (k * 135)[:, None].astype(np.uint8)
        y0 = a.forside_y
        pa.alpha_composite(Image.fromarray(arr, "RGBA"), (0, y0 - 230))
        d = ImageDraw.Draw(pa)
        f1 = font(a.fonter, "Playfair-500.ttf", 128)
        f2 = font(a.fonter, "Inter-500.ttf", 30)
        x = 120
        d.rectangle((x, y0 - 34, x + 72, y0 - 31), fill=SAND + (255,))
        d.text((x, y0), "Geitevikja", font=f1, fill=TEKST + (255,))
        skriv(d, (x + 4, y0 + 176), "ØYGARDEN", f2, DUS + (255,), 7.0)
        m = merke(dict(F, venstre=x, bunn=F["h"] - (y0 + 290)), a.fonter)
        m.legg(pa)
        sti = os.path.join(ut, "geitevikja-reel-forside.jpg")
        pa.convert("RGB").save(sti, quality=90, optimize=True, progressive=True)
        print("skrev %s (%.0f kB)" % (sti, os.path.getsize(sti) / 1e3), flush=True)


def kontaktark(film, sti, maks_kb=400):
    """Ett bilde per sekund av den ferdige filmen, lest tilbake fra filen."""
    kol, b, h = 5, 216, 384
    rader = (tl.ANTALL // tl.FPS + kol - 1) // kol
    ark = Image.new("RGB", (kol * b, rader * h), BAKGRUNN)
    for s in range(tl.ANTALL // tl.FPS):
        ra = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", "%.3f" % (s + 0.5), "-i", film, "-frames:v", "1", "-vf", "scale=%d:%d" % (b, h),
                             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        ark.paste(Image.frombytes("RGB", (b, h), ra), ((s % kol) * b, (s // kol) * h))
    for q in range(82, 30, -4):
        ark.save(sti, quality=q, optimize=True, progressive=True)
        if os.path.getsize(sti) <= maks_kb * 1000:
            break
    print("skrev %s (%.0f kB, kvalitet %d)" % (sti, os.path.getsize(sti) / 1e3, q), flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bilder", required=True)
    ap.add_argument("--skjerm", required=True)
    ap.add_argument("--logo", required=True)
    ap.add_argument("--ut", required=True)
    ap.add_argument("--fonter", default=os.path.join(os.path.expanduser("~"), ".cache", "mcty-fonter"))
    ap.add_argument("--format", choices=("9x16", "4x5", "begge"), default="begge")
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--prove", action="store_true")
    ap.add_argument("--enkeltbilder", help="kommaliste med filmbilder som lagres som JPEG i stedet for å kode filmen")
    ap.add_argument("--forsidebilde", type=int, default=84)
    ap.add_argument("--forside-y", type=int, default=1120)
    a = ap.parse_args()
    os.makedirs(a.ut, exist_ok=True)
    for navn in (("9x16", "4x5") if a.format == "begge" else (a.format,)):
        film = Film(a, navn)
        if a.enkeltbilder:
            for i in [int(x) for x in a.enkeltbilder.split(",")]:
                film.bilde(i).save(os.path.join(a.ut, "b-%s-%04d.jpg" % (navn, i)), quality=90)
            continue
        sti = film.kod(a.ut, a.crf)
        if navn == "9x16":
            film.forside(a.ut, a)
            kontaktark(sti, os.path.join(a.ut, "kontroll-reel.jpg"))


if __name__ == "__main__":
    main()
