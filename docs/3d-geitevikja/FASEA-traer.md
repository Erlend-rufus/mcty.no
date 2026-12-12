# Fase A: trær fra laserdata

Status: klar for gjennomgang. Ikke godkjent av MCTY.

Dette er data, ikke grafikk. `data/traer.json` sier hvor det står trær og kratt rundt
tomta, hvor høye de er og hvor brede kronene er. Tremodeller og materialer lages i
fase B, og plasseringen i 3D-visningen i fase C (`PLAN-REALISME.md`). `viser.js`,
GLB-filene og nettsidene er ikke endret.

## Resultat

| | |
|---|---|
| Trær | 933 |
| Av dem 5 m eller høyere | 810 |
| Av dem små trær, 3 til 5 m | 123 |
| Av dem uten eget toppunkt (se metode, punkt 5) | 78 |
| Type | 83 bartre, 121 løvtre, 729 usikker |
| Kratt | 1 715 punkter, 5 854 m² |
| Filstørrelse `traer.json` | 148 kB |
| Oppløsning | 1 m ruter. Finere finnes ikke i tjenesten, se under |

## Kilde og oppløsning

Samme data som i fase 7: Kartverkets overflatemodell (DOM) og terrengmodell (DTM),
1 m ruter, 400 x 400 m rundt modellorigo, hentet med `hent_omgivelser.py`. CC BY 4.0.

Finere oppløsning ble undersøkt og finnes ikke på de vertene som er tilgjengelige:

- `DescribeCoverage` for `nhm_dom_topo_25832` oppgir et rutenett på 1 x 1 m.
- `GetCoverage` med 0,5 m og 0,25 m ruter svarer, men hver 1 m rute er bare gjentatt
  to eller fire ganger i hver retning. Kontrollert på 200 x 200 m: avviket fra 1 m
  utgaven er 0,000 m i alle ruter.
- Tjenesten kan interpolere (bilineært, bikubisk). Det gir ikke flere målinger og er
  ikke brukt.
- Punkt-API-et (`ws.geonorge.no/hoydedata/v1/datakilder`) har bare `dom1` og `dtm1`,
  begge 1 m.
- Selve punktskyen ligger på `hoydedata.no`, som nettverket her ikke slipper gjennom.

Punktskyen ville gitt mye bedre trær: flere punkter per krone, og skille mellom
første og siste retur. Det er det viktigste som mangler, se «Hva som mangler».

## Slik kjøres det

```
pip install numpy scipy trimesh matplotlib mapbox_earcut shapely pillow
python3 docs/3d-geitevikja/tools/finn_traer.py data/geitevikja.modell.json \
    --data docs/3d-geitevikja/data --kart docs/3d-geitevikja/kontroll/faseA-traer.png
python3 docs/3d-geitevikja/tools/finn_traer.py data/geitevikja.modell.json \
    --data docs/3d-geitevikja/data --folsomhet
```

Skriptet gir samme fil hver gang (kontrollert med sjekksum over to kjøringer). Det
bruker ikke nett.

## Metode

1. **Samme klassifisering som omgivelsene.** Sjø, bygg, vegetasjon og tomt skilles
   med de samme reglene og tersklene som i `bygg_omgivelser.py`. Skriptet stopper
   hvis arealene avviker fra `omgivelser-volumer.json` (bygg 6 498 m², vegetasjon
   31 490 m²). Trær letes bare der omgivelsene viser vegetasjon, altså ikke i bygg,
   ikke i randen på 2 m rundt bygg, og ikke i smale striper (luftledninger).
2. **Kronehøyde.** DOM minus DTM innenfor vegetasjonen.
3. **Glatting tilpasset kronestørrelsen.** Gaussisk glatting med standardavvik 0,6 m
   for kroner på 5 m, stigende til 1,1 m ved 20 m. Bakken utenfor vegetasjonen trekkes
   ikke inn i snittet.
4. **Toppunkter.** Lokale maksima i et rundt vindu som vokser med høyden. Radius er
   halve kronebredden i Popescu og Wynne (2004), felles ligning for bar- og løvtrær:
   bredde = 2,515 + 0,00901 h². Det gir 1,5 m radius opp til ca. 8 m høyde og 3,1 m
   ved 20 m. Minst 1,5 m og høyst 3,5 m.
