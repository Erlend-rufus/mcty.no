# GPU-rendring hos Higgsfield

Utredning og oppsett for å rendre Cycles-bildene på en leid maskin med skjermkort i stedet for
på de fire CPU-kjernene her. Filnavnet følger rekkefølgen arbeidet ble gjort i. Det er ikke
«Fase C: Sanntid i nettleseren» i `PLAN-REALISME.md`, men det som skal til for å få fase D
(360-bilder) og fase E (stillbilder og film) gjennom på rimelig tid.

Ingenting i viseren, GLB-filene eller nettsidene er endret. Alle bildene er illustrasjoner og
skal merkes «Illustrasjon» der de vises.

## Kort svar

Det går. Higgsfield leier ut maskiner med skjermkort der en kan kjøre vilkårlige kommandoer.
Blender 5.3.1 lar seg installere på under ett minutt, Cycles finner kortet både med OptiX og
CUDA, og filer går begge veier gjennom de to vertene som er åpne herfra.

Målt på testscenen fra fase B (28 166 objekter, 54 teksturer pakket i filen, 232 MB), samme
innstillinger som i `FASE-B-ressurser.md`:

| | Her (4 CPU-kjerner) | Leid L40S (OptiX) | Forhold |
| --- | --- | --- | --- |
| Fra sjøsiden, 1600 x 900, første bilde | 475 s | 9,9 s | 48 ganger |
| Fugleperspektiv, 1600 x 900 | 629 s (fase B) | 5,6 s | 112 ganger |
| Fra vika, 1600 x 900 | 565 s (fase B) | 5,3 s | 107 ganger |
| 360-bilde, 4096 x 2048 | anslått 45 til 60 min (fase B) | 13,4 s | over 200 ganger, mot anslaget |
| Filmbilde, 1920 x 1080 | ikke målt | 5,2 s | |

Bildene er de samme. GPU-bildet og CPU-bildet av «fra sjøsiden» fra den samme pakkede scenen
avviker 0,6 av 255 i snitt, og 0,19 % av pikslene avviker mer enn 16. Det er støy, ikke
forskjell i innhold. Se `kontroll/faseC-sammenligning-cpu-gpu-fra-sjosiden.jpg` (CPU til
venstre, GPU til høyre).

Tre korte leier ble brukt til prøvene, og alle er avsluttet. Forbruk: 3,84 + 16,44 + 3,52 =
23,80 kreditter. Detaljene står under «Det som ble kjørt».

## Hva Higgsfield tilbyr

Avklart ved å lese verktøyenes egne beskrivelser og instruksen `/gpu`
(`get_preset_instructions`), og ved å prøve.

**Vilkårlige kommandoer: ja.** `gpu_rental_exec`: «Run one bash command on one of the user's
own running GPU boxes (from gpu_rent; status working) and return its exit code, stdout and
stderr. Each run starts a fresh bash in /workspace and is killed after timeout_s (default 60,
max 90 s); start longer work with nohup and poll its log in later calls.» Maskinen er en
Ubuntu 24.04 med root, apt og åpent nett ut. `download.blender.org` nås derfra (387 MB på
under 3 sekunder), selv om den er sperret herfra.

**Skjermkort og priser** (`gpu_list_gpus`, kreditter per GPU-time):

| Kort | Pris | Merknad |
| --- | --- | --- |
| L40S | 71 | 46 GB minne, RT-kjerner. Brukt i prøvene |
| RTX PRO 6000 | 98 | RT-kjerner |
| H100 | 120 | uten RT-kjerner |
| H200 | 134 | uten RT-kjerner |
| B200 | 176 | uten RT-kjerner |
| B300 | 197 | uten RT-kjerner |

Fra `/gpu`: «H100, H200, B200 and B300 have no RT cores, so OptiX ray tracing is slower on
them than on L40S or RTX PRO 6000», og «a still or a short test renders fine on one L40S. Long
Cycles or Karma animations go faster on RTX PRO 6000 or on several GPUs, and Cycles uses every
GPU in the box». De dyrere kortene er altså ikke bedre for Cycles. Maskinen hadde 4 CPU-kjerner
og 331 til 902 GB minne. Inntil 8 leier kan gå samtidig.

