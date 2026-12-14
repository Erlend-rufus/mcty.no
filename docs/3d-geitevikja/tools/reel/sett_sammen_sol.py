#!/usr/bin/env python3
"""Setter sammen sol-versjonen av Instagram-filmen om Geitevikja (FASE-I2).

    python3 sett_sammen_sol.py --bilder <mappe> --skjerm <mappe> --logo <logo.png> --ut <mappe>
        [--format 9x16|4x5|begge] [--prove] [--enkeltbilder 620,700,780]

--bilder  mappe med undermappene ute/, stue/ og terrasse/ fra fase I (rendre_reel.py) og sol/ fra
          sol_snitt.py (0000.jpg er kl. 07.00, 0150.jpg er kl. 22.00)
--skjerm  mappe fra opptak_360.js (s0000.png ... og finger.json)
--logo    MCTY-merket som PNG, fra lag_logo.js
--prove   tåler at bilder mangler (bruker nærmeste) og at de er små. Til gjennomsyn før full rendering

Lager geitevikja-reel-sol.mp4 (1080 x 1920), geitevikja-reel-sol-4x5.mp4 (1080 x 1350),
geitevikja-reel-sol-forside.jpg og kontroll-reel-sol.jpg. Filmene fra fase I røres ikke.

Klippet står i tidslinje_sol.py. Tekst, skjermramme, merke og koding er de samme som i sett_sammen.py,
som dette skriptet bygger på. Nytt her er sol-delen: overskrift, dato, klokke og en tidslinje som
følger sola. Klokkeslettet og himmelretningen leses fra soltabell.json, den samme tabellen som
bildene er rendret etter, så det som står i bildet stemmer med sola i bildet.
"""
import argparse
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HER)
import sett_sammen as ss  # noqa: E402
import tidslinje as tl  # noqa: E402
import tidslinje_sol as tls  # noqa: E402

D = tls.deler()
FILER = {"9x16": "geitevikja-reel-sol.mp4", "4x5": "geitevikja-reel-sol-4x5.mp4"}

# Overskriftene: tekst, første og siste filmbilde. Rekkefølgen er den samme som i sett_sammen.py
# (nummer tre står over skjermopptaket), med sol-overskriften til slutt.
TEKSTER = [
    ("Geitevikja, Øygarden", 2, 90),
    ("Se hver etasje", 184, D["ute"][1] - 10),
    ("Gå rundt selv", D["skjerm"][0] + 4, D["skjerm"][1] - 8),
    ("Fire boliger i Øygarden", D["stue"][0] + 8, D["terrasse"][1] - 10),
    ("Se sol og skygge hele dagen", D["sol"][0] + 6, D["sol"][1] - 10),
]
SOLOVERSKRIFT_PX = 70           # litt mindre enn de andre (74), så linjen går inn i den sikre sonen i 9:16
DATOTEKST = "21. juni"
KLOKKE_STEG = 30                # klokka i bildet går i hele og halve timer. Sola flytter seg for hvert bilde
TIMER = (7, 10, 13, 16, 19, 22)             # merkene på tidslinjen
RETNINGER = ("nord", "nordøst", "øst", "sørøst", "sør", "sørvest", "vest", "nordvest")     # som på nettsiden
FORSIDE = ("Sol og skygge", "GEITEVIKJA, ØYGARDEN")


def retningsord(asimut):
    return RETNINGER[int(round(asimut / 45.0)) % 8]


