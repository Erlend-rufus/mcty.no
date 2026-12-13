# Fase F

## Interiører

Gren: `claude/f-inne`, fra `main`. Gjelder innsiden av boligene: renderscenen, to stillbilder som
er rendret på nytt, ett nytt stillbilde, åtte 360-bilder, interiørfilen til 3D-visningen i
nettleseren og tekstene til bildene. Utekameraene, `fra-vika`, posteren, filmen, terreng-GLB-en
og AR-filene er ikke rørt.

Alt som beskrives her er illustrasjon. Møbler, lamper, tekstiler, planter, kjøkkeninnredning,
baderomsinnredning og overflater er ikke hentet fra tegningene, er ikke materialvalg og sier ikke
hva som følger med boligen. Arealer publiseres ikke: `viser.vis_areal` er fortsatt `false`.

### Hva som er gjort

| Del | Før | Etter |
|---|---|---|
| Møbler i renderscenen | 16 klosser per bolig fra `mobler` i modelldataene | Modeller med form, materialer og tekstiler i alle fire boligene, begge etasjer |
| Overflater inne | Ensfarget parkett og flis, ingen lister | Gulv med eikemønster, fliser på gulv og vegg i bad, gulvlister, fronter, benkeplater |
| Lys inne | Bare dagslys | Dagslys fra den målte sola, pluss pendler, downlights, bordlamper, gulvlampe og lys over speil |
| Stillbilder | `inne-stue`, `inne-kjokken` | Begge rendret på nytt med nye utsnitt. Nytt: `inne-soverom-2` |
| 360-bilder | 11 ståsteder | De fire i stua og de fire på terrassene er rendret på nytt. De tre ute er urørt |
| 3D-visningen | Møbler som klosser i `geitevikja-interior.glb` | Forenklede møbler i samme fil |

### Scenen

`tools/scene/interior_f.py` åpner `geitevikja-v5.blend` og lagrer
`/home/user/mcty-ressurser/scene/geitevikja-v6-inne.blend` (296 MB, utenfor git). De eksisterende
scenefilene er ikke endret. Skriptet tar omkring fem minutter.

    python3 docs/3d-geitevikja/tools/scene/hent_interior.py     # modeller og teksturer, én gang
    python3 docs/3d-geitevikja/tools/scene/interior_f.py

Slik er den bygget:

- Klossene (`mcty_del == 'mobler'`) fjernes. Møblene bygges én gang for bolig A, i husets egne
  akser, i samlingene `F-e1` og `F-e2`. Åtte tomme objekter i samlingen `interior-mobler` setter dem
  inn i de fire boligene. Bolig B er speilet om x = 7200 mm, som i tegningene.
- Plasseringen følger grunnflatene i `mobler` i `data/geitevikja.modell.json`: kjøkkenøy, høyskap,
  benk langs vestveggen, sofa, spisebord, senger og baderomsinnredning står der symbolene står.
  Blokken `mobler` er ikke endret, så kollisjonen i «Gå inn» er som før.
- Det som ikke har symbol i modelldataene, er lagt til som illustrasjon: stoler, lenestoler,
  sofabord, sidebord, nattbord, tepper, lamper, gardiner fra fase E, planter, vaser, boller, bilder,
  vask og platetopp, dusjvegg, toalett og håndklær.
- Høyskapet står foran en del av vindusbåndet i vest, slik symbolet på tegningen gjør. Det er ikke
  flyttet.
- Gulv, vegger og himlinger inne er lagt over i husets egne akser, så teksturene følger huset og
  ligger likt i det nedre og det øvre huset.
- Lyskilder: pendler 34 W med lysende kuppel, downlights 9 til 16 W, bordlamper 7 til 9 W,
  gulvlampe 22 W og 10 W over speilet. Tallene er Blenders watt for punkt- og spotlys og er valgt
  etter øyemål, ikke regnet fra armaturer.
- Kameraene bygges fra `film.stills` med `kameraer_pa_nytt.bygg_pa_nytt()`. Interiørkameraene står
  vannrett og bruker `skift_y`, så loddrette linjer er loddrette i bildet.

Endringer i `data/geitevikja.modell.json` (bare blokken `film.stills`):

| Kamera | Øye (lokal mm) | Ser mot | Bildevinkel | `skift_y` | Eksponering |
|---|---|---|---|---|---|
| `inne-stue` | 3350, 3350, 4210 | 6200, 700, 4210 | 60° | -0,06 | 3,2 |
| `inne-kjokken` | 4050, 640, 4260 | 1250, 3900, 4260 | 60° | -0,06 | 3,2 |
| `inne-soverom-2` | 3750, 7950, 4160 | 6300, 6800, 4160 | 60° | -0,1 | 3,6 |

