# Fase C: nabobygg med målt fotavtrykk og takform

Status: klar for gjennomgang. Ikke godkjent av MCTY.

Nabobyggene rundt tomta var grå klosser med flatt tak på medianhøyde. Nå bygges de fra
de samme laserdataene, men med målt takomriss, målt gesims- og mønehøyde og målt takform.
Det som ikke kan måles i en høydemodell (veggfarge, vinduer, takutstikk), er holdt nøytralt
og merket som illustrasjon.

`viser.js`, nettsidene og `geitevikja-omgivelser.glb` er ikke endret. Den nye filen kobles
inn av web-agenten og hovedscene-agenten, se «For dem som kobler inn filen».

## Resultat

| | |
|---|---|
| Byggkandidater fra fase 7 | 45 grupper, 6 498 m² (samme tall som `omgivelser-volumer.json`) |
| Takkropper etter deling | 56 |
| Bygg som vises | 50, pluss 2 fløyer. Til sammen 52 bygningsdeler i 40 grupper |
| Takform, bygg | 23 saltak, 13 flatt, 9 valmtak, 5 pulttak |
| Takform, fløyer | 1 saltak, 1 pulttak |
| Restavvik, uten de 10 prosent dårligste rutene | median 0,05 m, 90-prosentil 0,13 m, størst 0,34 m |
| Restavvik, alle ruter | median 0,15 m, størst 0,79 m |
| Deler med restavvik innen 0,10 m | 41 av 52 |
| Sikkerhet | 34 høy, 11 middels, 7 lav |
| Kandidater som ikke vises | 11 (se «Utvalg») |
| `assets/3d/geitevikja-nabobygg.glb` | 28,9 kB med Draco. Målet var under 150 kB |
| `/home/user/mcty-ressurser/nabobygg/nabobygg.glb` | 852 kB, uten Draco, én node per bygningsdel. `nabobygg.blend` er 258 kB |
| `data/nabobygg.json` | 107 kB |
| Kjøretid | ca. 16 s for analyse, geometri og kontrollbilder |

Restavviket er kvadratisk middel av overflatemodellen minus den tilpassede takflaten, i
rutene som ligger minst 0,7 m innenfor takkanten.

## Kilder

| Hva | Kilde | Bruk |
|---|---|---|
| Overflatemodell og terrengmodell, 1 m | Kartverket, Nasjonal høydemodell, via `wcs.geonorge.no`. CC BY 4.0. Samme filer som i fase 7 (`data/omgivelser-dom.png`, `-dtm.png`) | Takomriss, høyder og takform |
| Bygningspunkt | Kartverket, Matrikkelen - Bygningspunkt (WFS), via `wcs.geonorge.no/skwms1/wfs.matrikkelen-bygningspunkt` | Uavhengig kontroll, og bygningstype |
| Adressepunkter | Kartverkets adresse-API, `ws.geonorge.no/adresser/v1` | Uavhengig kontroll, som i fase 7 |
| Trær | `data/traer.json` (fase A) | Kontroll: ingen trær i byggene |

### Fotavtrykk fra kartdata: undersøkt, finnes ikke på de åpne vertene

- `wcs.geonorge.no/skwms1/wfs.fkb-bygning` svarer «UKJENT APPLIKASJON». FKB-Bygning er
  ikke åpent tilgjengelig herfra.
- `wfs.inspire-bu-core2d_limited` har bygningsflater, men er et begrenset testdatasett.
  Dekningen starter ved 9,7 grader øst, og en forespørsel for området rundt tomta
  (5,12 grader øst) gir 0 objekter.
- `wfs.matrikkelen-bygningspunkt` svarer og gir ett punkt per bygning med bygningstype og
  status, men ingen flate.

Fotavtrykkene er derfor ryddet opp fra rutenettet (rettvinklet regularisering), og
bygningspunktene er brukt som kontroll. Bare posisjon, bygningstype og status er lagret
i `data/nabobygg-bygningspunkt.json` (75 punkter i og like utenfor utsnittet).
Lisensen for Matrikkelen - Bygningspunkt er ikke kontrollert her. Tjenesten er åpen uten
innlogging. Bekreft vilkårene før bygningstypen brukes til noe som vises utad.

