# Fase C: sanntid i nettleseren

Mål (PLAN-REALISME.md, fase C): 3D-visningen i nettleseren skal ligne et sted og ikke en
modell av klosser, og fortsatt virke på en vanlig mobil. Geometrien på tomta er ikke
endret. Alt som er lagt til her, er illustrasjon av vegetasjon, overflater og lys.

Dette dokumentet gjelder nettleserdelen: `assets/3d/viser*.js`, vendor-bunten og
koblingen mot biblioteket fra fase B. Den kanoniske Blender-scenen står i
`FASE-C-scene.md` (gren `claude/real-scene`), nabobyggene i `FASE-C-nabobygg.md` (gren
`claude/real-nabobygg`). Begge grenene er flettet inn i `claude/real-web`, se «Grener».

## Hva som er gjort

| Område | Før | Nå |
|---|---|---|
| Vegetasjon | Ett glattet kronetak (nettet `vegetasjon`) | 929 trær og 1 506 krattpunkter fra laserdataene, tegnet som tremodeller fra biblioteket i tre detaljnivåer. Med klynger rundt de høyeste buskene blir det 5 065 planter. Kronetaket er skjult, men brukes fortsatt i solberegningen. |
| Treslag | Ingen | Samme treslag på samme sted som i Blender-scenen, lest fra en tabell som eksporteres fra scenen. |
| Terreng | Farger etter støy og helning | Berg, lyng, gress, mose og fjære etter bibliotekets terrengoppskrift og splat-kart, med teksturer. Detaljtekstur nær kameraet. Planert flate på tomta vises som grus. |
| Kledning | Lys arbeidsfarge med tegnede fuger | Trekledning fra biblioteket: stående bord med struktur og ulik tone fra bord til bord. Fargen leses fra modelldataene, der hovedscenen har skrevet den. |
| Nabobygg | Lyse volumer fra kronetaksberegningen | Egen fil med målt takomriss, gesims- og mønehøyde og takform. Vegger med kledning og farge, mørke tak, vinduer. |
| Himmel og lys | Regnet gradient, halvkulelys | Himmelbilder fra biblioteket som bakgrunn, HDR-himmelen som omgivelseslys, sollys i samme styrkeforhold som i biblioteket. Dis i horisontfargen. |
| Sjø | Regnede krusninger | Normalkart i to lag og speiling av himmelbildet. |
| Lasting | Alt før visning, ett nivå | Huset først, deretter omgivelser, så teksturer, himmel og trær. Tre kvalitetsprofiler, valgt automatisk. |
| Skyggekart | Tegnet på nytt i hvert bilde | Tegnes bare når sola, kartet eller det som kaster skygge endres. |
| Kildelag | Kronetaket som «Hentet fra Kartverket» | Trær, kratt og nabobygg som «Hentet fra Kartverket». Treslag, trekledning, veggfarger og vinduer utenfor tomta som «Antatt eller tolket». |

Før- og etterbilder ligger i `kontroll/faseC-web-for-*.jpg` og
`kontroll/faseC-web-etter-*.jpg`, se «Kontrollbilder».

## Filer

- `assets/3d/viser-traer.js` (ny): trær og kratt. Se «Trær».
- `assets/3d/geitevikja-traer.json` og `geitevikja-traer-fjern.webp` (nye): plassering,
  høyde, bredde og treslag per plante, og kryssplanbildene samlet i ett bilde. Lages av
  `docs/3d-geitevikja/tools/bygg_web_traer.py`. Egen fil fordi `/docs/` er sperret på
  nettstedet.
- `docs/3d-geitevikja/data/treslag-scene.json` (ny): treslag, bredde og dreining per
  plante, eksportert fra Blender-scenen med `tools/eksporter_treslag.py` (ny).
- `assets/3d/geitevikja-nabobygg.glb`: fra `claude/real-nabobygg`, koblet inn med
  `data-glb-nabobygg` på viserens element.