`inne-soverom-2` har ikke egen `soltid` og bruker scenens standard, 15. juni klokka 21.30. De to
andre har 21.00, som før.

### Modeller og teksturer: kilde og lisens

Alt som er hentet utenfra, kommer fra Poly Haven (polyhaven.com) og er lisensiert CC0 1.0. Det kan
brukes kommersielt uten navngivelse. Filene ligger utenfor git i
`/home/user/mcty-ressurser/modeller/` og `/home/user/mcty-ressurser/materialer/`. Adresse, md5,
opphav og lisens for hver av de 112 filene (114 MB) står i
`/home/user/mcty-ressurser/scene/interior.json`, som `hent_interior.py` skriver.

Modeller (glTF, 1k eller 2k teksturer):

| Poly Haven-id | Opphav | Lisens | Brukt til |
|---|---|---|---|
| `modern_arm_chair_01` | Vibrant Nordic | CC0 1.0 | Lenestoler i stua |
| `modern_coffee_table_01` | Amin | CC0 1.0 | Sofabord |
| `dining_chair_02` | James Ray Cock | CC0 1.0 | Spisestoler |
| `modern_ceiling_lamp_01` | James Ray Cock | CC0 1.0 | Pendler over spisebord og kjøkkenøy |
| `side_table_01` | James Ray Cock | CC0 1.0 | Sidebord i stua og nattbord |
| `potted_plant_01` | Rico Cilliers | CC0 1.0 | Stor plante i stua |
| `potted_plant_02` | Rico Cilliers | CC0 1.0 | Plante |
| `potted_plant_04` | James Ray Cock | CC0 1.0 | Liten plante på bord og benk |
| `ceramic_vase_01`, `ceramic_vase_03` | James Ray Cock | CC0 1.0 | Vaser |
| `wooden_bowl_01` | Oliver Harries | CC0 1.0 | Bolle på spisebord og kjøkkenøy |
| `hanging_picture_frame_01` | James Ray Cock | CC0 1.0 | Bilder på vegg |
| `standing_picture_frame_01` | James Ray Cock | CC0 1.0 | Liten ramme på sidebord |

Teksturer (2k, jpg):

| Poly Haven-id | Opphav | Lisens | Brukt til |
|---|---|---|---|
| `laminate_floor_03` | Dario Barresi, Charlotte Baglioni | CC0 1.0 | Gulv i oppholdsrom og soverom |
| `oak_veneer_01` | Jenelle van Heerden | CC0 1.0 | Spisebord, kjøkkenøy, sengegavl, benk i bad |
| `poly_wool_herringbone` | colormass, Rico Cilliers | CC0 1.0 | Sofa og tepper |
| `rough_linen` | colormass, Rico Cilliers | CC0 1.0 | Puter |
| `cotton_jersey` | colormass, Rico Cilliers | CC0 1.0 | Dyner og laken |
| `knitted_fleece` | colormass, Rico Cilliers | CC0 1.0 | Pledd |
| `waffle_pique_cotton` | colormass, Rico Cilliers | CC0 1.0 | Håndklær |
| `marble_01` | Rob Tuytel | CC0 1.0 | Fliser på gulv og vegg i bad |

Hentet, men ikke brukt i scenen: `ceramic_vase_02` (James Ray Cock) og `white_plaster_02`
(Rob Tuytel), begge CC0 1.0.

Laget i skriptet, uten innhold utenfra: sofa, spisebord, senger, kjøkkeninnredning (øy, skap,
benkeplate, vask, kran, platetopp, stekeovn), baderomsinnredning (servantskap, servant, speil,
toalett, dusjvegg, dusjhode, håndklær), tepper, gulvlampe, bordlamper, downlights, gulvlister,
veggfliser og bokstabel. Bildene i rammene er de som følger med rammemodellene fra Poly Haven.

Farger som er valgt: fronter grå-beige sRGB 172, 168, 156, benkeplate lys sRGB 226, 223, 215,
vegger og himling som i fase E. Nøytrale valg for illustrasjonen.

### Rendring

Rendret på leid L40S hos Higgsfield, etter kjøreboka i `FASE-C-gpu.md` med pakken fra
`tools/scene/gpuE/lag_pakke_e.sh`. Ingen KI-bildemodell er brukt på bildene.

| Jobb | Oppløsning | Stråler | Tid per bilde |
|---|---|---|---|
| Stillbilder inne (4) | 3840 x 2160 | 1024, terskel 0,008 | 182 til 199 s |
| 360 i stua (4) | 8448 x 4096 | 512, `--dicing-gulv 2` | 363 til 380 s |
| 360 på terrassene (4) | 8448 x 4096 | 256 | 159 til 172 s |

`inne-soverom-1` ble også rendret, med det gamle utsnittet fra fase E. Det er ikke publisert.

