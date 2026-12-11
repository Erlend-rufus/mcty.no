# Verifisert datagrunnlag: Geitevikja

Alt i dette dokumentet er lest ut av de åtte PDF-tegningene fra Aasebø Sag AS, datert
11.09.2026 med revisjon 16.11.2026. Ingenting her er antatt eller avrundet fra skjønn.
Tall som ikke står i tegningene står oppført under «Mangler» og skal ikke gjettes.

## Tegningssettet

| Tegning | Nr. | Ark | Gnr/bnr | Innhold |
|---|---|---|---|---|
| Situasjonsplan | A10-01 | A2 | 35/766 | Tomt, to bygg, murer, profiler, Norkart-basiskart |
| Plan 1. etasje | A20-02 | A3 | 35/765 | Inngangsplan, carport, soverom |
| Plan 2. etasje | A20-03 | A3 | 35/765 | Stue, kjøkken, terrasse |
| Snitt A og B | A30-01 | A3 | 35/765 | Etasjehøyder og kotehøyder |
| Terrengprofiler | A30-02 | A1 | 35/766 | Profil 1 til 4, eksisterende og nytt terreng |
| Murer | A30-03 | A2 | 35/766 | Mur 1 til 7 med høyder og lengder |
| Fasade Nord og Vest | A40-01 | A3 | 35/765 | Materialer og åpninger |
| Fasade Sør og Øst | A40-02 | A3 | 35/765 | Materialer og åpninger |

Prosjektering: Aasebø Sag AS, 5307 Ask. Fase: Byggemelding.
Kildefiler i ArchiCAD: `2 Manns Geitevikja Liten med carport.pln` (ArchiCAD 22) og
`Terreng 35,766.pln` (ArchiCAD 26).

## Tegningene er vektor, ikke bilder

Dette er det viktigste funnet. Linjene i PDF-ene er ekte vektorgeometri eksportert fra
ArchiCAD. Måler man dem med målestokkfaktoren, faller tallene eksakt på de påskrevne
målene. Verifisert i `tools/uttrekk.py`:

```
lengste horisontale (mm): 14400, 8412, 8400, 3000, 2999 ...
lengste vertikale  (mm):  4713, 3687, 2719, 2705 ...
```

Målestokkfaktor: 1 pt i PDF tilsvarer `målestokk / 72 × 25,4` mm i virkeligheten.
Ved 1:100 gir det 35,2778 mm per pt. Ved 1:500 gir det 176,389 mm per pt.

Konsekvens: 3D-modellen kan bygges målriktig direkte fra tegningene. Den trenger ikke
å være en kunstnerisk tolkning.

## Bygningstypen

To identiske tomannsboliger. Fire boliger totalt.

### Volum

- Ytre mål 2. etasje: 14 400 × 8 400 mm. Dette er bygningens fotavtrykk, og stemmer
  med «2-Manns 121,0 m²» på situasjonsplanen (14,4 × 8,4 = 120,96).
- 1. etasje er T-formet. Sørblokka mot terrassen går i full lengde, 14 400 × 3 687 mm.
  Kroppen mot bakveggen er 8 400 × 4 713 mm. Carportene ligger i de to åpne hjørnene,
  3 000 mm brede, under 2. etasje.
- Terrassen i 2. etasje krager 1 257 mm ut mot sør.
- Aksemål i plan: 3 000 + 8 400 + 3 000 på tvers, 4 713 + 3 687 i dybden.

### Høyder

Husetegningene bruker et lokalt høydesystem der 1. etasje er +39,15. Terrengtegningene
bruker tomtas virkelige høyder. Samme bygg står på 23,30 i profil 1 og 3, og 24,30 i
profil 2. Differansen mellom systemene er altså 15,85 m, og den virkelige høyden er den
som gjelder for 3D-modellen.

| Element | Mål |
|---|---|
| Gulv 1. etasje | 0 (lokalt +39,15) |
| Himlingshøyde 1. etasje | 2 414 mm |
| Etasjeskiller | 472 mm |
| Gulv 2. etasje | 2 886 mm (lokalt +42,04) |
| Himlingshøyde 2. etasje | 2 700 mm |
| Takoppbygg | 650 mm |
| Topp gesims | 6 240 mm over gulv (lokalt 45,39) |
| Planert terreng ved snitt B | lokalt 38,90, altså 250 mm under gulv 1. etasje |
| Topp gesims over planert terreng | 6 490 mm. Det er dette målet som er påskrevet snittene |

Rettet i fase 1: gesimsen ligger 6 240 over gulv, ikke 6 490. Tegningenes 6 490 er målt
fra planert terreng. Gulvet i nedre hus ligger derfor på kote 23,55 og i øvre hus på
24,55, slik profil 4 også viser. 23,30 og 24,30 er planert terreng, ikke gulv.

