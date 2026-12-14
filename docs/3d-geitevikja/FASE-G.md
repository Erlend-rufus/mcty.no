# Fase G: omgivelser etter fotoreferanse

Gren: `claude/g-omgivelser`, fra `main`. Omgivelsene i renderscenen og i 3D-visningen er lagt
nærmere det som står på stedet, og alt som er rendret ute, er rendret på nytt.

## Fotoreferansen

Eieren har lagt bilder fra Google Street View og Google 3D (mai 2026) i
`/home/user/mcty-ressurser/referanse/google-2026-05/`. De er brukt som faktareferanse og ikke til
noe annet: de ligger ikke i git, de er ikke brukt som tekstur, og ingenting er tegnet av eller
projisert fra dem. Det som er hentet ut, er fire observasjoner:

1. Bakken er frodig gress og eng, med mange løvtrær blandet med furu og noe gran. Lite lyng.
2. Berget er grå gneis med rosa og lyse årer, med kantete, sprengte flater, lav og mose.
3. Nabobyggene er hvite rekkehus med enkelte mørkegrå fasader og mørke tak, ett rødt hus med
   mørkt saltak og ett hvitt hus med mørkt tak.
4. Sjøen er rolig, og åsene rundt vika har spredt bebyggelse.

Alt annet er som i fase F: trærnes plassering, høyde og kronebredde, terrenget, strandlinjen og
nabobyggenes geometri er fra Kartverkets høydedata, og husene er fra arkitektens tegninger.

## Scenen

Ny scenefil: `/home/user/mcty-ressurser/scene/geitevikja-v7.blend` (346 MB). Eldre scenefiler er
ikke endret. Den er bygget slik, fra repo-roten:

    python3 docs/3d-geitevikja/tools/scene/interior_f.py \
      --inn /home/user/mcty-ressurser/scene/geitevikja-v6-kamera.blend --ut <midlertidig>.blend
    python3 docs/3d-geitevikja/tools/scene/omgivelser_g.py \
      --inn <midlertidig>.blend --ut /home/user/mcty-ressurser/scene/geitevikja-v7.blend

Første trinn setter møblene fra fase F inn i scenen med utekameraene, for utebildene ser inn
gjennom vinduene. Andre trinn er nytt (`tools/scene/omgivelser_g.py`, rundt 45 s) og nekter å
skrive over en fil som finnes. Loggen ligger ved siden av scenen (`geitevikja-v7.json`).

### Bakkedekke

`terreng.lag_kart()` flytter 72 % av lyngvekten til gress der hellingen er under 16 grader, og
ingenting over 30 grader (`ENG_AV_LYNG`). Berg og mose er ikke rørt. Andeler i det målte feltet:

| | Fase F | Fase G |
|---|---|---|
| Berg | 0,347 | 0,347 |
| Lyng | 0,369 | 0,131 |
| Gress | 0,169 | 0,406 |
| Mose | 0,115 | 0,115 |

Gressmaterialet og gresstuene er grønnere og mindre visne. Bunnvegetasjonen er strødd på nytt med
de nye vektene (tetthet for gress 24, lyng på gress ned til 0,03).

### Berg

`terreng.mat_terreng()`: lysheten er senket fra 1,2 til 0,54 (`BERG_LYSHET`), blokkene i berget
har fått ulik tone og skarpere kanter, det er lagt inn smale rosa årer og lyse årer som bånd av
strukket støy, brede rosa soner, mer mørk lav og mose på flatt berg. Alt er laget med støy i
materialet. Fjernterrenget har fått samme grå tone og grønnere bakke.

### Trær

Hvert tre står der det ble målt, med målt høyde. `omgivelser_g.py` kontrollerer dette etter
byttet og stopper hvis en posisjon eller høyde er endret. 246 av 929 trær har byttet treslag:

| | Fase F | Fase G |
|---|---|---|
| Bjørk | 266 | 511 |
| Furu | 541 | 295 |
| Gran | 121 | 121 |

Regelen står i `vegetasjon.velg_art()`: trær som formen ikke peker ut som gran, og som er lavere
enn 17 m, blir bjørk med andel 0,52 (`LOV_ANDEL`, `LOV_MAKS_M`). Kratt: bjørk 175 til 460, einer
349 til 154, furu 147 til 105.

Biblioteket har bare bjørk som løvtre. Or, rogn og tuja finnes ikke som modeller, så alle løvtrær
er bjørk.

### Nabobygg