**Betaling.** `gpu_rent`: «It bills credits by the second from when the box is ready (no
minimum) until gpu_rental_stop is called, credits run out, or it sits idle for
auto_pause_minutes (default 10).» Oppstartstiden faktureres ikke. Det stemte med målingene:
første leie var klar etter 3 min 30 s, og de 194,7 sekundene fra klar til stopp kostet
3,84 kreditter (71 / 3600 per sekund).

**Hvis leien glemmes.** Maskinen stopper av seg selv etter `auto_pause_minutes` uten arbeid
(5 til 1440, standard 10). Fra `/gpu`: «Idle means two checks in a row find the GPUs free and
nothing but system processes running, so a running install, script or app keeps the box up».
Med `auto_pause_minutes: null` gjelder: «the box bills until stopped, credits run out or
24 hours pass». En glemt L40S med `null` koster altså inntil 1704 kreditter. Oppsettet her
bruker alltid 5 minutter. Prøvd i leie 2: siste arbeid på maskinen var ferdig 21:58:40. Deretter
ble statusen bare lest. 22:05:16 sto den som `stopping`, og 22:05:20 var den `ended` med
`end_reason: idle`, uten noe kall til `gpu_rental_stop`. Det tok altså 6 min 40 s fra siste
arbeid, og ventetiden kostet 7,9 kreditter.

**Lagring.** `/workspace` følger kontoen og overlever at leien stoppes: «files there survive
gpu_rental_stop and show on their next box until they delete them». Alt annet forsvinner
(«/root, /tmp, /cache including HF_HOME, /models, /outputs, system paths»). Prøvd: Blender,
scenen og bildene fra første leie lå der i andre leie. Taket er 5 TiB.

**Filer inn og ut.** `media_upload` gir en opplastingsadresse på `upload.higgsfield.ai` og en
leseadresse på `d2ol7oe51mr4n9.cloudfront.net`, de to vertene som er åpne herfra. Det virker
begge veier:

- Herfra til maskinen: `media_upload`, PUT herfra, `media_confirm`, og maskinen henter filen
  med `curl` fra leseadressen. 232 MB gikk opp herfra på 41 sekunder og ned på maskinen på 10.
- Fra maskinen hit: maskinen gjør selv PUT til en opplastingsadresse den har fått på forhånd,
  og filen leses herfra på leseadressen. 164 MB gikk ut på noen sekunder og ned hit på 5.

Dette er annerledes enn i `FASE4.md`, der bildene gikk gjennom bildemodellene. Her er det
vanlige filer («general files»), og bare endelsen `.tar` er bekreftet å virke. En forespørsel
med `.blend`, `.bin`, `.tar.gz` og `.png` i samme kall ble avvist med «Invalid or blocked file
extension». Derfor pakkes alt i tar, og store pakker deles i flere tar-filer.

**Det som ikke kan brukes.** `gpu_job_quote` og `gpu_job_start` er merket «staff only for
now» og har bare faste maler, ikke Blender. `sandbox_exec` har ikke skjermkort. Leietypen
`blender_studio` har Blender ferdig installert med skrivebord i nettleseren. Den er ikke
prøvd, for en vanlig maskin (`compute`) med egen Blender trengte under ett minutt på oppsettet.

## Det som ble kjørt

Alt på L40S, ett kort, `auto_pause_minutes: 5`, Blender 5.3.1 fra den offisielle tarballen,
NVIDIA-driver 620.70.10.

**Leie 1** (`b0490ad6-77c8-4c0c-a4ff-2347bd0dccc7`), minste bevis:

| Steg | Tid |
| --- | --- |
| Fra `gpu_rent` til maskinen var klar | 3 min 30 s (ikke fakturert) |
| Hente pakken (232 MB, to filer samtidig) og kontrollere md5 | 10 s |
| Laste ned og pakke ut Blender, installere seks systembiblioteker | 40 s |
| Åpne scenen og rendre sju bilder | 56 s |
| Pakke bildene (32 MB) og sende dem ut | 5 s |
| Hente bildene hit | 3 s |

Stoppet med `gpu_rental_stop` 3 min 15 s etter at den var klar. Status etterpå:
`status: ended`, `end_reason: stopped`, `billing_settled: true`, 3,84 kreditter.

**Leie 2** (`df928ddc-36a0-447c-98ba-047c40e280d6`), kontroll av oppsettet: klar etter 10
sekunder. Blender lå på `/workspace` fra før, så oppsettet tok 7 sekunder. Den kjørte en
sammenligning med CUDA, tyngre innstillinger, en filmjobb som tidsgrensen skulle stoppe,
levering uten hjelp herfra og til slutt ventingen på at maskinen skulle stoppe av seg selv.

| Steg | Resultat |
| --- | --- |
| `/workspace` fra leie 1 | Blender, scenen og de sju bildene lå der |
| Ny jobbliste i en pakke uten scene (0,2 MB) | hentet og pakket ut over den gamle på under 1 s |
| De sju bildene fra leie 1 | hoppet over («fantes») |
| Tidsgrense 7 minutter på en jobbliste med 588 bilder | stoppet selv etter 314 s med kode 3: 28 rendret, 553 igjen |
| Levering | maskinen pakket 164 MB og sendte dem til plassen den hadde fått, 13 s etter at rendringen stoppet |
| Henting hit | 5 s, alle 28 bildene, uten at maskinen ble spurt |
| Ledig maskin | stoppet av seg selv etter 6 min 40 s, `end_reason: idle` |

Status etterpå: `status: ended`, `end_reason: idle`, `billing_settled: true`, 16,44 kreditter
for 13 min 53 s.

**Leie 3** (`72bc58c9-39f0-434f-b317-8864704ae966`), sluttkontroll av skriptene slik de ble
etter leie 2: leveringsadressene i pakken, og startkommandoen med ytre grense. Klar etter 11
sekunder. Startkommandoen ble sendt først 1 min 55 s senere. Den ventetiden var min, og den
ble fakturert.

| Steg | Resultat |
| --- | --- |
| Liten pakke uten scene (0,2 MB) med to nye jobber og én leveringsadresse | hentet, kontrollert og pakket ut på 1 s |
| Oppsett (Blender lå der, seks systembiblioteker installert på nytt) | 16 s |
| Fire nye bilder, de sju gamle hoppet over | 29 s, kode 0 |
| Levering til adressen som lå i pakken | 18 MB pakket og sendt på 3 s, `LEVERT=0` |
| Prosesser på maskinen da kjeden var ferdig | ingen. Vakten med den ytre grensen var borte |
| Henting hit | 1,7 s, de fire nye bildene |

Stoppet med `gpu_rental_stop` 10 sekunder etter at `FERDIG` kom. Status etterpå:
`status: ended`, `end_reason: stopped`, `billing_settled: true`, 3,52 kreditter for 2 min 58 s.

To ting kom fram i leie 3, og begge er rettet etterpå (se «Ikke prøvd»). `FERDIG` fra leie 2
lå igjen de første 20 sekundene, til den nye rendringen startet. Den som leste den da, ville
trodd at kjøringen var slutt. Og resultatfilen inneholdt det siste filmbildet fra leie 2 en
gang til. Det var likt det som var hentet før, så ingenting gikk tapt, men det viste at
merket for «sist pakket» ikke er nøyaktig på sekundet.

Etter de tre leiene viser `gpu_my` 0 av 8 leier i bruk. Saldoen var 1072,95 kreditter. Andre
deler av prosjektet brukte bildemodeller i samme tidsrom, så saldoen har falt mer enn de
23,80 som leiene kostet.