- `assets/3d/viser-lys.js`: skrevet om. Terreng, flatene på huset og nabobyggene,
  himmel, omgivelseslys og sjø, og stegvis lasting av teksturene (`detaljer()`).
- `assets/3d/viser.js`: kvalitetsprofiler, måling av bildetid, steg to i lastingen
  (`rot.viserAlt`), skyggekart ved behov, nabobygg fra egen fil.
- `assets/3d/viser-sol.js`: strålene i solstudien går fortsatt mot det målte kronetaket,
  ikke mot de tegnede trærne. Teksten om skygger er oppdatert.
- `assets/3d/viser-kilder.js`: nett med gjennomsiktig form (trærne) får klassefargen
  uten å miste formen.
- `assets/3d/vendor/three-viser.min.js`: bygd på nytt, se «Vendor-bunten».
- `assets/3d/geitevikja-poster.jpg`: tatt på nytt fra viseren, med trær, teksturer og
  nabobygg.
- `data/geitevikja.modell.json`: `kilder.deler.traer` og `kilder.deler.nabovindu` (nye),
  `kilder.deler.vegetasjon` og `kilder.deler.nabobygg` (omskrevet), og nye punkter i
  `kilder.generelt` (trekledning, treslag, veggfarger utenfor tomta).
  `materialer.kledning.tre` kommer fra `claude/real-scene` og er ikke endret her.
- `prosjekter/geitevikja/index.html` og `bolig/index.html`: `data-traer` og
  `data-glb-nabobygg` på viseren, og ny tekst under viseren.
- `docs/3d-geitevikja/tools/faseC_bilder.js` (ny): kontrollbilder og målinger.
- `docs/3d-geitevikja/tools/test_sol_utsikt.js` og `test_kommentar.js`: tilpasset, se
  «Tester».
- `docs/3d-geitevikja/tools/poster.mjs`: venter på alle detaljer og bruker høy profil.
- `docs/3d-geitevikja/tools/vendor/` (ny): byggeoppskriften for vendor-bunten.

## Stegvis lasting

Ingenting av 3D-visningen hentes før trykk på «Åpne 3D-modellen».

1. Kode, modelldata og husfilen. Modellen kan brukes: dreie, zoome, etasjer, rom.
2. Omgivelsesfilen (terreng, sjø, kronetak) og nabobyggfilen, parallelt.
3. Parallelt: teksturer til hus og terreng, himmelbilder, HDR-himmel, og trærne.
   Trærne kommer i to steg: først plasseringene og fellesbildet, så alle trær vises
   som kryssplan, deretter tremodellene.

Hvert steg tegner bildet på nytt når det er ferdig. Feiler et steg, står det forrige:
uten trær vises kronetaket, uten teksturer vises fargene, uten nabobyggfilen vises de
gamle volumene fra omgivelsesfilen. `rot.viserAlt` er et løfte som oppfylles når alt er
lastet eller har falt ut. Det brukes av testene og av `poster.mjs`.

## Kvalitetsprofiler

Profilen velges når viseren starter (`velgProfil` i `viser.js`):

| Profil | Velges for | Innhold |
|---|---|---|
| `hoy` | Skrivebord | Alle teksturer og normalkart, omgivelseslys fra HDR-himmelen, hele tremodeller nær kameraet, detaljtekstur og normalkart i terrenget, kratt kaster skygge |
| `middels` | Mobil og nettbrett (grov peker eller liten skjerm) | Normalkart på de viktigste flatene, omgivelseslys fra HDR-himmelen, færre hele tremodeller, ingen normalkart i terrenget, trær over 3 m kaster skygge |
| `lav` | Datasparing, lite minne eller få kjerner, og når nettleseren tegner uten skjermkort | Bare fargeteksturer, halvkulelys i stedet for HDR-himmelen, ingen hele tremodeller, bare trær over 5 m kaster skygge, pikseltetthet inntil 1,5 |

Tegner nettleseren uten skjermkort (programvare-GL), settes pikseltettheten til 0,67.
Bildet blir da uskarpt, men modellen kan dreies.

