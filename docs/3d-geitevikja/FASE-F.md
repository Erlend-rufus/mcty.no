# Fase F

## Terrengkant

Gren: `claude/f-terrengkant`, fra `main`. Gjelder terrenget på tomta i 3D-visningen i nettleseren
(`assets/3d/geitevikja.glb`) og i AR-filene (`assets/3d/ar/`). Blender-scenene, stillbildene,
filmen, 360-bildene og sidetekstene er ikke rørt.

### Feilen

Terrenget på tomta er et rutenett på 0,5 m (`bygg_modell.terreng`). Murene følger ikke rutene.

- **Muren mellom platåene (mur 2 og 3).** Spranget fra kote 23,30 til 24,30 gikk i trapp langs
  rutene, og de skrå trekantene stakk ut foran muren som sagtenner av grus. På øvre side falt
  grusen ned før den nådde muren. Dette er feilen som ble rettet i renderscenen i fase E
  (`tools/scene/plata_mot_mur.py`), men ikke i nettmodellen.
- **Muren langs nedre platå i vest (mur 4 til 7).** Muren står inntil 1,3 m innenfor
  tomtegrensen, mens platået gikk helt ut til grensen. Platået stakk derfor forbi muren og falt
  ned som en bratt flate utenfor, som skjulte muren. Flaten ble tegnet som berg.
- **Muren langs øvre platå i nord (mur 1).** Samme trapp som mellom platåene, men lavere.

### Løsningen

`bygg_modell.py` har fått `mot_mur()`, som kjøres når terrenget bygges med
`terreng(modell, kant_mot_mur=True)`. `bygg()` (nettmodellen) og `lag_ar.py` bruker den.
Uten argumentet gir `terreng()` nøyaktig samme rutenett som før (kontrollert felt for felt), så
`bygg_omgivelser.py`, `bygg_nabobygg.py`, `finn_traer.py` og `scene/terreng.py` er upåvirket.

1. Punkter på lav side av en mur som har fått murens eget platånivå, regnes som terrenget
   utenfor. Grunnlaget står i modelldataene (`murer`): overkant mur ligger på platånivå, og
   høyden er ned til eksisterende terreng. Hvilken side som er høy, leses av terrenget selv.
   Gjelder 77 punkter, alle i stripen mellom muren i vest og tomtegrensen.
2. Hjørnene i trekanter som går på tvers av et sprang ved en mur, flyttes vannrett inn til murens
   midtlinje (`tomt.murlinjer`, fra A10-01). Det er samme grep som i renderscenen. 322 punkter
   flyttes, lengst 0,94 m. Høyden regnes på nytt i det nye punktet med samme regel som resten av
   terrenget: platåpunkter beholder platånivået, punkter utenfor får eksisterende terreng fra
   profilene der de nå står.
3. Trekantene som da står loddrett inne i muren, fjernes der muren dekker dem i hele høyden
   (305 trekanter). 18 loddrette trekanter står igjen: ved nordenden av mur 1, der det
   interpolerte terrenget utenfor ligger inntil 0,38 m over murkronen, og ved sørenden av mur 7,
   der det ligger noen centimeter under murens underkant.

Ingen nivåer, murer eller hus er endret. Rekkevidden er to ruter for flytting og tre ruter for
stripen utenfor muren, regnet fra `terreng.rutenett_m`. Punkter ved enden av en mur flyttes ikke.

### Bygget på nytt

Som i `FASE8-lys-materialer.md` og `FASE8-ar.md`:

```
python3 docs/3d-geitevikja/tools/bygg_modell.py data/geitevikja.modell.json -o /tmp/raa.glb --interior /tmp/inne.glb
python3 docs/3d-geitevikja/tools/bygg_omgivelser.py data/geitevikja.modell.json --data docs/3d-geitevikja/data -o /tmp/omg.glb --adresser
python3 docs/3d-geitevikja/tools/bak_ao.py --hus /tmp/raa.glb /tmp/hus-ao.glb --inne /tmp/inne.glb /tmp/inne-ao.glb --omgivelser /tmp/omg.glb /tmp/omg-ao.glb
npx @gltf-transform/cli@4.5.1 draco /tmp/hus-ao.glb assets/3d/geitevikja.glb
python3 docs/3d-geitevikja/tools/lag_ar.py data/geitevikja.modell.json
```

Før endringen ga de samme kommandoene filer som var byte for byte like dem i `main` (hus,
interiør og omgivelser). Etter endringen er interiørfilen og omgivelsesfilen fortsatt byte for
byte like, så bare husfilen og AR-filene er byttet.

### Vekt

| Fil | Før | Etter |
|---|---|---|
| `assets/3d/geitevikja.glb` | 106 696 byte | 108 348 byte |
| `assets/3d/geitevikja-interior.glb` | 87 388 byte | uendret |
| `assets/3d/geitevikja-omgivelser.glb` | 130 588 byte | uendret |
| `assets/3d/ar/geitevikja-bord.glb` | 698 764 byte | 708 444 byte |
| `assets/3d/ar/geitevikja-bord.usdz` | 586 028 byte | 597 422 byte |
| `assets/3d/ar/geitevikja-full.glb` | 595 724 byte | 592 268 byte |
| `assets/3d/ar/geitevikja-full.usdz` | 494 358 byte | 492 971 byte |

Husfilen har 305 færre trekanter (56 285 etter baking av omgivelseslys, 56 590 før), men veier
1,7 kB mer fordi punktene langs murene ikke lenger ligger i rutenettet. Bordmodellen i AR har 45
flere trekanter fordi sokkelen følger de nye kantene.