`/workspace/mcty-gpu` inneholder nå Blender 5.3.1 (1,2 GB) og prøvekjøringen `prove1` (scenen
og bildene), til sammen rundt 1,9 GB av 5 TiB. Blender kan ligge, da går neste oppsett på 7
til 16 sekunder. `prove1` kan slettes fra neste leie med `rm -rf /workspace/mcty-gpu/prove1`.

## Målte tider

L40S, Cycles med OptiX, støyfjerning med OpenImageDenoise, 8 sprett og 24
gjennomsiktige sprett som i fase B. «Adaptiv» er terskelen for adaptiv sampling.

| Bilde | Oppløsning | Stråler | Adaptiv | Tid |
| --- | --- | --- | --- | --- |
| Fra sjøsiden (første bilde, scenen lastes til kortet) | 1600 x 900 | 128 | 0,02 | 9,9 s |
| Fugleperspektiv | 1600 x 900 | 128 | 0,02 | 5,6 s |
| Fra vika | 1600 x 900 | 128 | 0,02 | 5,3 s |
| Fra sjøsiden, uten adaptiv sampling (første bilde) | 1600 x 900 | 1024 | av | 20,8 s |
| Fra sjøsiden i 4K | 3840 x 2160 | 512 | 0,01 | 44,8 s |
| 360 fra parkeringen | 4096 x 2048 | 128 | 0,02 | 13,4 s |
| 360 fra parkeringen i 8K | 8192 x 4096 | 256 | 0,01 | 80,3 s |
| Filmbilde | 1920 x 1080 | 128 | 0,02 | 5,1 til 5,5 s, snitt 5,2 (26 bilder) |
| Filmbilde | 1920 x 1080 | 256 | 0,01 | 8,8 til 8,9 s |

Mellom filmbildene går det i tillegg rundt 1,3 sekunder til kamerabytte, lagring og status.
23 bilder på rad tok 6,5 sekunder per bilde alt medregnet.

**OptiX mot CUDA** på de tre stillbildene: 9,9 / 5,6 / 5,3 s med OptiX og 9,2 / 8,9 / 9,0 s
med CUDA. Skriptet velger OptiX når det finnes.

At 1600 x 900 og 1920 x 1080 tar like lang tid, tyder på at en fast kostnad per bilde
(oppdatering av scenen med 28 000 objekter på fire CPU-kjerner, støyfjerning, lagring) veier
tyngre enn selve strålesporingen ved disse innstillingene. Flere stråler koster derfor lite:
1024 stråler uten adaptiv sampling tok 20,8 s, mot 9,9 s for 128 stråler med adaptiv sampling,
begge som første bilde i en kjøring.

## Anslag for hele jobben

Regnet fra målingene over på testscenen, med 71 kreditter per time og 6,5 sekunder per
filmbilde alt medregnet. Hovedscenen (grenen `claude/real-scene`) er ikke målt og kan være
tyngre, så dette er størrelsesorden og ikke et tilbud.

| Jobb | Innstilling | Tid på L40S | Kreditter |
| --- | --- | --- | --- |
| 11 stillbilder | 3840 x 2160, 512 stråler | rundt 9 min | rundt 10 |
| 11 360-bilder (åtte utsiktspunkter og tre ute) | 4096 x 2048, 128 stråler | rundt 3 min | rundt 4 |
| 11 360-bilder | 8192 x 4096, 256 stråler | rundt 15 min | rundt 18 |
| Film, 576 bilder | 1920 x 1080, 128 stråler | rundt 62 min | rundt 75 |
| Film, 576 bilder | 1920 x 1080, 256 stråler | rundt 100 min | rundt 115 |

Oppstart, opplasting og henting kommer i tillegg med noen få minutter per leie. På CPU-kjernene
her ville de samme jobbene tatt fra flere timer (360) til flere døgn (film).

## Anbefaling

- Rendre stillbilder, 360-bilder og film på én L40S med OptiX. De dyrere kortene mangler
  RT-kjerner og gir ikke mer for Cycles.
