# Fase I2: Instagram-filmen med sol og skygge

Gren: `claude/reel-sol`, fra `main`. Bygger på fase I (`FASE-I.md`).

## Hva

En ekstra utgave av Instagram-filmen om Geitevikja, der sol og skygge har fått sin egen del.
Filmene fra fase I ligger urørt. De nye filene ligger ved siden av dem i
`docs/3d-geitevikja/sosiale/`:

| Fil | Innhold |
|---|---|
| `geitevikja-reel-sol.mp4` | 1080 x 1920 (9:16), til Reels |
| `geitevikja-reel-sol-4x5.mp4` | 1080 x 1350 (4:5), til feeden |
| `geitevikja-reel-sol-forside.jpg` | forsidebilde, 1080 x 1920 |
| `kontroll-reel-sol.jpg` | kontaktark, ett bilde per sekund |
| `innlegg.md` | har fått avsnittet «Variant med sol og skygge» |

Filmene er H.264 (yuv420p, bt709, faststart), 30 bilder per sekund, 900 bilder (30,0 s), uten
lydspor.

## Dreiebok

| Tid | Bilde | Tekst |
|---|---|---|
| 0 til 11,7 s | Innflyging og etasjene som løftes av, som i fase I (0,4 s kortere i starten, 0,5 s kortere til slutt) | «Geitevikja, Øygarden», «Se hver etasje» |
| 11,7 til 15,7 s | Skjermopptaket av 360-omvisningen (0,3 s kortere) | «Gå rundt selv» |
| 15,7 til 18,1 s | Stue og kjøkken | «Fire boliger i Øygarden» |
| 18,1 til 20,3 s | Utsikten fra terrassen | samme |
| 20,3 til 26,3 s | **Sol og skygge.** Fast kamera fra sørvest, høyt over husene. Sola går fra kl. 07.00 til kl. 22.00 den 21. juni, og skyggene vandrer over terrassene, plassen og tomta | «Se sol og skygge hele dagen», «21. JUNI», «kl. 07.00» til «kl. 22.00», «Sol fra øst» til «Sol fra nordvest», tidslinje |
| 26,3 til 30 s | MCTY-merket, nettadressen og «Bildene i filmen er illustrasjoner» | |

Sol-delen står etter interiøret og rett før sluttbildet. Da kommer den som det siste seeren ser
av boligene, og sluttbildets nettadresse blir svaret på hvor man kan prøve selv. Etter
360-opptaket ville den brutt rekken «gå rundt selv» og deretter «slik ser det ut inne».

I sol-delen står sola stille i 0,4 s først (kl. 07.00) og 0,6 s til slutt (kl. 22.00), så øyet rekker
å finne klokka. Imellom går det 6 minutter per filmbilde, altså 3 timer per sekund.

«Illustrasjon» står nede til venstre gjennom hele filmen. Filmen lover ikke et antall soltimer.

## Dato og klokkeslett

**21. juni 2027, kl. 07.00 til 22.00.** Begrunnelse:

- 21. juni er datoen sol og skygge på nettsiden åpner med (`viser-sol.js`), så filmen viser det
  samme som den som trykker seg inn på nettsiden får se først.
- Det er sommersolverv og den vanlige datoen i solstudier. Den viser kveldssola, som er det folk
  spør om på en terrasse som vender mot vest.
- Året betyr lite: solas plass kl. 07.00, 15.00 og 20.00 skiller mindre enn 0,02 grader mellom
  2026 og 2027. 2027 er første sommer etter at filmen er laget.
- Sola står opp kl. 04.12 og går ned kl. 23.11 denne dagen. 07.00 til 22.00 er de timene folk er
  våkne, og sola står da minst 5 grader over horisonten, så lyset kan gjengis troverdig. Seks
  sekunder holder ikke til hele døgnet uten at skyggene går for fort.

Datoen er altså den gunstigste i året. Det står «21. JUNI» i bildet hele tiden, og
innleggsteksten sier det samme.

## Solas plass

`tools/reel/sol_tabell.mjs` henter `solposisjon()`, `norskTilUtc()`, `utmTilGeo()` og
`solretning()` rett fra `assets/3d/viser-sol.js` og stedet fra modellorigo i
`data/geitevikja.modell.json` (60,34978° N, 5,12418° Ø). Tabellen skrives til `soltabell.json`,
og Blender leser den derfra. Sola i filmen står dermed der den står i 3D-modellen på nettsiden.