Tak er flatt, med mørk gesimskasse og et lite utstikk. To lufterør eller piper stikker
opp gjennom taket, synlig på fasade nord og sør.

### Arealer per bolig

| Rom | Areal |
|---|---|
| 1. etasje: Soverom | 8,3 m² × 2 |
| 1. etasje: Bad | 8,8 m² i bolig 1, 9,0 m² i bolig 2 |
| 1. etasje: Gang | 7,7 m² |
| 1. etasje: Sportsbod | 5,0 m² |
| 1. etasje: Carport | 18,0 m² |
| 2. etasje: Stue og kjøkken | 35,8 m² |
| 2. etasje: Soverom | 12,0 m² |
| 2. etasje: Bad | 4,8 m² |
| 2. etasje: Toalett | 4,8 m² |
| 2. etasje: Terrasse | 8,6 m² |

BRA oppgitt på tegningene: 40,6 m² i 1. etasje og 54,6 m² i 2. etasje, altså 95,2 m²
per bolig. Overbygget areal 8,6 m² og 13,9 m². BYA totalt 139,2 m².

Merk: tegningene bruker BRA slik det ble ført før NS 3940:2023. Før arealene brukes i
salgsmarkedsføring må de regnes om til BRA-i, BRA-e og BRA-b med åpent areal oppgitt
separat. Dette er en oppgave for megler eller takstmann, ikke for nettsiden.

### Åpninger

Vindus- og dørmål står som BxH i desimeter på plantegningene.

1. etasje: 6x14 (bad, nord), 16x14 (soverom, sør, fire stykker), 9x21 (innerdører),
11x21 (inngangsdører, øst og vest), 10x21 (sportsbod).

2. etasje: 5x12 (bad og toalett, nord), 11x21 (soverom, nord), 15x6 (høyt båndvindu,
øst og vest), 11x23 (sør, hjørner), 23x23 og 22x23 (skyvedører til terrasse).

### Materialer slik de framstår på fasadetegningene

Stående trekledning i lys, naturlig tone over det meste av fasaden. Mørke, nær sorte
horisontale bånd ved gesims, ved etasjeskillet og mot grunnmur. Mørke vindusrammer og
mørke inngangsdører. Terrassen har rekkverk i glass med mørk ramme, og en mørk
skillevegg mellom de to boligene som går fra bakken og opp forbi rekkverket.
Carportene er åpne, med én søyle i ytre hjørne. Rettet i fase 1: det mørke feltet på
fasade øst og vest er skilleveggen på terrassen sett fra siden, ikke en spilevegg på
carporten.

NCS- eller RAL-koder er ikke oppgitt. Fargene i modellen må derfor settes etter
fasadetegningene og godkjennes av MCTY før publisering.

## Tomta

### Beliggenhet

Geitevikja, 5353 Straume, Øygarden kommune. Gnr. 35. Koordinatsystem UTM 32N
(EPSG:25832). Basiskartet er hentet fra Norkart AS kartklient 11.09.2026 i 1:500.

Rutenettet på kartet viser E 286100 til E 286250 og N 6696600 til N 6696700, så tomta
ligger rundt E 286 190, N 6 696 655. Rettet i fase 1: en tidligere versjon av dette
dokumentet oppga E 298 100, som var feil lest.

Georefereringen er gjort i `tools/tolk.py` fra de sju blå rutenettlinjene i
rasterkartet. Avstanden mellom linjene stemmer med målestokk 1:500 innenfor 0,02 %.

Husenes fotavtrykk, tomtegrensen, murene og profillinjene ligger i vektorlaget og er
lest derfra. Nedre hus (vest) står med langsiden nord til sør og terrassen mot vest.
Øvre hus (øst) er dreid omkring 33 grader og har terrassen mot nordvest.

### Terreng

Terrenget faller fra omkring 31 m i øst og nordøst ned mot omkring 21 m i vest, mot
sjøen. Sjø og strandlinje er synlig i vestre del av situasjonsplanen.

Kotehøyder lest fra terrengprofilene:

- Profil 1: eksisterende terreng 22,68 ned til 21,47. Nytt terreng 23,30. Gesims 29,79.
- Profil 2: eksisterende terreng 30,02 via 28,00 ned til 24,00. Nytt terreng 24,30.
  Gesims 30,79. Avstand til nabogrense 4 020 mm.
- Profil 3: eksisterende terreng 21,00 stigende til 31,00. Nytt terreng 23,30 og 26,04,
  med 5 619 mm mellom. Gesims 29,79.