## Slik kjøres det

```
pip install numpy scipy shapely mapbox_earcut matplotlib pillow pymupdf
cd docs/3d-geitevikja/tools
python3 bygg_nabobygg.py ../../../data/geitevikja.modell.json --data ../data \
    -o /tmp/nabobygg.glb --full /home/user/mcty-ressurser/nabobygg/nabobygg.glb \
    --kart ../kontroll/faseC-nabobygg-ovenfra.jpg \
    --detaljer ../kontroll/faseC-nabobygg-restavvik.jpg \
    --perspektiv ../kontroll/faseC-nabobygg-perspektiv.jpg --adresser
npx @gltf-transform/cli@4.5.1 draco --quantize-position 16 /tmp/nabobygg.glb \
    ../../../assets/3d/geitevikja-nabobygg.glb
```

`--hent` henter bygningspunktene på nytt. Uten flagget leses den lagrede filen, så
kjøringen trenger ikke nett. `--adresser` trenger nett. To kjøringer etter hverandre gir
bytelike GLB-filer.

Skriptet stopper med feilmelding hvis antall byggkandidater eller arealet avviker fra
`omgivelser-volumer.json`. Da har skillet mellom bygg og vegetasjon endret seg i fase 7
eller fase A, og resultatet må ses over på nytt.

## Metode

1. **Byggkandidater.** Samme skille som i fase 7 og fase A: flater som er plane i
   overflatemodellen og ligger minst 2 m over terrenget (`finn_traer.klassifiser`).
2. **Takplan.** Innenfor hver kandidat deles takflaten i plan med regionvekst. Veksten
   starter der 3 x 3 ruter er plane, og en rute tas med hvis den ligger innen 0,20 m fra
   planet. Planet regnes på nytt med minste kvadrater etter hvert som regionen vokser.
   Plan brattere enn 50 grader eller lavere enn 1,8 m over terrenget forkastes.
3. **Takkropper.** To naboplan hører sammen hvis de er samme plan (hvert plan forklarer
   den andres ruter innen 0,15 m), eller hvis de møtes i en møne eller et grat (planene
   krysser hverandre i skjøten, og begge faller bort fra den). Flater på ulike nivåer
   blir egne takkropper. Slik deles bygg som var vokst sammen i rutenettet: 45 grupper ble
   til 56 takkropper. Tak med møner i to retninger (vinkelhus) deles i én kropp per møne.
4. **Retning.** Veggretningen tas fra takfallet (snittet av fallretningene, regnet
   modulo 90 grader). Flate tak har ikke noe fall. De får retningen til det minste
   omskrevne rektangelet, eller naboens retning hvis den passer nesten like godt.
5. **Fotavtrykk.** I takets egen retning legges det rektangelet som dekker flest takruter
   og færrest tomme ruter (0,5 m maskevidde). Deretter legges fløyer til som egne
   rektangler hvis de øker arealet med minst 8 m² og 8 prosent. Tak som ligger i ett
   plan (flatt tak eller pulttak), får fløyer og innhukk slått sammen til ett rettvinklet
   polygon. Til slutt flyttes hver kant dit overflatemodellen går fra tak til bakke:
   en rute regnes som tak hvis den ligger nærmere taket enn terrenget.
6. **Takform.** Fire former tilpasses rutene innenfor fotavtrykket med robust minste
   kvadraters metode: flatt tak (1 parameter), pulttak (2 eller 3), saltak (4: mønehøyde,
   møneposisjon og to fall) og valmtak (saltak pluss ett eller to valmplan). Mønet kan
   ligge langs begge veggretninger. Den enkleste formen velges hvis restavviket er
   høyst 1,3 ganger det laveste pluss 0,03 m, og aldri mer enn 0,06 m over det laveste.
   Deler smalere enn 4 m får bare flatt tak eller pulttak. Er restavviket over 0,40 m
   for alle former, regnes takformen som uavklart. Det skjedde ikke i dette utsnittet.