Geometrien er uendret. `tools/bygg_nabobygg.py` har ny palett og ny regel for veggfarge:

| Farge | sRGB | Antall deler |
|---|---|---|
| Hvit | `#E2E0D8` | 17 |
| Mørk grå | `#4F5256` | 12 |
| Grå | `#8E8F8B` | 9 |
| Brukket hvit | `#D5D1C5` | 7 |
| Brun beis | `#5C4838` | 4 |
| Lys grå | `#B5B4AD` | 2 |
| Rød | `#8C302B` | 1 |

Bygg med flatt tak eller pulttak, og bygg som Matrikkelen har som rekkehus, er hvite, og hver
tredje gruppe er mørk grå. Resten går på omgang gjennom de andre fargene. Fem deler har fast
farge (`FAST_FARGE`): N18 rød, N19 og N19b hvit, N22 hvit og N21 mørk grå. Takene er mørk grå
(`#3A3E43`).

**Avvik fra oppdraget.** Oppdraget antok at den store blokken nord for tomta er en industrihall i
mørk grå. Matrikkelen har N21 og N22 som bygningstype 131 (rekkehus), og volumet har pulttak og
gesims på 7 til 8 m, som de hvite rekkehusene i fotoreferansen. Blokken er derfor hvit (N22) med
mørk grå ende (N21). Skal den være mørk grå, er det én linje i `FAST_FARGE`, fulgt av
`bygg_nabobygg.py` og ny rendering.

Hvilket av byggene som er det røde, er ikke avklart. N18 er valgt fordi det har saltak og ligger
rett nedenfor tomta. Brune trerekkverk er ikke modellert.

### Bebyggelse på åsene

110 små hus er satt ut på åsene utenfor det målte feltet (samlingen `fjernhus`, fast frø). De er
illustrasjon og ikke målt, og er merket slik i scenen (`mcty_illustrasjon`) og i sidetekstene.

## Kameraer

`data/geitevikja.modell.json`: bare `fra-vika` er endret. De andre kameraene og filmbanen er som
i fase F.

| | Fase F | Fase G |
|---|---|---|
| Retning fra tomta | 255° | 270° |
| Avstand | 160 m | 220 m |
| Kote | 20 | 60 |
| Sikte mot kote | 6 | 11 |
| Bildevinkel | 23° | 24° |

Det gamle ståstedet sto lavt, og målte bartrær i skråningen skjulte det øvre huset og det meste av
det nedre. Ti kandidater ble rendret i lav oppløsning. Det valgte står høyere og rett vest, viser
begge husene uten trær foran, og har strandlinjen og sjøen nederst til høyre. Bildet viser også de
nærmeste nabobyggene.

## Rendering

Rendret på leid L40S hos Higgsfield etter kjøreboka i `FASE-C-gpu.md`, med pakken fra
`tools/scene/gpuE/lag_pakke_e.sh`. Ingen KI-bildemodell er brukt.

| Jobb | Oppløsning | Stråler | Tid |
|---|---|---|---|
| Åtte stillbilder (seks utekameraer, to planbilder) | 3840 x 2160 | 320 | 104 til 174 s per bilde |
| Film, 576 bilder | 1920 x 1080 | 128 | median 18,6 s per bilde per prosess, to prosesser samtidig, 5743 s til sammen |
| Sju 360-bilder (ute-tomta, ute-sjo, ute-fugl, fire terrasser) | 8448 x 4096 | 256, terskel 0,02 | 144 til 158 s alene, 486 og 490 s for de to som delte kortet med filmen |

Én leie, `084be520-7010-4001-b867-97a4291f85b6`, fra 21.16 til 23.43 UTC 13. desember 2026
(2 timer 26 minutter). Kostnad 172,94 kreditter (saldo 563,16 før, 390,22 etter). Leien er
stoppet, og `gpu_my` viser ingen aktive maskiner.

To feil underveis kostet tid på leien, anslagsvis 25 minutter:

- Filmlinja i `jobber.txt` manglet argumenter og startet med 320 stråler (46 s per bilde).
  Kjøringen ble stoppet etter om lag 15 minutter og startet på nytt med
  `--fra 1 --til 576 --px 1920x1080 --kvalitet full --straler 128 --minst 128 --sprett ute --format JPEG`,
  det samme som i fase F.
- 360-jobbene gikk først med 128 stråler, som er standard for `gpu`. De ble rendret på nytt med
  `--straler 256 --terskel 0.02` (ute-tomta også med `--dicing-gulv 2`), som i fase D.
  Bildene på siden er fra 256-runden.

