# Fase E: endelige stillbilder, 360-bilder og film

Gren: `claude/real-endelig`, fra `claude/realisme-samlet`. Stillbildene, de elleve 360-bildene og
filmen er rendret på nytt fra den målte scenen, på leid skjermkort. Ingen av bildene er bearbeidet
med KI. Alt er illustrasjoner og er merket slik.

Utgangspunktet var innsikten fra fase C og D: KI og ControlNet på overflatene flyttet bildene lite.
Det som skilte de gamle KI-stillbildene fra renderingene av den målte scenen, var utsnittet
(nabobygg og uthustak i forgrunnen) og lyset (flatt, med sola bak kameraet). Fase E endrer derfor
kameraer og soltid, ikke overflater.

## Kort svar

| Punkt | Resultat |
|---|---|
| Kameraer og lys | Seks utebilder med nye ståsteder og lav sol fra siden, to interiørbilder og to planbilder med ny soltid, ett nytt bilde (`fra-plataet`) og nytt førstebilde til 3D-visningen. 29 utekandidater og 7 inne- og plankandidater ble prøvd i forhåndsvisning først |
| Stillbilder | 3840 x 2160, 320 stråler, 47 til 134 s per bilde på L40S. Nettfilene er 1600 x 900 |
| KI-pass | Prøvd på to kameraer med `nano_banana_3` og P7. Fem bilder målt med uendret `kontroll.py`: fire forkastet, ett godkjent. Det godkjente ble vurdert som ikke bedre enn renderingen. Ingen KI-bilder er brukt |
| 360-bilder | Alle elleve rendret på nytt fra scenen v4, 8448 x 4096 med 256 stråler, 102 til 204 s per bilde |
| Film | 576 bilder i 1920 x 1080 med 128 stråler, sol 20.30, ny og roligere bane fra vest til sørvest. Flimmer målt på hele filmen: ingen bilder skiller seg ut. Nettfiler: AV1 i 1280 x 720 (986 kB) med H.264 i 960 x 540 (992 kB) som reserve |
| Scenen | Tre nye scenefiler ved siden av den låste: v3 (kameraer, dis uten lystre), v4 (platåkanten mot muren rettet), v5 (to kameraer til). `geitevikja.blend` og `geitevikja-v2.blend` er ikke endret |
| Kreditter | 169,24 av 250 brukt: leie 1 16,43, leie 2 149,06, KI 3,75. Saldo 921,22 før og 751,98 etter. Begge leiene er stoppet, og `gpu_my` viser ingen kjørende maskiner |
| Tester | Alle fem består på sluttilstanden: `test_kommentar.js` 38 av 38, `test_ar.js` 32, `test_sol_utsikt.js` 49, `test_360.js` 123, `test_sol.mjs` 42. Ingen fil i git er over 1 MB |

## 1. Kameraer og lys

### Solbanen

Soltidene er regnet ut med `omgivelser.sol_for` for tomta (60,3498° N, 5,1242° Ø, norsk
sommertid). Alle bildene bruker 15. juni 2027. Sensommer (15. og 30. august) ble prøvd på fem kandidater.
Juni er valgt: kveldssola står da lenger mot nord og treffer vestfasadene mer fra siden.

| Klokkeslett 15. juni | Asimut | Høyde over horisonten | Brukt til |
|---|---|---|---|
| 09.15 | 98,6° (øst) | 31,8° | `fra-parkeringen` |
| 18.30 | 267,2° (vest) | 28,7° | planbildene |
| 20.30 | 292,4° (vest-nordvest) | 14,2° | `fra-sor`, `fra-plataet`, `fugleperspektiv`, `viser-poster`, filmen |
| 21.00 | 298,6° (vest-nordvest) | 10,8° | `fra-sjosiden`, `fra-vika`, interiørbildene |
| 21.30 | 304,8° (nordvest) | 7,7° | 360-bildene (scenens standard fra fase C, uendret) |

### Valgene, bilde for bilde

