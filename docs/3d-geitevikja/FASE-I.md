# Fase I: film til Instagram

Gren: `claude/instagram-reel`, fra `main`.

## Hva

En film på 25 sekunder om Geitevikja til MCTYs Instagram-konto, i to formater, med forsidebilde,
forslag til innleggstekst og kontaktark. Alt ligger i `docs/3d-geitevikja/sosiale/`. Mappen er
sperret for nettet (`/docs/*` i `netlify.toml`), og det er meningen: filene hentes fra repoet og
lastes opp i Instagram.

| Fil | Innhold |
|---|---|
| `geitevikja-reel.mp4` | 1080 x 1920 (9:16), til Reels |
| `geitevikja-reel-4x5.mp4` | 1080 x 1350 (4:5), til feeden. Samme film, beskåret og med teksten flyttet |
| `geitevikja-reel-forside.jpg` | forsidebilde, 1080 x 1920 |
| `innlegg.md` | forslag til innleggstekst og praktiske råd |
| `kontroll-reel.jpg` | kontaktark, ett bilde per sekund |

Filmene er H.264 (yuv420p, bt709, faststart), 30 bilder per sekund, 750 bilder, uten lydspor.
Musikk legges på i Instagram.

## Dreiebok

| Tid | Bilde | Tekst |
|---|---|---|
| 0 til 6,3 s | Kameraet flyr inn over vika fra vestsørvest, senker seg og svinger rundt til det ser ned på det nedre huset | «Geitevikja, Øygarden» (0,1 til 3,3 s) |
| 6,3 til 12,2 s | Taket løftes av (6,3 til 8,2 s), så løftes 2. etasje (8,9 til 10,8 s). Planløsningen i 2. og deretter 1. etasje vises med møbler | «Se hver etasje» |
| 12,2 til 16,4 s | Skjermopptak av 360-omvisningen på nettsiden: en finger drar rundt i stua og trykker på markøren til kjøkkenet | «Gå rundt selv» |
| 16,4 til 18,9 s | Rolig panorering i stue og kjøkken, rendret i scenen | «Fire boliger i Øygarden» |
| 18,9 til 21,2 s | Rolig panorering over utsikten fra terrassen | samme |
| 21,2 til 25 s | MCTY-merket, `mcty.no/prosjekter/geitevikja`, «Bildene i filmen er illustrasjoner» | |

«Illustrasjon» står nede til venstre gjennom hele filmen, også på sluttbildet. Filmen nevner ikke
pris, areal eller ferdigstillelse, og lover ikke utsikt.

All tekst står i `TEKSTER` øverst i `tools/reel/sett_sammen.py`. Skriptet stopper før det koder
noe hvis en tekst inneholder utropstegn, lang tankestrek eller et ord fra forbudslista, eller hvis
en tekst havner utenfor den sikre sonen. Sonen i 9:16 er 250 px fra toppen, 400 px fra bunnen og
120 px fra høyre kant (72 px fra venstre). I 4:5 er margen 64 px.

## Hvordan den er laget

Alt ligger i `docs/3d-geitevikja/tools/reel/`.

| Fil | Gjør |
|---|---|
| `tidslinje.py` | Én sannhet for filmen: bildetall, klipp, kamerabaner, løft og renderinnstillinger. Ren Python, brukes av alle de andre |
| `bygg_reel.py` | Åpner `geitevikja-v7.blend` (fase G), legger inn løft og kameraer med nøkkelbilder og lagrer `geitevikja-reel.blend`. v7 røres ikke |
| `rendre_reel.py` | Rendrer ett opptak (`ute`, `stue` eller `terrasse`) til JPEG, ett bilde per filmbilde. Hopper over bilder som finnes |
| `opptak_360.js` | Skjermopptaket: Playwright mot en lokal server, styrt klokke, ett PNG per filmbilde |
| `lag_logo.js` | Tegner `favicon.svg` til PNG |
| `sett_sammen.py` | Klipper, legger på tekst, skjermramme, finger og sluttbilde, og koder begge formatene |
| `flimmer_flater.py` | Flimmermåling i flater uten tegning, for opptak der kameraet beveger seg raskt |
| `lag_pakke_reel.sh`, `boks_kjor_reel.sh` | Kodepakke til den leide maskinen og kjøreskript der |