Viseren måler tiden mellom bildene mens den tegner sammenhengende. Er medianen av 20
bilder over 45 ms, senkes profilen ett trinn. Den heves ikke igjen i samme besøk.
`data-kvalitet="hoy|middels|lav"` på viserens element låser profilen. Hendelsen
`viser:kvalitet` sier fra til tilleggene, og `rot.viserKvalitet()` gir profilen, målt
bildetid og hvor mange ganger den er senket.

Tak i vanlig visning, kontrollert i `test_sol_utsikt.js`: under 300 000 trekanter og
100 tegnekall per bilde i alle profiler. Bilder der skyggekartet tegnes på nytt, er
tyngre. Se «Målinger».

## Trær

Kilde: `docs/3d-geitevikja/data/traer.json` fra fase A (FASEA-traer.md). Hvert tre står
der laserdataene viser en trekrone, med målt høyde og kroneradius. Kratt er ruter på
2 m med vegetasjon på 2 til 5 m som ikke lar seg skille i enkelttrær.

`bygg_web_traer.py` gjør dataene om til én rad per plante. Modellen i biblioteket er
1 m høy og skaleres til målt høyde.

### Treslag

Laserdataene sier ikke hvilket treslag et tre er. Fase A tolket kroneformen som
bartre, løvtre eller usikker. Treslaget velges i Blender-scenen: `velg_art()` i
`tools/scene/vegetasjon.py`, med frøet `FRO + 2` der `FRO = 20261212` står i
`tools/scene/felles.py`. Regelen bruker kroneform, høyde, hvor tett trærne står,
terrengformen, koten og avstanden til bygg. De tre siste kommer fra scenens egne
terrengkart, som ikke finnes i nettleseren.

Nettleseren regner derfor ikke regelen på nytt. Den leser resultatet:

1. `tools/eksporter_treslag.py` åpner den bygde scenen og skriver
   `data/treslag-scene.json`: treslag, plassering, høyde, bredde og dreining for hvert
   objekt `tre_<art>_<rad>` og `kratt_<art>_<rad>`, der `rad` er raden i `traer.json`.
2. `bygg_web_traer.py` slår opp hver rad i tabellen. Trær får treslag og dreining fra
   scenen, målt høyde fra `traer.json`, og samme forhold mellom bredde og høyde som i
   scenen. Kratt får plassering, høyde, bredde, treslag og dreining fra scenen.
3. Planter scenen har utelatt, utelates også her: 4 trær og 209 krattruter.

Resultat (929 trær og 1 506 krattpunkter): furu 688, bjørk 441, gran 121, einer 349,
busk 836. Største avvik i plassering mellom scenen og `traer.json` er 0,0 m.

Uten tabellen bruker `bygg_web_traer.py` en egen regel (`treslag()` og `krattslag()`,
fast trekning etter plantens posisjon). Den er reserve, og gir ikke samme treslag som
scenen.

Tabellen må eksporteres på nytt når scenen bygges på nytt:

    python3 docs/3d-geitevikja/tools/eksporter_treslag.py
    python3 docs/3d-geitevikja/tools/bygg_web_traer.py

Scenen har to til tre modellvarianter per treslag. Nettleseren har én modell per
treslag og varierer høyde, bredde, dreining og fargetone.

### Klynger

Busk- og einermodellen har få og store greiner. Skalert opp til en krattrute på 3 til
5 m ser én modell ut som en stor bregne. Krattpunkter med busk eller einer på 2,2 m og
over tegnes derfor som en klynge (`KLYNGE` i `viser-traer.js`): hovedbusken med målt
høyde og smalere krone, og to eller tre lavere busker tett rundt. Plasseringen av
følgebuskene er fast per plante.

### Detaljnivå

Valgt per plante før hver tegning, etter avstand delt på trehøyde:

- nær: hele modellen (LOD0, 740 til 930 trekanter), som instanser per treslag
- middels: forenklet modell (LOD1, 110 til 300 trekanter), som instanser per treslag
- fjern: to kryssende plan med bilde av treet. Alle treslag ligger i ett nett med ett
  felles bilde, så alt som står langt unna tegnes i ett tegnekall