Takene i `FASE-C-web.md` målt av `test_sol_utsikt.js`: 553 kB gzippet før modellen kan brukes
(tak 1 500 kB), 1 862 kB med alle detaljer i profilen viseren valgte selv og 2 316 kB i høy
profil (tak 5 000 kB).

### Kontrollbilder

`tools/faseF_terrengkant.js` tar bilder fra faste kameraer i 3D-visningen, med trær og lav vekst
skjult. Bildene ligger i `kontroll/`, før til venstre og etter til høyre, merket «Illustrasjon».
Alle er under 400 kB.

| Fil | Viser |
|---|---|
| `faseF-terrengkant-nedre-mur3.jpg` | Fra nedre platå mot mur 3 |
| `faseF-terrengkant-nedre-mur2.jpg` | Fra nedre platå mot buen i mur 2 |
| `faseF-terrengkant-ovre-mur3.jpg` | Fra øvre platå ned på mur 3 |
| `faseF-terrengkant-ovre-mur2.jpg` | Fra øvre platå ned på buen i mur 2 |
| `faseF-terrengkant-vest.jpg` | Utenfra mot muren langs nedre platå i vest |
| `faseF-terrengkant-nord.jpg` | Utenfra mot muren langs øvre platå i nord |

### Tester

Kjørt på sluttilstanden med `python3 -m http.server 8791` fra repo-rota. Serveren er stoppet.

| Test | Resultat |
|---|---|
| `test_kommentar.js` | kode 0, 0 feil av 38 |
| `test_ar.js` | kode 0, 32 kontroller, «Alt OK» |
| `test_sol_utsikt.js` | kode 0, 49 kontroller, «Alt stemmer» |
| `test_360.js` | kode 0, 123 kontroller, «Alt i orden» |
| `test_sol.mjs` | kode 0, 42 kontroller, «Alt stemmer» |

### Avvik og svakheter

- Muren i vest vises nå som mur i 3D-visningen og i AR. I stillbildene, filmen og 360-bildene fra
  fase E (scene v4 og v5) står det fortsatt en bergflate foran muren, fordi renderscenen bare ble
  rettet mellom platåene. Skal bildene og 3D-visningen vise det samme, må renderscenen få samme
  retting i vest.
- `tools/scene/terreng.py` er ikke endret. Bygges renderscenen på nytt fra bunnen, trengs fortsatt
  `plata_mot_mur.py`, eller så kan `terreng.py` gå over til `terreng(modell, kant_mot_mur=True)`.
  Det krever at `terreng.py` slutter å forutsette et regelmessig rutenett.
- Der mur 2 forlater tomtegrensen i nord, er en kile av nedre platå smalere enn 1 m trukket inn
  til muren.
- På øvre platå ved buen i mur 2 ligger en liten flekk med gress og en senkning innenfor muren.
  Den var der før og er ikke rettet (synes i `faseF-terrengkant-ovre-mur2.jpg`).
- Kanten mellom grus og lyng der tomtegrensen ikke har mur, følger fortsatt rutenettet.
- `FASE8-ar.md` oppgir filvekter og trekanttall for AR-filene fra fase 8. De nye tallene står her.

### Ikke testet

- 3D-visningen er ikke sett i en nettleser med skjermkort eller av et menneske. Bildene og
  testene er fra hodeløs Chromium med programvaretegning.
- AR-filene er ikke åpnet på en telefon. `lag_ar.py` har lest dem inn igjen og kontrollert mål,
  og `test_ar.js` åpner GLB-filene i three.js.
- Netlify-utrulling er ikke prøvd. Grenen er ikke flettet.

## Kameraer, fra-vika og film

Gren: `claude/f-kamera`, fra `main`. Gjelder utebildene, førstebildet i 3D-visningen, filmen og
sidetekstene. Nabobyggene i scenen er ikke fjernet, skjult eller endret: bare ståsted, sikte og
bildevinkel er nye. Bildene er rendret direkte fra den målte scenen og er ikke bearbeidet med KI.
`inne-stue`, `inne-kjokken`, de innvendige 360-bildene, planbildene og `assets/3d/*.glb` er ikke rørt.

### Hva som var galt

Den store grå blokken som trakk blikket i `fugleperspektiv`, førstebildet, `fra-sor`,
`fra-plataet` og filmen, er nabobyggene rett nord for tomta (N21 og N22 i modelldataene, topp på
kote 35). Alle disse kameraene sto i sørvest og så mot nordøst, så blokken lå rett bak husene.
Fra vika ligger en annen grå bygning og et uthus vest-nordvest for husene (N18 og N19), til
venstre for husene i bildet.

### Framgangsmåte

1. Et enkelt skjema uten vegetasjon ble brukt lokalt til å sile ståsteder. Det overdriver trærne
   i øyehøyde, så valgene er gjort på ekte renderinger.
2. Kandidater ble rendret på GPU i lav oppløsning (1280 x 720 og 1920 x 1080, 96 til 128 stråler)
   i fire runder: 44 stillbilder og tre filmbaner på scenen v5, deretter 25 stillbilder og to
   filmprøver på v6.
3. De valgte kameraene ble rendret i 3840 x 2160 med 320 stråler, filmen i 1920 x 1080 med 128.

Kontaktark: `kontroll/faseF-kamera-kandidater-*.jpg`. Før og etter:
`kontroll/faseF-kamera-for-etter-*.jpg`. Filmen: `kontroll/faseF-kamera-film.jpg`.

### Valgte kameraer