Flimmerkontroll på filmen (`etterarbeid_e.py flimmer`): 574 bildepar, median rest 0,595 prosent,
største 0,866 prosent (bilde 284).

## Filer til nettsiden

Samme filnavn og formater som før. Størrelse i byte, før (main) og etter.

| Fil | Før | Etter |
|---|---|---|
| `assets/3d/stills/fra-sjosiden.jpg` | 301 778 | 319 323 |
| `assets/3d/stills/fra-plataet.jpg` | 277 280 | 290 709 |
| `assets/3d/stills/fra-sor.jpg` | 290 744 | 295 987 |
| `assets/3d/stills/fra-parkeringen.jpg` | 318 346 | 320 255 |
| `assets/3d/stills/fugleperspektiv.jpg` | 324 350 | 310 170 |
| `assets/3d/stills/fra-vika.jpg` | 314 581 | 328 060 |
| `assets/3d/stills/plan-1-etasje.jpg` | 315 254 | 320 570 |
| `assets/3d/stills/plan-2-etasje.jpg` | 306 820 | 326 102 |
| `assets/3d/geitevikja-poster.jpg` | 200 548 | 198 245 |
| `assets/3d/film/geitevikja-poster.jpg` | 197 562 | 193 229 |
| `assets/3d/film/geitevikja-av1.mp4` (AV1, 1280 x 720) | 942 760 | 941 374 |
| `assets/3d/film/geitevikja.mp4` (H.264, 960 x 540) | 990 122 | 990 918 |
| `assets/3d/film/geitevikja-1080.mp4` | 7 265 593 | 7 256 307 |
| `assets/3d/film/geitevikja-1080-av1.mp4` | 5 379 597 | 5 486 666 |
| `assets/3d/geitevikja-hd.mp4` | 23 938 467 | 23 905 324 |
| `assets/3d/geitevikja-nabobygg.glb` | 24 092 | 24 032 |
| `assets/3d/geitevikja-traer.json` | 83 443 | 83 413 |

360-bildene (`assets/3d/360/`), 4096-versjonen i byte og flisene i detaljnivået til sammen:

| Punkt | 4096 før | 4096 etter | Fliser etter |
|---|---|---|---|
| ute-tomta | 931 960 | 940 140 | 2 897 kB |
| ute-sjo | 943 768 | 949 590 | 2 278 kB |
| ute-fugl | 905 256 | 878 486 | 2 225 kB |
| hus-nedre-a-terrasse | 730 412 | 768 264 | 1 984 kB |
| hus-nedre-b-terrasse | 795 496 | 842 636 | 2 205 kB |
| hus-ovre-a-terrasse | 719 890 | 738 160 | 1 922 kB |
| hus-ovre-b-terrasse | 682 290 | 691 928 | 1 822 kB |

Mappa er 29 MB (28 MB før). `360.json` har fortsatt 11 punkter. De fire stuepunktene er ikke
rendret på nytt og er uendret. Ingen fil i git er over 1 MB bortsett fra de tre avtalte
filmfilene (`geitevikja-1080.mp4`, `geitevikja-1080-av1.mp4`, `geitevikja-hd.mp4`).

## 3D-visningen i nettleseren

- `assets/3d/geitevikja-nabobygg.glb`: nye veggfarger og mørkere tak, 24,0 kB (24,1 kB før).
- `assets/3d/geitevikja-traer.json`: treslag fra v7 (`tools/eksporter_treslag.py`, så
  `tools/bygg_web_traer.py`). 83,4 kB, 32,5 kB med gzip.
- `assets/3d/viser-lys.js`: bakken tegnes med mer gress og mindre lyng (`HEI.eng`), gresset er
  grønnere og mindre vissent, og berget har fått kjøligere tone med rosa årer fra støy i
  skyggeleggeren. Ingen nye filer hentes.

Vekten er kontrollert av `test_sol_utsikt.js` mot takene i `FASE-C-web.md` (1 500 kB før bruk,
5 000 kB med alle detaljer). Kontrollark: `kontroll/faseG-viser-1.jpg` og `-2.jpg`.

## Tekster

`prosjekter/geitevikja/index.html` og `tools/lag_sider.py` (og dermed `bolig/` og `grunneier/`):