7. **Høyder.** Gesims er takflaten ved laveste takkant. Møne er høyeste punkt på
   takflaten. Høydene over terreng regnes fra snittet av terrenget langs veggene.
8. **Geometri.** Takflaten er det laveste av de tilpassede planene, delt i ett polygon
   per plan. Taket har 0,25 m tykkelse, så takkanten gir et tydelig skille mot veggen.
   Veggene står 0,30 m innenfor takkanten og går fra 0,5 m under laveste terrengpunkt opp
   til undersiden av taket, også i gavlene. Der to deler står inntil hverandre, føres
   den laveste inn under den høyeste, så det ikke står en åpen spalte mellom veggene.
   Det målte omrisset i datafilen endres ikke av dette.

### Utvalg

63 deler ble tilpasset. 52 vises. De 11 andre står i `nabobygg.json` under `utelatt`
med grunn, og er tegnet med stiplet strek i kontrollbildet ovenfra.

| Grunn | Antall |
|---|---|
| Usikker fløy: færre enn 16 ruter eller restavvik over 0,25 m | 5 |
| Ikke bekreftet: gruppen har ikke noe bygningspunkt, og taket er lite plant, bratt eller står på bratt grunn | 3 |
| Kuttet av kanten på utsnittet (taket ligger nærmere kanten enn 1 m) | 2 |
| Mindre enn 10 m² | 1 |

Reglene for «ligger på tomta», «ligger i sjøen» og «lavere enn 1,8 m» traff ingen.

### Sikkerhet

- **Høy:** restavvik (trimmet) høyst 0,12 m, minst 85 prosent av rutene innen 0,3 m,
  minst 40 ruter, og gruppen har et bygningspunkt i Matrikkelen.
- **Lav:** restavvik over 0,25 m, færre enn 20 ruter, eller under 60 prosent innen 0,3 m.
- **Middels:** resten.

Lav: N03, N06, N08, N11, N19b, N35, N36. For N03, N06 og N11 er det takformen som er
usikker (restavvik 0,27 til 0,34 m, trolig arker, tilbygg eller flere nivåer). De andre
fire er små (12 til 19 ruter) og godt tilpasset, men har få målinger.

## Filer og format

### `assets/3d/geitevikja-nabobygg.glb` (nettleseren)

- Tre noder, én per materiale: `nabobygg__ute__vegg__nabobygg`,
  `nabobygg__ute__tak__nabobygg`, `nabobygg__ute__vindu__nabobygg`. Navnene følger
  mønsteret `<objekt>__<gruppe>__<materiale>__<del i kildelaget>` fra omgivelsesfilen.
