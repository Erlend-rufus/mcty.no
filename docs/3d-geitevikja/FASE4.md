# Fase 4: film og stillbilder

Status: ferdig med kjente avvik, se under. Fargene er godkjent av MCTY som arbeidsfarger,
møblering er lagt inn som illustrasjon, og Higgsfield er brukt på sju av ni stillbilder.
Eksteriørbildene har terreng og strandlinje fra Kartverkets høydedata.

Film og stillbilder er rendret i Blender (Cycles) fra de samme GLB-filene som
webviseren bruker. Kameraer, dato og klokkeslett ligger i modelldataene.

## Hva som er bygget

- `docs/3d-geitevikja/tools/render_film.py`: importerer GLB-filene i Blender, setter sol
  for tomtas posisjon og rendrer stillbilder og filmbilder.
- `docs/3d-geitevikja/tools/etterarbeid.py`: brenner «Illustrasjon» inn i hvert bilde og
  i filmen, og komprimerer.
- `data/geitevikja.modell.json`: seksjonen `film` med kameraer, kamerabane og tidspunkt
  for sola, og seksjonen `mobler` med møbler og kjøkkeninnredning for bolig A. Bolig B
  speiles i byggeskriptet.
- `assets/3d/geitevikja-interior.glb`: interiøret med møbler, 50 kB.
- `assets/3d/film/geitevikja.mp4`: gjennomflyging, 24 sekunder, 960 x 540, uten lyd.
- `assets/3d/stills/*.jpg`: ni stillbilder, 1600 x 900.
- `docs/3d-geitevikja/tools/hent_hoyde.py` og `docs/3d-geitevikja/data/hoyde.json`:
  terrenghøyder rundt tomta fra Kartverket, brukt av `render_film.py --omgivelser`.
- `prosjekter/geitevikja/index.html` og `css/site.css`: seksjonene «Film» og «Bilder».

## Møblering

Møbler og kjøkkeninnredning er enkle bokser med antatte standardmål. De er ikke hentet
fra tegningene, og de står i en egen seksjon i modelldataene slik at `interior.py` ikke
skriver over dem. Nettsiden sier at de er illustrasjon. Sanitærutstyr er ikke modellert,
så det finnes ikke noe bilde av bad.

## Terreng og strandlinje

De første eksteriørbildene hadde landskap som bildemodellen fant på. Sjøen lå i riktig
himmelretning, men for nær og for lavt under husene. Det er rettet:

- `hent_hoyde.py` henter høyder fra Kartverkets høydedata-API (DTM1 på land,
  dybdekurver i sjø) i tre rutenett rundt tomta: 2 m ut til 150 m, 5 m ut til 350 m
  og 50 m ut til 3 km. Lisensen er CC BY 4.0, og sidene krediterer Kartverket.
- `render_film.py --omgivelser` bygger terrenget av rutenettene og legger en havflate
  på kote 0. Tomtas eget terreng fra tegningene ligger oppå, med en jevn overgang på
  12 m ut til høydemodellen.
- Målt i høydemodellen er det 57 m fra det nedre huset og 76 m fra det øvre til
  nærmeste sjø, som ligger rett vest for husene. Høydemodellen viser 23 til 25 m ved
  hushjørnene og 20 til 33 m langs tomtegrensen, som stemmer med tegningenes kote 21
  til 31. Tallene er ikke brukt på nettsiden, fordi MCTY ikke har godkjent dem.
- Kameraene er flyttet så sjøen kommer med der den faktisk er. «Fra sjøsiden» viser nå
  terrassefasadene fra vest, uten sjø i bildet. «Fra vika» er nytt og viser husene på
  avstand over vika. Fugleperspektivet er tatt fra sørøst med vika bak husene.

## Higgsfield

Sju bilder er bearbeidet med Seedream 5.5 hos Higgsfield: fra sjøsiden, fra vika, fra
sør, fra parkeringen, fugleperspektivet, stue og kjøkken. Det går i to steg for
eksteriørene:

1. **Materialer.** Blender-renderet med terreng og havflate sendes inn som referanse,
   og instruksen ber om nye overflater og nytt lys på bygningene med alle kanter på
   samme sted.
2. **Landskap.** Resultatet sendes inn på nytt, og den jevne terrengflaten byttes til
   svaberg, lyng og furu og den blå flaten til sjø. Instruksen sier at terrengformen
   og strandlinjen skal ligge der de ligger i referansen.

Etter steg 2 limes bygningene, støttemurene og rekkverkene fra steg 1 inn igjen med en
maske fra Blender (`render_film.py --maske`). Det som er bygget kommer altså aldri fra
landskapssteget. Kontrollen før sammensetting:

- Kantene i Blender-renderet er sammenliknet med kantene i steg 1 innenfor masken.
  Beste overlapp var uten forskyvning i fire bilder og én piksel i det femte.
- Kantene i steg 1 og steg 2 hadde beste overlapp uten forskyvning i alle fem.
- Strandlinjen fra Blender-renderet er lagt oppå resultatet og sett over for de tre
  bildene med sjø. Den følger.

Forkastet underveis:

- I den første runden, før terrenget kom inn: flere forsøk der støttemurene fikk ny
  form, husene ble flyttet eller sjøen ble lagt på feil sted.
- Første landskapsforsøk fra vest i denne runden: bildemodellen la en sti i
  forgrunnen. Kjørt på nytt uten.