### Scenen

`bygg_reel.py` gjør fire ting med v7-scenen:

1. Tidslinjen settes til 30 bilder per sekund og 750 bilder, formatet til 1080 x 1920.
2. Beslagene på det nedre huset lå i ett objekt for hele bygget. De deles etter høyde i 1. etasje,
   2. etasje og tak, så ingen beslag blir hengende igjen når en etasje løftes.
3. Taklamper (spotter, downlights og pendler) lå i samme samling som møblene i etasjen. De flyttes
   til egne samlinger som følger himlingen over, så de løftes sammen med etasjen over og ikke blir
   svevende over planløsningen.
4. To tomme objekter, `reel.loft-tak` og `reel.loft-e2`, får nøkkelbilder i høyde. Taket og
   himlingen i 2. etasje henger på det første, 2. etasje og himlingen i 1. etasje på det andre.
   Hvert løft er 26 m med myk start, så delen er ute av bildet før neste løft begynner. Bare det
   nedre huset åpnes. Løftene står på null etter uteopptaket, så inneopptakene har tak.

Kameraene (`reel.kamera-ute`, `-stue`, `-terrasse`) har nøkkelbilder på hvert bilde, regnet ut i
`tidslinje.py`.

### Rendering

Cycles med OIDN og AgX, som i fase F og G. Sol 15. juni kl. 19.30 ute og kl. 21.00 inne (samme som
360-bildene). 128 stråler per bildepunkt ute, 384 i stua og 160 på terrassen, med adaptiv
prøvetaking. Tesselleringen er låst til et fast kamera og strøobjektene festet, som i fase F, så
terreng og gress ikke endrer seg fra bilde til bilde.

Rendret på leid GPU hos Higgsfield (L40S, 71 kreditter per time), to maskiner samtidig: én for
uteopptaket (374 bilder, to Blender-prosesser) og én for stue (78 bilder) og terrasse (82 bilder).
Uteopptaket tok 48 minutter, stue og terrasse 33 minutter. Maskinene kostet 74,73 og 40,56 kreditter,
til sammen 115,29 (saldo 333,59 før og 218,30 etter). Det første tallet inkluderer prøvene i lav
oppløsning. Begge leiene er stoppet, og `gpu_my` viste 0 maskiner i drift etterpå.

Før full rendering ble hele filmen rendret i 540 x 960 med færre stråler og hvert sjette bilde, i
tre runder. Det fanget disse feilene:

- Løftene sto igjen på 26 m i inneopptakene, så stua manglet tak. Rettet i `tidslinje.loft`.
- Stuekameraet sto inne i et skap og ga svart bilde. Flyttet til kjøkkenpunktet fra omvisningen.
- Planløsningen i 1. etasje ble liten og lå lavt i bildet. Kameraet går nå nærmere og sikter lavere
  når 2. etasje løftes.
- Tidslinjemerkene byttet kamera midt i stueopptaket, så de siste åtte bildene viste terrassen med
  stuas eksponering. `rendre_reel.py` løser merkene fra kameraene før rendering.

### Skjermopptaket

`opptak_360.js` åpner `prosjekter/geitevikja/` i Chromium i telefonformat (390 x 580 punkter,
skalering 3, altså 1170 x 1740 bildepunkter). Klokken i nettleseren styres med `page.clock`, så
hvert filmbilde tilsvarer nøyaktig 1/30 sekund uansett hvor lang tid maskinen bruker. Fingeren er
skriptet: et rolig drag, et raskere drag, et trykk på markøren «kjøkkenet» og et drag i kjøkkenet.
Posisjonene skrives til `finger.json`, og ringen tegnes i `sett_sammen.py`. Skjermen vises med
avrundede hjørner og en tynn kant på mørk bakgrunn, uten telefonramme.

