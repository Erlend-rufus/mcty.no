# Fase D: finpuss av realismen

Gren: `claude/real-finpuss`, fra `claude/realisme-samlet`. Fem svakheter som hovedscenen
(`FASE-C-scene.md`) og webvisningen (`FASE-C-web.md`) selv pekte på, er rettet i Blender-scenen
og i nettleseren. Geometri som er målt, er ikke endret. Alt som er lagt til eller justert her,
er antatt og er illustrasjon. Det står i kildelaget.

## Kort svar

| Punkt | Hva som er gjort | Hvor |
|---|---|---|
| 1. Nabobygg | Dempet palett, færre og ujevnt plasserte vinduer, svak aldring på veggene | scene og web |
| 2. Gressflater | Flekker av lyng og mose i gresset, visne tuer, fuktige flekker | scene og web |
| 3. Slepper i berget | Grunnere, smalere, bølgende og brutt i stykker, fylt med jord og vekst | scene |
| 4. Kameraet fra vika | Nytt ståsted på land vest for vika. Husene står mot himmelen | scene, `film.stills` |
| 5. Lav vegetasjon | Lyng- og gresstuer som små kort nær kameraet | web |

Scenen er bygget til `/home/user/mcty-ressurser/scene/geitevikja-v2.blend`. Den låste filen
`geitevikja.blend` er ikke rørt (samme md5 og tidsstempel før og etter, se «Kontroll»).

## 1. Nabobyggene

Problemet: store hvite flater, mørke vinduer i jevne rader og preg av kontorblokk. De trakk
blikket fra husene på tomta.

**Geometrien er uendret.** Takomriss, gesims, møne og takform kommer fra laserdataene som før.
De to GLB-filene er sammenlignet før og etter: posisjon, normal, teksturkoordinat og indekser
er like i alle vegg- og takflater (736 og 1 464 trekanter). Bare fargen per hjørne og
vindusflatene er endret.

**Farger** (`tools/bygg_nabobygg.py`, `PALETT`). Elleve dempede toner i mellomsjiktet, som på
vanlig bebyggelse på Vestlandet:

| Tone | Farge | Deler |
|---|---|---|
| gråhvit | #C9C6BD | 1 |
| varm grå | #A8A196 | 7 |
| lys grå | #B5B4AD | 2 |
| grå | #8E8F8B | 4 |
| mørk grå | #62656A | 8 |
| sand | #B3A892 | 3 |
| blågrå | #7F8A90 | 5 |
| dempet rød | #7A5049 | 5 |
| oker | #A39068 | 5 |
| brunsvart | #4D4741 | 7 |
| grågrønn | #828979 | 5 |

Fordelingen er fast (etter gruppenummer), ikke tilfeldig per kjøring. Bygg med stor fasade
(`STOR_FASADE`: gesims fra 5,5 m, eller en vegg over 18 m) får ikke gråhvit, lys grå, sand eller
oker. De lyse tonene tar oppmerksomheten, og sand og oker lyser gult i lavt kveldslys. Slike
bygg får varm grå, grå, grågrønn, blågrå eller mørk grå. Veggene er litt mørkere nederst
(`VEGG_NEDE` 0,86).