Planter utenfor synsfeltet tegnes ikke i de to nærmeste nivåene. Hvert nivå har et tak
for antall trekanter per profil (`BUDSJETT` i `viser-traer.js`). Når taket er nådd,
tegnes resten ett nivå enklere, nærmeste plante først.

Bladverket i biblioteket er mørkt, og himmellyset er blått. Fargen løftes og varmes
derfor per treslag (`LOFT` og `FARGETONE`), og hver plante får litt ulik tone. Trærne
tar bare halvparten av omgivelseslyset, ellers blir bladverket blekt. Tynne kvister
forsvinner i de små utgavene av bildene, så dekningen økes med avstanden.

### Skygger og solstudie

Trærne som tegnes, bytter detaljnivå når kameraet flytter seg. Skyggene kastes derfor
av egne, faste instanser (LOD1) som bare tegnes i skyggekartet. Hvor mange som er med,
følger profilen og rekkevidden til skyggekartet. Bakken mørknes i tillegg litt under
hver krone, også der skyggekartet ikke rekker.

Solstudien (soltider for terrassene) regner stråler mot det målte kronetaket, som før.
Kronetaket ligger i scenen, men er skjult. Bildet viser altså skygger fra tegnede trær,
mens tallene regnes mot målt kronetak. De to følger hverandre, men er ikke like i
detalj. `rot.viserTraer.vis(false)` viser kronetaket og skjuler trærne. Det brukes i
kontrollen av skyggekartet.

## Terreng

Terrenget følger `assets/3d/bibliotek/terreng/terrengoppskrift.js`: splat-kartet
(400 x 400 m, 1 m ruter) gir andelen berg, gress og mose, resten er lyng, og fjæra
regnes fra høyden. Utenfor kartet (fjernterrenget) regnes andelene fra helning og støy
som før. Hver klasse har fargetekstur fra biblioteket. I profilen `hoy` kommer
normalkart for berg og lyng, og en finere gjentakelse av teksturen nær kameraet. Den
planerte flata på tomta vises med grustekstur.

GLB-filene for hus og terreng har verken UV eller normaler. Teksturene legges derfor på
etter posisjon i verden.

## Kledning

Kledningen vises som tre (eierens beslutning), med trekledningen fra biblioteket:
stående bord med struktur fra fargekartet og litt ulik tone per bord.

Farge og bordbredde leses fra `data/geitevikja.modell.json`, `materialer.kledning.tre`,
som hovedscenen har skrevet:

- `farge` [0,76, 0,65, 0,51] (sRGB) er grunnfargen
- `bordbredde_mm` 148 er bredden på bordene. `spalte_mm` brukes ikke, fugene tegnes
  med fast bredde
- `farger_srgb.graning` brukes til en svak gråning på værutsatte bord

Mangler nøkkelen, brukes `TREFARGE` i `viser-lys.js`. Fyllfargen fra fasadetegningene
(`materialer.kledning.farge`) brukes ikke på treet. Nabobyggene bruker samme
kledningstekstur, men beholder sine egne veggfarger.

## Himmel, lys og sjø

- Bakgrunn: himmelbildene `lettskyet` (høy sol) og `ettermiddag` (lav sol) fra
  biblioteket, blandet etter solhøyden og dreid så sola i bildet står der
  `viser-sol.js` har satt den.
- Omgivelseslys: de små HDR-bildene gjøres om med PMREM. Bildene er rene himler, speilet
  under horisonten. Under horisonten legges derfor bakkens farge inn, og metningen over
  dempes litt. Uten dette blir alt i skygge blålilla. Laveste profil beholder
  halvkulelyset.
- Sollyset eies av `viser-sol.js`. Styrken er satt så forholdet mellom sol og himmel er
  som i biblioteket. Nøytral tonemapping, eksponering 0,9. Omgivelseslyset er satt til
  1,8 og den bakte skyggen i kroker stopper på 0,3, så vegger i skygge ikke blir svarte.