- Materialer: `vegg` (hvit grunnfarge, fargen ligger i `COLOR_0`), `tak` (#454A50) og
  `vindu` (#39434A, var #1E2A33 før fase D). Ensidige flater med normaler.
- `TEXCOORD_0` er i meter. Vegg: u langs veggen, v oppover fra sokkelen. Tak: u på tvers
  av fallet, v langs fallet målt på takflaten. Sett `repeat` til 1 delt på `flis_m` fra
  `assets/3d/bibliotek/materialer/materialer.json`: 1,184 m for `kledning` (stående bord
  blir da loddrette), 2,0 m for `tak`. Vindu: 0 til 1 per vindusflate.
- `COLOR_0` på veggene er veggfargen i lineært lys. Kledningsteksturen i biblioteket har
  husets egen tone bakt inn (0,938, 0,8, 0,67). Bruk den som struktur: del fargekartet på
  tonen, eller bruk bare lysheten, før det ganges med `COLOR_0`.
- Vinduene er flate rektangler 5 cm utenfor veggen, uten dybde. De ligger i egen node og
  kan skjules.
- Draco med 16 bits posisjon (0,6 cm trinn), så vinduene ikke flimrer mot veggen. Filen er
  pakket ut igjen med `bibliotek/dedraco.mjs` og sammenlignet med originalen: største
  avvik i posisjon er 5 mm.

### `/home/user/mcty-ressurser/nabobygg/` (Blender)

`nabobygg.glb` har én node per bygningsdel (`nabobygg_N01`, `nabobygg_N02b` for fløy),
de samme materialene pluss `karm` (lyse, grå karmer rundt vinduene, #BDBAB2), og `extras` med id,
takform, sikkerhet og veggfarge. `blender_nabobygg.py` har `importer(glb, teksturmappe)`
som setter materialene NB_vegg, NB_tak, NB_vindu og NB_karm med teksturene fra
`materialer/mcty`. `nabobygg.blend` er det samme ferdig importert. Se `LESMEG.md` der.

### `data/nabobygg.json`

Én post per bygningsdel i `bygg`:

| Felt | Innhold |
|---|---|
| `id`, `bygg`, `floy` | N01 til N50. Fløyer har bokstav (N02b) og samme `bygg` som hoveddelen |
| `gruppe_fase7` | Nummeret til byggkandidaten i fase 7, så delene kan spores tilbake |
| `takform` | flatt, pulttak, saltak eller valmtak |
| `takomriss` | Målt takkant, UTM (EPSG:25832) |
| `fotavtrykk`, `areal_m2` | Takomrisset flyttet 0,30 m inn (antatt takutstikk) |
| `hoyder` | Terreng (min, snitt, maks), gesims og møne som kote, og gesims- og mønehøyde i meter over terrengsnittet |
| `takplan` | For hvert plan: fall i grader, fallretning, areal og ligning |
| `mone` | Endepunkter, lengde, kote og retning (0 til 180 grader fra nord) |
| `restavvik` | RMS for alle ruter, RMS uten de 10 prosent dårligste, andel innen 0,3 m, største avvik, antall ruter |
| `sikkerhet` | høy, middels eller lav |
| `bygningspunkt` | Matrikkelens punkter som er knyttet til delen: bygningstype, status, avstand |
| `veggfarge`, `vinduer` | Ikke målt. Merket `"malt": false` |

`utelatt` har de 11 kandidatene som ikke vises, med grunn. `kontroll` har tallene under.
`terskler` og `antakelser` har alle valgene i skriptet.

## For dem som kobler inn filen

**Dette erstattes.** De gamle klossene er noden og nettet
`omgivelser__ute__nabobygg__nabobygg` med materialet `nabobygg` i
`assets/3d/geitevikja-omgivelser.glb` (kildelaget `nabobygg`). Filen er ikke endret.
Skjul den noden når `geitevikja-nabobygg.glb` lastes, ellers står byggene dobbelt.
Listen `bygg` i `data/omgivelser-volumer.json` erstattes av `data/nabobygg.json`.

**Kildeteksten.** `kilder.deler.nabobygg` i `data/geitevikja.modell.json` sier i dag at
byggene vises med flatt tak og at takform ikke er målt. Den er ikke endret her. Forslag:

- tekst: «Hentet fra Kartverket: takflatene i overflatemodellen, vist med målt takomriss,
  målt gesims- og mønehøyde og målt takform.»
- merknad: «Veggfarger, vinduer og takutstikk er ikke målt og er illustrasjon. Arker,
  piper og små tilbygg vises ikke. Bygg kan være kommet til eller revet siden skanningen.»

Oppdatert i fase D: kildeteksten er endret, og merknaden sier nå også at aldring er antatt
og at fargene er dempet. Se `FASE-D-finpuss.md`.

**Merking.** Bilder der nabobyggene har farger og vinduer, er illustrasjoner og skal
merkes «Illustrasjon». Den som vil vise bare det målte, kan skjule vindusnoden og gi
veggene én nøytral farge.

**Trær.** Ingen trær eller kratt i `data/traer.json` står innenfor et takomriss. Fire
trær har en krone som rekker inn over en takkant.

## Målte kontroller

### Restavvik per takform

| Takform | Deler | Trimmet, median | Trimmet, størst | Alle ruter, median | Alle ruter, størst |
|---|---|---|---|---|---|
| Flatt | 13 | 0,04 m | 0,10 m | 0,15 m | 0,49 m |
| Pulttak | 6 | 0,04 m | 0,16 m | 0,17 m | 0,67 m |
| Saltak | 24 | 0,06 m | 0,34 m | 0,12 m | 0,79 m |
| Valmtak | 9 | 0,05 m | 0,27 m | 0,15 m | 0,52 m |

Forskjellen mellom «trimmet» og «alle ruter» er piper, arker, takvinduer og ruter ved
kanten av en nabodel. De vises som røde og blå flekker i `faseC-nabobygg-restavvik.jpg`.

### Restavvik per bygningsdel

Areal er fotavtrykket innenfor veggene. Gesims og møne er meter over terrengsnittet.
Fall er grader per takplan. Punkt er bygningstypen i Matrikkelen.

| Id | Takform | Areal m² | Gesims m | Møne m | Fall | RMS trimmet m | RMS alle m | Ruter | Sikkerhet | Punkt |
|---|---|---|---|---|---|---|---|---|---|---|
| N01 | flatt | 179 | 5,7 | 5,7 | 0 | 0,04 | 0,04 | 158 | høy | 181,112 |
| N02 | saltak | 181 | 3,7 | 8,0 | 24/25 | 0,03 | 0,09 | 161 | høy | 112 |
| N02b | saltak | 31 | 1,9 | 4,0 | 24/13 | 0,03 | 0,20 | 23 | middels | ingen |
| N03 | valmtak | 157 | 4,1 | 8,1 | 30/34/42/34 | 0,27 | 0,52 | 137 | lav | 181,112 |
| N04 | valmtak | 59 | 1,8 | 3,9 | 22/20/21/36 | 0,04 | 0,09 | 48 | høy | 181 |
| N05 | valmtak | 172 | 3,8 | 6,0 | 21/23/20/21 | 0,03 | 0,07 | 144 | høy | 111 |
| N06 | saltak | 134 | 4,4 | 6,1 | 17/18 | 0,28 | 0,62 | 116 | lav | 112 |
| N07 | saltak | 394 | 3,1 | 5,3 | 16/5 | 0,09 | 0,23 | 359 | høy | 111 |
| N08 | flatt | 21 | 2,7 | 2,7 | 0 | 0,01 | 0,01 | 12 | lav | ingen |
| N09 | flatt | 93 | 8,0 | 8,0 | 0 | 0,05 | 0,10 | 74 | høy | 112 |
| N10 | saltak | 54 | 1,2 | 3,3 | 20/26 | 0,05 | 0,12 | 44 | høy | 181 |
| N11 | saltak | 126 | 0,9 | 3,0 | 28/26 | 0,34 | 0,79 | 107 | lav | 111 |
| N12 | saltak | 80 | 1,6 | 4,1 | 37/36 | 0,05 | 0,08 | 66 | høy | 183 |
| N13 | pulttak | 47 | 2,5 | 3,5 | 7 | 0,13 | 0,28 | 37 | middels | ingen |
| N14 | saltak | 64 | 2,1 | 4,8 | 34/33 | 0,06 | 0,10 | 51 | høy | ingen |
| N15 | saltak | 66 | 4,0 | 7,0 | 33/37 | 0,06 | 0,08 | 54 | høy | 111 |
| N16 | saltak | 29 | 2,3 | 3,6 | 8/26 | 0,12 | 0,28 | 22 | middels | 183 |
| N17 | pulttak | 217 | 4,3 | 5,6 | 5 | 0,01 | 0,12 | 191 | høy | 112 |
| N18 | saltak | 140 | 3,1 | 5,0 | 21/19 | 0,11 | 0,21 | 121 | høy | 112 |
| N19 | saltak | 142 | 1,7 | 7,3 | 22/22 | 0,03 | 0,21 | 120 | høy | ingen |
| N19b | pulttak | 23 | 1,5 | 3,2 | 15 | 0,16 | 0,19 | 16 | lav | ingen |
| N20 | flatt | 60 | 2,6 | 2,6 | 0 | 0,10 | 0,26 | 47 | middels | ingen |
| N21 | pulttak | 94 | 8,0 | 9,6 | 7 | 0,02 | 0,04 | 78 | høy | 131,181 |
| N22 | pulttak | 206 | 7,0 | 8,4 | 7 | 0,05 | 0,67 | 182 | høy | 131,131 |
| N23 | valmtak | 85 | 4,7 | 6,8 | 28/25/24 | 0,05 | 0,12 | 62 | høy | 111 |
| N24 | valmtak | 62 | 3,5 | 5,8 | 27/28/27 | 0,05 | 0,15 | 50 | høy | ingen |
| N25 | pulttak | 40 | 1,9 | 2,5 | 4 | 0,02 | 0,15 | 30 | middels | ingen |
| N26 | saltak | 89 | 3,7 | 6,2 | 29/26 | 0,06 | 0,17 | 75 | høy | 111 |
| N27 | saltak | 30 | 2,8 | 3,4 | 12/12 | 0,03 | 0,08 | 24 | middels | 181,181 |
| N28 | saltak | 114 | 4,1 | 8,9 | 44/44 | 0,09 | 0,17 | 96 | høy | 112 |
| N29 | flatt | 384 | 6,1 | 6,1 | 0 | 0,04 | 0,10 | 347 | høy | 136 |
| N30 | flatt | 117 | 6,2 | 6,2 | 0 | 0,04 | 0,21 | 88 | høy | 121,121 |
| N31 | valmtak | 100 | 3,5 | 5,6 | 21/19/25 | 0,07 | 0,23 | 81 | høy | 111 |
| N32 | valmtak | 55 | 3,4 | 5,3 | 20/24/22 | 0,06 | 0,15 | 40 | høy | ingen |
| N33 | saltak | 67 | 1,7 | 4,8 | 36/30 | 0,12 | 0,20 | 55 | middels | ingen |
| N34 | saltak | 64 | 4,8 | 6,1 | 24/20 | 0,09 | 0,12 | 45 | høy | 111 |
| N35 | saltak | 24 | 3,7 | 5,6 | 24/26 | 0,03 | 0,05 | 18 | lav | ingen |
| N36 | saltak | 23 | 4,5 | 6,2 | 18/26 | 0,06 | 0,07 | 19 | lav | ingen |
| N37 | flatt | 386 | 6,1 | 6,1 | 0 | 0,04 | 0,18 | 351 | høy | 136 |
| N38 | flatt | 376 | 3,1 | 3,1 | 0 | 0,06 | 0,15 | 334 | høy | 136 |
| N39 | valmtak | 154 | 2,9 | 7,0 | 27/26/44/32 | 0,11 | 0,20 | 133 | høy | 111,181 |
| N40 | flatt | 126 | 6,0 | 6,0 | 0 | 0,04 | 0,46 | 108 | høy | 121,121 |
| N41 | saltak | 57 | 2,7 | 5,5 | 29/29 | 0,03 | 0,05 | 40 | høy | 181 |
| N42 | flatt | 129 | 9,5 | 9,5 | 0 | 0,04 | 0,11 | 102 | middels | ingen |
| N43 | flatt | 148 | 9,5 | 9,5 | 0 | 0,06 | 0,17 | 123 | middels | ingen |
| N44 | valmtak | 138 | 2,4 | 4,6 | 22/20/24/21 | 0,04 | 0,15 | 118 | høy | 111 |
| N45 | saltak | 116 | 4,6 | 6,7 | 22/22 | 0,03 | 0,08 | 101 | høy | 111 |
| N46 | saltak | 177 | 3,6 | 5,8 | 22/22 | 0,02 | 0,08 | 153 | høy | 112 |
| N47 | flatt | 34 | 2,3 | 2,3 | 0 | 0,07 | 0,10 | 20 | middels | 181 |
| N48 | saltak | 52 | 2,0 | 4,9 | 35/32 | 0,04 | 0,08 | 41 | høy | 181 |
| N49 | flatt | 207 | 9,0 | 9,0 | 0 | 0,07 | 0,49 | 185 | høy | 142 |
| N50 | saltak | 140 | 4,2 | 7,7 | 31/36 | 0,18 | 0,38 | 121 | middels | 111 |

### Kontrollbilder

Alle fire er sett på.

- `kontroll/faseC-nabobygg-ovenfra.jpg`: takomriss, veggliv og møner over
  overflatemodellen, med bygningspunkter, adressepunkter, trær og tomtegrense. Omrissene
  følger takene i rutenettet. Utelatte kandidater er stiplet.
- `kontroll/faseC-nabobygg-restavvik.jpg`: én rute per bygningsdel med overflatemodellen
  minus takflaten. Flatene er hvite (innen noen centimeter) med en blå rand på én rute
  langs kantene. Randen er kantrutene, som i en 1 m modell er et snitt av tak og bakke.
  Røde flekker inne på takene er piper og arker.
- `kontroll/faseC-nabobygg-perspektiv.jpg`: fire perspektiver med enkel skyggelegging,
  uten vegetasjon. Viser at saltak, valmtak og vinkelhus henger sammen, at veggene når
  ned i terrenget, og at ingen bygg svever. Illustrasjon.
- `kontroll/faseC-nabobygg-cycles.jpg`: to bilder fra Blender Cycles (64 stråler,
  1280 x 720) med fullversjonen og materialene fra `blender_nabobygg.py`, sammen med
  terrenget og prosjektets hus. Den gamle noden og vegetasjonen er tatt ut av bildet.
  Viser at importen virker, at kledning og takbelegg ligger riktig på UV-ene, og at
  byggene står i terrenget. Illustrasjon.

### Tomta, sjøen og trærne

| Kontroll | Resultat |
|---|---|
| Bygg på tomta | Ingen. Ingen takomriss berører tomtegrensen. Nærmeste er N17, 5,4 m fra grensen |
| Bygg i sjøen | Ingen. To deler har ruter over sjø: N12 (15 prosent av takomrisset) og N16 (14 prosent). Begge har bygningstype 183 (naust) i Matrikkelen og står i strandkanten |
| Trær i byggene | 0 av 933 trær og 0 av 1 715 krattpunkter står innenfor et takomriss |

### Bygningspunkt i Matrikkelen

51 punkter ligger i utsnittet med 15 m rand, som i fase 7.

| | |
|---|---|
| Punkt på eller innen 3 m fra et tak | 41 |
| Innen 6 m | 44 |
| Uten tak innen 6 m | 7 |
| Grupper som vises uten bygningspunkt | 4 av 40 (N08, N20, N25, N42 og N43) |

De sju punktene uten tak: seks har bygningstype 181 (garasje, uthus, anneks) og ett har
type 112. To av dem har status IG (igangsettingstillatelse), altså bygg som ikke
nødvendigvis sto der ved skanningen. For de andre måler overflatemodellen 0 til 4 m over
terreng ved punktet, bortsett fra ett sted med 9 m, trolig et tre. Forklaringen er trolig
at byggene er lavere enn 2 m, står under trær eller er mindre enn tersklene. Det er ikke
kontrollert på annen måte.

De fire gruppene uten punkt vises fordi takene er plane og godt tilpasset. N42 og N43
er to flate tak på 129 og 148 m² med gesims 9,5 m over terreng. De ligger mellom N49
(bygningstype 142, 9 m unna) og N37 (bygningstype 136, 7 m unna). Ingen av de fem delene
har sikkerhet «høy», og `gruppen_har_bygningspunkt` er `false` i datafilen.

### Adressepunkter, som i fase 7

| | Fase C | Fase 7 |
|---|---|---|
| Adressepunkter i utsnittet (15 m rand) | 45 | 45 |
| På eller innen 3 m fra et bygg | 41 | 40 |
| Innen 10 m | 42 | 41 |
| Lengste avstand | 68,4 m | 69,6 m |
| Bygg over 60 m² | 39 | 27 |
| Av dem med adressepunkt innen 5 m | 32 | 26 |

Det er flere bygg over 60 m² nå fordi sammenvokste grupper er delt. En del som er skilt
ut fra et større bygg, deler adresse med resten av bygget, så ikke alle har eget punkt.

## Usikkerhet og kjente svakheter

- **Oppløsningen er 1 m.** Takkanten er bestemt til omtrent en halv meter. Finere data
  finnes ikke på de åpne vertene (se `FASEA-traer.md`). Punktskyen ville gitt skarpere
  kanter og sikrere takform.
- **Fotavtrykket er takets, ikke veggenes.** Laseren ser taket ovenfra. Veggene er satt
  0,30 m innenfor takkanten. Det virkelige takutstikket er ikke målt og varierer.
- **Arker, kvister, piper og takvinduer vises ikke.** De ligger i restavviket.
- **Bare rettvinklede former.** Skrå hjørner og buede vegger blir rettet opp. Takformer
  ut over de fire (mansard, halvvalm, sagtak) blir tilpasset som den nærmeste av dem.
- **Slake saltak.** Minste fall for en side i et saltak er 4 grader. N07 har fall
  16 og 5 grader og er tilpasset som saltak, men kan være et pulttak med knekk.
- **Deling av sammenbygde hus.** Delingen følger sprang i takhøyden. To hus med samme
  mønehøyde vegg i vegg blir ett bygg. Et hus med tilbygg i annen høyde blir to.
- **Veggfarger er ikke målt.** Elleve dempede farger er fordelt etter gruppenummer, én
  farge per gruppe av sammenbygde deler. Bygg med stor fasade (gesims fra 5,5 m eller en
  vegg over 18 m) får ikke de to lyseste tonene og ikke sand eller oker. Fordelingen er fast, ikke tilfeldig, men
  sier ingenting om de virkelige fargene. Ortofoto er ikke brukt (lisens ikke avklart, se
  `PLAN-REALISME.md`). Paletten ble dempet i fase D, se `FASE-D-finpuss.md`.
- **Vinduer er ikke målt.** 261 vindusflater står ujevnt på 27 av delene der
  Matrikkelen har et boligpunkt (bygningstype 111 til 179). Før fase D var det 721
  flater i jevne rader på 28 deler. Etasjehøyde 2,7 m og brystning 0,9 m er antatt.
  Garasjer, uthus og naust har ingen.
- **Aldring er ikke målt.** Svake flekker og striper på veggene i Blender-scenen og i
  nettleseren er antatt og er illustrasjon.
- **Terrenget under byggene** er Kartverkets terrengmodell, som er interpolert under bygg.
  På bratt grunn kan gesimshøyden på oversiden bli lav. N11 har 0,9 m.
- **Alder.** Dataene viser området slik det var ved skanningen. Bygg kan være kommet til
  eller revet.
- **Kanten av utsnittet.** To bygg som er kuttet av kanten på rutenettet, vises ikke.
  De ligger rundt 200 m fra tomta.

## Ikke testet

- Filen er ikke lastet i `viser.js`. Navnene følger mønsteret til omgivelsesfilen, men
  koblingen (skjule den gamle noden, teksturer, kildelag) er web-agentens.
- Tekstur på veggene i nettleseren er ikke prøvd. UV-ene er kontrollert i Blender med
  bibliotekets kledning og takbelegg.
- Ingen kontroll mot ortofoto eller befaring.

## Antakelser

| Antakelse | Verdi |
|---|---|
| Takutstikk | 0,30 m |
| Taktykkelse (synlig takkant) | 0,25 m |
| Vegger under laveste terrengpunkt | 0,5 m, som i fase 7 |
| Takfarge | #454A50, mørk grå |
| Veggfarger | gråhvit, varm grå, lys grå, grå, mørk grå, sand, blågrå, dempet rød, oker, brunsvart, grågrønn (fase D). Veggene er litt mørkere nederst |
| Vinduer | 0,8, 1,0 eller 1,3 m brede og 1,15 m høye, brystning 0,9 m, etasjehøyde 2,7 m, plasser hver 3,4 m der 62 prosent får vindu, flyttet inntil 0,35 m langs veggen (fase D) |
| Vindusglass og karm | #39434A og #BDBAB2 (fase D) |
| Et bygningspunkt støtter et tak | innen 6 m |

Alle terskler står øverst i `bygg_nabobygg.py` og i `terskler` i `nabobygg.json`.