**Vinduer** (`VINDU`). 261 flater på 27 bygningsdeler, mot 721 flater på 28 deler før. Plassene
står hver 3,4 m, 62 prosent av dem får vindu, bredden er 0,8, 1,0 eller 1,3 m, og hvert vindu
er flyttet inntil 0,35 m langs veggen. Regelen er fast per bygningsdel, vegg og plass, så to
kjøringer gir like filer. Glasset er grått (#39434A, før #1E2A33) og karmene lyst grå
(#BDBAB2, før hvite), så vinduene ikke står som mørke ruter med hvit ramme.

**Aldring.** I Blender (`tools/blender_nabobygg.py`, `ALDRING`): store, svake flekker i tonen
(0,16), loddrette, mørkere striper der vann renner (0,10), og de mest værslitte flekkene er
trukket mot grått (0,22). I scenen dempes veggfargene i tillegg (`tools/scene/omgivelser.py`:
metning og lyshet ganget med 0,8), så byggene ikke trekker blikket i lavt kveldslys. I
nettleseren (`assets/3d/viser-lys.js`, `NABOALDRING`): ujevn tone 0,2, striper 0,09 og
gråning 0,2. Vinduene har ruhet 0,36 i nettleseren og 0,14 i Blender.

**Merking.** `kilder.deler.nabobygg` sier nå: «Veggfarger, vinduer, aldring og takutstikk er
ikke målt. De er antatt og er illustrasjon». `kilder.deler.nabovindu` og
`kilder.generelt` («Veggfarger på bygg utenfor tomta») er oppdatert på samme måte.
`docs/3d-geitevikja/data/nabobygg.json` har fortsatt `"malt": false` på veggfarge og vinduer.
`FASE-C-nabobygg.md` er rettet der tallene var gamle.

## 2. Gressflater som kystlynghei

Problemet: gresset i terrengkartet ligger i sammenhengende flater og leses som plen på avstand.

**Scenen** (`tools/scene/terreng.py`). Vektene for lyng, gress og mose brukes både av
materialet og av bunnvegetasjonen, så farge og planter følger hverandre.

| Navn | Verdi | Virkning |
|---|---|---|
| `HEI_FLEKK` | 0,34, 0,54, 0,85 | Flekker på noen meter der inntil 85 prosent av gresset blir lyng |
| `HEI_MOSE` | 0,30 | Andelen av gresset som blir mose i moseflekkene |
| `PLEN_VED_HUS` | 0,3 (før 0,6) | Hvor mye lyng som blir gress nær nabohus |
| `FUKT` | 0,60, 0,75, 0,38 | Fuktige flekker: mørkere, litt grønnere og blankere |

Gresset har lavere metning og en oliven tone, større sprang fra mørkt til tørt og gulbrunt, og
flekker med vissent fjorårsgress. Andelene i terrenget er berg 0,347, lyng 0,369 (før 0,360),
gress 0,169 (før 0,177) og mose 0,115.

**Nettleseren** (`assets/3d/viser-lys.js`, `HEI`). Samme idé i terrengskyggen: flekker der 72
prosent av gresset går ut (30 prosent av det blir mose, resten lyng), visne partier og fuktige
flekker som er mørkere og blankere. Flekkene regnes ut i skyggeprogrammet. Det er ingen nye teksturer.

Kildelaget har fått et nytt punkt under `kilder.generelt`: «Vekst og farge på bakken», klasse
antatt.

## 3. Slepper i berget

Problemet: sleppene så tegnet ut ovenfra. De var svarte, like brede over alt og sammenhengende.

Endret i `relieff_noder` og `mat_terreng` i `tools/scene/terreng.py`:

| Navn | Verdi | Før |
|---|---|---|
| `SLEPPE_BREDDE` | 0,003 til 0,030, varierer langs sleppa | fast 0,011 og 0,008 |
| `SLEPPE_BOLGE_M` | 0,22 m, kantene bølger | rette linjestykker |
| `SLEPPE_DYBDE` | 0,05 og 0,04 m | 0,12 og 0,09 m |
| `SLEPPE_STYRKE` | 0,15 til 0,62 | 0,08 til 0,60, én mørk farge |
| Finrelieff i sleppa | 0,025 | 0,05 |

Sleppene er borte i partier, så de ikke danner et sammenhengende nett. De smale er en svak
skygge. De brede er fylt med jord, mose og lyng, og fargen skifter langs sleppa. Den dype
renna ga en skarp, svart skygge i lavt sollys, og det var skyggen som fikk sleppa til å se
tegnet ut. Nettleseren har ingen slepper, så dette gjelder bare Blender-scenen.

## 4. Kameraet `film.fra-vika`

Problemet: fra det gamle ståstedet viste bildet mest skog og et stort nabobygg.

| | Retning | Avstand | Kote | Ser mot kote | Bildevinkel |
|---|---|---|---|---|---|
| Før | 235 grader | 150 m | 30 | 5 | 40 grader |
| Nå | 270 grader | 120 m | 10 | 13,5 | 34 grader |

Det nye ståstedet er på land på vestsiden av vika, 5,7 m over bakken (bakken er på kote 4,3).
Vika ligger mellom kameraet og skråningen opp til husene. Det gamle ståstedet hang 35 m over
sjøen.

**Slik ble det funnet.** En enkel synlighetsmodell (numpy) sender siktlinjer fra kameraet til
380 punkter på veggene som vender mot kameraet, og stopper dem mot terrenget, 929 målte trær,
1 702 krattpunkter og nabotakene. Ingen trær er fjernet eller flyttet. Antall trær i scenen er
likt før og etter (se «Kontroll»).

| Ståsted | Synlig andel av veggene | Nedre hus | Øvre hus |
|---|---|---|---|
| Før: 235 grader, 150 m, kote 30 | 18 prosent | 8 | 31 |
| K1: 270, 100 m, kote 22 | 71 | 97 | 48 |
| K4 og K5: 262,5, 130 m, kote 21 til 22 | 55 | 86 | 27 |
| K6: 270, 120 m, kote 6 | 40 | 68 | 15 |
| Valgt: 270, 120 m, kote 10 | 49 | 72 | 29 |

Synligheten styres mest av retningen. Rundt 270 grader er det en åpning i skogen, ved 255
grader er rundt 30 prosent synlig. K1 viser mest av husene, men har ingen sjø i bildet og er
ikke et bilde fra vika. K5 henger 21 m over sjøen. K6 er i øyehøyde på stranda, men et tak og
trær i forgrunnen dekker for mye. Det valgte ståstedet har sjø i forgrunnen, skråningen i
midten og husene mot himmelen. Modellen er grov (trærne er ellipsoider), så tallene er til å
sammenligne ståsteder med, ikke til å oppgi.

Bildet `assets/3d/stills/fra-vika.jpg` som ligger på sidene, er fra det gamle ståstedet og er
ikke byttet. Det må rendres på nytt i full kvalitet før det byttes, og alt-teksten på sidene
(«fra sørvest») må da rettes til vest.

## 5. Lav vegetasjon nær kameraet i nettleseren

Problemet: bakken ser malt ut på nært hold.

Ny modul `assets/3d/viser-lavvekst.js`, lastet etter trær og detaljer. Hver tue er tre
skråstilte kort (6 trekanter) med ett av fire bilder i et lite atlas, `assets/3d/geitevikja-lavvekst.webp`
(26,5 kB), laget av `tools/bygg_web_traer.py`. Bunten har ikke instansierte attributter, så
tuene bygges om i én sammenslått geometri per slag når kameraet har flyttet seg.

| Profil | Tuer på det meste | Rekkevidde |
|---|---|---|
| `lav` | 0 | 0 |
| `middels` | 2 600 | 28 m |
| `hoy` | 5 000 | 40 m |

Tuene står bare der terrengkartet har lyng, gress eller mose, over kote 1,6, i helning under
36 grader og ikke på tomtas opparbeidede flater. De står i felt etter samme støy som flekkene
i bakken, og fargen hentes fra bakkens farge på stedet. 14 362 plasser er kandidater. Fra
utsiktspunktene langt unna tegnes ingen. Tuene er egen del i kildelaget
(`kilder.deler.lavvekst`, klasse antatt), og med kildelaget på får de klassefargen.

## Bygging og rendering av v2

```
flock /home/user/mcty-ressurser/render.lock python3 docs/3d-geitevikja/tools/scene/bygg_scene.py \
    --ut /home/user/mcty-ressurser/scene/geitevikja-v2.blend \
    --nabobygg /home/user/mcty-ressurser/nabobygg/nabobygg-v2.glb
```

`bygg_scene.py` skriver nå kartene til `kart-<filnavn>` og loggen til `<filnavn>.json` når
utfilen ikke heter `geitevikja.blend`. Slik kan en ny versjon bygges ved siden av den låste
uten å skrive over noe. `nabobygg-v2.glb` er filen fra `bygg_nabobygg.py --full`.

En pakket kopi til GPU-rendering ligger i
`/tmp/claude-0/s/729962664354/scratchpad/finpuss/gpu/scene.blend`
(md5 431350ed73badec4e11bdd6afd23f2ea). `pakk_scene.py` melder at scenen ikke er selvstendig
fordi én sti til `mcty-traer.blend` står igjen. Det samme gjelder den pakkede kopien av den
låste scenen, som er rendret på GPU av en annen økt.

## Målinger

### Vekt i nettleseren

Gzip. Tak: 1 500 kB før modellen kan brukes, 5 000 kB med alle detaljer.

| | Før bruk | I alt |
|---|---|---|
| Fase C, profil `lav` | 513 til 1 005 kB | 1 834 kB |
| Nå, profil `lav` | 514 til 1 004 kB | 1 842 kB |
| Fase C, profil `hoy` | 513 til 1 232 kB | 2 262 kB |
| Nå, profil `hoy` | 1 231 kB | 2 296 kB |

Endring per fil, gzip: `viser-lavvekst.js` 8,8 kB (ny), `geitevikja-lavvekst.webp` 26,6 kB
(ny), `viser-lys.js` 14,1 til 15,6 kB, `geitevikja-nabobygg.glb` 23,3 til 20,2 kB,
`geitevikja-traer.json` 32,2 til 32,7 kB, `geitevikja.modell.json` 16,9 til 17,3 kB.

### Trekanter og tegnekall

Tak: 300 000 trekanter og 100 tegnekall. Skrivebord, 1093 x 614, profil `hoy`:

| Visning | Fase C | Nå |
|---|---|---|
| Fugleperspektiv | 194 729 trekanter, 63 kall | 193 809, 63 |
| Fra sjøen | 201 001, 63 | 201 419, 65 |
| Fra parkeringen | 216 413, 63 | 216 987, 65 |
| Fugleperspektiv med sol | 194 729, 63 | 193 809, 63 |
| Terrasse, nedre hus | 208 845, 37 | 211 993, 39 |
| Terrasse, øvre hus | 201 304, 71 | 204 206, 73 |
| Inne | 246 578, 62 | 250 410, 64 |

Mobil-emulering (iPhone 13), 686 x 860, profil `middels`:

| Visning | Fase C | Nå |
|---|---|---|
| Fugleperspektiv | 149 529, 59 | 148 609, 59 |
| Fra sjøen | 148 029, 59 | 147 109, 59 |
| Fra parkeringen | 167 181, 59 | 166 849, 61 |
| Terrasse, nedre hus | 158 178, 39 | 157 083, 36 |
| Terrasse, øvre hus | 158 288, 55 | 159 006, 57 |
| Inne | 187 206, 58 | 187 582, 60 |

Tuene alene, samme ståsted med og uten (`hoy`): terrassen 678 tuer, 4 068 trekanter og 2
kall. Parkeringen 249 tuer, 1 494 trekanter og 2 kall. Fra sjøen 223 tuer, 1 338 trekanter og
2 kall. Nabobyggene har 920 færre trekanter i vinduene.

Bildetid i programvaretegning (SwiftShader) ligger fra 7 prosent lavere til 25 prosent høyere
enn i fase C, mest på terrassen (1 029 til 1 286 ms). Målingene ble tatt mens maskinen også
rendret, så tallene er usikre. Bildetid på ekte skjermkort er ikke målt.

### Blender

Forhåndsvisning 640 x 360, nivå `prove`, 4 kjerner: 53 til 67 s per bilde i den gamle scenen
og 65 til 103 s i den nye, med 5,0 til 5,4 GB toppminne i begge. Flere av kjøringene gikk
mens maskinen gjorde annet arbeid. Terrengmaterialet har flere noder enn før (395), og det
koster noe. I nivå `middels`, 960 x 540, tok `film.fra-sjosiden` 395 s og `film.fra-vika`
709 s i den nye scenen. Full kvalitet er ikke målt.

## Tester

Kjørt mot `python3 -m http.server 8791` fra repo-roten, etter siste endring i kode:

| Test | Resultat |
|---|---|
| `test_sol.mjs` | Alt stemmer |
| `test_kommentar.js` | 0 feil av 38 |
| `test_ar.js` | Alt OK |
| `test_sol_utsikt.js` | Alt stemmer, 49 kontroller, i fem av fem kjøringer etter rettingen som er beskrevet under. Under takene for vekt, trekanter og tegnekall i alle profiler |

### Én kontroll var ustabil, også før denne grenen

Kontrollen «ut av øyehøyde: fri bane, linse og grenser som før» i `test_sol_utsikt.js` gikk
gjennom i noen kjøringer og feilet i andre, uten at koden var endret imellom. Alle kjøringene
er talt med:

| Kode | Kjøringer | Gikk gjennom | Feilet på denne kontrollen |
|---|---|---|---|
| Denne grenen, før rettingen | 8 | 5 | 3 |
| Basisgrenen `claude/realisme-samlet` (6faa5aa) | 5 | 4 | 1 |
| Denne grenen, etter rettingen | 5 | 5 | 0 |

Ingen andre kontroller feilet i noen av de 18 kjøringene. Den første av de åtte kjøringene på
grenen ble gjort før den siste fargeregelen og kameraflyttingen.

**Årsak.** Testen trykket på fugleperspektiv, ventet 1,3 s på klokka og leste så kameraet.
Flukten varer 0,9 s, men viseren avslutter den i det første bildet som kommer etter 0,9 s. Med
programvaretegning kommer bildene omtrent hvert halve sekund (median 520 til 580 ms, lerret
732 x 411, profil `lav`). Da er flukten ofte ikke avsluttet etter 1,3 s, og testen leser
grensene som gjelder mens kameraet flytter seg.

**Kommer det fra denne grenen?** Målingene tyder ikke på det. Samme steg ble kjørt 24 ganger
på hver gren, uten resten av testen. Flukten var ikke avsluttet etter 1,3 s i 6 av 24 forsøk
på denne grenen og i 13 av 24 på basisgrenen. I en egen måling av tiden mellom bildene, med
12 flukter på hver gren, var medianen 538 og 543 ms på grenen og 523 og 577 ms på
basisgrenen. I profil `lav`, som viseren velger selv med programvaretegning, tegnes ingen tuer. Utfallet varierer mye fra økt til økt (2, 4, 4 og 9 av
12), så tallene sier ikke at grenen er raskere, bare at feilen fantes fra før.

**Retting.** Steget venter nå til viseren har satt grensene for fri bane tilbake, og deretter
1,3 s, slik `tilOye` i samme fil gjør på veien inn. Selve kontrollen er uendret. Kommer
kameraet aldri ut, går ventingen ut etter 30 s, og kontrollen feiler. Endringen ligger i en
egen commit og kan tas ut uten å røre resten. De andre faste ventetidene i testen er ikke
endret. De ga ingen feil i de 18 kjøringene.

## Kontroll

- **Den låste scenen.** `geitevikja.blend` har md5 525a96df6d079becaa8bca2165444ff2 og
  tidsstempel 03:37 både før og etter arbeidet. `scene.json` og `kart/` er urørt.
- **Trær.** Loggen for v2 og loggen for den låste scenen har samme antall: furu 541, gran 121,
  bjørk 266, kratt 1 og 1 506 krattplanter, 4 utelatt, 2 435 objekter. Nabobygg 52, kameraer 26.
- **Nabobygg.** Geometrien i vegg og tak er lik før og etter i begge GLB-filene, punkt for
  punkt.

## Kontrollbilder

Alle er merket «Illustrasjon» og er under 400 kB. Blender-bildene er forhåndsvisninger i
640 x 360 med 24 stråler, unntatt `faseD-finpuss-scene-middels.jpg`. Den gamle og den nye
scenen er rendret med samme innstillinger.

| Fil i `kontroll/` | Viser |
|---|---|
| `faseD-finpuss-scene-fugl.jpg` | Fugleperspektiv før og etter: nabobygg, lynghei og berg |
| `faseD-finpuss-scene-sjosiden.jpg` | Terrassesiden fra vest før og etter |
| `faseD-finpuss-scene-berg.jpg` | Sleppene i berget sett ovenfra, før og etter |
| `faseD-finpuss-scene-vika.jpg` | `film.fra-vika` før og etter flytting |
| `faseD-finpuss-scene-vika-kandidater.jpg` | Ståstedene som ble prøvd |
| `faseD-finpuss-scene-middels.jpg` | To bilder i nivå `middels`, 960 x 540, fra den nye scenen |
| `faseD-finpuss-web-fugl.jpg` | Nettleseren, fugleperspektiv før og etter |
| `faseD-finpuss-web-sjo.jpg` | Nettleseren, fra sjøsiden før og etter |
| `faseD-finpuss-web-terrasse.jpg` | Nettleseren, terrassen på nedre hus før og etter |
| `faseD-finpuss-web-tuer.jpg` | Nettleseren, samme ståsted med og uten tuer |

## Det som fortsatt er svakt

- **Nabobyggene er fortsatt enkle kasser.** De er roligere, men uten takutstikk i detalj,
  dører, sokkel eller terrasser. På nært hold i nettleseren (fra terrassen på nedre hus) er
  nabobygget en glatt vegg med stående bord.
- **Blågrå og lys grå vegger er lyse i nettleseren.** Lyset i webvisningen er sterkere enn i
  Blender, så samme tone ser lysere ut der.
- **Tuene i nettleseren er kort.** På en til to meters hold ser man at de er flate, og enkle
  tuer i kanten av et felt kan se ut som små vinkler. De er noe gulere enn bakken under.
- **Gress i skygge har et blågrønt skjær i Blender** når sola står lavt (se bildet av berget).
- **Sleppene** er rolige ovenfra, men er ikke vurdert på nært hold i full kvalitet.
- **Det nye bildet fra vika viser husene små.** De står på høyden 120 m unna. Nedre hus synes
  godt, øvre hus ligger delvis bak.
- **Rendertiden i Blender har økt** med anslagsvis 20 til 30 prosent i forhåndsvisning.

## Ikke testet

- Ingen bilder i full kvalitet (1600 x 900, 320 stråler) av den nye scenen. To bilder er
  rendret i nivå `middels` i 960 x 540. Et fullt bilde tar
  44 til 53 minutter på denne maskinen. GPU ble ikke leid: 0 kreditter brukt.
- De publiserte stillbildene og 360-bildene er ikke rendret på nytt. De viser den gamle scenen.
- Film (kamerabanene) er ikke rendret med den nye scenen.
- Webvisningen er bare kjørt med programvaretegning i Chromium, ikke på ekte telefon eller
  skjermkort, og ikke i Safari eller Firefox.
- Vinter, andre soltider enn kveld og morgen i juni, og skyet vær er ikke sett på.

## Merknader fra arbeidet

- **Rendering henger når sola flyttes flere ganger i samme prosess.** To ganger sto Cycles
  fast i oppbyggingen av lystreet (`LightTree::build`) i bildet etter at soltiden var byttet
  for andre eller tredje gang i samme Python-prosess. Det skjedde både i den nye scenen og i
  den låste, så det skyldes ikke endringene her. Én gang endte samme forløp med
  segmenteringsfeil. Med én prosess per kamera gikk alle kjøringene bra.
  Årsaken er ikke funnet. Inntil den er det, bør `render_scene.render()` brukes med én prosess
  per soltid, og med tidsgrense.
- **Nodetest uten lås.** Materialene ble én gang bygget i minnet uten scenen og uten rendering,
  for å finne feil før en låst kjøring (392 MB toppminne, ingen filer skrevet). All bygging av
  scenen, all rendering og all pakking har gått under `render.lock`.
- **Bildemodeller er ikke brukt** til geometri eller til noe annet i denne fasen.