- Profil 4, gjennom begge hus: 30,00 via 27,57, 25,59, 24,55, 24,30, 23,55, 23,30 og
  22,58 ned til 22,00.

Det øvre huset står altså omkring 1 m høyere enn det nedre.

### Støttemurer

Sju murer, mål fra A30-03.

| Mur | Høyde | Målsatt lengde | Målt på A10-01 |
|---|---|---|---|
| Mur 1 | 300 til 893 mm | 10 918 mm | 10,94 m |
| Mur 2 | 893 til 1 000 mm | 20 161 mm | 21,19 m |
| Mur 3 | 1 000 mm | 7 760 mm | 7,76 m |
| Mur 4 | 603 til 1 200 mm | 5 694 mm | 5,75 m |
| Mur 5 | 1 200 til 2 300 mm | ikke målsatt | 10,16 m |
| Mur 6 | 2 300 til 2 400 mm | 5 465 mm | 5,65 m rett, pluss bue |
| Mur 7 | 2 400 mm, avtrappet mot null | 9 062 mm | 9,06 m |

Rettet i fase 1: alle sju murene er stedfestet på situasjonsplanen. En tidligere
versjon av dette dokumentet sa at Mur 6 og 7 manglet, og hadde byttet om flere av
lengdene. Murene danner to sammenhengende kjeder. Den vestre (Mur 4, 5, 6 og 7) holder
nedre platå på kote 23,30 opp mot terrenget i vest og sør. Den østre (Mur 1, 2 og 3)
holder øvre platå på kote 24,30. Alle murene har spilegjerde på toppen.

### Uteareal fra situasjonsplanen

Per bolig er det oppgitt uteareal på 110,8, 116,1, 118,4 og 121,3 m², i tillegg til
terrasser på 9,0 m², parkering, og carport oppgitt som 14,0 m² på situasjonsplanen.

Merk avviket: plantegningen oppgir carport 18,0 m², situasjonsplanen 14,0 m². Trolig
måler de to forskjellige ting: 3 000 × 4 713 under bygget gir 14,1 m², og tar man med
dekket som stikker 1 357 ut foran bakveggen, blir det 18,2 m². Dette er en sannsynlig
forklaring, ikke en bekreftelse, og tallet må avklares før det brukes noe sted.

### Basiskartet som teksturgrunnlag

Situasjonsplanen inneholder et innebygd rasterkart på 4678 × 3001 piksler i 300 dpi.
Kartflaten dekker 197,9 × 127,0 m, altså omkring 4,2 cm per piksel på bakken. Det er
god nok oppløsning til å legges som bakketekstur under 3D-modellen, og gir veier,
nabobygg, vegetasjon og strandlinje gratis.

Rettigheter må avklares først. Kartet er merket © 2026 Norkart AS/Geovekst og
kommunene/NASA, Meti © OpenStreetMap. Bruk på offentlig nettside krever enten avtale
med Norkart, eller at vi bytter til ortofoto og høydedata fra Kartverket under deres
åpne lisens.

## Mangler

Dette er ikke i tegningene og skal hentes inn, ikke gjettes.

1. IFC- eller ArchiCAD-eksport av de to kildefilene. Se `epost-til-anders.md`.
2. NCS- eller RAL-koder for kledning, bånd, vinduer og dører.
3. Takfall, sluk og eventuell takterrasse eller teknisk oppbygg.
4. Løst i fase 1: plassering og rotasjon av byggene er lest fra situasjonsplanen.
5. Hvilket gnr/bnr som hører til hvilket bygg. Husetegningene oppgir 35/765 og
   terrengtegningene 35/766.
6. Om carportarealet er 14,0 eller 18,0 m².
7. Løst i fase 1: Mur 6 og Mur 7 er stedfestet. Gjenstår: Mur 2 og Mur 6 har avvik
   mellom målsatt lengde og planlinje, og Mur 5 er ikke målsatt.
8. Leveransebeskrivelse for interiør: kjøkken, bad, gulv og overflater. Møbleringen på
   plan 2 er arkitektens illustrasjon, ikke en leveranse.
9. Fremdrift: når er boligene ferdige, og hva er status på byggesaken.
10. Om adresse og gnr/bnr skal vises offentlig på nettsiden.
11. Profil 5 er tegnet inn på situasjonsplanen, gjennom parkeringen i nordøst, men
    finnes ikke på A30-02. Terrenget ved parkeringen i nordøst er derfor ikke
    dokumentert, og modellen viser eksisterende terreng der.
12. Profil 4 oppgir gesims 30,69 på øvre hus, profil 2 oppgir 30,79. Modellen bruker
    30,79.
13. Om de to husene er speilvendte i forhold til hverandre. Planen er nær symmetrisk,
    så det kan ikke leses av situasjonsplanen.
