# Fase 4: film og stillbilder

Status: ferdig med kjente avvik, se under. Fargene er godkjent av MCTY som arbeidsfarger,
møblering er lagt inn som illustrasjon, og Higgsfield er brukt på fem av åtte stillbilder.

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
- `assets/3d/stills/*.jpg`: åtte stillbilder, 1600 x 900.
- `prosjekter/geitevikja/index.html` og `css/site.css`: seksjonene «Film» og «Bilder».

## Møblering

Møbler og kjøkkeninnredning er enkle bokser med antatte standardmål. De er ikke hentet
fra tegningene, og de står i en egen seksjon i modelldataene slik at `interior.py` ikke
skriver over dem. Nettsiden sier at de er illustrasjon. Sanitærutstyr er ikke modellert,
så det finnes ikke noe bilde av bad.

## Higgsfield

Fem bilder er bearbeidet med Seedream 5.5 hos Higgsfield: fra sjøsiden, fra sør, fra
parkeringen, stue og kjøkken. Blender-renderet sendes inn som referanse, og instruksen
ber om nye overflater og nytt lys med alle kanter på samme sted.

Hvert resultat er kontrollert ved å legge kantene fra Blender-renderet oppå resultatet.
Kontrollen er gjort med øyet, ikke målt. Resultater som brøt med modellen er forkastet:

- Første forsøk fra sjøsiden: støttemurene fikk ny form, og det ble lagt inn fjord og
  holmer.
- Andre forsøk fra sjøsiden: sjø i horisonten og dører der tegningen har vinduer.
- Fugleperspektivet: terrengutsnittet ble til et platå med stup. Bildet på siden er
  Blender-renderet.
- Soverom i 2. etasje: det ble lagt inn en terrassedør og sjøutsikt. Bildet er tatt ut.
- Soverom i 1. etasje: sjø utenfor vinduet. Et nytt forsøk ble ikke ferdig. Bildet er
  tatt ut.

Kjente avvik i bildene som er brukt:

- Landskapet utenfor tomta er oppdiktet lynghei. Det er ikke slik det ser ut på stedet,
  og nettsiden sier det.
- Støttemuren i bildet fra sør har fått et lyst betongfelt under den mørke muren.
- Kjøkkenbildet har fått en oppvaskkum som ikke er modellert.
- Kledningen er vist som lys, stående trekledning. Tonen følger arbeidsfargen, men
  bordbredde og overflate er modellens valg, ikke arkitektens.

Filmen er ikke bearbeidet. Bildemodeller holder ikke geometrien fast når kameraet
flytter seg, så filmen viser modellen i arbeidsfarger.

Kostnad: 11 bilder i Seedream 5.5 og ett i GPT Image 2.6.

## Slik bygges det på nytt

```
pip install bpy pyproj pillow numpy scipy trimesh mapbox_earcut
cd docs/3d-geitevikja/tools
python3 bygg_modell.py ../../../data/geitevikja.modell.json -o /tmp/raa.glb --interior /tmp/inne.glb
python3 render_film.py ../../../data/geitevikja.modell.json /tmp/raa.glb /tmp/inne.glb /tmp/ut
python3 etterarbeid.py /tmp/ut ../../..
```

`--prove` rendrer små bilder med få stråler. `--kun <id>` rendrer bare stillbilder som
begynner med den id-en. Bildene som skal bearbeides sendes til Higgsfield før
`etterarbeid.py`, og resultatet legges tilbake i `stills`-mappen med samme filnavn.

## Sol

Solretningen er regnet ut med NOAA-formlene for tomtas posisjon, 60,350 N og 5,124 Ø,
den 15. juni 2027 klokka 17.00 norsk sommertid: asimut 245,8 grader, høyde 39,4 grader.
Tidspunktet er valgt fordi ettermiddagssola står på terrassefasadene. Det er ikke en
solstudie. De bearbeidede bildene følger ikke denne solretningen nøyaktig.

## Akseptansekriteriene

| Kriterium i `PLAN.md` | Resultat |
|---|---|
| Fotorealistisk film og stillbilder | Delvis. Fem stillbilder er bearbeidet, filmen og tre bilder er rene modellrendre |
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
| Stillbilder, åtte stykker | 42 til 195 kB hver, 1,1 MB til sammen | ikke satt |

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