Kreditter: én leie av én L40S (71 kreditter per time) i 51 min 45 s, fra 18.30 til 19.22 UTC
13. desember 2026. Det kostet 61,24 kreditter. Av tiden gikk 49 minutter til rendring og levering og
resten til oppstart og feilen under. Leien er stoppet. Rammen var først 200 kreditter og ble
senere opphevet av eieren.

Feil som ble funnet underveis: kontrollen av `pyproj` i `tools/scene/gpuE/boks_oppsett_e.sh`
startet Blender uten `--python-use-system-env`, så Blender leste ikke `PYTHONPATH` og kontrollen
feilet selv om pakken lå der. Rendreskriptet selv hadde flagget. Kontrollen er rettet. I denne
kjøringen ble rendringen startet for hånd etter at oppsettet stoppet på kontrollen.

`pakk_scene.py` melder at scenen ikke er selvstendig, fordi den peker på
`finpuss/traer/mcty-traer.blend` i en midlertidig mappe som ikke finnes lenger. Pekeren er arvet
fra v5. Ingen bibliotek er lenket derfra, og scenen rendret riktig på den leide maskinen.

### Filer til nettsiden

Stillbilder, 1600 x 900, merket «Illustrasjon» (`tools/scene/etterarbeid_e.py stills`):

| Fil | Før | Etter |
|---|---|---|
| `assets/3d/stills/inne-stue.jpg` | 115 kB | 161 kB |
| `assets/3d/stills/inne-kjokken.jpg` | 98 kB | 167 kB |
| `assets/3d/stills/inne-soverom-2.jpg` | fantes ikke | 107 kB |

360-bilder, samme formater som i fase D og E (`tools/scene/fremkall_360.py fremkall`): 1024, 2048
og 4096 piksler brede WebP og detaljnivået 8192 i åtte fliser. Råfilene ligger i
`/home/user/mcty-ressurser/faseF/360-exr/`.

| Ståsted | Stråler | Rendertid | 4096 før | 4096 etter | 8192 i fliser, etter |
|---|---|---|---|---|---|
| `hus-nedre-a-stue` | 512 | 359 s | 187 kB | 457 kB | 1076 kB |
| `hus-nedre-b-stue` | 512 | 367 s | 171 kB | 419 kB | 1011 kB |
| `hus-ovre-a-stue` | 512 | 376 s | 174 kB | 461 kB | 1035 kB |
| `hus-ovre-b-stue` | 512 | 375 s | 162 kB | 445 kB | 1000 kB |
| `hus-nedre-a-terrasse` | 256 | 162 s | 732 kB | 730 kB | 1851 kB |
| `hus-nedre-b-terrasse` | 256 | 168 s | 795 kB | 795 kB | 2047 kB |
| `hus-ovre-a-terrasse` | 256 | 166 s | 714 kB | 720 kB | 1846 kB |
| `hus-ovre-b-terrasse` | 256 | 153 s | 681 kB | 682 kB | 1767 kB |

Stuebildene veier mer enn før fordi det er mer å se i dem. Ståsted, startretning og navn i
`assets/3d/360/360.json` er uendret, og oppføringene for `ute-fugl`, `ute-sjo` og `ute-tomta` er
de samme som før. Mappa har 122 filer som før og veier 29,0 MB (25,1 MB før). Største fil er
fortsatt `ute-sjo-4096.webp` på 944 kB. Kontrollbildene `faseD-*` fra fremkallingen er skrevet til
en midlertidig mappe og ikke lagt i git, så de gamle står urørt.

### 3D-visningen i nettleseren

`tools/mobler_web.py` tegner forenklede møbler fra de samme grunnflatene i `mobler`: sofa med
armlener og puter, lenestoler, bord med bein, stoler, senger med gavl, dyne og puter, skap med
sokkel og benkeplate, pendler, gulvlampe, planter, tepper og nattbord. `bygg_modell.py` kaller den
i `bygg_interior()` i stedet for å tegne én kloss per møbel. Møblene ligger i de samme gruppene
som før (`e1`, `e2`), så viseren er uendret.

    python3 docs/3d-geitevikja/tools/bygg_modell.py data/geitevikja.modell.json -o raa.glb --interior inne.glb
    python3 docs/3d-geitevikja/tools/bak_ao.py --hus raa.glb hus-ao.glb --inne inne.glb inne-ao.glb
    npx @gltf-transform/cli@4.5.1 draco inne-ao.glb assets/3d/geitevikja-interior.glb

Bare `assets/3d/geitevikja-interior.glb` er skrevet. `geitevikja.glb` er ikke rørt.

| | Før | Etter |
|---|---|---|
| `geitevikja-interior.glb` | 87 kB | 148 kB |
| Samme fil gzippet, slik testen måler | 40 kB | 78 kB |
| Trekanter i visningen «Gå inn» (skrivebord, lav profil) | 163 450 | 168 510 |
| Tegnekall samme sted | 57 | 72 |