Retning er regnet fra midten av bebyggelsen (0° er nord, 270° er vest). Sikte er forskyvningen
av punktet kameraet ser mot, i meter øst og nord fra midten. Bildevinkelen er loddrett.

| Bilde | Retning | Avstand | Kote | Sikte mot kote | Sikte [øst, nord] | Vinkel | Sol 15. juni | Nabobygg i bildet |
|---|---|---|---|---|---|---|---|---|
| `fugleperspektiv` | 285° | 60 m | 55 | 26 | 0, 0 | 24° | 20.30 | Ingen |
| Førstebildet (`viser-poster`, utsiktspunktet «Oversikt») | 292° | 46 m | 46 | 27,3 | 0, 0 | 38° | 20.30 | To i øst øverst i bildet, kanten av blokken i nord helt til venstre |
| `fra-sor` | 212° | 44 m | 25,5 | 28,5 | 1, -1 | 32° | 20.30 | Kanten av blokken i nord helt til venstre, delvis bak det nedre huset |
| `fra-plataet` | 235° | 26 m | 25 | 27,8 | 0, -4 | 50° | 20.30 | Ingen |
| `fra-vika` | 255° | 160 m | 20 | 6 | 8, -31,5 | 23° | 21.00 | En stripe av uthuset i vest i venstre bildekant |
| `fra-sjosiden` (uendret kamera) | 272° | 46 m | 27 | 26,5 | 0, -6 | 34° | 21.00 | Et tak bak det øvre huset |
| `fra-parkeringen` (uendret kamera) | 45° | 42 m | 30,5 | 27 | -3, -4 | 36° | 09.15 | Et lite bygg ved sjøen til høyre |

- **Fugleperspektivet** er flyttet fra sørvest (225°) til vest-nordvest. Derfra ligger blokken i
  nord utenfor venstre bildekant, og husene fyller bildet med terrassefasadene mot kameraet.
- **Førstebildet** er rendret fra et nytt utsiktspunkt, «Oversikt», som står først i
  `viser.utsiktspunkt` og er `viser.standard`. 3D-visningen åpner derfor i samme ståsted som
  bildet. Utsiktspunktet «Fugl» står urørt, fordi 360-bildet `ute-fugl`, testene og
  `kameraer_pa_nytt.midten()` bruker det. 3D-visningen viser fortsatt alle nabobyggene når
  besøkende dreier modellen.
- **Fra sør** har samme ståsted som før. Siktet er flyttet 3 m mot øst og 1 m mot sør, og
  bildevinkelen er 32° i stedet for 33°. Blokken i nord lå før fritt til venstre for husene. Nå
  ses bare kanten av den helt til venstre, delvis bak det nedre huset. Lenger sør og øst står
  kameraet inne i trær eller under terrenget (svarte fliser i kontaktarket), så ståstedet ble
  beholdt. To varianter som skjærer blokken helt bort (S11 og S12), skjærer også terrassen på
  det nedre huset, og ble valgt bort.
- **Fra platået** har samme ståsted som før. Siktet er dreid 8 m mot øst og 2 m mot sør, så
  blokken i nord faller utenfor venstre bildekant og huset fyller venstre halvdel av bildet.
- **Fra vika** sto før 120 m unna på kote 12 med 17° bildevinkel og viste bare skråningen og
  husene. Nå står kameraet 160 m unna i vest-sørvest, 20 m over sjøen, og ser ned på
  strandlinjen. Det nedre huset ses øverst til venstre med det øvre bak. Strandlinje, terreng og
  trær er de målte fra Kartverket. Husene er små i bildet. Det følger av avstanden: strandlinjen ligger rundt 75 m fra
  husene, det nedre platået ligger på kote 23,30, og gesimsen er 6,49 m over platået.

### Terrengkanten i vest

Scenen v5 hadde platået trukket helt ut til tomtegrensen i vest, inntil 1,3 m utenfor
støttemuren, så muren lå skjult bak en bergflate. Nettmodellen er rettet på grenen
`claude/f-terrengkant` med `mot_mur()` i `tools/bygg_modell.py`. Samme retting er gjort i
renderscenen, så bilder, film og 3D-visning viser det samme:

- `tools/bygg_modell.py` er hentet uendret fra `claude/f-terrengkant` (commit 628ea7e), så
  flettingen blir ren. GLB-filene er ikke bygget på nytt på denne grenen.
- `tools/scene/kant_mot_mur.py` åpner en scene, regner ut `terreng(modell, kant_mot_mur=True)` og
  bytter punkter og flater i `terreng-tomt` og `plata`. Materialer og modifikatorer står. Den
  nekter hvis rutenettet i scenen ikke er det samme som i modelldataene.
- Resultat: 322 punkter flyttet (høyst 0,94 m), 77 punkter regnes nå som eksisterende terreng,
  305 trekanter fjernet. Muren i vest er synlig som betongmur i `fra-sjosiden`,
  `fugleperspektiv`, førstebildet og filmen.
- Svakhet: terrengmaterialets masker for hvor det strøs lyng og gress, er ikke bygget på nytt.
  Stripen mellom muren og tomtegrensen kan derfor ha mindre bunnvegetasjon enn terrenget rundt.

Scenefilen er `/home/user/mcty-ressurser/scene/geitevikja-v6-kamera.blend` (v5, så
`kant_mot_mur.py`, så `kameraer_pa_nytt.py`). Eldre scenefiler er ikke endret.

### Film

576 bilder i 1920 x 1080, 24 bilder per sekund, 128 stråler, sol som 15. juni klokka 20.30.