Ståstedene er av typen `bane` i `data/geitevikja.modell.json`: retning fra husenes midtpunkt,
avstand i meter og kote. Kameraet ser mot midtpunktet, forskjøvet med `ser_mot_forskyvning_m`
(øst, nord). Bildevinkelen er den loddrette (`bildevinkel_grader` settes på sensorhøyden).

| Bilde | Ståsted | Sikte | Bildevinkel | Sol | Begrunnelse |
|---|---|---|---|---|---|
| `fra-sjosiden` | 272°, 46 m, kote 27 | kote 26,5, forskjøvet 6 m mot sør | 34° | 21.00 | Terrassefasadene fyller bildet. Nabobyggene ligger bak husene og bak kollen. Sola står bak kameraet, 27 grader til venstre, og gir lange skygger mot høyre |
| `fra-plataet` (nytt) | 234,8°, 26,2 m, kote 25,0 | kote 27,5, forskjøvet 8 m mot vest og 2 m mot sør | 50° | 20.30 | Øyehøyde på det nedre platået. Viser kledning, rekkverk og søyler på nært hold. Vidvinkelen gir sterkt perspektiv |
| `fra-sor` | 212°, 44 m, kote 25,5 | kote 29, forskjøvet 2 m mot vest | 33° | 20.30 | Fra skråningen nedenfor, lavere enn før. Uthustakene som fylte forgrunnen er ute av bildet. Sola kommer fra venstre, nesten vinkelrett på synsretningen |
| `fra-parkeringen` | 45°, 42 m, kote 30,5 | kote 27, forskjøvet 3 m mot vest og 4 m mot sør | 36° | 09.15 | Fra svaberget i nordøst med vika bak. Kveldssol her ga motlys og flat fasade. Morgensola står bak kameraet, 54 grader til venstre, og lyser opp inngangssiden |
| `fugleperspektiv` | 225°, 80 m, kote 66 | kote 23 | 30° | 20.30 | Fra sørvest i stedet for sørøst, så sola kommer fra venstre og murene kaster skygge. Smalere bildevinkel gjør husene større enn nabobyggene |
| `fra-vika` | 266°, 120 m, kote 12 | kote 21, forskjøvet 16 m mot sør | 17° | 21.00 | Avstandsbilde fra vest med lang brennvidde. Det store nabobygget i nord ligger utenfor venstre kant |
| `viser-poster` (nytt) | 235°, 70 m, kote 64 | kote 27,3 | 38° | 20.30 | Samme ståsted og bildevinkel som startbildet i 3D-visningen (`viser.standard` = `fugl`), så førstebildet og modellen ligger oppå hverandre |
| `inne-stue`, `inne-kjokken` | uendret | uendret | uendret | 21.00 | Lav sol rett inn gjennom glassdørene i vest |
| `plan-2-etasje`, `plan-1-etasje` | uendret | uendret | uendret | 18.30 | Høyere sol, så rommene er lyse og skyggene korte nok til at planløsningen kan leses |

Forkastede kandidater står med begrunnelse på kontrollarkene
`kontroll/faseE-kandidater-ute-1.jpg`, `faseE-kandidater-ute-2.jpg` og `faseE-kandidater-inne.jpg`.
De viktigste: fra 245° og 255° dekker trær husene, fra 232° og kote 38 dominerer taket, i
nordøst gir kveldssol motlys, og det første nye `fra-vika` (270°, bildevinkel 28°) viste
nabobygget i nord like stort som husene.

Ett kamera i fullkvalitet ble byttet etter at bildet var sett: `fra-vika` ble rendret to ganger.
Det forkastede bildet ligger utenfor git.

### Det som er endret i kode og data

- `data/geitevikja.modell.json`: bare blokken `film` (soltid, filmbane, stillkameraer med egen
  `soltid`, `ser_mot_forskyvning_m`). Web-visningen leser ikke disse feltene.
- `tools/scene/omgivelser.py`: `bygg_kameraer` forstår `ser_mot_forskyvning_m` og `skift_x`/`skift_y`
  for ståsteder av typen `bane` (fire linjer).