- Bruk gevinsten på kvalitet. 360-bilder i 8192 x 4096 med 256 stråler og film med 256 stråler
  koster til sammen rundt 135 kreditter på testscenen. Saldoen er over 1000.
- Mål hovedscenen før de store jobbene: én kjøring med `--prove`, så ett fullt bilde av hver
  type. Regn om anslagene med de tallene.
- Del filmen i biter på 45 til 60 minutter, etter hverandre eller i to leier side om side med
  hvert sitt navn. Hver bit har sin egen tidsgrense, og en avbrutt bit fortsetter der den slapp.
- Behold CPU-kjernene her til små prøver (`--prove`) og til å kontrollere jobblisten før leie.

## Oppsettet

Skriptene ligger i `docs/3d-geitevikja/tools/gpu/`. De som begynner med `boks_`, kjøres på
den leide maskinen og følger med i pakken. Resten kjøres herfra, fra repo-roten.

| Skript | Gjør |
| --- | --- |
| `pakk_scene.py` | Gjør lenkede data lokale, pakker alle teksturer inn i .blend-filen og kontrollerer at ingenting peker ut av filen. `--testscene` bygger testscenen fra fase B og skriver en jobbliste for den |
| `render_gpu.py` | Rendrer en jobbliste: stillbilder, 360-bilder og film i biter. Velger OptiX, så CUDA, ellers CPU. Hopper over bilder som finnes. Har tidsgrense |
| `jobber-eksempel.json` | Eksempel på jobbliste |
| `lag_pakke.sh` | Samler scene, jobbliste og skript i tar-filer på inntil 400 MB, med md5-manifest. Med `-` som scene lages en liten pakke med bare ny jobbliste og nye skript |
| `last_opp.sh` | Laster én fil opp herfra til en adresse fra `media_upload` |
| `lag_kommando.sh` | Skriver kommandoen som startes på maskinen med `gpu_rental_exec` |
| `boks_oppsett.sh` | Installerer Blender i `/workspace/mcty-gpu` (bare første gang) og systembibliotekene, og sjekker at Cycles ser kortet |
| `boks_kjor.sh` | Rendrer med tidsgrense, og leverer bildene etterpå |
| `boks_pakk.sh`, `boks_send.sh`, `boks_lever.sh` | Pakker bildene som ikke er sendt før, og sender dem til adressene som fulgte med pakken |
| `hent_resultat.sh` | Henter resultatfilene hit og pakker dem ut |

MCP-kallene (`media_upload`, `gpu_rent` og de andre) kan bare gjøres av agenten, ikke fra et
skript. Derfor er oppsettet en kjørebok med skript til alt imellom, og ikke én kommando.

### Jobblisten

```json
{
  "felles": {"px": [1600, 900], "straler": 128, "terskel": 0.02, "stoyfjerning": true, "format": "PNG"},
  "jobber": [
    {"navn": "fra-sjosiden", "type": "still",
     "kamera": {"pos": [-51.4, 5.4, 29.0], "ser_mot": [3.4, 0.6, 25.0], "bildevinkel_grader": 38}},
    {"navn": "pano-parkering", "type": "360", "px": [4096, 2048],
     "kamera": {"pos": [34.5, 31.7, 35.0], "retning_grader": 225}},
    {"navn": "film-del-1", "type": "film", "px": [1920, 1080], "bilder": [1, 144],
     "kamera": {"forste_bilde": 1, "per_bilde": [{"pos": [], "ser_mot": [], "bildevinkel_grader": 38}]}},
    {"navn": "film-fra-scenen", "type": "film", "bilder": [1, 576], "kamera": {"objekt": "kamera"}}
  ]
}
```

Posisjoner er i meter i scenens koordinater (x øst, y nord, z opp). `retning_grader` er
himmelretningen som havner midt i 360-bildet. En filmjobb har enten ett kameraoppsett per
bilde (`per_bilde`, slik `render_film.py` regner banen) eller et animert kamera som ligger i
scenen (`objekt`). Andre felt: `maks_sprett`, `gjennomsiktige_sprett`, `eksponering`,
`stoyfjerner`, `steg`, og `format` med `JPEG` og `kvalitet` for mindre filer. Bildene havner i
`ut/<navn>/<navn>.png` eller `ut/<navn>/<navn>_0001.png`, og `ut/tider.json` har tiden per bilde.