| Punkt | Retning | Avstand | Kote | Sikte mot kote | Sikte [øst, nord] |
|---|---|---|---|---|---|
| 1 | 260° | 60 m | 55 | 26 | -1, -4 |
| 2 | 275° | 58 m | 54 | 26 | -1,5, -4 |
| 3 | 290° | 56 m | 52 | 26 | -2,9, -3,3 |
| 4 | 304° | 54 m | 50 | 26,5 | -3,5, -2,3 |

Bildevinkelen er 28° (før 32°). Den gamle banen gikk fra vest til sørvest (268° til 220°) og
endte med blokken i nord midt bak husene. Den nye går motsatt vei, fra vest til nordvest, høyere
og med smalere bildevinkel. Kameraet ser ned på husene, og siktet er trukket noen meter mot
kameraet, så nabobyggene i øst bare ses som smale striper i øvre bildekant. Banen krysser ikke
nord, fordi `rendre_e.py` regner retningen som et tall mellom knutepunktene.

`tools/scene/gpuE/rendre_e.py` leser nå `ser_mot_forskyvning_m` per knutepunkt i `film.bane`, og
`--bane <navn>` velger en bane fra `film.bane_kandidater` til prøver. Den gamle
`tools/render_film.py` og `tools/gpu/pakk_scene.py` leser ikke forskyvningen.

| Fil | Format | Størrelse | Brukes |
|---|---|---|---|
| `assets/3d/film/geitevikja-av1.mp4` | AV1, 1280 x 720, 320 kbit/s | 943 kB | Skjermer under 900 px og sparemodus, første kilde |
| `assets/3d/film/geitevikja.mp4` | H.264, 960 x 540, 320 kbit/s | 990 kB | Reserve for de lette |
| `assets/3d/film/geitevikja-1080-av1.mp4` | AV1, 1920 x 1080, 2000 kbit/s | 5,4 MB | Vindu på minst 900 px, første kilde |
| `assets/3d/film/geitevikja-1080.mp4` | H.264, 1920 x 1080, 2400 kbit/s | 7,3 MB | Reserve for 1080-versjonen |
| `assets/3d/geitevikja-hd.mp4` | H.264, 1920 x 1080, 8000 kbit/s | 23,9 MB | Bare nedlastingslenken |
| `assets/3d/film/geitevikja-poster.jpg` | JPEG, bilde 1 | 198 kB | Plakat |

Alle er uten lyd og har «Illustrasjon» brent inn i hvert bilde. Flimmermålingen
(`etterarbeid_e.py flimmer`) gir median 0,58 % rest mot nabobildene, størst 0,82 %.

Inngangssiden velger film i JavaScript: er vinduet minst 900 px bredt og sparemodus ikke er
slått på, brukes filene i 1920 x 1080, ellers de lette. Kildene byttes først rett før første
avspilling. Byttes de ved sidelasting, henter Chromium filen med en gang selv med
`preload="none"`. Start først når filmflaten er i synsfeltet, og ingen start ved redusert
bevegelse, er som før. Filmen i full kvalitet er bare en nedlastingslenke under filmen.
`tools/test_film.js` prøver dette i fem oppsett.

### Sider og tekster

Alt-tekster og bildetekster er rettet i `prosjekter/geitevikja/index.html` og i
`tools/lag_sider.py`, og `bolig/` og `grunneier/` er bygget på nytt. Tekstene sier hvor kameraet
står, og at utsnittene er valgt for å vise husene, så nabobyggene ligger i bildekanten eller
utenfor, men er med i 3D-visningen og 360-bildene. Bildeteksten til `fra-vika` sier at kameraet
står 160 m unna og 20 m over sjøen.

### Fotoreferanse fra eieren (ikke tatt inn i denne runden)

Etter at filmen var satt i gang, sendte eieren skjermbilder fra Google Street View og Googles
3D-visning av området, datert mai 2026. De er brukt som faktareferanse og ingenting annet: de
ligger ikke i git, er ikke brukt som tekstur, ikke tegnet av og ikke projisert. Bildene er sett
gjennom, og dette er fakta de viser som avviker fra det scenen i dag antar:

- Bakken: mye frodig grønt gress og eng, og tomta framstår som en gresslette. Scenen har mer
  lyng og mindre gress enn dette.
- Trær: mange løvtrær (bjørk, or, rogn) blandet med furu og noe gran og tuja. Scenen har for
  stor andel bartrær.
- Berg: grå gneis med lyse og rosa årer, sprengte skjæringer med kantete flater, lav og mose.
  Scenens berg er lysere og glattere.
- Nabobygg: hvite rekkehus med enkelte mørkegrå fasader, mørke tak og brune trerekkverk, et
  rødt hus med mørkt saltak, et hvitt hus med mørkt tak, og en mørk grå hall i nord. Scenen
  bruker en antatt, nøytral palett (`PALETT` i `tools/scene/omgivelser.py`).
- Sjøen er rolig, og åsene over vika har spredt bebyggelse.

Dette er ikke rettet i `geitevikja-v6-kamera.blend`. Rettingen krever endringer i
`tools/scene/vegetasjon.py` (treslag og vekter for lyng og gress), i bergmaterialet og i
fargene på nabobyggene (`mcty_farge`), kontroll lokalt, og ny rendering av alle utebilder og
hele filmen. Filmen var tre firedeler ferdig da referansen kom, og en delvis retting ville gitt
bilder og film som ikke stemmer med hverandre. Kameraene ligger i
`data/geitevikja.modell.json`, så neste runde trenger bare å rette scenen og rendre på nytt.

### Rendering på leid L40S

