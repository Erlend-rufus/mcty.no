# ControlNet: strukturstyrt bildemodell på leid skjermkort

Verktøyene her gir Cycles-renderingene fotopreg med en åpen bildemodell (SDXL) som styres av
dybde-, kant- og normalkart fra den kanoniske scenen. Bildemodellen maler bare overflater og lys.
Geometrien kommer fra kartene, og hus, murer og nabobygg limes inn fra renderingen etterpå, som i
`tools/ki/`. Kontrollen er den samme som før: `tools/ki/kontroll.py`, uendret.

Bakgrunn, måltall og vurdering står i `docs/3d-geitevikja/FASE-D-controlnet.md`. Alle bildene er
illustrasjoner og skal merkes «Illustrasjon».

## Filene

| Fil | Hvor | Hva |
| --- | --- | --- |
| `rendr_kart.py` | leid maskin (Blender) | Rendrer bildet og hjelpekartene med `tools/ki/hjelpekart.py` og `tools/scene/render_scene.py` uendret. Velger OptiX eller CUDA |
| `kontrollkart.py` | leid maskin eller hjemme | Lager styrekartene til ControlNet av hjelpekartet: dybde, geometriske kanter, normaler i kamerarommet, uskarp rendering (flis) og låsemaske |
| `modeller.json` | | Modellvektene som brukes, og lisensene som godtas |
| `hent_modeller.py` | leid maskin | Leser lisensen på modellkortet hos Hugging Face, nekter alt som ikke står på listen, laster ned og skriver `lisenser.json` |
| `kjor_controlnet.py` | leid maskin | Kjører en jobbliste: SDXL bilde-til-bilde med ControlNet (union), med eller uten flis, normaler, låsemaske, IP-Adapter og arbeid i dobbel oppløsning |
| `jobber-runde1.json`, `jobber-runde2.json`, `jobber-runde3.json` | | Jobblistene som er kjørt, med ledetekstene |
| `lisenser-kjoring.json` | | Lisens og versjon (commit) per modell, slik `hent_modeller.py` leste dem på leid maskin |
| `boks_oppsett_cn.sh` | leid maskin | Installerer det som mangler i `/workspace/mcty-cn` (Python-miljø, pakker til Blenders Python) |
| `boks_kjor_cn.sh` | leid maskin | Hele kjeden: oppsett, modeller og rendring samtidig, styrekart, bildemodell, utsending |
| `boks_send_cn.sh` | leid maskin | Pakker resultatene og sender dem til adressene fra `media_upload` |
| `lag_pakke_cn.sh` | hjemme | Pakker scenen, koden og stilbildene til opplasting |
| `lag_kommando_cn.sh` | hjemme | Skriver kommandoen som startes med `gpu_rental_exec` |
| `kontroller_alle.py` | hjemme | Kjører `tools/ki/sett_sammen.py` (kontroll og innliming) på alle bildene og skriver tabellen |
| `krav.txt` | | Python-pakkene til bildemodellen, med versjoner |

## Slik styres bildemodellen

Startbildet er Cycles-renderingen i 1920 x 1080. `styrke` sier hvor mye av den som males om
(0 er ingenting, 1 er alt). ControlNet får inntil fire kart samtidig:

- **dybde**: invers dybde fra hjelpekartet, nært er lyst, himmelen er svart.
- **kant**: ikke Canny av renderingen, men kanter regnet fra geometrien: grenser mellom klasser
  (himmel, hus, mur, nabobygg, tre, terreng, plate, sjø), dybdesprang, grensen mellom trær og mellom
  stamme og krone, og knekker i normalen på bygg. Inne i lyng og berg er det ingen streker. Det som
  er målt, er altså låst, og overflatene er frie. Bare inne i bygg legges Canny av renderingen til,
  så vinduer og kledning følger med.
- **normal**: flatenormaler i kamerarommet (rødt mot venstre, grønt opp, blått mot kamera).
- **flis**: en uskarp utgave av renderingen. Den holder lys, skygger og farger på plass når
  styrken er høy.

`las` holder i tillegg bygg og murer fra renderingen under selve genereringen (maske). Innlimingen
etterpå gjøres uansett, så dette er bare et hjelpemiddel mot at modellen maler noe inntil husene.

To grep avgjør om bildene kommer gjennom kontrollen. Uten ett av dem ble ingen av 36 bilder
godkjent, fordi kantene på trekronene flyttet seg rundt 1,5 piksler:

- **`"sett": "4k"` og `"ned": 2`**: bildemodellen arbeider i 3840 x 2160, som er størrelsen
  hjelpekartet allerede har. Startbildet er renderingen forstørret to ganger, styrekartene lages i
  full størrelse (`MCTY_STYRESETT=4k=3840x2160`), og resultatet forminskes til 1920 x 1080. Én
  piksel usikkerhet i bildemodellen blir en halv piksel i bildet som kontrolleres. Trærne males om
  og får fotopreg. Rundt 45 s per bilde på L40S, 15 GB minne.
- **`"las": "bygg+tre"`**: trærne holdes som renderingens egne piksler, på samme måte som bygg.
  Trekantene står da helt stille, men trærne beholder det dataskapte preget. Går i 1920 x 1080,
  6 til 9 s per bilde.