Film deles i biter ved å gi flere jobber med hvert sitt bildeintervall, eller ved å la
tidsgrensen stoppe kjøringen og starte den på nytt. Bilder som finnes, rendres ikke igjen.

### Kjørebok

1. **Pakk scenen.**
   `python3 docs/3d-geitevikja/tools/gpu/pakk_scene.py --inn <scene.blend> --ut <arbeid>/scene.blend`.
   Den avslutter med feil hvis noe fortsatt peker ut av filen. For testscenen:
   `--testscene --glb <mappe med hus.glb og omg.glb uten Draco> --ut ... --testjobber <arbeid>/jobber.json`.
2. **Skriv jobblisten** og prøv den lokalt i liten oppløsning:
   `python3 docs/3d-geitevikja/tools/gpu/render_gpu.py --scene <arbeid>/scene.blend --jobber <arbeid>/jobber.json --ut <arbeid>/prove --prove --enhet CPU`
   (under `flock /home/user/mcty-ressurser/render.lock` når det tar over to minutter).
3. **Bestill plasser til resultatet.** `media_upload` med `files`: så mange `.tar`-navn som
   resultatet trenger (én per 400 MB, og et par ekstra). Skriv `upload_url` for hver i en fil,
   én per linje, og noter `url` i samme rekkefølge. Adressene gjelder i 24 timer.
4. **Lag pakken.** `MCTY_SEND=<filen fra steg 3> docs/3d-geitevikja/tools/gpu/lag_pakke.sh <arbeid>/scene.blend <arbeid>/jobber.json <arbeid>/send`.
5. **Last opp pakken.** For hver `mcty-gpu-pakke-NN.tar`: `media_upload` med filnavnet,
   `last_opp.sh <fil> '<upload_url>'`, og `media_confirm` med `type: file` når svaret er 200.
6. **Lag startkommandoen.**
   `docs/3d-geitevikja/tools/gpu/lag_kommando.sh <arbeid>/send <navn> <minutter> <url> [<url> ...]`
   med leseadressene fra steg 5 i samme rekkefølge som filene. `<minutter>` er tidsgrensen.
7. **Sjekk før leie.** `gpu_my` (ingen leier som går fra før), `balance` og `gpu_list_gpus`.
8. **Lei.** `gpu_rent` med `gpu_type: L40S`, `gpu_count: 1`, `kind: compute`,
   `auto_pause_minutes: 5`, `max_credits_per_hour: 71` og en ny `idempotency_key`. Bruk aldri
   `auto_pause_minutes: null`.
9. **Vent** med `gpu_rental` til `status` er `working` (10 sekunder til 3,5 minutter i prøvene).
10. **Start.** `gpu_rental_exec` med kommandoen fra steg 6. Den svarer «startet» med en gang.
    Alt videre går i bakgrunnen på maskinen.
11. **Følg med** med `gpu_rental_exec`:
    `cd /workspace/mcty-gpu; tail -5 hent-<navn>.log; grep -a "mcty\]" <navn>/kjor.log | tail -5; cat <navn>/ut/status.json; cat <navn>/FERDIG`.
    `FERDIG` kommer når rendringen er slutt og bildene er sendt. `KODE=0` er alt ferdig,
    `KODE=3` er stoppet av tidsgrensen med bilder igjen, `KODE=124` er et bilde som hang og
    ble stoppet, `LEVERT=0` er alt sendt. `KODE=hent-N` betyr at hentingen eller oppsettet
    feilet (les `hent-<navn>.log`), og `KODE=grense` at den ytre grensen slo til.
12. **Stopp.** `gpu_rental_stop` straks `FERDIG` finnes. Bekreft med `gpu_rental` at `status`
    er `ended`, og med `gpu_my` at ingen leier går.