| Leie | Økt | Tid | Kreditter | Innhold |
|---|---|---|---|---|
| 1 | `67dca00b` | ca. 9 min | 10,93 | Første runde kandidater i lav oppløsning |
| 2 | `3d6af0c8` | 1 t 39 min (18.01 til 19.40 UTC) | 116,65 | Flere kandidater, alle utebilder i 3840 x 2160 med 320 stråler, filmen (576 bilder, 128 stråler, ca. 8 s per bilde med to prosesser) |
| Sum | | | 127,58 | |

L40S til 71 kreditter per time. Kredittgrensen på 200 ble opphevet av eieren underveis. Begge
leiene er stoppet, og `gpu_my` viser ingen aktive leier. Pakking og levering fulgte oppskriften i
`FASE-C-gpu.md` med skriptene i `tools/scene/gpuE/`.

### Tester

Kjørt mot `python3 -m http.server 8791` fra repo-rota, etter at alle filene var på plass:

| Test | Resultat |
|---|---|
| `test_sol.mjs` | bestått |
| `test_kommentar.js` | 38 OK, 0 feil |
| `test_ar.js` | 32 OK, 0 feil |
| `test_sol_utsikt.js` | 49 OK, 0 feil |
| `test_360.js` | 123 OK, 0 feil |
| `test_film.js` (ny) | 47 OK, 0 feil |

`test_film.js` prøver fem oppsett i Chromium (390, 880 og 1440 px, og 390 og 1440 px med redusert
bevegelse): ingen filmfil hentes før filmen er i synsfeltet, riktig versjon hentes og bare den,
filmen i full kvalitet hentes aldri av siden, lenketeksten oppgir riktig størrelse, og ved
redusert bevegelse starter filmen bare med knappen.

### Svakt eller ikke gjort

- `fra-vika`: husene er små i bildet, og det øvre huset er for det meste skjult bak det nedre.
  Det er prisen for å få med strandlinjen fra et ståsted 160 m unna. En flik av en låve ses i
  venstre kant.
- `fra-sor`: en smal stripe av blokken i nord ses fortsatt helt til venstre. Ståsteder lenger
  sør og øst havnet inne i trær eller under terrenget.
- Førstebildet i 3D-visningen har nabobygg i øvre bildekant.
- Filmen ser nokså bratt ned på husene. Det er det som holder nabobyggene ute av bildet.
- Fotoreferansen fra eieren er ikke tatt inn (se over). Vegetasjon, berg og nabobyggenes farger
  er som i v5.
- Terrengkanten i vest: materialmaskene for terrenget er ikke bygget på nytt etter rettingen, så
  fordelingen av berg, lyng og gress i den smale stripa er den gamle.
- Planbildene (`plan-1`, `plan-2`) og 360-bildene ute og på terrassene er ikke rendret på nytt
  på v6 og viser fortsatt den gamle vestkanten. GLB-filene er ikke rørt her. De rettes i PR #31.
- `tools/bygg_modell.py` er hentet uendret fra grenen `claude/f-terrengkant` (628ea7e) for å få
  `mot_mur()`. Flettes PR #31 først, skal denne fila ikke gi konflikt.
- `FASE-F.md` finnes også i PR #31, så de to delene må settes sammen ved fletting.
- Ikke prøvd på ekte telefoner, i Safari eller i Firefox. Valget av film er bare prøvd i Chromium.
- 1080-filmene og filmen i full kvalitet er over 1 MB i git, etter avtale.

## Interiører

Gren: `claude/f-inne`, fra `main`. Gjelder innsiden av boligene: renderscenen, to stillbilder som
er rendret på nytt, ett nytt stillbilde, åtte 360-bilder, interiørfilen til 3D-visningen i
nettleseren og tekstene til bildene. Utekameraene, `fra-vika`, posteren, filmen, terreng-GLB-en
og AR-filene er ikke rørt.

Alt som beskrives her er illustrasjon. Møbler, lamper, tekstiler, planter, kjøkkeninnredning,
baderomsinnredning og overflater er ikke hentet fra tegningene, er ikke materialvalg og sier ikke
hva som følger med boligen. Arealer publiseres ikke: `viser.vis_areal` er fortsatt `false`.

### Hva som er gjort

| Del | Før | Etter |
|---|---|---|
| Møbler i renderscenen | 16 klosser per bolig fra `mobler` i modelldataene | Modeller med form, materialer og tekstiler i alle fire boligene, begge etasjer |
| Overflater inne | Ensfarget parkett og flis, ingen lister | Gulv med eikemønster, fliser på gulv og vegg i bad, gulvlister, fronter, benkeplater |
| Lys inne | Bare dagslys | Dagslys fra den målte sola, pluss pendler, downlights, bordlamper, gulvlampe og lys over speil |
| Stillbilder | `inne-stue`, `inne-kjokken` | Begge rendret på nytt med nye utsnitt. Nytt: `inne-soverom-2` |
| 360-bilder | 11 ståsteder | De fire i stua og de fire på terrassene er rendret på nytt. De tre ute er urørt |
| 3D-visningen | Møbler som klosser i `geitevikja-interior.glb` | Forenklede møbler i samme fil |

### Scenen

`tools/scene/interior_f.py` åpner `geitevikja-v5.blend` og lagrer
`/home/user/mcty-ressurser/scene/geitevikja-v6-inne.blend` (296 MB, utenfor git). De eksisterende
scenefilene er ikke endret. Skriptet tar omkring fem minutter.

    python3 docs/3d-geitevikja/tools/scene/hent_interior.py     # modeller og teksturer, én gang
    python3 docs/3d-geitevikja/tools/scene/interior_f.py