- `tools/scene/kameraer_pa_nytt.py`: bygger kameraene i en ferdig scene på nytt fra modelldataene,
  uten å bygge scenen. Setter også disen til ikke å være lyskilde (se punkt 2).
- `tools/scene/plata_mot_mur.py`: retter platåkanten mot muren (se punkt 2).
- `tools/scene/gpuE/`: kjøreskript for leid maskin (`lag_pakke_e.sh`, `boks_oppsett_e.sh`,
  `boks_kjor_e.sh`, `rendre_e.py`).
- `tools/scene/etterarbeid_e.py`: fra renderinger til nettfiler, kontrollark og flimmermåling.

## 2. Scenen: v3, v4 og v5

Scenefilene ligger i `/home/user/mcty-ressurser/scene/`. Den låste `geitevikja.blend`
(md5 `525a96df…`) og `geitevikja-v2.blend` er ikke rørt.

| Fil | Fra | Endring |
|---|---|---|
| `geitevikja-v3.blend` | v2 | Teksturer pakket inn, kameraene bygget på nytt, disen er ikke lyskilde |
| `geitevikja-v4.blend` | v3 | Platåkanten mot muren mellom platåene rettet. Brukt til alle stillbilder, 360-bilder og filmen |
| `geitevikja-v5.blend` | v4 | Kameraene `fra-vika` (nytt ståsted) og `viser-poster` lagt til. Samme geometri som v4 |

**Disen og lystreet.** 42 materialer går gjennom nodegruppen `MCTY_dis`, som har en
emisjonsnode. Med `emission_sampling` på `AUTO` bygget Cycles et lystre over alle trekantene i
scenen. Det tok 14 til 28 s per start og hang noen ganger. `kameraer_pa_nytt.dis_ikke_lyskilde()`
setter `emission_sampling = "NONE"` på disse materialene. Forventningen i bildet er den samme,
bare sola og himmelen velges som lys. Målt på L40S: et stillbilde i 4K med 320 stråler gikk fra
137 s til rundt 60 s, og et filmbilde fra 13,7 s til 6,8 s.

**Platåkanten.** `plata` og `terreng-tomt` deler punkter i et rutenett på 0,5 m. Der platåene
møtes, går 116 flater i `plata` fra kote 23,30 til 24,30 tvers gjennom muren, som er 0,15 m tykk.
De skrå trekantene stakk ut foran muren som sagtenner av grus. Feilen fantes i v2 og syntes i
`fra-sor`, `fra-plataet`, `fugleperspektiv`, planbildene og filmen. `plata_mot_mur.py` flytter 120
punkter vannrett inn til murens midtlinje, høyst 0,67 m. Høydene og muren er ikke endret. Den
første produksjonskjøringen på v3 (ti stillbilder og fire 360-bilder) ble forkastet og kjørt på
nytt på v4. Før og etter: `kontroll/faseE-platakant.jpg`.

Terrenget i web-visningen (`geitevikja.glb`) har samme feil og er ikke rettet her. Rettingen
hører hjemme i `terreng.py`, som bør dele rutenettet langs murlinjen.

## 3. Rendering på leid L40S

Kjøreboka i `FASE-C-gpu.md` og `tools/gpu/` er fulgt: L40S, `auto_pause_minutes` 5,
`max_credits_per_hour` 71, stopp med `gpu_rental_stop` og bekreftelse med `gpu_my`.

| Leie | Økt | Hva | Kreditter |
|---|---|---|---|
| 1 | `7dcf4108…` | Oppsett, Blender lagt i `/workspace`, tidsprøver som fant lystreet | 16,43 |
| (start feilet) | `71104ce8…`, `a531ed2a…` | `start_failed_timeout` to ganger, ingen maskin | 0 |
| 2 | `83a17926…` | Filmprøve, stillbilder på v3 (forkastet), stillbilder, 360-bilder og film på v4 | 149,06 |
| KI | | Seks jobber sendt, fem fullført | 3,75 |
| I alt | | Saldo før 921,22, etter 751,98 | 169,24 |

