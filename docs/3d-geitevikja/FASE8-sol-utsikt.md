# Fase 8: sol og skygge, og utsikt i øyehøyde

To tillegg til 3D-visningen av Geitevikja:

1. **Sol og skygge.** Dato og klokkeslett velges, og modellen viser skyggene fra
   solbanen over tomta. Husene, terrenget, nabobygg og vegetasjon kaster skygge.
   For hver terrasse står det om den har sol i øyeblikket, og når på dagen den har det.
2. **Utsikt.** Åtte faste punkter i øyehøyde, fra terrassen og fra stua i hver bolig.
   Kameraet står fast, og man kan se seg rundt.

Alt er beregning fra modell og laserdata. Det er ikke en garanti, og teksten i
visningen sier det.

## Filer

| Fil | Hva |
| --- | --- |
| `assets/3d/viser-sol.js` | Ny. Solposisjon, UTM til bredde og lengde, norsk tid, skyggekart, skyggeprøve med stråler, kontrollene. Kobles på med `koble(rot.viserTillegg)`. |
| `assets/3d/viser.js` | Øyehøyde som kameramodus, velger for utsiktspunktene, flere felt i `rot.viserTillegg`, lasting av `viser-sol.js`. Retningslyset opprettes som før. |
| `assets/3d/viser-kommentar.js` | Én linje: en kommentarlenke tar kameraet ut av øyehøyde før den stiller det. |
| `data/geitevikja.modell.json` | `viser.utsiktspunkt` har fått åtte punkter med `oyehoyde: true`. Nytt: `viser.bygg_navn` og `viser.sol`. |
| `css/site.css` | Regler for de nye kontrollene, lagt til sist. Ingen nye farger. |
| `docs/3d-geitevikja/tools/test_sol.mjs` | Kontroll av regnestykkene mot fasit. |
| `docs/3d-geitevikja/tools/kontroll_sol.py` | Lager fasiten med pyproj og PyEphem. |
| `docs/3d-geitevikja/tools/test_sol_utsikt.js` | Kontroll i nettleseren. |

three-bunten (`assets/3d/vendor/three-viser.min.js`) er uendret. Skyggekart ligger i
`WebGLRenderer`, og ingen nye symboler trengtes. HTML-sidene er uendret: kontrollene
lages av skriptene, slik kildelaget gjør.

## Sol: metode

**Sted.** `modellorigo.utm` er [286185, 6696655] i EUREF89 UTM sone 32. Omregnet med
Krügers rekker gir det 60,34978° nord, 5,12418° øst.

**Nord.** I GLB-filene er x øst, y opp og z sør, i UTM-rutenettet. Rutenettets nord er
ikke sann nord. Tomta ligger 3,9° vest for sonens midtmeridian, og meridiankonvergensen
er −3,370°: rutenettets nord peker 3,37° vest for sann nord. Solas kompassretning
regnes mot sann nord og dreies med konvergensen før den brukes i modellen. Uten dette
ville alle skygger ligget 3,4° feil. Modellen har ingen annen dreining.