Slik er den bygget:

- Klossene (`mcty_del == 'mobler'`) fjernes. Møblene bygges én gang for bolig A, i husets egne
  akser, i samlingene `F-e1` og `F-e2`. Åtte tomme objekter i samlingen `interior-mobler` setter dem
  inn i de fire boligene. Bolig B er speilet om x = 7200 mm, som i tegningene.
- Plasseringen følger grunnflatene i `mobler` i `data/geitevikja.modell.json`: kjøkkenøy, høyskap,
  benk langs vestveggen, sofa, spisebord, senger og baderomsinnredning står der symbolene står.
  Blokken `mobler` er ikke endret, så kollisjonen i «Gå inn» er som før.
- Det som ikke har symbol i modelldataene, er lagt til som illustrasjon: stoler, lenestoler,
  sofabord, sidebord, nattbord, tepper, lamper, gardiner fra fase E, planter, vaser, boller, bilder,
  vask og platetopp, dusjvegg, toalett og håndklær.
- Høyskapet står foran en del av vindusbåndet i vest, slik symbolet på tegningen gjør. Det er ikke
  flyttet.
- Gulv, vegger og himlinger inne er lagt over i husets egne akser, så teksturene følger huset og
  ligger likt i det nedre og det øvre huset.
- Lyskilder: pendler 34 W med lysende kuppel, downlights 9 til 16 W, bordlamper 7 til 9 W,
  gulvlampe 22 W og 10 W over speilet. Tallene er Blenders watt for punkt- og spotlys og er valgt
  etter øyemål, ikke regnet fra armaturer.
- Kameraene bygges fra `film.stills` med `kameraer_pa_nytt.bygg_pa_nytt()`. Interiørkameraene står
  vannrett og bruker `skift_y`, så loddrette linjer er loddrette i bildet.

Endringer i `data/geitevikja.modell.json` (bare blokken `film.stills`):

| Kamera | Øye (lokal mm) | Ser mot | Bildevinkel | `skift_y` | Eksponering |
|---|---|---|---|---|---|
| `inne-stue` | 3350, 3350, 4210 | 6200, 700, 4210 | 60° | -0,06 | 3,2 |
| `inne-kjokken` | 4050, 640, 4260 | 1250, 3900, 4260 | 60° | -0,06 | 3,2 |
| `inne-soverom-2` | 3750, 7950, 4160 | 6300, 6800, 4160 | 60° | -0,1 | 3,6 |

`inne-soverom-2` har ikke egen `soltid` og bruker scenens standard, 15. juni klokka 21.30. De to
andre har 21.00, som før.

### Modeller og teksturer: kilde og lisens

Alt som er hentet utenfra, kommer fra Poly Haven (polyhaven.com) og er lisensiert CC0 1.0. Det kan
brukes kommersielt uten navngivelse. Filene ligger utenfor git i
`/home/user/mcty-ressurser/modeller/` og `/home/user/mcty-ressurser/materialer/`. Adresse, md5,
opphav og lisens for hver av de 112 filene (114 MB) står i
`/home/user/mcty-ressurser/scene/interior.json`, som `hent_interior.py` skriver.

Modeller (glTF, 1k eller 2k teksturer):

| Poly Haven-id | Opphav | Lisens | Brukt til |
|---|---|---|---|
| `modern_arm_chair_01` | Vibrant Nordic | CC0 1.0 | Lenestoler i stua |
| `modern_coffee_table_01` | Amin | CC0 1.0 | Sofabord |
| `dining_chair_02` | James Ray Cock | CC0 1.0 | Spisestoler |
| `modern_ceiling_lamp_01` | James Ray Cock | CC0 1.0 | Pendler over spisebord og kjøkkenøy |
| `side_table_01` | James Ray Cock | CC0 1.0 | Sidebord i stua og nattbord |
| `potted_plant_01` | Rico Cilliers | CC0 1.0 | Stor plante i stua |
| `potted_plant_02` | Rico Cilliers | CC0 1.0 | Plante |
| `potted_plant_04` | James Ray Cock | CC0 1.0 | Liten plante på bord og benk |
| `ceramic_vase_01`, `ceramic_vase_03` | James Ray Cock | CC0 1.0 | Vaser |
| `wooden_bowl_01` | Oliver Harries | CC0 1.0 | Bolle på spisebord og kjøkkenøy |
| `hanging_picture_frame_01` | James Ray Cock | CC0 1.0 | Bilder på vegg |
| `standing_picture_frame_01` | James Ray Cock | CC0 1.0 | Liten ramme på sidebord |

Teksturer (2k, jpg):

| Poly Haven-id | Opphav | Lisens | Brukt til |
|---|---|---|---|
| `laminate_floor_03` | Dario Barresi, Charlotte Baglioni | CC0 1.0 | Gulv i oppholdsrom og soverom |
| `oak_veneer_01` | Jenelle van Heerden | CC0 1.0 | Spisebord, kjøkkenøy, sengegavl, benk i bad |
| `poly_wool_herringbone` | colormass, Rico Cilliers | CC0 1.0 | Sofa og tepper |
| `rough_linen` | colormass, Rico Cilliers | CC0 1.0 | Puter |
| `cotton_jersey` | colormass, Rico Cilliers | CC0 1.0 | Dyner og laken |
| `knitted_fleece` | colormass, Rico Cilliers | CC0 1.0 | Pledd |
| `waffle_pique_cotton` | colormass, Rico Cilliers | CC0 1.0 | Håndklær |
| `marble_01` | Rob Tuytel | CC0 1.0 | Fliser på gulv og vegg i bad |