- Dis: i horisontfargen, lest av himmelbildet.
- Sjø: normalkart i to lag, speiling av himmelbildet etter innfallsvinkel.

## Nabobygg

`assets/3d/geitevikja-nabobygg.glb` (29 kB) lastes sammen med omgivelsene når
`data-glb-nabobygg` står på viserens element. Nettene `nabobygg` i omgivelsesfilen
fjernes da. Filen har tre flater:

- vegg: egne farger per bygg (`COLOR_0`), tegnet med kledningsteksturen
- tak: mørk takflate
- vindu: mørkt glass

Alle tre har materialet `nabobygg` i viseren. Vegg og tak har kilden `nabobygg`,
vinduene `nabovindu`. Lastes ikke filen, vises de gamle volumene, og det skrives en
advarsel i konsollen.

## Kildelaget

- `traer` (ny): «Trær og kratt utenfor tomta», klasse «Hentet fra Kartverket». Teksten
  sier at treslaget er tolket og at trærne som tegnes, er illustrasjoner.
- `vegetasjon`: omdøpt til «Kronetak utenfor tomta, brukt i solstudien».
- `nabobygg`: «Hentet fra Kartverket». Teksten er skrevet om til målt takomriss, gesims-
  og mønehøyde og takform.
- `nabovindu` (ny): «Vinduer på bygg utenfor tomta», klasse «Antatt eller tolket».
- `generelt`: «Trekledning», «Treslag» og «Veggfarger på bygg utenfor tomta», alle
  «Antatt eller tolket».

Teksten under viseren sier nå at trærne er plassert etter laserdata, med målt høyde og
kronebredde, at treslaget er tolket, at trærne er tegnet som illustrasjoner, og at
veggfarger og vinduer på nabobyggene ikke er målt.

## Vendor-bunten

`assets/3d/vendor/three-viser.min.js` er three.js r187 bygd med esbuild 0.28.2 fra
`docs/3d-geitevikja/tools/vendor/entry.js`, som lister nøyaktig det viseren bruker.
Nytt i fase C: `InstancedMesh`, `TextureLoader`, `CanvasTexture`, `PMREMGenerator`,
`HDRLoader`, `Frustum`, `Sphere`, `Matrix4`, `Quaternion` og noen konstanter.

    sh docs/3d-geitevikja/tools/vendor/bygg.sh

Skriptet installerer three og esbuild i en midlertidig mappe (ikke i repoet), bygger
bunten og kopierer Draco-dekoderen som følger samme three-versjon. En ny bygging ga
filer som er like byte for byte med dem som ligger i repoet.

| | Rå | Gzip |
|---|---|---|
| Før | 651 173 | 163,1 kB |
| Nå | 657 638 | 165,6 kB |

KTX2 og meshopt er ikke tatt inn. Teksturene i biblioteket er WebP og små, og
Basis-dekoderen alene veier mer enn den ville spart. Trekantene i tremodellene er få.

## Målinger

Alt er målt i Chromium uten skjermkort (SwiftShader, programvare-GL) på en
utviklingsmaskin. Ingen fysisk telefon er målt. Bildetidene under sier derfor hvordan
det går uten skjermkort, ikke hvordan det går på en telefon.

### Vekt

Gzip, nivå 9. Tak: 1 500 kB før modellen kan brukes, 5 000 kB med alle detaljer.

| | Før bruk | I alt |
|---|---|---|
| Før fase C | | 528 kB |
| Nå, det som må til før bruk (kode, Draco, modelldata, husfil) | 390 kB | |
| Nå, målt i nettleseren, profil `lav` (valgt automatisk uten skjermkort) | 513 til 1 005 kB | 1 834 kB |
| Nå, målt i nettleseren, profil `hoy` | 513 til 1 232 kB | 2 262 kB |