13. **Hent.** `media_confirm` for plassene som ble brukt (`<navn>/resultat/sendt.txt` på
    maskinen har én linje per sendt fil, med linjenummeret i adressefilen), og
    `docs/3d-geitevikja/tools/gpu/hent_resultat.sh <mappe> <url> [<url> ...]` med leseadressene
    fra steg 3. Adresser som ikke ble brukt, hoppes over. Leseadressen virker også uten
    `media_confirm`.
14. **Neste runde med samme scene** (360-bildene etter stillbildene, neste filmbit):
    `lag_pakke.sh - <ny jobber.json> <arbeid>/send2` gir en pakke på noen hundre kB uten scenen.
    Bruk samme `<navn>` i steg 6. Scenen og bildene som er ferdige, ligger på `/workspace`.

Går noe galt underveis: kall `gpu_rental_stop` først, og finn feilen etterpå. Bildene som er
ferdige, ligger på `/workspace` og kan sendes ut fra en ny leie med `bash boks_lever.sh`.

## Tidsgrensen

Leien stoppes i fem lag, og hvert lag virker uten de andre:

1. `render_gpu.py --tidsgrense-min` begynner ikke på et nytt bilde når tida ikke rekker, og
   avslutter med kode 3. Prøvd på leid maskin: med grense på 7 minutter stoppet den etter
   314 sekunder, med 28 bilder rendret, 7 hoppet over og 553 igjen.
2. `timeout` i `boks_kjor.sh` dreper Blender hvis ett bilde henger forbi grensen. Ikke utløst
   på leid maskin. Prøvd lokalt med en stedfortreder for Blender som hang: stoppet etter 60
   sekunder med kode 124, og bildene som fantes, ble pakket likevel.
3. Startkommandoen fra `lag_kommando.sh` kjører hele kjeden (henting, oppsett, rendring,
   levering) i sin egen sesjon med en ytre grense på tidsgrensen pluss 25 minutter. Når kjeden
   er ferdig, eller når grensen er nådd, stoppes alt som er igjen i sesjonen. Prøvd på leid
   maskin i leie 3 for en kjede som ble ferdig: ingen prosesser sto igjen. At grensen stopper
   en kjede som henger, er bare prøvd lokalt.
4. Når ingenting kjører, stopper `auto_pause_minutes` leien uten at noen gjør noe. Prøvd på
   leid maskin: `end_reason: idle` etter 6 min 40 s.
5. Agenten kaller `gpu_rental_stop` så snart `FERDIG` finnes, og bekrefter statusen.

En leie som startes med kjøreboka, varer altså ikke lenger enn tidsgrensen pluss 25 minutter
pluss ventetiden før maskinen regnes som ledig, også om agenten faller ut rett etter start.
Med 60 minutters tidsgrense er det i verste fall rundt 110 kreditter på en L40S.

Bildene sendes ut av maskinen selv før lag 4 slår inn, og de ligger i tillegg på `/workspace`.
Ingenting går tapt om agenten faller ut underveis.

## Risiko

- **Leseadressen er åpen.** Den som har adressen til en opplastet fil, kan hente den uten
  innlogging, og `media_upload` kaller den «a permanent URL». Jeg fant ikke noe verktøy for å
  slette filene. Adressene er lange og tilfeldige, men legg ikke noe der som ikke tåler det.
  Scenen inneholder husmodellen og terrenget, ingen personopplysninger.
- **Hovedscenen er ikke målt.** Tidene gjelder testscenen. Kjør jobblisten med `--prove` på
  maskinen først (`MCTY_ARG="--prove"` i steg 6), og regn om før filmen startes.
- **Film er ikke vurdert som film.** 26 filmbilder er rendret og sett enkeltvis. Om
  støyfjerningen gir flimmer mellom bildene ved 128 stråler, er ikke undersøkt. 256 stråler
  koster lite ekstra.