def klokketekst(minutter):
    m = int(minutter // KLOKKE_STEG) * KLOKKE_STEG
    return "%02d.%02d" % (m // 60, m % 60)


def overskrift(tekst, F, fonter, px):
    """Som ss.overskrift, med valgfri skriftstørrelse."""
    f = ss.font(fonter, "Playfair-500.ttf", px)
    b = int(f.getlength(tekst)) + 60
    im = Image.new("RGBA", (b, 190), (0, 0, 0, 0))
    skygge = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ds = ImageDraw.Draw(skygge)
    ds.text((30, 52), tekst, font=f, fill=(0, 0, 0, 210))
    ds.rectangle((30, 30, 30 + 64, 33), fill=(0, 0, 0, 160))
    im.alpha_composite(skygge.filter(ImageFilter.GaussianBlur(9)))
    d = ImageDraw.Draw(im)
    d.rectangle((30, 28, 30 + 64, 31), fill=ss.SAND + (255,))
    d.text((30, 50), tekst, font=f, fill=ss.TEKST + (255,))
    return ss.Lag(im, F["venstre"] - 30, F["topp"] - 18, tekst)


class Tidslinje:
    """Dato, klokke, himmelretning og en linje med en knott som følger sola gjennom dagen."""

    def __init__(self, F, fonter, bunn):
        self.F = F
        self.x0, self.x1 = F["venstre"], F["b"] - F["hoyre"]
        self.bunn = bunn                                        # underkanten: like over «Illustrasjon»
        self.f_dato = ss.font(fonter, "Inter-600.ttf", 22)
        self.f_kl = ss.font(fonter, "Inter-500.ttf", 30)
        self.f_tall = ss.font(fonter, "Inter-600.ttf", 62)
        self.f_ret = ss.font(fonter, "Inter-400.ttf", 28)
        self.f_time = ss.font(fonter, "Inter-400.ttf", 21)
        self.siffer = max(self.f_tall.getlength(c) for c in "0123456789")
        self.y_time = bunn - 50                                 # timetallene under linjen
        self.y_linje = bunn - 74
        self.y_tall = bunn - 176                                # overkanten av klokka
        self.y_dato = bunn - 214
        self.r = 13                                             # knotten
        self.lx0, self.lx1 = self.x0 + self.r + 4, self.x1 - self.r - 5
        # mørkt slør nederst, så teksten kan leses mot lyse flater
        topp = self.y_dato - 230
        h = F["h"] - topp
        t = np.clip(np.arange(h) / 250.0, 0.0, 1.0)
        arr = np.zeros((h, F["b"], 4), np.uint8)
        arr[..., 0], arr[..., 1], arr[..., 2] = ss.BAKGRUNN
        arr[..., 3] = ((t * t * (3 - 2 * t)) * 170)[:, None].astype(np.uint8)
        self.slor = ss.Lag(Image.fromarray(arr, "RGBA"), 0, topp, "slør nederst")
        # det som står stille: dato, linje og timetall
        im = Image.new("RGBA", (F["b"], F["h"]), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        ss.skriv(d, (self.x0, self.y_dato), DATOTEKST.upper(), self.f_dato, ss.SAND + (255,), 3.2)
        d.rounded_rectangle((self.lx0, self.y_linje - 2, self.lx1, self.y_linje + 2), 2, fill=ss.TEKST + (70,))
        for time in TIMER:
            x = self.x_for(time * 60)
            d.rectangle((x - 1, self.y_linje - 8, x + 1, self.y_linje + 8), fill=ss.TEKST + (150,))
            d.text((x, self.y_time), "%02d" % time, font=self.f_time, fill=ss.DUS + (255,), anchor="ma")
        self.fast = im

    def x_for(self, minutter):
        return self.lx0 + (self.lx1 - self.lx0) * (minutter - tls.SOL_FRA) / float(tls.SOL_TIL - tls.SOL_FRA)

    def lag(self, k):
        """Hele tidslinjen for solbilde k, som ett gjennomsiktig lag i bildets størrelse."""
        s = tls.sol(k)
        im = self.fast.copy()
        d = ImageDraw.Draw(im)
        x = self.x_for(s["minutter"])
        d.rounded_rectangle((self.lx0, self.y_linje - 2, x, self.y_linje + 2), 2, fill=ss.SAND + (255,))
        d.ellipse((x - self.r - 3, self.y_linje - self.r - 3, x + self.r + 3, self.y_linje + self.r + 3), fill=ss.BAKGRUNN + (150,))
        d.ellipse((x - self.r, self.y_linje - self.r, x + self.r, self.y_linje + self.r), fill=ss.SAND + (255,))
        # klokka: «kl.» og sifre i faste ruter, så tallene ikke hopper sidelengs
        px = self.x0
        d.text((px, self.y_tall + 23), "kl.", font=self.f_kl, fill=ss.DUS + (255,))
        px += self.f_kl.getlength("kl.") + 16
        for c in klokketekst(s["minutter"]):
            if c == ".":
                d.text((px, self.y_tall), c, font=self.f_tall, fill=ss.TEKST + (255,))
                px += self.f_tall.getlength(c)
            else:
                d.text((px + self.siffer / 2.0, self.y_tall), c, font=self.f_tall, fill=ss.TEKST + (255,), anchor="ma")
                px += self.siffer
        d.text((self.x1 - 3, self.y_tall + 26), self.retningstekst(k), font=self.f_ret, fill=ss.DUS + (255,), anchor="ra")
        return im

    @staticmethod
    def retningstekst(k):
        return "Sol fra " + retningsord(tls.sol(k)["asimut"])

    def boks(self):
        """Ytterkanten av alt som kan stå i tidslinjen, uansett klokkeslett."""
        b = None
        for k in range(0, tls.SOL_ANTALL, 5):
            x = self.lag(k).getchannel("A").point(lambda a: 255 if a > 40 else 0).getbbox()
            b = x if b is None else (min(b[0], x[0]), min(b[1], x[1]), max(b[2], x[2]), max(b[3], x[3]))
        return b


class Kilde(ss.Kilde):
    def __init__(self, mappe, prove):
        super().__init__(mappe, prove)
        m = os.path.join(mappe, "sol")
        self.finnes["sol"] = sorted(int(f[:4]) for f in os.listdir(m) if f[:4].isdigit() and f.endswith((".jpg", ".png"))) if os.path.isdir(m) else []


class Film(ss.Film):
    def __init__(self, a, navn):
        ss.TEKSTER = TEKSTER[:4]                    # ss.Film lager overskriftene og kontrollerer dem
        super().__init__(a, navn)
        F = self.F
        F["fil"] = FILER[navn]
        self.kilde = Kilde(a.bilder, a.prove)
        self.overskrifter = [(o, fra, til) for (o, _, _), (_, fra, til) in zip(self.overskrifter, TEKSTER)]
        t, fra, til = TEKSTER[4]
        self.soloverskrift = overskrift(t, F, a.fonter, SOLOVERSKRIFT_PX)
        self.overskrifter.append((self.soloverskrift, fra, til))
        self.tidslinje = Tidslinje(F, a.fonter, self.merke.y)
        self.kontroll_sol()

    def kontroll_sol(self):
        F = self.F
        feil = []
        tekster = [t[0] for t in TEKSTER] + [DATOTEKST] + list(FORSIDE) + ["Sol fra " + r for r in RETNINGER] + ["kl."]
        for t in tekster:
            for f in ss.FORBUDT:
                if f in t.lower():
                    feil.append("«%s» inneholder «%s»" % (t, f))
        sone = (F["venstre"], F["topp"], F["b"] - F["hoyre"], F["h"] - F["bunn"])
        b = self.soloverskrift.boks()
        b = (b[0] + 20, b[1] + 20, b[2] - 20, b[3] - 20)
        for navn, b in ((self.soloverskrift.navn, b), ("tidslinjen", self.tidslinje.boks())):
            inne = b[0] >= sone[0] - 1 and b[1] >= sone[1] - 1 and b[2] <= sone[2] + 1 and b[3] <= sone[3] + 1
            print("  %-5s %-34s %s  %s" % (self.navn, navn, b, "i sikker sone" if inne else "UTENFOR SIKKER SONE"), flush=True)
            if not inne:
                feil.append("%s: «%s» står utenfor den sikre sonen %s" % (self.navn, navn, sone))
        if self.tidslinje.boks()[3] > self.merke.y - 4:
            feil.append("tidslinjen går ned i «Illustrasjon»")
        if feil:
            raise SystemExit("\n".join(feil))

    def bilde(self, i):
        F = self.F
        pa = Image.new("RGBA", (F["b"], F["h"]), ss.BAKGRUNN + (255,))
        O, H = tls.OVERGANG, tls.OVERGANG // 2

        def video(navn, kildebilde, styrke):
            if styrke <= 0.003:
                return
            im = self.kilde.les(navn, kildebilde, F).convert("RGBA")
            if styrke < 0.997:
                im.putalpha(int(round(255 * styrke)))
            pa.alpha_composite(im)

        def morkere(ut):                            # toner ut mot bakgrunnsfargen
            if ut < 1:
                pa.alpha_composite(Image.new("RGBA", pa.size, ss.BAKGRUNN + (int(255 * (1 - ut)),)))

        a, b, k = D["ute"]
        if i < b + O:
            video("ute", k + i - a, ss.klem((b + O - i) / float(O)))
        sa, sb, sk = D["stue"]
        ta, tb, tk = D["terrasse"]
        za, zb, _ = D["sol"]
        if sa <= i < ta + H:
            video("stue", sk + i - sa, ss.klem((i - sa + 1) / 6.0))
        if ta - H <= i < za + H:                    # overtoning fra stua, midt på klippet
            video("terrasse", tk + i - ta, ss.mykt((i - (ta - H) + 1) / float(O)))
        if za - H <= i < zb + O:                    # overtoning fra terrassen, og ut mot bakgrunnen til slutt
            video("sol", tls.solbilde(i), ss.mykt((i - (za - H) + 1) / float(O)))
            morkere(ss.klem((zb + O - i) / float(O)))
        fra, til, _ = D["skjerm"]
        if fra <= i < til:
            inn = ss.mykt((i - fra + 1) / 11.0)
            ut = ss.klem((til - i) / 7.0)
            self.skjerm.legg(pa, i - fra + 2, inn * ut, 46 * (1 - inn))
        for lag, fra, til in self.overskrifter:
            s = ss.kurve(i, fra, til)
            if s > 0:
                if not (D["skjerm"][0] <= fra < D["skjerm"][1]):
                    self.slor.legg(pa, s)
                lag.legg(pa, s, 14 * (1 - ss.mykt(ss.klem((i - fra + 1) / 10.0))))
        _, fra, til = TEKSTER[4]
        s = ss.kurve(i, fra, til)
        if s > 0:
            self.tidslinje.slor.legg(pa, s)
            lag = self.tidslinje.lag(tls.solbilde(i))
            if s < 0.997:
                lag.putalpha(lag.getchannel("A").point(lambda v: int(v * s)))
            pa.alpha_composite(lag)
        fra = D["slutt"][0]
        if i >= fra + 4:
            s = ss.mykt((i - fra - 3) / 16.0)
            n = self.logo.size[0]
            ny = int(round(n * (0.965 + 0.035 * s)))
            logo = self.logo.resize((ny, ny), Image.LANCZOS) if ny != n else self.logo.copy()
            if s < 0.997:
                logo.putalpha(logo.getchannel("A").point(lambda v: int(v * s)))
            pa.alpha_composite(logo, (self.logo_xy[0] + (n - ny) // 2, self.logo_xy[1] + (n - ny) // 2))
            s2 = ss.mykt((i - fra - 14) / 16.0)
            self.adresse.legg(pa, s2, 12 * (1 - s2))
        self.merke.legg(pa)
        return pa.convert("RGB")

    def kod(self, ut, crf):
        gammel = tl.ANTALL
        tl.ANTALL = tls.ANTALL                      # ss.Film.kod teller til tl.ANTALL
        try:
            return super().kod(ut, crf)
        finally:
            tl.ANTALL = gammel

    def forside(self, ut, a):
        """Forsidebildet: et bilde fra sol-delen med tittel, lagt så det tåler beskjæring til 4:5 og 1:1."""
        F = self.F
        pa = self.kilde.les("sol", a.forsidebilde, F).convert("RGBA")
        hoyde = 560
        arr = np.zeros((hoyde, F["b"], 4), np.uint8)
        arr[..., 0], arr[..., 1], arr[..., 2] = ss.BAKGRUNN
        k = np.concatenate([np.linspace(0, 1, 170) ** 1.5, np.ones(220), np.linspace(1, 0, 170) ** 1.5])
        arr[..., 3] = (k * 150)[:, None].astype(np.uint8)
        y0 = a.forside_y
        pa.alpha_composite(Image.fromarray(arr, "RGBA"), (0, y0 - 200))
        d = ImageDraw.Draw(pa)
        f1 = ss.font(a.fonter, "Playfair-500.ttf", 112)
        f2 = ss.font(a.fonter, "Inter-500.ttf", 28)
        x = 120
        d.rectangle((x, y0 - 34, x + 72, y0 - 31), fill=ss.SAND + (255,))
        d.text((x, y0), FORSIDE[0], font=f1, fill=ss.TEKST + (255,))
        ss.skriv(d, (x + 4, y0 + 158), FORSIDE[1], f2, ss.DUS + (255,), 6.0)
        m = ss.merke(dict(F, venstre=x, bunn=F["h"] - (y0 + 268)), a.fonter)
        m.legg(pa)
        sti = os.path.join(ut, "geitevikja-reel-sol-forside.jpg")
        pa.convert("RGB").save(sti, quality=90, optimize=True, progressive=True)
        print("skrev %s (%.0f kB)" % (sti, os.path.getsize(sti) / 1e3), flush=True)


def kontaktark(film, sti, maks_kb=400):
    """Ett bilde per sekund av den ferdige filmen, lest tilbake fra filen."""
    kol, b, h = 6, 180, 320
    sek = tls.ANTALL // tls.FPS
    rader = (sek + kol - 1) // kol
    ark = Image.new("RGB", (kol * b, rader * h), ss.BAKGRUNN)
    for s in range(sek):
        ra = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", "%.3f" % (s + 0.5), "-i", film, "-frames:v", "1", "-vf", "scale=%d:%d" % (b, h),
                             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        ark.paste(Image.frombytes("RGB", (b, h), ra), ((s % kol) * b, (s // kol) * h))
    for q in range(84, 30, -4):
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
    ap.add_argument("--forsidebilde", type=int, default=110, help="solbildet forsiden lages av (110 er kl. 18.00)")
    ap.add_argument("--forside-y", type=int, default=1230)
    a = ap.parse_args()
    os.makedirs(a.ut, exist_ok=True)
    print("%d bilder, %.2f s" % (tls.ANTALL, tls.ANTALL / float(tls.FPS)), flush=True)
    for navn in (("9x16", "4x5") if a.format == "begge" else (a.format,)):
        film = Film(a, navn)
        if a.enkeltbilder:
            for i in [int(x) for x in a.enkeltbilder.split(",")]:
                film.bilde(i).save(os.path.join(a.ut, "b-%s-%04d.jpg" % (navn, i)), quality=92)
            continue
        sti = film.kod(a.ut, a.crf)
        if navn == "9x16":
            film.forside(a.ut, a)
            kontaktark(sti, os.path.join(a.ut, "kontroll-reel-sol.jpg"))


if __name__ == "__main__":
    main()