**Oppstart.** Blender ligger som tar-fil i `/workspace`, som overlever mellom leiene. I leie 2
tok henting av pakken 10 s og `boks_oppsett.sh` 5 s (Blender fra hurtiglageret på 3 s). Den kalde
oppstarten som kostet rundt 30 kreditter i fase D, ble unngått.

**Leie 2** varte 2 timer og 6 minutter (13.58 til 16.04 UTC). Filmen tok 66 minutter (rundt 78
kreditter) og 360-bildene rundt 24 minutter (rundt 28 kreditter). Resten gikk til filmprøven,
stillbildene, den forkastede kjøringen på v3, pakking og sending, og tiden det tok å se på
resultatene mellom kjøringene. KI-forbruket er regnet ut som differansen mellom saldoendringen og
de to leiene.

**Tider på v4.** Stillbilder i 3840 x 2160 med 320 stråler og støyfjerning: 47 til 92 s når de
gikk alene (`fra-sjosiden` 67, `fra-sor` 59, `fra-plataet` 48, `fugleperspektiv` 82,
`fra-parkeringen` 53, `inne-stue` 48, `inne-kjokken` 47, `plan-2-etasje` 56, `plan-1-etasje` 52).
`viser-poster` tok 134 s fordi det gikk samtidig med et 360-bilde. 360-bilder i 8448 x 4096 med
256 stråler: 102 til 127 s alene, 137 til 204 s for de tre som delte kortet med ekstrabildene.

**Det som gikk galt underveis.**

- `pyproj` manglet i Blenders Python på maskinen. Soltid per kamera trenger den. Den er lagt i
  `/workspace/mcty-gpu/pyekstra` med pip, og `boks_oppsett_e.sh` og `boks_kjor_e.sh` er oppdatert.
  Det nye trinnet i `boks_oppsett_e.sh` er ikke kjørt slik det står. På maskinen ble det samme
  gjort for hånd.
- Opplastingen avviser filer over omtrent 500 MB (svar 413). En leveranse på 735 MB ble avvist,
  delt i to og sendt på nytt. `tools/gpu/boks_lever.sh` setter nå høyere grenser ned til 450 MB.
- `gpu_rental_exec` må være ferdig innen rundt 50 s, ellers gir klienten tidsavbrudd.

## 4. KI-pass

Prøvd etter oppskriften i `FASE-C-ki.md`: `nano_banana_3`, ledeteksten `p7-kanonisk.txt` uendret
(md5 kontrollert i sandkassen), 2K, hus og nabobygg låst, uendret `tools/ki/kontroll.py`.
Hjelpekartene ble rendret fra v5.

| Kamera | Variant | Kontroll | Brudd |
|---|---|---|---|
| `fra-sjosiden` | a, b, c | alle forkastet | nytt mot himmelen: furua over taket fikk ny og større krone (275 til 515 px) |
| `fra-parkeringen` | a | ikke levert | jobben ble stoppet av tjenestens innholdsfilter, uten bilde |
| `fra-parkeringen` | b | forkastet | nytt mot himmelen (674 px) |
| `fra-parkeringen` | c | godkjent | ingen |

Det godkjente bildet ble sett på ved siden av renderingen (`kontroll/faseE-ki-prove.jpg`).
Vurdering: berget og åsene i det fjerne får mer fotopreg, men grusplassen er blitt til flekkete
asfalt, disen er borte, åsene har fått en vegetasjon som ikke er målt, og lyset på omgivelsene
stemmer ikke lenger med lyset på husene, som er limt inn fra renderingen. Ett KI-bilde blant ni
renderinger ville også gitt bildeserien to uttrykk. Det er ikke bedre enn renderingen, og
renderingen er brukt. I den forkastede varianten av `fra-sjosiden` gjorde modellen dessuten det
skårne berget under terrassen om til mur, som ledeteksten forbyr. Fjernt terreng ble ikke til vann
i noen av de fem bildene.

Tekstene på sidene sier derfor at bildene ikke er bearbeidet med KI.

## 5. 360-bildene