«Målt i nettleseren» er alt 3D-visningen har hentet fra trykket til modellen kan
brukes, medregnet filer som lastes parallelt og ikke trengs for å komme i gang
(omgivelser, nabobygg). Tallet før bruk er en øvre grense og varierer mellom kjøringer:
uten skjermkort tar det lang tid før første bilde er tegnet, og flere av filene i neste
steg rekker å komme imens. I alle kjøringer er det under taket.

Posterbildet, som hentes med siden før trykk, er 152 kB (før 100 kB). Det har flere
detaljer og komprimeres dårligere.

### Trekanter, tegnekall og bildetid

Bildetid er tiden det tar å tegne ett bilde, uten nytt skyggekart.

Skrivebord, 1093 x 614 bildepunkter:

| Visning | Før | Nå, `hoy` |
|---|---|---|
| Fugleperspektiv | 206 258 trekanter, 87 kall, 241 ms | 194 729, 63, 1 257 ms |
| Fra sjøen | 206 258, 87, 203 ms | 201 001, 63, 1 101 ms |
| Fra parkeringen | 206 258, 87, 163 ms | 216 413, 63, 1 252 ms |
| Fugleperspektiv med sol | 299 320, 91, 217 ms | 194 729, 63, 1 377 ms |
| Terrasse, nedre hus | 294 089, 77, 127 ms | 208 845, 37, 1 029 ms |
| Terrasse, øvre hus | 212 877, 105, 147 ms | 201 304, 71, 561 ms |
| Inne | 208 517, 100, 254 ms | 246 578, 62, 1 146 ms |

Mobil-emulering (iPhone 13), 686 x 860 bildepunkter:

| Visning | Før | Nå, `middels` |
|---|---|---|
| Fugleperspektiv | 206 258 trekanter, 87 kall, 209 ms | 149 529, 59, 671 ms |
| Fra sjøen | 206 258, 87, 189 ms | 148 029, 59, 472 ms |
| Fra parkeringen | 206 258, 87, 174 ms | 167 181, 59, 663 ms |
| Fugleperspektiv med sol | 299 320, 91, 204 ms | 149 529, 59, 654 ms |
| Terrasse, nedre hus | 294 441, 78, 134 ms | 158 178, 39, 411 ms |
| Terrasse, øvre hus | 211 257, 93, 91 ms | 158 288, 55, 313 ms |
| Inne | 208 441, 98, 195 ms | 187 206, 58, 532 ms |

Profilen viseren velger selv uten skjermkort (`lav`, pikseltetthet 0,67):

| Visning | Skrivebord, 732 x 411 | Mobil-emulering, 229 x 288 |
|---|---|---|
| Fugleperspektiv | 150 109 trekanter, 58 kall, 315 ms | 147 261, 56, 155 ms |
| Fra sjøen | 148 417, 58, 244 ms | 146 481, 57, 103 ms |
| Terrasse, nedre hus | 152 506, 36, 214 ms | 144 666, 36, 72 ms |

Skrivebord, `middels`, 1093 x 614: fugleperspektiv 156 901 trekanter, 60 kall, 814 ms.
Fra sjøen 161 785, 60, 681 ms. Terrasse 176 873, 35, 626 ms.

Lesning:

- Trekanter og tegnekall i vanlig visning er lavere enn før i de fleste visninger, og
  under taket (300 000 og 100) i alle profiler.
- Uten skjermkort er hvert bilde 2,5 til 8 ganger tregere enn før ved samme oppløsning.
  Hvert bildepunkt gjør mer arbeid: teksturer, omgivelseslys og skyggekart. Viseren
  velger derfor `lav` og lavere oppløsning når det ikke finnes skjermkort. Da er
  bildetiden omtrent som før, men bildet er uskarpt.
- Et bilde der skyggekartet tegnes på nytt (sola flyttes), er tyngre og over taket i
  de to øverste profilene:

| Profil | Trekanter | Tegnekall | Tid uten skjermkort |
|---|---|---|---|
| `lav`, mobil-emulering | 299 018 | 99 | 245 til 259 ms |
| `middels`, mobil-emulering | 346 550 | 102 | 892 ms |
| `middels`, skrivebord | 353 922 | 103 | 1 434 ms |
| `hoy`, skrivebord | 469 262 | 107 | 2 165 ms |

  I `middels` går 72 000 av trekantene i skyggekartet til 250 trær, resten til terreng
  og hus. Før fase C ble skyggekartet tegnet i hvert bilde med sola på (299 320
  trekanter, 91 kall). Nå skjer det bare mens sola flyttes.

### Lastetid

Lokal server, ingen nettforsinkelse. Tiden går med til å tegne og pakke ut teksturer
uten skjermkort.

| | Kan brukes etter | Alt lastet etter |
|---|---|---|
| Før, skrivebord | 2,3 s | 4,1 s |
| Før, mobil-emulering | 2,5 s | 4,6 s |
| Nå, skrivebord, `hoy` | 2,1 til 5,1 s | 8,5 til 15,2 s |
| Nå, skrivebord, `middels` | 2,4 s | 10,2 s |
| Nå, skrivebord, valgt selv (`lav`) | 4,0 s | 7,0 s |
| Nå, mobil-emulering, `middels` | 2,4 s | 13,2 s |
| Nå, mobil-emulering, valgt selv (`lav`) | 2,2 s | 7,5 s |

Spredningen for `hoy` kommer av at flere målinger er tatt mens maskinen gjorde annet.

## Tester

Kjørt på `3cb0d0e` mot lokal server. Etter det er bare dette dokumentet endret.

| Test | Resultat |
|---|---|
| `test_sol.mjs` | Alt stemmer |
| `test_sol_utsikt.js` | 49 OK, 0 feil |
| `test_kommentar.js` | 38 OK, 0 feil |
| `test_ar.js` | 32 OK, 0 feil |

Fra `test_sol_utsikt.js`:

- Skyggekart mot stråler: 97,7 % enige punkter ved vintersol midt på dagen (172 av
  176), 98,9 til 100 % i de fire andre tidspunktene.
- Ingen feil eller advarsler i konsollen: skrivebord, høy profil, redusert bevegelse
  og mobil-emulering.
- Mobil-emulering: skyggekartet er 2048, glidebryteren er 44 px høy, siden ruller ikke
  sidelengs.

Endringer i testene:

- `test_sol_utsikt.js`: vekten kontrolleres mot to tak (1 500 kB før bruk, 5 000 kB i
  alt), også med høy profil låst. Trekanter og tegnekall kontrolleres per profil og i
  mobil-emulering. Ny kontroll av at trærne er lastet, at kronetaket er skjult og at
  trærne kaster skygge i skyggekartet. Sammenligningen av skyggekart og stråler gjøres
  med det målte kronetaket synlig, siden strålene går mot det. Testen venter på
  `rot.viserAlt` før den måler.
- `test_kommentar.js`: venter på interiøret før den trykker på et rom.

## Kontrollbilder

I `docs/3d-geitevikja/kontroll/`. «for» er grenen `claude/realisme-samlet` før fase C,
«etter» er denne grenen. Skrivebord er tatt med profil `hoy`, mobil-emulering med
`middels`.

| Visning | Skrivebord | Mobil-emulering |
|---|---|---|
| Fugleperspektiv | `faseC-web-for-fugl-skrivebord.jpg`, `faseC-web-etter-fugl-skrivebord.jpg` | `faseC-web-for-fugl-mobil.jpg`, `faseC-web-etter-fugl-mobil.jpg` |
| Fra sjøen | `…-sjo-skrivebord.jpg` | `…-sjo-mobil.jpg` |
| Fra parkeringen | `…-parkering-skrivebord.jpg` | `…-parkering-mobil.jpg` |
| Fugleperspektiv med sol | `…-fugl-sol-skrivebord.jpg` | `…-fugl-sol-mobil.jpg` |
| Terrasse, nedre hus | `…-terrasse-skrivebord.jpg` | `…-terrasse-mobil.jpg` |
| Terrasse, øvre hus | `…-terrasse-ovre-skrivebord.jpg` | `…-terrasse-ovre-mobil.jpg` |
| Inne | `…-inne-skrivebord.jpg` | `…-inne-mobil.jpg` |