Innstillingen som er brukt i sammenligningsarkene, er `g65` i `jobber-runde3.json`: 4K, styrke 0,65, flis
med vekt 0,7 i 80 % av stegene, og en ledetekst som ber om glatt berg og tydelige slagskygger.
Ledeteksten for `viser-fugl` i jobblistene nevner sjø, selv om kameraet ikke ser sjø. Fjernt
terreng ble malt som vann der. Ta ordene om sjø ut før den brukes igjen.

`sett` peker på en mappe med styrekart (`styr-<navn>`). Bare hele forstørrelser går: sidene må
være delelige med åtte, og kartet har dobbel oppløsning, så 1920 og 3840 er de to mulige bredene.

## Oppskrift

Rammen er den samme som i `docs/3d-geitevikja/FASE-C-gpu.md` (leie, betaling, filflyt). Her står
bare det som er særskilt for ControlNet. Stier er fra roten av repoet.

1. **Pakk scenen** til en selvstendig kopi. Den låste scenen røres ikke:
   `python3 docs/3d-geitevikja/tools/gpu/pakk_scene.py /home/user/mcty-ressurser/scene/geitevikja.blend <arbeid>/scene.blend`.
   Skriptet melder «scenen er ikke selvstendig» på grunn av 86 svake bibliotekreferanser til
   `mcty-traer.blend`. Det er en falsk alarm: den pakkede filen har ingen biblioteker og ingen
   upakkede bilder, og den rendret riktig på leid maskin.
2. **Reserver plasser** med `media_upload`: én per pakkefil (`.tar`) og fire til seks til
   resultatene. Legg opplastingsadressene til resultatene i en tekstfil, én per linje.
3. **Lag pakken**:
   `MCTY_SEND=<adressefil> docs/3d-geitevikja/tools/controlnet/lag_pakke_cn.sh <arbeid>/scene.blend <arbeid>/pakke`.
   Last opp hver fil med `docs/3d-geitevikja/tools/gpu/last_opp.sh <fil> '<upload_url>'` og bekreft
   med `media_confirm` (type `file`).
4. **Lag startkommandoen**:
   `docs/3d-geitevikja/tools/controlnet/lag_kommando_cn.sh <arbeid>/pakke <navn> alt jobber-runde1.json <leseadresse> [...]`.
   Miljøvariabler til maskinen settes med `MCTY_MILJO`, for eksempel
   `MCTY_MILJO="MCTY_TID_MIN=20 MCTY_STYRESETT=4k=3840x2160"` når jobblisten har jobber med
   `"sett": "4k"`. `MCTY_GRENSE_S` er den ytre tidsgrensen for hele kjeden (standard 45 minutter).
5. **Lei** én L40S: `gpu_rent` med `kind: compute`, `auto_pause_minutes: 5`,
   `max_credits_per_hour: 71` og en ny `idempotency_key`. Sjekk `gpu_my` og `balance` først. Vent
   med `gpu_rental` til statusen er `working`.
6. **Start** med `gpu_rental_exec` og kommandoen fra steg 4. Følg med med korte kall (hvert kall må
   bli ferdig på under ett minutt):
   `cd /workspace/mcty-cn/<navn>; tail -5 kjor-jobber-runde1.log; cat FERDIG`.
   Tiden før bildemodellen starter i en ny leie varierer mye: Blender og torch leses fra kald
   `/workspace` som tusenvis av små filer. Det tok 216 s i den andre leien og 1501 s i den tredje,
   med samme innhold. Leien betales mens det pågår. Se «Det som ligger igjen på /workspace».
7. **Stopp** med `gpu_rental_stop` straks `FERDIG` finnes. Bekreft med `gpu_rental` (`ended`) og
   `gpu_my` (ingen leier som går).
8. **Hent** resultatene: `docs/3d-geitevikja/tools/gpu/hent_resultat.sh <mappe> <leseadresse> [...]`.
   Kartene (rendering, `-kart.npz`, kamera) kommer i én fil per kamera, bildene i én fil.
9. **Kontroller og sett sammen** hjemme, uten leie:
   `python3 docs/3d-geitevikja/tools/controlnet/kontroller_alle.py --kart <mappe>/kart --bilder <mappe>/ut --ut <mappe>/ferdig`.
   Tabellen havner i `<mappe>/ferdig/oversikt.md`. Bare godkjente bilder kan brukes.
10. **Ny runde** med andre innstillinger på samme kart: lag en ny jobbliste,
    `lag_pakke_cn.sh - <arbeid>/pakke2` (uten scene, noen hundre kB), og start med
    `lag_kommando_cn.sh <arbeid>/pakke2 <samme navn> runde <jobbliste> <leseadresse>`. Miljøet,
    modellene, scenen og kartene ligger på `/workspace` fra forrige leie.

## Det som ligger igjen på /workspace

`/workspace/mcty-cn/venv` (Python-miljøet, rundt 7 GB), `/workspace/mcty-cn/modeller` (vektene og
`lisenser.json`, rundt 18 GB), `/workspace/mcty-cn/blpy` (pakker til Blenders Python) og
`/workspace/mcty-cn/<navn>` (scenen, kartene og bildene fra kjøringen). Neste leie bruker dem
direkte. Slett `/workspace/mcty-cn` når arbeidet er avsluttet.

## Lisenser

`hent_modeller.py` laster bare ned modeller der lisensfeltet på modellkortet er `apache-2.0`, `mit`
eller `openrail++`. Resultatet fra kjøringen, med versjon (commit) per modell, ligger i
`lisenser-kjoring.json`. Modeller som ikke er brukt fordi lisensen ikke tillater kommersiell bruk,
står i `modeller.json` under `ikke_brukt`.