Alle elleve ståsteder er rendret på nytt fra v4 med oppsettet fra `FASE-D-360.md`: 8448 x 4096,
terskel 0,02, `--dicing-gulv 2` for stuepunktene og `ute-tomta`, nå med 256 stråler i stedet for
128. Sola er scenens standard, 15. juni klokka 21.30, som før. Fremkallingen
(`fremkall_360.py`) er uendret: 8192 i åtte fliser, 4096, 2048 og 1024 i WebP, og manifestet
`assets/3d/360/360.json`. Mappa har 122 filer som før og veier 25,1 MB (25,0 MB før). Største fil er
`ute-sjo-4096.webp` på 944 kB (974 kB før). Manifestet sier 256 stråler og `kvalitet: gpu` for
alle elleve, og ingen er merket som test.

Bildene viser nå de dempede nabobyggene og lyngheia fra fase D, og platåkanten fra v4.
Kontrollark: `kontroll/faseE-360.jpg`.

## 6. Filmen

Filmen er rendret på nytt fra v4 på leid L40S: 576 bilder (24 s med 24 bilder per sekund),
1920 x 1080, 128 stråler per bildepunkt med støyfjerning (OptiX), sol som 15. juni klokka 20.30
(asimut 292,4°, høyde 14,2°). Snittet var 6,9 s per bilde, 3967 s i alt.

**Banen** er ny (`film.bane` i `data/geitevikja.modell.json`), med loddrett bildevinkel 32°
(`film_bildevinkel_grader`):

| Punkt | Retning | Avstand | Kote | Sikte mot kote |
|---|---|---|---|---|
| 1 | 268° | 66 m | 53 | 26 |
| 2 | 250° | 60 m | 49 | 26 |
| 3 | 234° | 55 m | 45 | 25,5 |
| 4 | 220° | 52 m | 42 | 25 |

Den gamle banen gikk fra 300° til 172° på 58 til 78 m med bildevinkel 38°. Den nye er en kortere
og roligere bue (48 grader i stedet for 128) på vest- og sørvestsiden, der terrassefasadene
vender. Kameraet synker 11 m og kommer 14 m nærmere underveis. Sola står bak kameraet og til
venstre hele veien: 24 grader til venstre for ryggen i første bilde, 72 grader i siste. Første og
siste bilde ble prøvd i forhåndsvisning på CPU før GPU-kjøringen, og fem bilder ble rendret på
GPU for å måle flimmer før hele filmen ble satt i gang.

**Flimmer.** Målt med `etterarbeid_e.py flimmer` på alle 576 bildene. Det som står igjen når et
bilde sammenlignes med snittet av de to naboene, er i median 0,70 % av full lyshet og høyst
0,89 % (bilde 235). Endringen fra bevegelsen selv er 2,09 %. Den største verdien er 1,27 ganger
medianen, så ingen bilder skiller seg ut, og det er ingen flekker som kommer og går. Bildene 234
til 236 er også sett på i full størrelse: restene ligger langs kanter som flytter seg, og som fint
korn i lyngen. Prøven på fem bilder ga 0,86 % mot 2,51 % bevegelse, så 128 stråler ble beholdt.

**Nettfilene.**

| Fil | Innhold | Vekt |
|---|---|---|
| `assets/3d/film/geitevikja-av1.mp4` | AV1, 1280 x 720, rundt 330 kbit/s. Første kilde i `<video>` | 986 kB |
| `assets/3d/film/geitevikja.mp4` | H.264, 960 x 540, rundt 330 kbit/s. Reserve for nettlesere uten AV1 | 992 kB |
| `assets/3d/film/geitevikja-poster.jpg` | Første bilde i filmen, 1600 x 900 | 198 kB |

Vektgrensen på rundt 1 MB per fil i git gir rundt 330 kbit/s. Det er lite for en film med lyng og
trær i hele bildet: originalen i 1920 x 1080 (H.264, crf 18) veier 48,9 MB. Tre varianter ble målt
mot de rendrede bildene i 1280 x 720:

| Variant | SSIM | PSNR |
|---|---|---|
| H.264, 960 x 540 | 0,887 | 31,3 dB |
| H.264, 1280 x 720 | 0,880 | 31,0 dB |
| AV1, 1280 x 720 | 0,945 | 33,0 dB |

Derfor står AV1-fila først, og H.264 i 960 x 540 er reserve. Utsnitt fra alle tre er sett på mot
originalen: AV1 holder takfalser, vindusrammer og kledning tydeligere. Begge filene har merket
«Illustrasjon» i hvert bilde og er uten lyd. `<video>` har `width="1280" height="720"`.
`etterarbeid_e.py film` har fått `--kbit` (to gjennomganger mot fast bitrate), `--bredde` og
`--kodek av1`.

Prøvd i hodeløs Chromium: før filmflaten er i synsfeltet hentes bare plakaten. Deretter hentes
AV1-fila og spiller i 1280 x 720. Med AV1-kilden fjernet spiller H.264-fila. Ved
`prefers-reduced-motion` hentes ikke filmen. Kontrollark: `kontroll/faseE-film.jpg`.

## 7. Nettsidene

- `assets/3d/stills/`: ni bilder erstattet med samme filnavn, pluss `fra-plataet.jpg`. 1600 x 900,
  96 til 313 kB, merket «Illustrasjon». De nye bildene har mer fin detalj enn de gamle og veier mer.
- `assets/3d/geitevikja-poster.jpg`: rendret fra `viser-poster`, 198 kB. Det har ikke innbrent
  merke, for siden legger selv «Illustrasjon» oppå (`.viser-merke`), som før.
- `prosjekter/geitevikja/index.html`: ti figurer med nye alt-tekster og bildetekster med soltid,
  ny innledning til bildene som skiller målt fra antatt, ny tekst til filmen og til 360-bildene.
- `tools/lag_sider.py` og de to genererte sidene (`bolig/`, `grunneier/`): samme alt-tekster,
  seks bilder under «Husene på tomta» i stedet for fire, nye forbehold og ny tekst om sola.
- Målt eller tegnet: husene og murene (arkitektens tegninger), terreng, strandlinje, trærnes
  plassering, høyde og kronebredde, og nabobyggenes takomriss, høyde og takform (Kartverkets
  høydedata). Antatt: materialer og farger på husene, treslag, lyng, gress og einer, bergoverflaten,
  nabobyggenes veggfarger og vinduer, møbler. Skyer og dis er illustrasjon.
- `robots.txt`, `netlify.toml` og skjemaattributtene er ikke rørt. Ingen arealer er lagt til.

## 8. Tester

Kjørt på sluttilstanden (nye stillbilder, 360-bilder, film og sider) med
`python3 -m http.server 8791` fra repo-rota. Serveren er stoppet etterpå.

| Test | Resultat |
|---|---|
| `node docs/3d-geitevikja/tools/test_kommentar.js http://localhost:8791 <mappe>` | kode 0, 0 feil av 38 |
| `node docs/3d-geitevikja/tools/test_ar.js http://localhost:8791 <mappe>` | kode 0, 32 kontroller, «Alt OK» |
| `node docs/3d-geitevikja/tools/test_sol_utsikt.js http://localhost:8791 <mappe>` | kode 0, 49 kontroller, «Alt stemmer» |
| `node docs/3d-geitevikja/tools/test_360.js http://localhost:8791 <mappe>` | kode 0, 123 kontroller, «Alt i orden» |
| `node docs/3d-geitevikja/tools/test_sol.mjs` | kode 0, 42 kontroller, «Alt stemmer» |

Testene ble også kjørt etter stillbildene og etter 360-bildene, med samme resultat.

**Vekt.** Ingen fil i git er over 1 MB. De største er de to filmfilene (992 kB og 986 kB). Før var
den største `assets/3d/360/ute-sjo-4096.webp` på 974 kB, som nå er 944 kB. Alle kontrollarkene
`faseE-*.jpg` er under 400 kB (det største er 362 kB).

**Egen prøve av filmen** i hodeløs Chromium står under punkt 6. Den ligger ikke i repoet som test.

## 9. Kontrollark