- Soverom i 2. etasje: det ble lagt inn en terrassedør og sjøutsikt. Bildet er tatt ut.
- Soverom i 1. etasje: sjø utenfor vinduet. Bildet er tatt ut.

Kjente avvik i bildene som er brukt:

- **Bergoverflate og vegetasjon er laget av en bildemodell.** Terrengformen og
  strandlinjen er fra høydemodellen, men hvor det er berg, lyng og trær er ikke stedet
  slik det er.
- **Omgivelsene er ryddet for alt som er bygget.** Kartverket fører området rundt som
  blant annet industriområde og tettbebyggelse. Nabohus, veier, kaier og annet som
  finnes i dag, er ikke med i bildene. Sidene sier det.
- **Høydemodellen viser terrenget da det ble skannet**, ikke terrenget etter utbygging,
  og den er 2 m grov nær tomta. Overgangen mellom tomtas terreng og høydemodellen er
  en tolkning.
- **Fjernt terreng er grovt.** Utenfor 350 m er rutenettet 50 m.
- Kjøkkenbildet har fått en oppvaskkum som ikke er modellert.
- Kledningen er vist som lys, stående trekledning. Tonen følger arbeidsfargen, men
  bordbredde og overflate er bildemodellens valg, ikke arkitektens.

Filmen er ikke bearbeidet og er ikke rendret på nytt. Den viser fortsatt modellen i
arbeidsfarger på en nøytral flate, uten terrenget rundt. En prøve med terrenget i
arbeidsfarger ga ikke et bedre resultat.

Kostnad: 31 bilder i Seedream 5.5 og ett i GPT Image 2.6.

## Slik bygges det på nytt

```
pip install bpy pyproj pillow numpy scipy trimesh mapbox_earcut
cd docs/3d-geitevikja/tools
python3 bygg_modell.py ../../../data/geitevikja.modell.json -o /tmp/raa.glb --interior /tmp/inne.glb
python3 hent_hoyde.py ../../../data/geitevikja.modell.json -o ../data/hoyde.json
python3 render_film.py ../../../data/geitevikja.modell.json /tmp/raa.glb /tmp/inne.glb /tmp/ut --omgivelser ../data/hoyde.json
python3 etterarbeid.py /tmp/ut ../../..
```

`--prove` rendrer små bilder med få stråler. `--kun <id>` rendrer bare stillbilder som
begynner med den id-en. `--maske` rendrer hvite masker av alt som er bygget. Bildene som skal bearbeides sendes til Higgsfield før
`etterarbeid.py`, og resultatet legges tilbake i `stills`-mappen med samme filnavn.

## Sol

Solretningen er regnet ut med NOAA-formlene for tomtas posisjon, 60,350 N og 5,124 Ø,
den 15. juni 2027 klokka 17.00 norsk sommertid: asimut 245,8 grader, høyde 39,4 grader.
Tidspunktet er valgt fordi ettermiddagssola står på terrassefasadene. Det er ikke en
solstudie. De bearbeidede bildene følger ikke denne solretningen nøyaktig.

## Akseptansekriteriene

| Kriterium i `PLAN.md` | Resultat |
|---|---|
| Fotorealistisk film og stillbilder | Delvis. Seks stillbilder er bearbeidet, filmen og de to planbildene er rene modellrendre |
| Filmen ligger i hero | Avvik. Filmen ligger i egen seksjon under 3D-visningen, se under |
| Én gjennomflyging på 20 til 30 sekunder, uten lyd | 24 sekunder, uten lydspor |
| Seks til åtte stillbilder | Åtte: tre eksteriør, stue, kjøkken, fugleperspektiv og to planbilder. Soverom og bad mangler |
| Alle merket «Illustrasjon» i selve bildet | Brent inn i alle åtte bildene og i hvert filmbilde |
| Reell solvinkel for stedet | Regnet ut for renderne, se over |
| Film under 3 MB | Se vekttabellen |

Vekt:

| Ressurs | Størrelse | Tak i planen |
|---|---|---|
| Film, 576 bilder, H.264 | 656 kB | 3 MB |
| Posterbilde til filmen | 24 kB | 150 kB |
| Stillbilder, åtte stykker | 89 til 191 kB hver, 1,2 MB til sammen | ikke satt |

Stillbildene lastes først når de rulles inn i synsfeltet.

Testet i Chromium mot en lokal kopi: filmen hentes ikke før den rulles inn i synsfeltet,
den starter da av seg selv, pauseknappen virker, og med redusert bevegelse starter den
først ved trykk. Alle åtte bildene laster. Romvelgeren virker med møblert interiør.

## Avvik fra planen

- **Filmen er ikke fotorealistisk**, se avsnittet om Higgsfield.
- **Soverom og bad mangler blant bildene.**
- **Filmen ligger ikke i hero.** Hero på prosjektsiden er 3D-visningen med posterbilde,
  og planen krever at førstevisningen ikke venter på tunge ressurser. Filmen hentes
  først når den kommer i synsfeltet, og starter ikke ved redusert bevegelse.
- **Planen legger bearbeidingen til Higgsfields Blender-miljø.** Her er det brukt
  bildemodell på ferdige rendre i stedet, fordi geometrien da kan kontrolleres mot
  renderet bilde for bilde.
- **Kartgrunnlag er ikke brukt.** Kartrettighetene er ikke avklart, så det ligger ingen
  bakketekstur i noe bilde.