| Klokke | Asimut (fra sann nord) | Høyde | Tekst i bildet |
|---|---|---|---|
| 07.00 | 69,4° | 15,4° | Sol fra øst |
| 09.00 | 94,8° | 29,9° | Sol fra øst |
| 12.00 | 143,2° | 49,1° | Sol fra sørøst |
| 15.00 | 209,1° | 50,6° | Sol fra sørvest |
| 18.00 | 260,1° | 32,7° | Sol fra vest |
| 21.00 | 298,3° | 11,2° | Sol fra nordvest |
| 22.00 | 310,8° | 5,2° | Sol fra nordvest |

Kl. 07.00, 15.00 og 20.00 er de samme tallene som fasiten i `tools/test_sol.mjs` (69,39, 209,13
og 285,96 grader for 2026).

Scenen har y-aksen mot rutenettets nord (UTM 32), ikke sann nord. Forskjellen på stedet er 3,37
grader (meridiankonvergensen). Nettsiden tar hensyn til den, og det gjør sol-opptaket også
(`asimut_rutenett` i tabellen). `omgivelser.solposisjon()`, som resten av scenen bruker, gjør det
ikke. Stillbildene og fase I har derfor sola 3,4 grader feil i kompassretning. Det er ikke rettet
her, siden det ville endret bilder som er godkjent.

Himmelretningen i bildet («Sol fra vest») bruker de samme åtte ordene og grensene som nettsiden.

## Lys

Sola flyttes med `omgivelser.flytt_sol()`, og sollampas styrke og farge, solskiva og disfargene
måles med `omgivelser.mal_himmel()` for hvert 18. minutt og bindes sammen med rette linjer
(`solmaaling.json`). Sollampa går fra 31 W/m² med varm farge kl. 07.00 til 40 W/m² kl. 13.36 og ned
til 17 W/m² og tydelig oransje kl. 22.00. Himmelen er scenens fysiske himmel og følger sola.

Scenens eksponering er stilt inn for kveldssol. Midt på dagen holder den uten endring. Morgen og
kveld løftes den litt (`EKSPONERING` i `tidslinje_sol.py`: 0,45 trinn ved 14 graders solhøyde og
0,55 ved 4 grader), ellers ble kl. 07.00 mørkere enn en sommermorgen ser ut. Kvelden er fortsatt
mørkere og varmere enn dagen, slik den skal være.

## Kamera

Fast kamera 105 m fra husene, i kompassretning 234° (sørvest) og 38° over vannrett, med 40°
loddrett bildevinkel. Valgt etter tre runder med prøvebilder (9 ståsteder, 6 klokkeslett):

- Begge terrassene, plassen foran dem og tomta rundt er synlige, og husene står mellom
  overskriften og tidslinjen i begge formater.
- Om morgenen faller husskyggene mot kameraet og dekker terrassene. Utover dagen trekker de seg
  unna, og fra ettermiddagen ligger terrassene i sol. Det er nettopp det delen skal vise.
- Rett vest (250°) ga en lys stripe langs takkanten de første 60 minuttene, fordi kameraet da ser
  rett mot sola og takbeslaget speiler den. Det så ut som en tegnet strek. Ved 234° er den borte.

## Rendering

451 tidspunkter (hvert 2. minutt) i 1080 x 1920 med 64 stråler, Cycles og OptiX på leid L40S hos
Higgsfield, seks Blender-prosesser samtidig (ca. 5,7 s per bilde). `sol_snitt.py` veier fem og fem tidspunkter sammen
(vekt 1, 2, 3, 2, 1) til filmens 151 solbilder. Det virker som lukkertid: skyggekantene glir, og de
små skyggene i gress og grus jevnes ut. Støymønsteret er det samme i alle bilder
(`use_animated_seed` av), siden kameraet står stille.

Bakgrunnen for dette er flimmerprøven (sju nabobilder i full størrelse, målt som rest mot snittet
av nabobildene, i prosent av full lyshet):

| | Hele bildet | Gress |
|---|---|---|
| 160 stråler, nytt støymønster per bilde | 1,22 | 1,40 |
| 160 stråler, samme støymønster | 0,88 | 0,92 |
| 64 stråler x 5 tidspunkter veid sammen (ferdig) | 0,64 | 0,68 |