5. **Kroner.** Vannskille (watershed) fra toppunktene på den glattede flaten, med flom
   fra de høyeste rutene først. En rute tas bare med hvis den er minst halvparten så
   høy som toppen, minst 2 m over terreng, og ikke lenger fra toppen enn
   1,0 m + 0,5 x høyden (høyst 8 m). Høy vegetasjon som blir til overs (minst 5 m høy,
   minst 6 m² sammenhengende), får trær i en andre runde, i sitt eget høyeste punkt.
   Det er brede kroner og tette grupper der flaten ikke har egne topper. De er merket
   «uten eget toppunkt» og får alltid type usikker.
6. **Stammen.** Settes mellom toppunktet og kronens tyngdepunkt (halvveis, høyst
   1,5 m fra toppunktet). Den skal stå under kronen og på land. Kroner som bare ligger
   over sjø, er forkastet (1 stk., trolig mast eller båt).
7. **Små trær og kratt.** Et toppunkt under 5 m blir et lite tre bare hvis det er
   minst 3 m høyt, kronen er 3 til 30 m², og kronen fyller minst 45 prosent av
   sirkelen rundt seg. Alt annet mellom 2 og 5 m er kratt. Kratt skrives som punkter i
   et 2 m rutenett, med høyde (90-prosentilen) og dekning (andelen av ruta).
8. **Tomta.** Det som står på tomta i dag, er utelatt, som i fase 7. Segmenteringen
   kjøres med tomta medregnet, så kroner i grensen deles riktig, og deretter fjernes
   trær med stamme på tomta og kratt på tomta.

## Type: bartre, løvtre eller usikker

Det finnes ingen fasit for treslag her, og tersklene er ikke kalibrert mot noe. De er
satt fra geometri. To mål må være enige:

- **Fall:** hvor bratt kronen faller fra toppen, i meter per meter utover.
- **Slankhet:** høyde delt på kronebredde.

Bartre: fall minst 1,7 og slankhet minst 1,9. Løvtre: fall høyst 1,0 og slankhet
høyst 1,3. Alt imellom er usikker. Kroner under 8 m², trær under 5 m og trær uten
eget toppunkt er alltid usikre.

Hvor usikkert skillet er:

- Fordelingen av begge målene har én topp, ikke to. Fall: 0,73 til 2,09 (5 til 95
  prosent), median 1,23. Slankhet: 1,02 til 2,47, median 1,49. Dataene viser altså
  ikke to grupper. Skillet er lagt i hver ende av én sammenhengende fordeling.
- Slankhet følger høyden (korrelasjon 0,61). «Bartre» betyr derfor i stor grad
  «høyt, slankt og spisst», og «løvtre» betyr «lavt og bredt». Av 121 løvtrær er 101
  mellom 5 og 8 m. Av 29 trær over 20 m er 17 bartre og ingen løvtre.
- Furu har avrundet krone når den er voksen. Furu havner derfor som usikker eller
  som løvtre, ikke som bartre. «Bartre» her betyr i praksis granlignende krone.
- Med 1 m ruter har en krone på 5 m bredde ca. 20 ruter. Overflatemodellen er
  dessuten jevn i tette bestand. Et tredje mål (profilen: hvor mye av kronehøyden
  som er igjen halvveis ut) ble prøvd og forkastet, fordi det ikke fulgte noe annet.
- Om skanningen er gjort med eller uten løv, er ukjent. Uten løv blir løvtrær lavere
  og mer ujevne i overflatemodellen.

`sikkerhet` går fra 0 til 0,6. Det er et mål på hvor tydelig formen er, ikke en
sannsynlighet. Median for de klassifiserte er 0,38. 78 prosent av trærne er usikre.
Fase C må velge treslag for dem på annet grunnlag, og siden bør si at treslaget er en
tolkning (se åpne valg i `PLAN-REALISME.md`).

## Format

`data/traer.json` har feltet `_merknad` med format, enheter, koordinatsystem og kilde.
Kort:

- `traer.kolonner` og `traer.rader`: `ost`, `nord` (EPSG:25832), `x`, `z` (modellens
  koordinater, som i `geitevikja-omgivelser.glb`: x = øst, y = opp og lik kote,
  z = sør), `y_topp` (kote for toppen, målt), `y_bakke` (terrenget i 3D-modellen ved
  stammen), `kote_dtm` (terrengmodellen ved stammen), `hoyde` (topp over
  terrengmodellen), `radius` (sirkel med samme areal som kronen), `areal` (m²),
  `type` (0 usikker, 1 bartre, 2 løvtre), `sikkerhet`, `merke`.