Interiørfilen hentes først når en etasje velges eller «Gå inn» brukes, så vekten før modellen kan
brukes er uendret (1022 kB mot taket på 1500 kB). Med alle detaljer er vekten 1897 kB mot taket på
5000 kB.

### Tekster

- `prosjekter/geitevikja/index.html` og `prosjekter/geitevikja/bolig/index.html`: nye alt-tekster
  for `inne-stue` og `inne-kjokken`, ny bildetekst for `inne-kjokken`, og ny figur
  `inne-soverom-2` med alt-tekst og bildetekst.
- Boligsiden: overskriften over interiørbildene er «Stue, kjøkken og soverom». Avsnittet under
  sier at møbler, lamper, tekstiler, planter, kjøkkeninnredning og overflater er illustrasjon,
  ikke materialvalg, og ikke sier hva som følger med boligen.
- Inngangssiden: møblene i 3D-visningen omtales som «forenklede former», ikke «enkle volumer».
- `tools/lag_sider.py` har de samme tekstene. Boligsiden er skrevet av skriptet.

### Kontroll

Før og etter, alle under 400 kB (`tools/scene/kontroll_f.py`):

- `kontroll/faseF-inne-stue.jpg`, `kontroll/faseF-inne-kjokken.jpg`: stillbildene før og etter.
- `kontroll/faseF-inne-soverom-2.jpg`: det nye bildet.
- `kontroll/faseF-inne-360-<punkt>.jpg`: de åtte 360-bildene før og etter.
- `kontroll/faseF-inne-web.jpg`: «Gå inn» i 3D-visningen før og etter.

Tester:

Kjørt 13. desember 2026 fra repo-rota, etter at alle filene var på plass. Port 8791 var opptatt
av en annen agents server med en annen arbeidskopi, så serveren her gikk på 8793
(`python3 -m http.server 8793`).

| Test | Resultat |
|---|---|
| `node tools/test_kommentar.js http://localhost:8793 <mappe>` | 38 OK, 0 feil |
| `node tools/test_ar.js http://localhost:8793 <mappe>` | 32 OK, 0 feil |
| `node tools/test_sol_utsikt.js http://localhost:8793 <mappe>` | 49 OK, 0 feil |
| `node tools/test_360.js http://localhost:8793 <mappe>` | 123 OK, 0 feil |
| `node tools/test_sol.mjs` | 42 OK, 0 feil |

Ingen fil i git er over 1 MB. Største fil i denne endringen er `ute-sjo-4096.webp`, som ikke er
endret, og av de endrede er det `hus-nedre-b-terrasse-4096.webp` på 795 kB.

### Svakt eller ikke testet

- Senga, sofaen og kjøkkenet er laget i skriptet og er enklere enn modellene fra Poly Haven. Dyna
  ser stiv ut, og soverombildet er det svakeste av de tre.
- Det er ikke dørblader i døråpningene inne. Åpningene står åpne, som i fase E.
- Høyskapet dekker en del av vindusbåndet i vest i kjøkkenet. Det følger tegningssymbolet, men
  bør avklares med arkitekten.
- Lysstyrken på lampene er satt etter øyemål. Eksponeringen inne er løftet 3,2 til 3,6 trinn over
  utescenen, så det som ses gjennom vinduene er lysere enn i utebildene.
- 360-bildene inne har sola klokka 21.30, stillbildene 21.00 (soverommet 21.30).
- Utebildene og filmen er ikke rendret på nytt her. Der de viser inn gjennom vinduene, er det
  fortsatt den gamle møbleringen. 360-bildene ute (`ute-*`) er heller ikke rendret på nytt.
- Scenen bygger på v5. Rettelsen av muren i vest som gjøres i utescenen i fase F, er ikke med, så
  360-bilder med utsikt mot vest kan vise den gamle bergflaten.
- Skyggene i interiørfilen til nettleseren (AO) er bakt uten omgivelsesfilen.
- Møblene i nettleseren er forenklede former og ligner ikke i detalj på møblene i bildene.
- I 360-bildene fra stua står en spisestol tett ved ståstedet og blir stor når en ser rett ned.
- Bad og soverom i 1. etasje er møblert og ble sett på i forhåndsvisning i lav oppløsning, men er
  ikke rendret i full kvalitet og er ikke med i noe publisert stillbilde.
- Ikke testet på fysisk mobil. Testene er kjørt i Chromium med programvaregrafikk.
- `interior_f.py` er kjørt én gang i sin endelige form. Scenen er ikke bygget fra bunnen av
  (`bygg_scene.py`) med de nye møblene, bare fra v5.