Resten i rad to er ikke støy, men små skygger som flytter seg når sola går 2 grader per bilde.
Det er derfor det ble rendret tre ganger så mange tidspunkter i stedet for flere stråler.

Kreditter: 18,44 for prøvene (lav oppløsning, kameravalg, flimmerprøver) og 56,84 for hele
opptaket (48 minutter), til sammen 75,28. Begge leiene er stoppet, og `gpu_my` viser 0 maskiner.

De ferdige solbildene ligger i `/home/user/mcty-ressurser/reel/bilder/sol/` (151 bilder), sammen med
bildene fra fase I i `bilder/ute`, `bilder/stue` og `bilder/terrasse`, skjermopptaket i `opptak/`,
merket og skriftene. De 451 enkelttidspunktene ligger i
`/home/user/mcty-ressurser/reel/bilder/sol-tidspunkter/` (og på den leide lagringen i
`/workspace/mcty-gpu/reel/ut/solfull`), slik at snittet kan lages på nytt med andre vekter uten ny
rendering. Scenen er
`/home/user/mcty-ressurser/scene/geitevikja-reel-sol.blend`. `geitevikja-reel.blend` er ikke endret.

## Skjermopptak av glidebryteren: vurdert og valgt bort

Oppdraget ba om en vurdering av 2 til 3 sekunder skjermopptak av glidebryteren på nettsiden. Det er
ikke med, av tre grunner:

1. **Bryteren og modellen er ikke på skjermen samtidig.** På mobil ligger 3D-flaten øverst (fra 342
   til 773 punkter ned på siden) og sol-bryteren 2 957 punkter ned. Et ekte skjermopptak viser
   enten en finger på en bryter uten modell, eller en modell der skyggene flytter seg uten at noen
   rører noe. Å klippe de to sammen ville vist en skjerm som ikke finnes.
2. **Det ville svekket delen.** Nettmodellens skygger er enklere enn renderingen. Rett etter seks
   sekunder med rendret lys ville det sett ut som et steg ned.
3. **Tiden.** Filmen er 30 sekunder. 2,5 sekunder til måtte tas fra innflygingen eller etasjene.

Tidslinjen i bildet gjør jobben i stedet: den ser ut som en bryter som dras, og sluttbildet sender
folk til nettsiden. Innleggsteksten sier at dato og klokkeslett kan velges der.

Funnet i punkt 1 gjelder også nettsiden: den som drar i sol-bryteren på mobil, ser ikke modellen
mens hun drar. Det bør løses der (for eksempel ved at 3D-flaten følger med nedover), og da kan et
skjermopptak bli aktuelt.

## Verktøy

Alt ligger i `docs/3d-geitevikja/tools/reel/`. Filene fra fase I er ikke endret.

| Fil | Gjør |
|---|---|
| `sol_tabell.mjs` | Solas plass for 451 tidspunkter med nettsidens regnestykke. Skriver `soltabell.json` |
| `tidslinje_sol.py` | Dato, kamera, eksponering og klippet (900 bilder). Ren Python |
| `sol_scene.py` | Kameraet, måling av himmel og sollys, og innstilling av sola for ett tidspunkt |
| `bygg_sol.py` | `geitevikja-reel.blend` til `geitevikja-reel-sol.blend`. Bruker `solmaaling.json` hvis den finnes, ellers måles det |
| `rendre_sol.py` | Rendrer tidspunktene. Hopper over bilder som finnes |
| `sol_snitt.py` | 451 tidspunkter til 151 solbilder |
| `sett_sammen_sol.py` | Setter sammen filmene, forsiden og kontaktarket. Bygger på `sett_sammen.py` |
| `boks_kjor_sol.sh`, `lag_pakke_sol.sh` | Kjøring på leid maskin. Starter på nytt hvis en prosess står stille |

## Bygge på nytt