### Sammensetting

`sett_sammen.py` leser de rendrede bildene, skjermopptaket og merket, legger på tekst (Playfair
Display 500 til overskrifter, Inter til resten, hentet fra fonts.gstatic.com til en mellomlagermappe)
og sender bildene rett til ffmpeg (libx264, crf 18, tak 16 Mbit/s). 4:5-utgaven er midtutsnittet
av 9:16-bildet (rad 285 til 1635) med teksten satt på nytt, ikke en skalert kopi.

## Bygge på nytt

```sh
R=/home/user/mcty-ressurser
T=docs/3d-geitevikja/tools/reel
A=/tmp/reel            # arbeidsmappe

# 1. Scenen (lokalt, ca. ett minutt)
flock $R/render.lock python3 $T/bygg_reel.py --inn $R/scene/geitevikja-v7.blend --ut $R/scene/geitevikja-reel.blend

# 2. Skjermopptak og merke
python3 -m http.server 8765 &            # fra repo-rota
node $T/opptak_360.js $A/opptak           # 130 PNG og finger.json
node $T/lag_logo.js favicon.svg $A/logo.png

# 3. Rendering. Lokalt går det, men sakte (CPU). På leid maskin:
$T/lag_pakke_reel.sh $A/pakke             # last opp, hent på maskinen i /workspace/mcty-gpu/reel
#   bash boks_oppsett_e.sh
#   bash boks_kjor_reel.sh bygg
#   nohup bash boks_kjor_reel.sh rendre full ute 2 > f-ute.log 2>&1 &
#   nohup bash boks_kjor_reel.sh rendre full stue 1 > f-stue.log 2>&1 &
#   nohup bash boks_kjor_reel.sh rendre full terrasse 1 > f-terrasse.log 2>&1 &
#   bash boks_kjor_reel.sh status full
# Hent ut/full/{ute,stue,terrasse} til $A/bilder.

# 4. Kontroll og sammensetting
python3 $T/flimmer_flater.py $A/bilder/ute        # og stue, terrasse
python3 $T/sett_sammen.py --bilder $A/bilder --skjerm $A/opptak --logo $A/logo.png --ut docs/3d-geitevikja/sosiale
```

`sett_sammen.py --prove` tåler små bilder og hull i rekken og brukes til gjennomsyn før full
rendering. `--enkeltbilder 50,300,700` lagrer enkeltbilder i stedet for å kode.

Skal bare teksten eller klippet endres, holder det med punkt 4 hvis de rendrede bildene er tatt
vare på. De ligger ikke i repoet (ca. 330 MB). Endres kamerabaner eller løft i `tidslinje.py`,
må scenen bygges og de berørte opptakene rendres på nytt.

To ting å vite om den leide maskinen: `/workspace` er ikke delt direkte mellom to maskiner som
kjører samtidig (hver ser lageret slik det var da den startet), så hver maskin må sende sine egne
resultater. Og `gpu_rental_exec` gir opp etter ca. 60 sekunder, så lange jobber startes med
`nohup` og følges med korte kall.

## Kontroll

- **Tekst og sikker sone.** `sett_sammen.py` kontrollerer alle tekster mot forbudslista og den sikre
  sonen før koding. Overskriftene står i rad 280 til 357 og «Illustrasjon» i rad 1474 til 1520 av 1920
  i 9:16, innenfor 250 px fra toppen, 400 px fra bunnen og 120 px fra høyre.
- **Filformat.** `ffprobe` på begge filmene: H.264 High, yuv420p, bt709, 30 bilder per sekund, 750
  bilder, 25,000 s, ett videospor og ingen lyd, `moov` foran `mdat` (faststart). 30,5 MB og 24,0 MB.