- **Mengden data.** 576 PNG-bilder i 1920 x 1080 er rundt 2,2 GB, altså seks resultatfiler.
  `"format": "JPEG"` gir langt mindre filer.
- **Blender-versjonen.** Scenen lagres i 5.3.1 her, og maskinen installerer 5.3.1
  (`BLENDER_VERSJON` i `boks_oppsett.sh`). En eldre Blender kan ikke åpne filen.
- **Oppstartstiden varierer.** 3 min 30 s, 10 s og 11 s i de tre prøvene. Den faktureres ikke.
- **90 sekunder per kommando.** Alt som tar lengre tid, må gå i bakgrunnen med `nohup`, slik
  skriptene gjør.
- **Systempakkene forsvinner** når leien stoppes. `boks_oppsett.sh` installerer dem på nytt
  hver gang (7 til 16 sekunder).
- **Et bilde kan komme i to resultatfiler.** `boks_pakk.sh` tar med alt som er nyere enn
  forrige pakking, med ti sekunders margin, så de siste bildene kan bli sendt en gang til.
  `hent_resultat.sh` pakker ut i samme mappe, og like filer legger seg oppå hverandre.
- **Kredittene er felles.** Bildemodellene som andre deler av prosjektet bruker, trekker fra
  samme saldo. Saldoen var 1172,75 før første leie.
- **Samme mappe fra to leier.** `/workspace` deles av alle leier på kontoen. To leier som
  skriver til samme `<navn>` samtidig, overskriver hverandre. Bruk ulike navn for parallelle
  kjøringer.

## Ikke prøvd

- RTX PRO 6000 og flere kort i samme maskin. Med den faste kostnaden per bilde er det ikke
  sikkert at flere kort hjelper. To leier ved siden av hverandre med hver sin filmbit er en
  enklere måte å halvere tiden på.
- Leietypen `blender_studio`.
- Opplasting av enkeltfiler over 210 MB herfra. Pakken deles ved 400 MB.
- Fire små rettelser som ble gjort etter leie 3, er prøvd lokalt mot en kopi av mappene og ikke
  på en leid maskin. Startkommandoen fjerner en gammel `FERDIG` før noe annet. Feiler hentingen
  eller oppsettet, skrives `FERDIG` med `KODE=hent-N`. Slår den ytre grensen til, skrives
  `KODE=grense`. Og `boks_pakk.sh` setter merket for «sist pakket» før den lager lista, ti
  sekunder tilbake i tid, så et bilde som blir ferdig mens det pakkes, kommer med neste gang.
  Lokalt ga fem prøver av startkommandoen riktig `FERDIG` og ingen prosesser igjen, og et bilde
  som ble ferdig under pakkingen, kom med i neste pakke.
- At den ytre grensen stopper en kjede som henger, og at `timeout` stopper en Blender som
  henger, er prøvd lokalt og ikke utløst på leid maskin.
- Hele filmen og alle 360-bildene. Det avgjøres når hovedscenen er ferdig.

## Hvis Higgsfield ikke kan brukes

Skriptene er ikke bundet til Higgsfield. `boks_*.sh` og `render_gpu.py` kjører på en hvilken
som helst Linux-maskin med NVIDIA-kort. Det som må byttes, er filflyten og selve leien. Andre
tjenester med leie per time (for eksempel RunPod, Lambda eller Vast.ai) krever at eieren åpner
verten i nettverksinnstillingene for dette miljøet og legger inn en nøkkel. Det er ikke gjort.

## Kontrollbilder

I `kontroll/`:

- `faseC-sammenligning-cpu-gpu-fra-sjosiden.jpg`: samme scene og innstillinger, CPU her
  (475 s) til venstre og L40S (9,9 s) til høyre
- `faseC-gpu-fra-sjosiden.jpg`: GPU-bildet i full størrelse
- `faseC-gpu-360-parkering.jpg`: 360-bildet i 8192 x 4096, nedskalert
- `faseC-gpu-filmbilde-288.jpg`: filmbilde 288 med 256 stråler, nedskalert