Alle ligger i `docs/3d-geitevikja/kontroll/`, er under 400 kB og merket «Illustrasjon».

| Fil | Innhold |
|---|---|
| `faseE-kandidater-ute-1.jpg`, `faseE-kandidater-ute-2.jpg`, `faseE-kandidater-inne.jpg` | Kandidatene i forhåndsvisning, de valgte er rammet inn |
| `faseE-for-etter-<id>.jpg` (elleve filer) | Stillbildet slik det var, og det nye, side om side. `fra-plataet` er nytt og har ikke noe før-bilde. `viser-poster` er førstebildet i 3D-visningen |
| `faseE-platakant.jpg` | Platåkanten mot muren før og etter |
| `faseE-ki-prove.jpg` | KI-prøven mot renderingene |
| `faseE-360.jpg` | De elleve 360-bildene |
| `faseE-film.jpg` | Åtte bilder fra filmen |

## 10. Det som fortsatt er svakt

- De gamle KI-stillbildene så mer ut som fotografier, særlig i berg og lyng. De nye viser det som
  er målt, men lyngen er gjentatte tuer og berget er glatt på nært hold.
- Nabobygg syns fortsatt: det store i nord i `fugleperspektiv` og `viser-poster`, og en grå blokk
  til venstre i `fra-sor` og `fra-plataet`. De er der i virkeligheten, men fargene og vinduene er
  antatt.
- `fra-vika` viser ikke sjøen, og husene er små i bildet. Navnet på fila er beholdt, men bildet
  er nå et avstandsbilde fra vest.
- I `fra-sjosiden` står busker og en furu på kollen bak husene og ser ut som de står på taket.
- `fra-plataet` har sterkt vidvinkelperspektiv.
- Kanten mellom grus og lyng langs platåene er hakkete i planbildene (rutenettet på 0,5 m).
- Interiørene har møbler som enkle volumer.
- Terrenget i web-visningen har fortsatt sagtennene ved muren mellom platåene.
- 360-bildene har sola klokka 21.30, stillbildene 09.15 til 21.00 og filmen 20.30. Det står i
  tekstene, men er ikke ett felles tidspunkt.
- Nettfilmen er hardt komprimert for å holde seg under rundt 1 MB per fil. Lyng og kledning er
  mykere enn i originalen, mest i H.264-reserven.
- Et grått nabobygg står i venstre kant gjennom hele filmen og blir større mot slutten. Fargen og
  vinduene på det er antatt.
- Filmen viser nesten ikke sjøen. Teksten på siden nevner derfor ikke sjø.

## 11. Ikke testet

- Sidene er ikke sett i en nettleser av et menneske etter endringene. Testene kjører hodeløst.
- Det nye trinnet for `pyproj` i `boks_oppsett_e.sh` er ikke kjørt på en ren maskin.
- KI-passet er bare prøvd på to av seks utekameraer.
- Filmen er prøvd i hodeløs Chromium, ikke i Safari eller Firefox. Nettlesere som ikke spiller
  AV1, skal ta H.264-fila. Det er bare prøvd ved å fjerne AV1-kilden i Chromium.
- Filmen er ikke sett avspilt av et menneske, bare som enkeltbilder og målinger.
- Netlify-utrulling er ikke prøvd. Grenen er ikke flettet.

## 12. Filer utenfor git

I `/home/user/mcty-ressurser/faseE/`: `stills/` (4K PNG og JSON for de elleve kameraene),
`stills-v3/` (den forkastede kjøringen), `forkastet/` (første `fra-vika`), `360-exr/` (elleve EXR),
`film/bilder/` (576 enkeltbilder i 1920 x 1080, 521 MB), `film/geitevikja-1080p.mp4` (originalen,
48,9 MB), `film/film.json`, `film/flimmer.json` og `film/film-hoved.log`.

Scenefilene v3, v4 og v5 ligger i `/home/user/mcty-ressurser/scene/`. Hos Higgsfield ligger
pakken, Blender og resultatene i `/workspace/mcty-gpu/`, som overlever mellom leiene.