**Solposisjon.** NOAAs solkalkulator (Meeus' formler): deklinasjon, tidsjevning,
timevinkel, høyde og asimut. Høyden som vises er korrigert for lysbrytning.
Sol opp og ned er regnet for flat horisont, med solas overkant i horisonten (−0,833°).

**Tid.** Norsk tid med sommertid etter EU-regelen: fra siste søndag i mars kl. 01.00
UTC til siste søndag i oktober kl. 01.00 UTC.

**Skygger i bildet.** Ett skyggekart fra retningslyset. Når sol er slått på, kaster
omgivelsene skygge (terreng, fjernterreng, vegetasjon, nabobygg; ikke sjøen) og tar
imot skygge. Når sol er slått av, er lys og skygger som før.

**Terrassene.** En egen skyggeprøve med stråler, uavhengig av skyggekartet. Seks
punkter per terrasse, 1,0 m over dekket, og en stråle fra hvert punkt mot sola gjennom
alle trekanter i modell og omgivelser. Teksten sier «hele», «deler av» eller «skygge».
Dagen regnes i steg på 10 minutter, og tidene gjelder «sol på minst halve terrassen».

## Sol: kontrolltall

Kjør `node docs/3d-geitevikja/tools/test_sol.mjs`. Fasiten kommer fra
`kontroll_sol.py` (pyproj og PyEphem), og fra formler som kan regnes for hånd.

| Kontroll | Regnet her | Fasit |
| --- | --- | --- |
| Bredde, lengde | 60,34978°, 5,12418° | pyproj: samme til 5 desimaler |
| Meridiankonvergens | −3,370° | pyproj −3,36959°, geodetisk linje −3,36974° |
| Solhøyde sann middag 21. juni 2026 | 53,088° (kl. 13.41, asimut 179,88°) | 90 − 60,350 + 23,44 = 53,090° |
| Solhøyde sann middag 21. desember 2026 | 6,213° (kl. 12.38, asimut 180,10°) | 90 − 60,350 − 23,44 = 6,210° |
| Jevndøgn 20. mars 2026, solsenter i horisonten, opp | asimut 90,34°, soltid 6,02 (kl. 06.48) | øst, kl. 6 soltid |
| Samme, ned | asimut 270,11°, soltid 18,01 (kl. 18.47) | vest, kl. 18 soltid |
| Solhøyde sann middag ved jevndøgn | 29,603° | 90 − 60,350 = 29,650° |
| 15 tidspunkter gjennom året mot PyEphem | størst avvik 0,004° asimut, 0,005° høyde | |
| Sol opp og ned mot PyEphem | innenfor 0,9 minutt | 21.3: 06.39 og 18.56. 21.6: 04.12 og 23.11. 21.9: 07.22 og 19.42. 21.12: 09.45 og 15.30 |
| Norsk tid mot nettleserens Europe/Oslo | 70 128 timer i 2024 til 2031, 0 avvik | |

Kontroll i modellen (`test_sol_utsikt.js`):

- Ved jevndøgn kl. 12.30 står sola i 175,2°. Skyggene faller mot 355,2° sann nord,
  som er 358,6° i rutenettet. Sett ovenfra med nord opp ligger skyggene nord for
  husene. Morgen 21. juni (sol i 69°) faller de mot vest, kveld (sol i 286°) mot øst-sørøst.
- Skyggekartet mot stråler, i punkter sett ovenfra innenfor skyggekartet:

| Tidspunkt | Sol | Punkter | Enige |
| --- | --- | --- | --- |
| 21. desember kl. 12.30 | 178°, 6,3° høyt | 182 | 99,5 % |
| 21. juni kl. 07.00 | 69°, 15,4° | 407 | 98,8 % |
| 21. juni kl. 20.00 | 286°, 18,0° | 431 | 98,8 % |
| 21. mars kl. 12.30 | 175°, 29,9° | 584 | 100 % |
| 21. juni kl. 15.00 | 209°, 50,6° | 682 | 100 % |

  Alle avvikene ligger på vegetasjon, og alle går samme vei: strålen sier skygge,
  kartet viser sol. Punkter på kanten av en skygge er holdt utenfor.
- Skyggeprøven som brukes for terrassene gir samme svar som three.js sin `Raycaster`
  i alle punktene unntatt ett av rundt 2 300.

Tider regnet for terrassene i 2026 (sol på minst halve terrassen):

| | 21. mars | 21. juni | 21. september | 21. desember |
| --- | --- | --- | --- | --- |
| Nedre hus, bolig A | 13.10 til 18.30 | 13.20 til 22.40 | 14.00 til 19.10 | rundt 13.10 |
| Nedre hus, bolig B | 12.30 til 18.30 | 13.20 til 22.40 | 13.20 til 19.20 | 12.20 til 13.20 |
| Øvre hus, bolig A | 15.00 til 18.30 | 14.50 til 22.00 | 15.50 til 19.20 | ingen |
| Øvre hus, bolig B | 14.30 til 17.40 | 14.50 til 22.40 | 15.10 til 18.30 | ingen |

Disse tallene er ikke kontrollert mot noe utenfor modellen. De bør ikke brukes i
salgsmateriell før noen har vurdert dem mot stedet, se svakhetene under.

## Sol: oppløsning og rekkevidde

- Skyggekartet dekker 110 m til hver side for bebyggelsen på tvers av solretningen
  (`viser.sol.skygge_radius_m`). Utenfor tegnes ingen skygger, og kanten kan ses i
  bildet. Langs solretningen rekker kartet til alt i modellen, så terreng langt unna
  skygger for tomta når sola står lavt.
- 4096 punkter i bredden på skrivebord: 5,4 cm per punkt. 2048 på mobil og små
  skjermer: 10,7 cm per punkt. Smale ting som rekkverk og stolper gir uskarpe eller
  manglende skygger på mobil.
- Terrengmodellen under omgivelsene har ruter på 1 m nær tomta og grovere lenger ute
  (se `FASE7-omgivelser.md`). Skyggekanter fra terreng og vegetasjon er ikke mer
  nøyaktige enn det.
- Skyggeprøven for terrassene bruker hele modellen, også terreng utenfor skyggekartet,
  og er ikke bundet av kartets oppløsning.

## Utsikt: metode

Punktene ligger i `viser.utsiktspunkt` med `type: "bygg"` og `oyehoyde: true`.
`lokal_mm` er kameraets sted i husets egne akser, 1600 mm over gulvet i 2. etasje
(`typologi.hoyder.gulv2` pluss 1600). Terrassen ligger i 2. etasje.
`ser_mot_lokal_mm` gir blikkretningen, rett ut fra fasaden mot sjøen.

- Terrasse: 600 mm utenfor fasaden, midt på terrassen.
- Stue: 2250 mm innenfor fasaden, bak den ene ruta i skyvedøra.

I øyehøyde står kameraet fast. Dra eller bruk piltastene for å se seg rundt. Zoom og
flytting er slått av, og blikket kan ikke vippes mer enn 36° opp eller ned. Glass
gjøres nesten gjennomsiktig. Interiøret for 2. etasje lastes ved første bruk. Et annet
utsiktspunkt eller et etasjevalg tar kameraet ut igjen. Det er ingen fri
bevegelse inne i huset.

## Utsikt: kontroll

Fra `test_sol_utsikt.js`, med stråler fra kameraet:

| Punkt | Kote | Over gulv | Til tak | Nærmeste tette flate | Ser mot (sann nord) |
| --- | --- | --- | --- | --- | --- |
| Nedre hus, terrasse A og B | 28,04 | 1,60 m over terrassedekket | 1,15 m | 0,68 m | 267° |
| Nedre hus, stue A og B | 28,04 | 1,60 m over stuegulvet | 1,15 m | 2,01 m | 267° |
| Øvre hus, terrasse A og B | 29,04 | 1,60 m over terrassedekket | 1,15 m | 0,70 m | 300° |
| Øvre hus, stue A og B | 29,04 | 1,60 m over stuegulvet | 1,15 m | 2,01 m | 300° |

- Fra stuepunktene går blikket gjennom glass 2,2 til 2,5 m foran kameraet, og ikke
  gjennom noen tett flate før fjernterrenget.
- Fra nedre hus ligger sjøen i synsfeltet, nærmeste treff 86 m fra terrassene. Fra
  stua i bolig B i nedre hus dekker en vegetasjonsflate fra laserdataene sjøen rett
  frem. Fra øvre hus ligger sjøen ytterst til venstre i bildet, og et nabobygg fra
  laserdataene fyller høyre del.
- Alle åtte bildene er sett på. Fem av dem ligger i `kontroll/`.

## Kontrollbilder

I `docs/3d-geitevikja/kontroll/`:

- `fase8-sol-vinter-middag-ovenfra.jpg`, `fase8-sol-sommer-morgen-ovenfra.jpg`,
  `fase8-sol-sommer-kveld-ovenfra.jpg`, `fase8-sol-jevndogn-middag-ovenfra.jpg`:
  rett ovenfra, nord opp i bildet.
- `fase8-sol-sommer-kveld.jpg`: fugleperspektiv 21. juni kl. 20.00.
- `fase8-sol-kilder-kommentar.jpg`: sol, kildelag og kommentarmarkør samtidig.
- `fase8-utsikt-*.jpg`: fem av utsiktspunktene.
- `fase8-mobil-sol.jpg`: iPhone 13-emulering.

## Testet

Chromium med programvare-GL, skrivebord 1280 x 900 og iPhone 13-emulering.
`test_sol_utsikt.js` har 42 kontroller, alle går gjennom. `test_kommentar.js` fra
fase 5 går fortsatt gjennom (38 kontroller).

- Ingen 3D lastes før trykk. Ingen feil eller advarsler i konsollen på begge sidene
  som har visningen.
- Tastatur: bryteren med Enter, glidebryteren med piltaster (5 minutter per trykk),
  piltaster for å se seg rundt i øyehøyde. Dato, klokkeslett og utsiktsvelger har `label`.
- Redusert bevegelse: kameraet hopper rett til og fra utsiktspunktene.
- Kildelag og kommentarmodus samtidig med sol: skjemaet åpner seg, skyggene tegnes
  på kildefargene.
- Sol av igjen: lysets sted, styrke, skyggeramme og kartstørrelse er som før.
- Mobil: skyggekart 2048, glidebryteren er 44 px høy, siden ruller ikke sidelengs.
  Ett bilde med nytt skyggekart tar rundt 150 ms i programvare-GL, og dagen for fire
  terrasser regnes på rundt 2,5 s. Tallene sier lite om en ekte telefon.
- Vekt etter trykk: 421 kB gzippet, medregnet interiøret (15,5 kB) og `viser-sol.js`
  (9,5 kB). Grensen er 600 kB.

## Ikke testet

- Ekte telefon, Safari, Firefox, og Netlify-forhåndsvisning. Bildetakt på mobil med
  skyggekart er ikke målt på enhet.
- Skjermleser.
- Terrassetidene mot observasjon på stedet eller mot et annet solprogram med terreng.
- `tools/poster.mjs` er ikke kjørt på nytt. Punktet det bruker (`fugl`) er uendret.

## Svakheter og usikkerhet

1. **Vegetasjonen er den største usikkerheten.** Laserdataene gir trekroner som tette
   flater. Ekte trær slipper gjennom lys, mister løv om vinteren, vokser og blir
   felt. Skannedatoen er ikke kjent i prosjektet. Alt lavere enn 2 m mangler.
   Flere av terrassetidene avgjøres av vegetasjon.
2. **Nabobygg er grove volumer** fra laserdata, bare innenfor 200 m. Et av dem fyller
   mye av utsikten fra øvre hus. Formen er ikke kontrollert mot kart eller foto.
3. **Skyggekartet og strålene er uenige i rundt 1 % av punktene**, alle på
   vegetasjon, der kartet viser sol og strålen sier skygge. Årsaken er at bare
   baksider kaster skygge i kartet, og vegetasjonsflatene er ikke lukkede.
   Terrassetekstene bruker strålene.
4. **Terrassetidene er grove.** Steg på 10 minutter, seks punkter per terrasse, 1,0 m
   over dekket, og terskelen «minst halve». Rekkverk og takutstikk i modellen
   teller med, møbler og markiser finnes ikke.
5. **Sol opp og ned gjelder flat horisont.** Teksten sier at terreng og bygg kan
   skjule sola før det.
6. **Lysstyrken er ikke fysisk.** Retningslyset forsterkes inntil 1,6 ganger når sola
   står lavt, så skyggene kan leses, og tones ut de siste 2° over horisonten.
   Skyggenes sted er riktig, lysmengden er det ikke.
7. **Himmelen er svart** i utsiktsbildene. Himmel, omgivelseslys og materialer hører
   til et annet arbeid. Utsikten viser form og retning, ikke stemning.
8. **Tomteterrenget i modellen har trinn** som kaster små skygger som ikke finnes i
   virkeligheten.
9. **Skyggeprøven bruker hele bygget** uansett hvilken etasje som vises.
10. **En kommentarlenke laget i øyehøyde** gjenskapes i fri bane. Kameraet ender
    minst 3 m fra siktepunktet, ikke i øyepunktet.
11. **Stuepunktene ser gjennom én rute.** Karmer og sprosser er tegnet etter
    modellen, og glasset er gjort nesten gjennomsiktig. Speiling og farge i glasset
    finnes ikke.

## Kjøre kontrollene

```
node docs/3d-geitevikja/tools/test_sol.mjs
python3 -m http.server 8765 &
node docs/3d-geitevikja/tools/test_sol_utsikt.js http://localhost:8765 /tmp/skjermbilder
node docs/3d-geitevikja/tools/test_kommentar.js http://localhost:8765 /tmp/skjermbilder
```

Fasiten i `test_sol.mjs` lages på nytt med
`pip install pyproj ephem && python3 docs/3d-geitevikja/tools/kontroll_sol.py`.