- **Enkeltbilder.** Kontaktarket `sosiale/kontroll-reel.jpg` (ett bilde per sekund) og bilder fra hver
  scene i begge formater er sett gjennom: tekst, «Illustrasjon», skjermramme, finger og sluttbilde.
  Utsnitt i full størrelse av nabobilder fra hvert opptak er sett gjennom for støy.
- **Etasjeanimasjonen.** Sett bilde for bilde i prøvene og i ferdig rendering. Tak, himling, beslag og
  taklamper følger etasjen de hører til. Ingenting henger igjen i lufta over planløsningen.
- **Flimmer.** `etterarbeid_e.py flimmer` (som i fase F og G) på de siste 34 bildene i uteopptaket,
  der kameraet nesten står stille: median 0,46 prosent rest mot nabobildene, størst 1,00. Fase F og G
  lå på 0,58 og 0,60. I resten av filmen flytter bildet seg flere bildepunkter per bilde, og da måler
  det tallet bevegelsen (3,3 prosent i uteopptaket). `tools/reel/flimmer_flater.py` måler derfor det
  samme bare i flater uten tegning: stue 0,14 prosent (median), terrasse 0,22, uteopptaket 1,22 med
  0,67 i sluttbildene. Tallet for uteopptaket er høyere fordi tak og grus har fin tekstur som beveger
  seg, og fordi etasjene som løftes er flater i bevegelse. Det er altså en øvre grense, ikke ren støy.
- **Skjermopptaket.** 130 bilder sett gjennom som kontaktark: skarpt bilde hele veien, markøren
  treffes, og kjøkkenet åpnes med utsyn mot spisebord og vinduer.

## Svakheter

- **Filmen er ikke sett som avspilling.** Den er kontrollert med enkeltbilder, kontaktark og
  flimmermåling. Rytme, tempo og hvordan teksten oppleves i fart bør ses på en telefon før
  publisering.
- **Kameraet ender sør for huset, ikke på sjøsiden.** Dreieboka sa at kameraet skulle senke seg mot
  husene fra sjøsiden. Det flyr inn fra sjøen i vestsørvest, men svinger rundt til rett sør og ser
  ned på huset derfra. Grunnen er høydeformatet: da står husets langside loddrett i bildet, og
  planløsningen fyller bildet. Fra vest ble den et smalt bånd.
- **Ingen bevegelsesuskarphet.** Under innflygingen flytter terrenget nær huset seg opptil 18
  bildepunkter per bilde. På enkelte skjermer kan det gi litt hakking i gress og stein de første
  sekundene.
- **Søyler blir stående.** Når 2. etasje løftes, står de mørke søylene til terrasse og carport igjen
  på bakken rundt 1. etasje. De hører til konstruksjonen og er riktige, men kan se litt løsrevet ut.
- **Bare det nedre huset åpnes**, og det øvre huset er ute av bildet når etasjene vises.
- **Pendelen i stua er stor i bildet.** Kameraet står ved kjøkkenøya, like under en pendel, og den
  fyller mye av det øvre venstre hjørnet i 9:16.
- **Mørkt slør øverst.** For at overskriften skal kunne leses mot lys himling og himmel, er de øverste
  ca. 600 bildepunktene dempet i scenene med tekst. I 9:16 ligger det meste av dette under
  Instagrams egne knapper.
- **Skjermopptaket viser nettsiden slik den er i dag**, med bildetekstene derfra («Ser mot nordvest»
  og lignende). Endres omvisningen, bør opptaket tas på nytt.
- **Fontene hentes fra fonts.gstatic.com** ved første kjøring og ligger ikke i repoet.
- **De rendrede enkeltbildene ligger ikke i repoet.** Nytt klipp eller ny tekst uten ny rendering
  krever at de er tatt vare på, ellers må de rendres på nytt (ca. 115 kreditter).
- **«Fire boliger i Øygarden»** bygger på modellen (to hus med to boliger i hvert). Endres prosjektet,
  må teksten rettes i `TEKSTER`.