- «Antatt» er delt i to. Antatt: materialer og farger på husene, treslaget til hvert enkelt tre,
  hvor gress, lyng og einer står, og nabobyggenes vinduer. Hentet fra fotoreferanse:
  vegetasjonstype, bergtype og nabobyggenes farger, observert i Google Street View i mai 2026,
  ikke kopiert, og fargen på hvert enkelt nabobygg er ikke kontrollert.
- Småhusene på åsene utenfor det målte området er oppgitt som illustrasjon.
- Alt-tekster for `fra-sjosiden`, `fra-sor`, `fra-parkeringen`, `fugleperspektiv`, `fra-vika`,
  `plan-1-etasje` og `plan-2-etasje` er rettet. Bildeteksten til `fra-vika` sier 220 meter unna
  og 60 meter over sjøen.
- `robots.txt`, `netlify.toml`, skjemaattributtene og `viser.vis_areal` er ikke rørt.

## Kontroll

| Fil | Viser |
|---|---|
| `kontroll/faseG-for-etter-<id>.jpg` | Hvert stillbilde og førstebildet før og etter (ni ark) |
| `kontroll/faseG-viser-1.jpg`, `-2.jpg` | 3D-visningen i nettleseren før og etter |
| `kontroll/faseG-film.jpg` | Bilder fra filmen før og etter |
| `kontroll/faseG-360-<punkt>.jpg` | Hele kula før og etter for ute-tomta, ute-sjo, ute-fugl, hus-nedre-a-terrasse og hus-ovre-b-terrasse |

Arkene lages med `etterarbeid_e.py kontroll --fase G --for-tekst ...` (nye valg i denne fasen).
Alle er under 400 kB og merket «Illustrasjon».

## Tester

Kjørt på ferdig tilstand 14. desember 2026 mot `python3 -m http.server` fra repo-rota.

| Test | Resultat |
|---|---|
| `test_kommentar.js` | 0 feil av 38 |
| `test_ar.js` | Alt OK |
| `test_sol_utsikt.js` | Alt stemmer (vektbudsjettene i `FASE-C-web.md` holdes) |
| `test_360.js` | Alt i orden |
| `test_film.js` | Alt bestått |
| `test_sol.mjs` | 70128 timer kontrollert, 0 avvik |

## Svakt eller ikke testet

- **Nabobyggenes farger er lagt etter inntrykket fra fotoreferansen, ikke bygg for bygg.**
  Bare noen få bygg har fast farge. Hvilket hus som er det røde (lagt på N18) er ikke
  fastslått, og fordelingen ellers er trukket fra paletten.
- **N21 og N22 er ikke gjort til mørk grå industrihall.** Matrikkelen fører dem som rekkehus
  (bygningstype 131), så de er hvite med mørk grå endefasade. Hvis eieren vet at det er en
  hall, er det én linje i `FAST_FARGE` i `bygg_nabobygg.py`.
- **Bare bjørk som løvtre.** Or, rogn og tuja finnes ikke som egne modeller. Løvtrærne er
  bjørk i ulike størrelser. Treslaget til hvert enkelt tre er fortsatt antatt.
- **Brune trerekkverk på nabobyggene er ikke modellert.** Nabobyggene er fortsatt enkle volumer.
- **Småhusene på åsene over vika er illustrasjon**, plassert etter en fast tilfeldig fordeling
  utenfor det målte området. Det står i teksten på siden.
- **Fra vest (fra-vika) viser nå nabobyggene tydelig**, og sjøen er bare en stripe nede til
  høyre. Husene er større og det øvre huset er synlig, men bildet er mer et oversiktsbilde enn
  et bilde fra vika.
- **Planbildene viser nå møbler.** Taklamper henger fritt der taket er skåret bort, og sengene
  ser flate ut ovenfra.
- **Berget kan se nokså rosa ut i lav sol.** Fargen er ikke målt mot en prøve.
- **3D-visningen i nettleseren:** gresset er en jevn grønnfarge uten struktur, og berget er
  lite endret der. Det er ikke lagt inn nye teksturer, for å holde vektbudsjettet.
- **Filmen er kontrollert med flimmermåling og enkeltbilder, ikke sett som avspilling av et
  menneske.**
- **Stuepunktene i 360 er ikke rendret på nytt.** Utsikten gjennom vinduene der viser den
  gamle vegetasjonen.
- `geitevikja-v7.json` peker i feltet `inn` på en midlertidig fil som er slettet. Oppskriften
  for å bygge scenen på nytt står under «Scenen» over.
- Advarselen «ikke selvstendig» fra `pakk_scene.py` er den kjente og ufarlige fra fase E.