- `merke` er en sum: 1 kan være et lite bygg, 2 kronen henger inn over tomta,
  4 står i kanten av utsnittet, 8 uten eget toppunkt.
- `kratt.kolonner` og `kratt.rader`: `ost`, `nord`, `x`, `z`, `y_bakke`, `hoyde`,
  `dekning`.
- `terskler` og `kontroll` har alle tall i dette dokumentet.

Nær tomta er terrenget i 3D-modellen tomtas eget, ikke terrengmodellen (svakhet 1 i
`FASE7-omgivelser.md`). For 16 trær avviker `y_bakke` mer enn 0,5 m fra `kote_dtm`,
høyst 5,0 m. Der må fase C velge: stå på `y_bakke` med målt høyde, eller ha toppen på
målt kote. Forslag: stå på `y_bakke` med `hoyde`, så treet ikke blir strukket.

## Målte kontroller

| Kontroll | Målt |
|---|---|
| Trær per hektar land (13,76 ha) | 67,8 |
| Trær per hektar vegetasjon (3,15 ha) | 296 |
| Høyde: laveste, 10 prosent, median, 90 prosent, høyeste | 3,0, 4,5, 8,0, 14,8 og 27,4 m |
| Kroneradius: laveste, median, 90 prosent, største | 1,0, 2,6, 4,0 og 6,9 m |
| Avstand til nærmeste tre: minste, median | 1,9 og 4,9 m |
| Vegetasjon dekket av kroner | 25 153 m² av 31 490 m² |
| Kratt | 5 854 m² |
| Over 5 m, men uten krone | 461 m² |
| Stammer i sjø | 0 |
| Stammer i fotavtrykket til et nabobygg (fra `omgivelser-volumer.json`) | 0 |
| Stammer i en byggrute | 0 |
| Stammer på tomta | 0 |
| Stammer i de nye husene | 0 |
| Kroner som ligger over de nye husene | 0 |
| Kroner som henger inn over tomta | 1 (merket) |
| Toppunkt fjernet på tomta | 10 |
| Vegetasjon fjernet på tomta | 236 m², samme tall som i fase 7 |
| Mulig lite bygg (minst halve kronen er plan) | 1 (merket, type usikker) |

Kroneradius mot høyde:

| Høyde | Antall | Kroneradius, median | Kronebredde delt på høyde |
|---|---|---|---|
| 3 til 5 m | 123 | 2,0 m | 0,93 |
| 5 til 8 m | 344 | 2,4 m | 0,77 |
| 8 til 12 m | 246 | 3,0 m | 0,60 |
| 12 til 16 m | 153 | 3,3 m | 0,48 |
| 16 til 20 m | 38 | 3,9 m | 0,45 |
| over 20 m | 29 | 4,9 m | 0,44 |

Vurdering: 73 prosent av trærne over 5 m er mellom 5 og 12 m, og 191 er mellom 12 og
20 m. Det er rimelig for kystskog og hager med furu, bjørk og annet løv. De 29 trærne
over 20 m står i tre tette grupper, og 17 av dem har spiss krone. Det ligner plantet
gran, men det er ikke kontrollert. Kronebredden er 44 til 60 prosent av høyden for
trær over 8 m, som er i øvre del av det vanlige for furu og gran. Kronene her går ned
til halv trehøyde og er målt i en jevn overflatemodell, så de er trolig noe for brede.

Antallet avhenger av valgene. Toppunkter i hele utsnittet (`--folsomhet`):

| Glatting (m), søkeradius (m) | Toppunkter | Av dem 5 m eller høyere |
|---|---|---|
| Som valgt: 0,6 til 1,1, og 1,5 til 3,5 | 1 073 | 645 |
| Uten glatting | 1 426 | 1 014 |
| Mindre glatting: 0,4 til 0,8 | 1 275 | 862 |
| Mer glatting: 0,8 til 1,5 | 924 | 518 |
| Større vindu: 2,0 til 4,5 | 992 | 606 |
| Mer glatting og større vindu | 867 | 500 |

Antall trær er altså usikkert med omtrent 20 prosent hver vei bare på grunn av
valgene. Hva som er riktig, kan ikke avgjøres uten fasit.