I tillegg:

- `faseC-web-middels-fugl-skrivebord.jpg`: profil `middels` på skrivebord
- `faseC-web-lav-fugl-skrivebord.jpg` og `faseC-web-lav-fugl-mobil.jpg`: profilen
  viseren velger uten skjermkort, med lav oppløsning
- `faseC-web-naer-kratt.jpg`: krattklynger på nært hold, tatt før siste justering av
  lyset

Bildene lages med:

    NODE_PATH=<mappe med playwright> node docs/3d-geitevikja/tools/faseC_bilder.js \
      http://localhost:<port> <utmappe> <forstavelse> [enhet=skrivebord|mobil] [kvalitet=hoy|middels|lav]

## Vurdering

Det som er blitt bedre:

- Stedet leses som kystlandskap: berg, lyng og gress i stedet for flekket grønnfarge,
  trær med stamme og krone i stedet for et grønt teppe, og sjø som speiler himmelen.
- Husene leses som trehus. Bordene er synlige på nært hold.
- Nabobyggene har takform, farge og vinduer, og ser ut som hus.
- Utsikten fra terrassene har dybde: sjø, holmer, åser og himmel.

Det som ikke holder:

- Det er ikke fotorealistisk. Trærne er flate blad på få trekanter, og det synes på
  nært hold. Furua er noe gråblå i sollys.
- Bakken er en malt flate. Det finnes ingen lav vegetasjon nær kameraet (lyng, gress,
  småbusker), bare krattet fra laserdataene. Et forsøk med lyngtuer ble forkastet
  fordi det så feil ut.
- Kanten rundt grusen på tomta er hakkete. Den følger rutene i terrengnettet.
- Åsene langt unna har synlig gjentakelse i teksturen.
- Himmelbakgrunnen er uskarp (2048 x 1024).
- Kledningen har samme farge som i hovedscenen, men lyset er et annet. Fasader i
  skygge er mørkere enn i stillbildene i `assets/3d/stills/`.
- Interiøret er uendret: enkle volumer uten materialer.
- Ytelsen på en vanlig mobil er ikke målt. Uten skjermkort er hvert bilde flere ganger
  tregere enn før, og viseren må ned i lav profil og lav oppløsning for å kunne
  brukes. På en telefon med skjermkort er mønsteret et annet, men det er en antakelse
  til det er målt.

## Gjenstår

1. Måle på fysiske telefoner (iPhone og en vanlig Android) og justere grensen på 45 ms,
   budsjettene for trær og valget av profil etter det.
2. Billigere skyggekastere for trær langt unna, så et bilde med nytt skyggekart holder
   seg under taket også i `middels` og `hoy`.
3. Lav vegetasjon nær kameraet. Det krever egne modeller som tåler å stå tett.
4. Skarpere himmelbakgrunn.
5. Mindre gjentakelse i teksturen på fjernterrenget.
6. Jevnere kant mellom grus og terreng på tomta.
7. Flere modellvarianter per treslag, som i scenen.
8. Interiør med materialer.
9. Splat-kartet er 202 kB som PNG og kan gjøres mindre.
10. Posterbildet er 52 kB tyngre enn før.
11. Solstudien regner mot målt kronetak, bildet viser skygger fra tegnede trær. De kan
    avvike for enkelttrær.
12. Treslagstabellen må eksporteres på nytt hver gang scenen bygges.
13. AR-filene (`assets/3d/ar/`, laget av `lag_ar.py`) er ikke bygd på nytt. De viser
    fortsatt kledningen med fyllfargen fra fasadetegningene og har ingen trær.

## Grener

`claude/real-web` inneholder flettinger av `claude/real-nabobygg` (61109d8) og
`claude/real-scene` (1d3757e). Flettes de to inn i `claude/realisme-samlet` først, blir
forskjellen i denne grenen mindre.