Hentet, men ikke brukt i scenen: `ceramic_vase_02` (James Ray Cock) og `white_plaster_02`
(Rob Tuytel), begge CC0 1.0.

Laget i skriptet, uten innhold utenfra: sofa, spisebord, senger, kjøkkeninnredning (øy, skap,
benkeplate, vask, kran, platetopp, stekeovn), baderomsinnredning (servantskap, servant, speil,
toalett, dusjvegg, dusjhode, håndklær), tepper, gulvlampe, bordlamper, downlights, gulvlister,
veggfliser og bokstabel. Bildene i rammene er de som følger med rammemodellene fra Poly Haven.

Farger som er valgt: fronter grå-beige sRGB 172, 168, 156, benkeplate lys sRGB 226, 223, 215,
vegger og himling som i fase E. Nøytrale valg for illustrasjonen.

### Rendring

Rendret på leid L40S hos Higgsfield, etter kjøreboka i `FASE-C-gpu.md` med pakken fra
`tools/scene/gpuE/lag_pakke_e.sh`. Ingen KI-bildemodell er brukt på bildene.

| Jobb | Oppløsning | Stråler | Tid per bilde |
|---|---|---|---|
| Stillbilder inne (4) | 3840 x 2160 | 1024, terskel 0,008 | 182 til 199 s |
| 360 i stua (4) | 8448 x 4096 | 512, `--dicing-gulv 2` | 363 til 380 s |
| 360 på terrassene (4) | 8448 x 4096 | 256 | 159 til 172 s |

`inne-soverom-1` ble også rendret, med det gamle utsnittet fra fase E. Det er ikke publisert.

Kreditter: én leie av én L40S (71 kreditter per time) i 51 min 45 s, fra 18.30 til 19.22 UTC
13. desember 2026. Det kostet 61,24 kreditter. Av tiden gikk 49 minutter til rendring og levering og
resten til oppstart og feilen under. Leien er stoppet. Rammen var først 200 kreditter og ble
senere opphevet av eieren.

Feil som ble funnet underveis: kontrollen av `pyproj` i `tools/scene/gpuE/boks_oppsett_e.sh`
startet Blender uten `--python-use-system-env`, så Blender leste ikke `PYTHONPATH` og kontrollen
feilet selv om pakken lå der. Rendreskriptet selv hadde flagget. Kontrollen er rettet. I denne
kjøringen ble rendringen startet for hånd etter at oppsettet stoppet på kontrollen.

`pakk_scene.py` melder at scenen ikke er selvstendig, fordi den peker på
`finpuss/traer/mcty-traer.blend` i en midlertidig mappe som ikke finnes lenger. Pekeren er arvet
fra v5. Ingen bibliotek er lenket derfra, og scenen rendret riktig på den leide maskinen.

### Filer til nettsiden

Stillbilder, 1600 x 900, merket «Illustrasjon» (`tools/scene/etterarbeid_e.py stills`):

| Fil | Før | Etter |
|---|---|---|
| `assets/3d/stills/inne-stue.jpg` | 115 kB | 161 kB |
| `assets/3d/stills/inne-kjokken.jpg` | 98 kB | 167 kB |
| `assets/3d/stills/inne-soverom-2.jpg` | fantes ikke | 107 kB |

360-bilder, samme formater som i fase D og E (`tools/scene/fremkall_360.py fremkall`): 1024, 2048
og 4096 piksler brede WebP og detaljnivået 8192 i åtte fliser. Råfilene ligger i
`/home/user/mcty-ressurser/faseF/360-exr/`.

| Ståsted | Stråler | Rendertid | 4096 før | 4096 etter | 8192 i fliser, etter |
|---|---|---|---|---|---|
| `hus-nedre-a-stue` | 512 | 359 s | 187 kB | 457 kB | 1076 kB |
| `hus-nedre-b-stue` | 512 | 367 s | 171 kB | 419 kB | 1011 kB |
| `hus-ovre-a-stue` | 512 | 376 s | 174 kB | 461 kB | 1035 kB |
| `hus-ovre-b-stue` | 512 | 375 s | 162 kB | 445 kB | 1000 kB |
| `hus-nedre-a-terrasse` | 256 | 162 s | 732 kB | 730 kB | 1851 kB |
| `hus-nedre-b-terrasse` | 256 | 168 s | 795 kB | 795 kB | 2047 kB |
| `hus-ovre-a-terrasse` | 256 | 166 s | 714 kB | 720 kB | 1846 kB |
| `hus-ovre-b-terrasse` | 256 | 153 s | 681 kB | 682 kB | 1767 kB |

Stuebildene veier mer enn før fordi det er mer å se i dem. Ståsted, startretning og navn i
`assets/3d/360/360.json` er uendret, og oppføringene for `ute-fugl`, `ute-sjo` og `ute-tomta` er
de samme som før. Mappa har 122 filer som før og veier 29,0 MB (25,1 MB før). Største fil er
fortsatt `ute-sjo-4096.webp` på 944 kB. Kontrollbildene `faseD-*` fra fremkallingen er skrevet til
en midlertidig mappe og ikke lagt i git, så de gamle står urørt.

### 3D-visningen i nettleseren