Kontrollbilde: `kontroll/faseA-traer.png`. Sett på: kronene følger flekkene i
kronehøyden, tomta er tom, ingen merker ligger på bygg eller i sjøen, og treet rett
sørøst for tomta står utenfor grensen. I de tetteste og høyeste bestandene (sørvest
for tomta og i sørøstre hjørne) er kronene store og kantete, og flere trær mangler
eget toppunkt. Der er oppdelingen mest usikker.

## Usikkerhet og kjente svakheter

1. **For få trær i tett skog.** Bare trær som har en egen topp i overflatemodellen,
   blir funnet. Trær under kronetaket og trær som står tett, slås sammen. 296 trær
   per hektar vegetasjon er trolig lavere enn antall stammer. Det som telles, er
   synlige kroner.
2. **Brede løvkroner kan være delt i flere trær**, og flere stammer i en klynge kan
   være ett tre. Det går ikke å skille i 1 m ruter.
3. **Posisjonen er usikker med 1 til 2 m.** Toppunktet ligger i en rute på 1 m, er
   flyttet av glattingen, og stammen står ikke nødvendigvis under toppen.
4. **Kroneradius er en likearealsirkel.** Kronene er ikke runde, og i tett skog er
   radien satt av naboene.
5. **Type er en tolkning**, se eget avsnitt. Den kan ikke brukes som treslag.
6. **Små bygg kan stå som trær.** Boder og naust under 20 m² regnes som vegetasjon i
   fase 7. Én krone er merket som mulig bygg. Små bygg med skrått eller ujevnt tak
   fanges ikke av merket.
7. **Kratt over 2 m er målt, lavere vegetasjon er ikke.** Lyng, einer, busker og
   hekker under 2 m finnes ikke i dataene. Det samme gjelder trær under 2 m. De må
   legges på som materiale eller illustrasjon, ikke som målte objekter.
8. **Kratt er ikke kontrollert som kratt.** Det er vegetasjon på 2 til 5 m uten
   tydelig treform. Det kan være busker, hekker, ungskog eller nedre del av en krone.
9. **461 m² høy vegetasjon har ingen krone**, spredt i småflekker under 6 m². Den
   vises ikke hvis fase C bare tegner trær og kratt.
10. **Randen rundt bygg er utelatt** (2 m), som i fase 7. Trær som står inntil en
    vegg, mangler eller har avkuttet krone. I alt er 4 065 m² over 2 m utelatt i
    fase 7 (rand, striper, småflekker), og det gjelder også her.
11. **Trær i kanten av utsnittet** (23 stk., merket) har avkuttet krone.
12. **Skannetidspunktet er ukjent.** Trær kan være felt eller ha vokst. Årstiden er
    også ukjent.
13. **Kronen som henger inn over tomta** (1 tre) er ikke klippet. I fase 7 er
    vegetasjonen klippet i tomtegrensen.

## Hva som mangler

- **Punktskyen.** Med laserpunktene fra `hoydedata.no` kunne trærne vært funnet med
  flere punkter per krone, kronebunn og stammehøyde kunne vært målt, og andelen
  returer gjennom kronen ville sagt mer om bar eller løv. Krever at verten åpnes,
  eller at filene lastes ned for hånd.
- **Fasit.** Ingen befaring, flybilder eller skogdata er brukt. Alle kontroller over
  er indre kontroller. Ortofoto (Norge i bilder, krever lisens) eller en befaring med
  20 til 30 trær ville vist om antall og type stemmer.
- **Treslag.** Type er kroneform. Skog- og treslagskart (NIBIO SR16) ligger ikke på
  vertene som er tilgjengelige.
- **Utenfor 200 m.** Trær finnes bare i utsnittet på 400 x 400 m, som volumene i
  fase 7.

## Antakelser

- Tersklene er valg, ikke målinger. De står øverst i `finn_traer.py` og i
  `terskler` i `traer.json`.
- Ligningen for søkevinduet er fra amerikansk skog (Popescu og Wynne 2004) og er ikke
  tilpasset norsk kystskog.
- 5 m er brukt som grense mellom tre og kratt, etter oppdraget. 3 m er valgt som
  nedre grense for små, frittstående trær.
- Det som står på tomta i dag, er antatt fjernet ved utbygging, som i fase 7.