```sh
T=docs/3d-geitevikja/tools/reel; R=/home/user/mcty-ressurser
node $T/sol_tabell.mjs                                    # bare hvis dato eller tidsrom endres
flock $R/render.lock python3 $T/bygg_sol.py -- --inn $R/scene/geitevikja-reel.blend --ut $R/scene/geitevikja-reel-sol.blend
# rendering på leid maskin, i /workspace/mcty-gpu/reel (reel.blend ligger der fra fase I):
#   bash boks_oppsett_e.sh && bash boks_kjor_sol.sh bygg
#   nohup bash boks_kjor_sol.sh rendre solfull 3 > f-sol.log 2>&1 &
#   python3 kode/$T/sol_snitt.py ut/solfull/sol ut/solsnitt/sol
#   bash boks_kjor_reel.sh pakk solsnitt && bash boks_kjor_reel.sh send solsnitt '<url>'
python3 $T/flimmer_flater.py $R/reel/bilder/sol
python3 $T/sett_sammen_sol.py --bilder $R/reel/bilder --skjerm $R/reel/opptak --logo $R/reel/logo.png \
  --fonter $R/reel/fonter --ut docs/3d-geitevikja/sosiale
```

Skal bare tekst, klipp eller tidslinjens utseende endres, holder siste linje. Endres dato, tidsrom
eller kamera, må `soltabell.json` lages på nytt (dato og tidsrom), `solmaaling.json` slettes så
himmelen måles på nytt (ca. 20 minutter på CPU), og opptaket rendres på nytt.

## Kontroll

- Solas plass: `sol_tabell.mjs` bruker `solposisjon` fra `assets/3d/viser-sol.js` og gir 07.00
  69,4° / 15,4° høyde, 12.00 143,2° / 49,1°, 15.00 209,1° / 50,6°, 18.00 260,1° / 32,7°,
  21.00 298,3° / 11,2°, 22.00 310,8° / 5,2°. Det stemmer med fasiten i `tools/test_sol.mjs`, som
  fortsatt går gjennom (70128 timer, 0 avvik). Scenen legger til meridiankonvergensen (3,37°).
- Enkeltbilder i full størrelse fra hver del i begge formater. Kl. 07.00 står det «Sol fra øst» og
  husskyggene faller mot vest, mot kameraet. Kl. 12.30 «Sol fra sørøst», skyggene mot nordvest.
  Kl. 18.30 «Sol fra vest», terrassene i sol og skyggene mot øst. Kl. 21.30 «Sol fra nordvest»,
  lavt og varmt lys. Dato og klokkeslett er lesbare også i kontaktarkets størrelse.
- Flimmer: tabellen over, og `flimmer_flater.py` på de ferdige solbildene (median 0,15 %, høyest
  0,23 %).
- Tekst i sikker sone: `sett_sammen_sol.py` måler hver tekst og stopper hvis noe går utenfor.
  Alt ligger innenfor i begge formater. «Illustrasjon» står i alle 900 bilder.
- Format (ffprobe): H.264 High, yuv420p, bt709, 30 bilder per sekund, 900 bilder, 30,000 s, ingen
  lyd, moov foran mdat. 37,3 MB (9:16) og 28,0 MB (4:5).
- Tekstene i film, forside, `innlegg.md` og denne filen er sjekket for utropstegn, lange
  tankestreker og ordene på forbudslisten.
- Filene fra fase I er ikke endret (`git status`), og `geitevikja-reel.blend` har samme md5.

## Svakheter

- Filmen er kontrollert som enkeltbilder og kontaktark, ikke sett avspilt. Bevegelsen i
  skyggene er målt, ikke vurdert med øyet.
- Det er fortsatt litt uro i gress og grus (0,5 til 1,1 % avhengig av tid på dagen, mest sent på
  ettermiddagen). Det er små skygger som flytter seg, ikke støy, men det kan se ut som svak
  dirring på en stor skjerm.
- 21. juni er årets lengste dag og dermed den gunstigste for sol. Datoen står i bildet og i
  innlegget, men filmen sier ikke noe om vinterhalvåret. Det gjør nettsiden.
- Himmel og lysstyrke er målt hvert 18. minutt og regnet jevnt imellom. Solas retning er regnet
  for hvert tidspunkt.
- Klokka i bildet går i steg på 30 minutter, mens sola flytter seg 6 minutter per bilde.
- Sløret bak teksten gjør toppen og bunnen av bildet mørkere enn midten.
- Glidebryteren på nettsiden vises ikke, se avsnittet over.
- Stillbildene fra tidligere faser bruker `omgivelser.solposisjon` uten meridiankonvergens og
  ligger 3,4° feil i retning. Det er ikke rettet her.