`tools/mobler_web.py` tegner forenklede møbler fra de samme grunnflatene i `mobler`: sofa med
armlener og puter, lenestoler, bord med bein, stoler, senger med gavl, dyne og puter, skap med
sokkel og benkeplate, pendler, gulvlampe, planter, tepper og nattbord. `bygg_modell.py` kaller den
i `bygg_interior()` i stedet for å tegne én kloss per møbel. Møblene ligger i de samme gruppene
som før (`e1`, `e2`), så viseren er uendret.

    python3 docs/3d-geitevikja/tools/bygg_modell.py data/geitevikja.modell.json -o raa.glb --interior inne.glb
    python3 docs/3d-geitevikja/tools/bak_ao.py --hus raa.glb hus-ao.glb --inne inne.glb inne-ao.glb
    npx @gltf-transform/cli@4.5.1 draco inne-ao.glb assets/3d/geitevikja-interior.glb

Bare `assets/3d/geitevikja-interior.glb` er skrevet. `geitevikja.glb` er ikke rørt.

| | Før | Etter |
|---|---|---|
| `geitevikja-interior.glb` | 87 kB | 148 kB |
| Samme fil gzippet, slik testen måler | 40 kB | 78 kB |
| Trekanter i visningen «Gå inn» (skrivebord, lav profil) | 163 450 | 168 510 |
| Tegnekall samme sted | 57 | 72 |

Interiørfilen hentes først når en etasje velges eller «Gå inn» brukes, så vekten før modellen kan
brukes er uendret (1022 kB mot taket på 1500 kB). Med alle detaljer er vekten 1897 kB mot taket på
5000 kB.

### Tekster

- `prosjekter/geitevikja/index.html` og `prosjekter/geitevikja/bolig/index.html`: nye alt-tekster
  for `inne-stue` og `inne-kjokken`, ny bildetekst for `inne-kjokken`, og ny figur
  `inne-soverom-2` med alt-tekst og bildetekst.
- Boligsiden: overskriften over interiørbildene er «Stue, kjøkken og soverom». Avsnittet under
  sier at møbler, lamper, tekstiler, planter, kjøkkeninnredning og overflater er illustrasjon,
  ikke materialvalg, og ikke sier hva som følger med boligen.
- Inngangssiden: møblene i 3D-visningen omtales som «forenklede former», ikke «enkle volumer».
- `tools/lag_sider.py` har de samme tekstene. Boligsiden er skrevet av skriptet.

### Kontroll

Før og etter, alle under 400 kB (`tools/scene/kontroll_f.py`):

- `kontroll/faseF-inne-stue.jpg`, `kontroll/faseF-inne-kjokken.jpg`: stillbildene før og etter.
- `kontroll/faseF-inne-soverom-2.jpg`: det nye bildet.
- `kontroll/faseF-inne-360-<punkt>.jpg`: de åtte 360-bildene før og etter.
- `kontroll/faseF-inne-web.jpg`: «Gå inn» i 3D-visningen før og etter.

Tester:

Kjørt 13. desember 2026 fra repo-rota, etter at alle filene var på plass. Port 8791 var opptatt
av en annen agents server med en annen arbeidskopi, så serveren her gikk på 8793
(`python3 -m http.server 8793`).

| Test | Resultat |
|---|---|
| `node tools/test_kommentar.js http://localhost:8793 <mappe>` | 38 OK, 0 feil |
| `node tools/test_ar.js http://localhost:8793 <mappe>` | 32 OK, 0 feil |
| `node tools/test_sol_utsikt.js http://localhost:8793 <mappe>` | 49 OK, 0 feil |
| `node tools/test_360.js http://localhost:8793 <mappe>` | 123 OK, 0 feil |
| `node tools/test_sol.mjs` | 42 OK, 0 feil |

Ingen fil i git er over 1 MB. Største fil i denne endringen er `ute-sjo-4096.webp`, som ikke er
endret, og av de endrede er det `hus-nedre-b-terrasse-4096.webp` på 795 kB.

### Svakt eller ikke testet

- Senga, sofaen og kjøkkenet er laget i skriptet og er enklere enn modellene fra Poly Haven. Dyna
  ser stiv ut, og soverombildet er det svakeste av de tre.
- Det er ikke dørblader i døråpningene inne. Åpningene står åpne, som i fase E.
- Høyskapet dekker en del av vindusbåndet i vest i kjøkkenet. Det følger tegningssymbolet, men
  bør avklares med arkitekten.
- Lysstyrken på lampene er satt etter øyemål. Eksponeringen inne er løftet 3,2 til 3,6 trinn over
  utescenen, så det som ses gjennom vinduene er lysere enn i utebildene.
- 360-bildene inne har sola klokka 21.30, stillbildene 21.00 (soverommet 21.30).
- Utebildene og filmen er ikke rendret på nytt her. Der de viser inn gjennom vinduene, er det
  fortsatt den gamle møbleringen. 360-bildene ute (`ute-*`) er heller ikke rendret på nytt.
- Scenen bygger på v5. Rettelsen av muren i vest som gjøres i utescenen i fase F, er ikke med, så
  360-bilder med utsikt mot vest kan vise den gamle bergflaten.
- Skyggene i interiørfilen til nettleseren (AO) er bakt uten omgivelsesfilen.
- Møblene i nettleseren er forenklede former og ligner ikke i detalj på møblene i bildene.
- I 360-bildene fra stua står en spisestol tett ved ståstedet og blir stor når en ser rett ned.
- Bad og soverom i 1. etasje er møblert og ble sett på i forhåndsvisning i lav oppløsning, men er
  ikke rendret i full kvalitet og er ikke med i noe publisert stillbilde.
- Ikke testet på fysisk mobil. Testene er kjørt i Chromium med programvaregrafikk.
- `interior_f.py` er kjørt én gang i sin endelige form. Scenen er ikke bygget fra bunnen av
  (`bygg_scene.py`) med de nye møblene, bare fra v5.
