# Fase C: den kanoniske Blender-scenen

Status: **Scenen er klar.** Lys, materialer, vegetasjon og kameraer er låst i commiten
«Fase C: scenen er klar» på grenen `claude/real-scene`, og den kanoniske scenefilen er bygget
fra den koden 13. desember 2026 kl. 03.37 (scenens egenskap `mcty_bygget` er
`2026-12-13T03:37:15`). Bilder som skal passe sammen (stillbilder, 360-bilder, film) rendres fra
denne filen eller fra en kopi av den. Grensesnittet under er fast.

Én Blender-scene for alt som rendres i fotokvalitet: stillbilder, 360-bilder og film.
Scenen bygges fra de samme kildene som webviseren (modelldataene, Kartverkets høydedata og
`data/traer.json`), av ett skript. Ingen geometri er lagt til for hånd.

Alle bilder fra scenen er illustrasjoner og skal merkes «Illustrasjon» der de vises.

## Filer

| Hva | Sted |
| --- | --- |
| Byggeskript | `docs/3d-geitevikja/tools/scene/bygg_scene.py` (hjelpemoduler i samme mappe) |
| Renderskript | `docs/3d-geitevikja/tools/scene/render_scene.py` |
| Ferdig scene | `/home/user/mcty-ressurser/scene/geitevikja.blend` (utenfor git, om lag 115 MB) |
| Kart som scenen leser | `/home/user/mcty-ressurser/scene/kart/` (utenfor git, lages av byggeskriptet) |
| Byggelogg med tall | `/home/user/mcty-ressurser/scene/scene.json` |
| Sammenligning med stillbildene | `docs/3d-geitevikja/kontroll/faseC-*.jpg` |

Hjelpemodulene: `felles.py` (stier, nodebygging), `hus.py` (hus, murer, interiør og materialene
deres), `terreng.py` (kart, terrengnett, terrengmaterialet, sjø), `vegetasjon.py` (trær, kratt,
bunnvegetasjon), `omgivelser.py` (sol, himmel, dis, nabobygg, kameraer) og `hent_ekstra.py`
(henter steinmodellene som bunnvegetasjonen bruker).

Scenen krever ressursbiblioteket fra Fase B i `/home/user/mcty-ressurser/` (se `RESSURSER.md`).

## Bygge scenen

Fra repo-roten:

    python3 docs/3d-geitevikja/tools/scene/bygg_scene.py

Valg: `--ressurser <mappe>` (standard `/home/user/mcty-ressurser`), `--ut <fil.blend>`
(standard `<ressurser>/scene/geitevikja.blend`), `--nabobygg <fil.glb>` (standard
`<ressurser>/nabobygg/nabobygg.glb`, se under), `--soltid <tidspunkt>`.

Bygget tar om lag 20 til 30 sekunder og er reproduserbart: samme inndata gir samme scene.
Alt som er tilfeldig (treslag for usikre trær, dreining, bunnvegetasjon, gardiner) har fast frø.

## Rendre et bilde

Fra repo-roten. Renderinger som tar over to minutter skal kjøres under låsen, så bare én
går om gangen på maskinen:

    flock /home/user/mcty-ressurser/render.lock \
      python3 docs/3d-geitevikja/tools/scene/render_scene.py \
      --kamera film.fra-sjosiden --px 1600x900 --kvalitet full --ut /tmp/fra-sjosiden.png

| Valg | Betydning |
| --- | --- |
| `--kamera <navn>` | Navnet på et kamera i scenen, se listen under. Kan gjentas for flere bilder i én kjøring |
| `--px <bredde>x<høyde>` | Oppløsning. Standard 1600x900, og 4096x2048 med `--panorama` |
| `--kvalitet prove\|middels\|full` | `prove` til utsnitt og lys (få stråler), `middels` til gjennomsyn, `full` til leveranse |
| `--ut <fil.png>` | Utfil. Med flere kameraer: en mappe, og filene får kameraets navn |
| `--panorama` | Likesidet 360-bilde (equirectangular) fra kameraets ståsted. Blikkretningen ligger midt i bildet |
| `--maske <samling>` | Skriver i tillegg `<ut>-maske-<samling>.png`: hvitt der samlingen er synlig, svart ellers. Kan gjentas |
| `--exr` | Skriver i tillegg `<ut>.exr` (flere lag, med dybde) og `<ut>.lin.exr` (lineære fargeverdier før AgX) |
| `--straler <n>` | Overstyrer antall stråler i kvalitetsnivået |
| `--eksponering <f>` | Legges til scenens eksponering (blendertrinn) |
| `--soltid <tidspunkt>` | Annet tidspunkt for sola enn scenens, ISO 8601 med tidssone. Himmel, sollys og dis følger med |
| `--merk` | Brenner «Illustrasjon» inn i bildet |
| `--blend <fil>` | Annen scenefil enn standard |
| `--liste` | Skriver kameraene og samlingene i scenen og avslutter |

Ved siden av hvert bilde skrives `<ut>.json` med kamera, oppløsning, kvalitet, rendertid i
sekunder, toppminne i MB (`minne_mb`), solas tidspunkt og når scenen ble bygget.

Minne: alle prosesser på maskinen deler én grense på 14,3 GB. Går summen over, dreper kjernen
den største prosessen. Minnet følger underdelingen av det nære terrenget (`dicing` i
`render_scene.KVALITET`, i bildepunkter per flate), og finere underdeling koster mye:

| Bilde | Underdeling | Toppminne |
| --- | --- | --- |
| `film.fra-sjosiden`, 1600x900 | 8 | 5,4 GB |
| `film.fra-sjosiden`, 1600x900 | 2,0 (nivået `full`) | 9,7 GB |
| `film.fra-sjosiden`, 1600x900 | 1,2 | over grensen |
| Panorama 4224x2048 fra terrassen (målt av 360-agenten) | 6 | 5,8 GB |
| Panorama 4224x2048 fra terrassen | 3 | 8,0 GB |

Av de 5,4 GB er om lag 1,3 GB trær og 0,5 GB bunnvegetasjon. Derfor går nivåene ikke finere enn 2,0, og
store panoramaer må bruke grovere underdeling (legg et eget nivå i `render_scene.KVALITET`).
Relieff som er finere enn underdelingen kommer fra normalene, så bildet taper lite. Kjør også
korte forhåndsvisninger under låsen når andre rendrer: to renderinger får sjelden plass samtidig.

Fra Python (i en prosess der `bpy` er lastet):

    import sys; sys.path.insert(0, "docs/3d-geitevikja/tools/scene")
    import render_scene
    render_scene.render("film.fra-sjosiden", px=(1600, 900), kvalitet="full", ut="/tmp/a.png")
    render_scene.render("viser.hus-nedre-a-terrasse", kvalitet="middels", ut="/tmp/p.png", panorama=True)

Signaturen er `render(kamera, px, kvalitet, ut, panorama, maske, exr, straler, eksponering, blend,
merk, soltid)`. `render()` åpner scenefilen hvis den ikke alt er åpen, og returnerer rendertiden i
sekunder. Skal du endre noe før rendering (flytte et kamera, lage en kamerabane), åpne filen med
`render_scene.apne()`, gjør endringen og kall `render()`: endringen lagres ikke i scenefilen.
Kvalitetsnivåene ligger i `render_scene.KVALITET` (stråler, støyterskel, underdeling, tetthet og
rekkevidde i bunnvegetasjonen), og et eget nivå kan legges til der før `render()` kalles.

## Koordinater

Blender-enheter er meter. x = øst, y = nord, z = opp, og z er lik kote (NN2000).
Origo er modellorigo i `data/geitevikja.modell.json` (UTM 286185, 6696655, sone 32).
Det er samme system som GLB-filene, med aksene byttet: GLB (x, y, z) er Blender (x, -z, y).

## Kameraer

Ett kamera per utsiktspunkt i modelldataene. Navnet er kilden pluss id-en:

| Navn | Kilde i `data/geitevikja.modell.json` |
| --- | --- |
| `viser.<id>` | `viser.utsiktspunkt`: `viser.fugl`, `viser.sjo`, `viser.parkering` og de åtte i øyehøyde, `viser.hus-nedre-a-terrasse`, `viser.hus-nedre-a-stue`, `viser.hus-nedre-b-terrasse`, `viser.hus-nedre-b-stue`, `viser.hus-ovre-a-terrasse`, `viser.hus-ovre-a-stue`, `viser.hus-ovre-b-terrasse`, `viser.hus-ovre-b-stue` |
| `film.<id>` | `film.stills`: `film.fra-sjosiden`, `film.fra-vika`, `film.fra-parkeringen`, `film.fugleperspektiv`, `film.fra-sor`, `film.plan-2-etasje`, `film.plan-1-etasje`, `film.inne-stue`, `film.inne-kjokken`, `film.inne-soverom-2`, `film.inne-soverom-1` |

Ståsted, blikkretning og bildevinkel er regnet ut på samme måte som i `viser.js` og
`render_film.py`: type `bane` er retning, avstand og kote fra midten av bebyggelsen, type
`bygg` er punkter i husets lokale akser. Bildevinkelen er loddrett (38 grader for
banekameraene, `synsfelt_grader` for øyehøyde, `bildevinkel_grader` der filmen oppgir det).

Egenskaper på hvert kamera:

| Egenskap | Innhold |
| --- | --- |
| `mcty_kilde`, `mcty_id`, `mcty_navn`, `mcty_type` | Fra modelldataene |
| `mcty_eksponering` | Tillegg til scenens eksponering for dette kameraet. `render()` legger det til |
| `mcty_soltid` | Eget tidspunkt for sola for dette kameraet. Tomt betyr scenens tidspunkt. `render()` flytter sola før bildet og tilbake for neste kamera |
| `mcty_skjul` | Grupper som skjules for dette kameraet, som tekst med komma mellom (planbildene skjuler tak og etasjen over) |
| `mcty_bygg` | Huset kameraet hører til, tomt for banekameraene |
| `mcty_inne` | Sant for kameraer som står inne i et hus |
| `mcty_maal` | Punktet kameraet ser mot |

Kameraene ligger i samlingen `kameraer`. Kamerabanen i `film.bane` ligger som fire tomme
objekter `bane.0` til `bane.3` med ståsted og blikkmål (`mcty_maal`), til bruk for film.

## Samlinger

| Samling | Innhold |
| --- | --- |
| `hus` | De to nye husene, støttemurer og gjerder. Undersamlinger: `hus-nedre`, `hus-ovre`, `murer`. Detaljer som ikke står i tegningene (beslag, vannbrett, gardiner) ligger i `hus-detaljer` |
| `interior` | Innervegger, gulv, trapp og møbler som illustrasjon, fra `bygg_modell.py` |
| `terreng` | `terreng-tomt` og `plata` (tomtas terreng fra tegningene), `terreng-naer` (Kartverket 1 m, 400 x 400 m), `terreng-fjern` (ut til 3 km) |
| `sjo` | Havflaten på kote 0 |
| `traer` | Ett objekt per tre fra `data/traer.json`, og kratt fra krattpunktene. Egenskaper per tre: `mcty_art`, `mcty_type`, `mcty_hoyde`, `mcty_radius` |
| `bunnvegetasjon` | Lyng, gress, einer og stein under 2 m. Finnes ikke i dataene, og er strødd etter terrengoppskriften. Tettheten følger avstanden til det aktive kameraet |
| `nabobygg` | Bygg rundt tomta fra laserdataene, med målt fotavtrykk og takform |
| `kameraer` | Kameraene over |
| `lys` | `sol` (tomt objekt som peker mot sola), `sollys` (sollampa) og `solskive` (skiva kameraet ser) |
| `bibliotek` | Kildeobjektene som trær og bunnvegetasjon er instanser av. Skjult i render |

Objektene i `hus` og `interior` har navn `<bygg>__<gruppe>__<materiale>__<del>`, som i
GLB-filene, og egenskapene `mcty_gruppe` (`e1`, `e2`, `tak`, `ute`), `mcty_del` og `mcty_bygg`.
Objekter som er lagt til som illustrasjon har `mcty_illustrasjon`.

## Lys og fargebehandling

Lyset er en sommerkveld med lav sol. Sola står på stedets virkelige plass for tidspunktet
i scenens egenskap `mcty_soltid` (15. juni 2027 kl. 21.30: sola står 7,7 grader over horisonten i nordvest, asimut 304,8). Det er valgt for at bildene skal ligne
stillbildene i `assets/3d/stills/`, og er ikke en solstudie.

Ett kamera har eget tidspunkt: `film.fugleperspektiv` ser mot nordvest, rett mot kveldssola, og
terrenget blir flatt og mørkt i motlys. Det bildet rendres derfor med morgensol samme dag
kl. 06.30 (sola i nordøst, 12 grader over horisonten), som gir lavt sidelys fra det ståstedet.
Tidspunktet står i kameraets egenskap `mcty_soltid` og settes i `KAMERA_LYS` i `omgivelser.py`,
eller med feltet `soltid` på utsiktspunktet i modelldataene. `--soltid` går foran begge.

Slik er lyset satt sammen:

| Del | Hva |
| --- | --- |
| Himmel | Cycles sin fysiske himmelmodell uten solskive, med et tynt slør og striper av høye skyer. Skyfargen hentes fra den samme modellen, så den følger tidspunktet |
| Sollys | Lampa `sollys`. Lysmengden og fargen måles fra solskiva i himmelmodellen når scenen bygges og når sola flyttes. Om lag en tredel av det direkte lyset tas bort (`SOL_GJENNOM` = 0,7 i `omgivelser.py`), som slør og dis lavt på himmelen gjør. Det gir mykere skygger og en himmel som er lys i forhold til landskapet |
| Solskive | Objektet `solskive`, en lysende skive 25 km borte som bare kameraet ser. Den lyser ikke opp noe |
| Dis | Nodegruppen `MCTY_dis`, satt inn sist i hvert materiale. Mengden følger avstanden fra kameraet, fargen er himmelens farge ved horisonten. Glass har ingen dis |
| Glød | Kompositornoden `glod`: en svak glød rundt det lyseste. Kompositoren gjør ikke annet |
| Fargebehandling | AgX, med scenens eksponering i `mcty_eksponering` (-2,3 blendertrinn) |

Disen lå først i kompositoren, regnet fra dybden i hvert bildepunkt. Det ga prikker i glass og
løv, der enkelte stråler går langt og drar snittet av dybden opp. Derfor ligger den nå i
materialene. Den som vil skru av eller endre disen, bruker nodene i gruppen `MCTY_dis`:
`dis_styrke` (0 til 1), `dis_rolig` og `dis_solside` (farger) og `dis_solretning`.

Egenskaper på scenen: `mcty_soltid` (sola slik den står nå), `mcty_soltid_standard` (scenens
tidspunkt), `mcty_sol_asimut`, `mcty_sol_hoyde`, `mcty_eksponering`,
`mcty_horisont` (himmelens farge i 16 retninger langs horisonten, målt), `mcty_sollys`
(sollysets styrke i rødt, grønt og blått, målt), `mcty_bygget` og `mcty_ressurser`.

## Hva som er målt, og hva som er illustrasjon

| Del | Kilde |
| --- | --- |
| Hus, murer, tomteterreng | Tegningene, via `data/geitevikja.modell.json` og `bygg_modell.py`. Mål er ikke endret |
| Terreng og sjø | Kartverkets høydedata (CC BY 4.0), som i `FASE7-omgivelser.md` |
| Nabobygg: fotavtrykk, høyder, takform | Kartverkets overflatemodell, se `FASE-C-nabobygg.md` på grenen `claude/real-nabobygg` |
| Nabobygg: veggfarger, vinduer, karmer | Antatt. Illustrasjon |
| Trær og kratt: plass, høyde, kronebredde | `data/traer.json`, se `FASEA-traer.md` |
| Treslag for trær med type usikker | Valgt av byggeskriptet, se under. Illustrasjon |
| Bunnvegetasjon, steiner, knauser i lyngen, relieff i berget, sprekker, lav, tang | Illustrasjon, lagt oppå målt terreng |
| Kledning i tre, takfarge, vinduskarmer, beslag, vannbrett, gardiner, møbler | Illustrasjon. Fargen på kledningen er ikke et materialvalg |
| Sol og himmel | Solas plass er regnet ut for stedet og tidspunktet. Skyer og dis er illustrasjon |

## Slik er scenen laget

### Trær og kratt

Hvert tre i `data/traer.json` blir ett objekt på målt plass. Trærne i biblioteket er 1 m høye
i egne akser og skaleres til målt høyde (topp minus bakke) i høyden og til målt kroneradius i
bredden. Bredden holdes innenfor et spenn per treslag (for furu 0,6 til 1,9 ganger bibliotekets
form), så et tre aldri blir urimelig smalt eller bredt. Trær som står i sjøen, på hus eller på
tomtas bearbeidede flater utelates.

Treslaget følger `type` der laserdataene sier noe (1 bartre, 2 løvtre). For de usikre (78 %)
velges treslaget med en fast regel og fast frø, etter det som er vanlig ytterst på Vestlandet:

| Forhold | Virkning |
| --- | --- |
| Utgangspunkt | Furu dominerer. Om lag 20 % bjørk og 6 % gran |
| Høyt (over 17 m) og tett holt | Mye mer gran (plantet gran og sitkagran står slik) |
| Slank krone | Noe mer gran |
| Bred, lav krone | Aldri gran |
| Søkk og le, nær hus | Mer bjørk |
| Rygger og nær sjøen (under kote 6) | Mindre bjørk |
| Under 3 m | Løv blir kratt, bar blir einer |

Krattpunktene (vegetasjon mellom 2 og 5 m) blir kratt, einer, småbjørk og småfuru, med
dekningen i punktet som sannsynlighet. I den bygde scenen står det 541 furuer, 121 graner og 266 bjørker fra
trepunktene, og 1 506 krattpunkter fordelt på 835 kratt, 349 einer, 175 småbjørk og 147 småfuru.
Fire trær er utelatt etter regelen over.
Webviseren leser treslagene fra den bygde scenen (`tools/eksporter_treslag.py` på grenen
`claude/real-web`), så de er like i de to.

### Bunnvegetasjon

Lyng, gresstuer, einer og stein finnes ikke i dataene. De strøs med geometrinoder på
terrengnettene etter de samme kartene som styrer terrengmaterialet (berg, lyng, gress, mose),
så lyng står der materialet er lyng. Tettheten er full nær det aktive kameraet (6,5 lyngplanter
og 20 gresstuer per kvadratmeter innenfor 22 m) og faller med avstanden. Bare det kameraet ser
blir strødd. `render()` setter dette for kameraet som rendres. Lenger unna enn rekkevidden
(170 til 400 m etter planteslag) bærer terrengmaterialet bildet alene.

### Berg og terreng

Terrengnettene følger målt høyde. Oppå legges et relieff som forskyvning i materialet: svaberg
i store former, blokker og slepper i to retninger, tuer i lyng og gress. Relieffet er noen
desimeter på det meste og regnes fra posisjonen i grunnplanet, så tilstøtende nett får samme
forskyvning. Bergfargen kommer fra fototeksturer, tonet etter flyfotoet, med lav, vannsig,
mørke slepper og et mørkt belte og tang i fjæra ved kote 0. Sjøen er en flate med små bølger,
speiling og lysere vann der det er grunt.

Fordelingen mellom berg, lyng, gress og mose kommer fra kartene i fase 7 (helning, høyde og
flyfoto). I tillegg stikker det knauser av berg opp i lyngen, og gresset står flekkvis. Begge
deler styres av støyfunksjoner med fast frø og er illustrasjon: de er lagt inn fordi lyngflater
uten berg i dagen ser ut som et teppe sett ovenfra. Det samme nodeoppsettet styrer både fargen og
hvor plantene strøs, så knausene er bare der det ikke står lyng.

På avstand bærer terrengmaterialet bildet alene, for de strødde plantene blir færre jo lenger
unna de står. Derfor har lyngflaten mørke tuer i selve materialet (ellers står plantene som mørke
prikker på lys bunn), og gressflaten har store flekker fra mørkt grønt til tørt og gult med
skygge mellom tuene (ellers ser den ut som en plen). Sleppene i berget vises bare der det er
berg.

### Husene

Geometrien kommer uendret fra `bygg_modell.py`. Materialene er nye:

| Del | Utførelse i scenen |
| --- | --- |
| Kledning | Stående trekledning, bord for bord i husets egne akser, med spalte, årer, kvister og ujevn gråning. Se under |
| Mørke bånd, karmer | Mørk, matt flate. Karmene har dybde fra modellen |
| Glass | Gjennomsiktig med speiling som øker mot streifende vinkel. Speilingen regnes fra vinkelen alene, så ruta er lik sett utenfra og innenfra. Bak glasset ses rommene med møbler og gardiner |
| Rekkverk | Klart glass |
| Tak | Mørk, matt takflate med fototekstur. Takfargen står ikke i tegningene og er illustrasjon. Flaten er helt matt, ellers blir taket lyst og blankt i motlys |
| Dekke, sokkel, mur | Fototeksturer fra Fase B. Muren er plasstøpt betong med spilegjerde som i A30-03 |
| Innsiden av ytterveggene | Malt flate (materialet `innervegg`), ikke kledning. Bare materialet er byttet, geometrien er uendret |
| Beslag, vannbrett, gardiner | Lagt til som illustrasjon i `hus-detaljer`, innenfor eller noen millimeter utenpå de målte flatene |

### Kledning i tre

Eieren har bestemt at kledningen vises som tre. Scenen viser stående kledning i lys furu eller
gran som har begynt å gråne svakt. Fargen er valgt som illustrasjon og er ikke et materialvalg.
Tallene ligger i `data/geitevikja.modell.json` under `materialer.kledning`, så web og AR kan
følge etter:

| Felt | Innhold |
| --- | --- |
| `tre.status` | «illustrasjon, ikke materialvalg» |
| `tre.retning`, `tre.bordbredde_mm`, `tre.spalte_mm` | Stående, 148 mm, 9 mm |
| `tre.farge` | Én samlet farge til flater uten tekstur |
| `tre.farger_srgb` | `lys`, `mork` og `graning`, som materialet i scenen blander mellom |
| `historikk` | Den gamle arbeidsfargen fra A40-02, beholdt |
| `farge`, `kilde` | Uendret, så eldre kode virker som før |

### Nabobygg

Når `/home/user/mcty-ressurser/nabobygg/nabobygg.glb` finnes (laget av `bygg_nabobygg.py` på
grenen `claude/real-nabobygg`), brukes byggene derfra, med målt fotavtrykk og takform. Ellers
brukes volumene fra fase 7. Veggfargene er antatt av den som laget filen, ikke målt. I scenen
dempes de (mindre metning og lyshet), så nabobyggene ikke trekker blikket. Vinduene er enkle
mørke felt med karm. Det er ikke lagt til detaljer som ikke er målt.

## Rendertid

Målt på maskinen scenen er laget på: 4 kjerner, ingen GPU, 14,3 GB minne.

<!-- RENDERTID -->
Sluttbildene er rendret ett om gangen under låsen, uten andre renderinger samtidig:

| Bilde | Innstilling | Rendertid | Toppminne | Sammenligning |
| --- | --- | --- | --- | --- |
| `film.fra-sjosiden` | `full`, 1600x900, sol 21.30 | 2 639 s (44 min) | 9,5 GB | `kontroll/faseC-sammenligning-fra-sjosiden.jpg` |
| `film.fugleperspektiv` | `full`, 1600x900, sol 06.30 | 3 759 s (63 min) | 7,4 GB | `kontroll/faseC-sammenligning-fugleperspektiv.jpg` |
| `film.fra-vika` | `full`, 1600x900, sol 21.30 | 3 188 s (53 min) | 7,5 GB | `kontroll/faseC-sammenligning-fra-vika.jpg` |
| `viser.fugl` (tillegg) | `middels`, 1600x900, sol 21.30 | 981 s (16 min) | 6,7 GB | `kontroll/faseC-cycles-viser-fugl.jpg` (ikke noe stillbilde å sammenligne med) |

`full` er 320 stråler per bildepunkt med støyterskel 0,015, underdeling 2,0 og støyfjerning (OIDN).
Bildene med kildefil og sidefil (`<bilde>.json`) ligger i `/home/user/mcty-ressurser/scene/render/full/`.

Andre tall: scenen bygges på 15 til 30 sekunder. En forhåndsvisning i 640x360 med nivået `prove`
tar 1 til 2 minutter, et utsnitt på en firedel av bildet i `middels` 2 til 6 minutter. Av tiden går
om lag ett minutt med til å laste scenen og dele opp terrenget, uansett oppløsning.
<!-- /RENDERTID -->

## Sammenligning med stillbildene

<!-- VURDERING -->
Bildene ligger i `docs/3d-geitevikja/kontroll/`: `faseC-sammenligning-<id>.jpg` viser dagens
stillbilde til venstre og renderingen til høyre, `faseC-cycles-<id>.jpg` renderingen alene.

Stillbildene i `assets/3d/stills/` er KI-bearbeidet og viser et ubebygd svaberglandskap uten
naboer og skog. Den målte scenen har en boligblokk og flere mindre bygg rundt tomta og skog mot vika.
Bildene blir derfor ulike uansett kvalitet, og sammenligningen under gjelder hvor troverdig hvert
bilde er som fotografi.

`fra-sjosiden` (referansen): Husene tåler sammenligningen. Kledningen har bord, spalter og
ujevn gråning, karmene har dybde, glasset speiler himmelen og viser rom bak, og rekkverk og
spilegjerde stemmer med tegningene. Lyngmatten er sammenhengende, og bergflatene har relieff og
slepper. Tonene ligger nær stillbildet (snitt for hele bildet 117, 112, 98 mot 119, 113, 105).
Det som skiller: lyset er flatere, fordi kameraet ser mot øst med kveldssola skrått bak seg, mens
stillbildet har sidelys med lange skygger. Trærne har grove kroner på nært hold. Nabobyggene er
flater med enkle vinduer og ser ut som modeller. Stillbildet har mer berg i dagen og mer variasjon i
bunnvegetasjonen enn det målte terrenget gir.

`fugleperspektiv`: Dette bildet er svakere enn de to andre. Terrengformen, husene og trærne stemmer med målingene,
og berget i forgrunnen har form og varmt sidelys. Men gressflatene er for jevne og ligner plen,
sleppene i berget er tynne mørke streker som ser tegnet ut, og nabobyggene er lyse kasser. Bildet
leses som en god 3D-modell, ikke som et flyfoto. Det er rendret med morgensol kl. 06.30, fordi
kveldssola står rett imot fra dette ståstedet.

`fra-vika`: Fra det målte ståstedet skjuler skogen det meste av husene, så bildet viser for det meste trær,
vika og nabobyggene. Granene og furuene ser troverdige ut i lavt sidelys, og vannet speiler
skogen. Krattet på bergflaten til venstre står som enkeltbusker, og fjæra er en lys stripe uten
detaljer. Stillbildet viser husene fritt på en naken kolle sett fra samme sted, og det stemmer
ikke med terreng og skog.

Tillegg, `viser.fugl` (`faseC-cycles-viser-fugl.jpg`, uten stillbilde å sammenligne med): oversikt
fra sørvest i kveldslyset. Her står husene fritt med varmt lys på kledning og berg, og bildet fungerer bedre
som oversikt enn `film.fugleperspektiv`.

Samlet: husene er på et nivå der de kan stå ved siden av stillbildene. Landskapet er det ikke
ennå, særlig ikke sett ovenfra. Der stillbildene er pene fordi landskapet er diktet, er
disse bildene riktige: alt som vises står der dataene sier, og det som er illustrasjon er listet
i tabellen over.
<!-- /VURDERING -->

## Gjenstår

<!-- GJENSTAR -->
Punkt 1, 3, 4 og 7 (`film.fra-vika`) er fulgt opp i fase D i scenen `geitevikja-v2.blend`, se
`FASE-D-finpuss.md`. Listen under beskriver scenen slik den var etter fase C.

1. Gressflater på avstand. Materialet har flekker og tuer, men flatene ser fortsatt ut som plen
   ovenfra. Tettere strøing på avstand koster minne. Et flyfoto lagt som farge på terrenget kan
   gi veier, hager og plener som mangler i scenen i dag.
2. Trær. Biblioteket har to til tre varianter per treslag, og kronene er grove på nært hold. Flere
   varianter og furuer formet av vind vil særlig hjelpe i `fra-sjosiden`.
3. Nabobygg. Fotavtrykk og takform er målt, veggfarger og vinduer er antatt. Eieren bør avgjøre
   om de skal vises slik, dempes mer eller holdes utenfor enkelte bilder.
4. Sleppene i berget ser tegnet ut ovenfra. De bør få bredde og jord og mose som varierer mer.
5. Fjæresonen er smal og enkel. I `fra-vika` er den en lys stripe uten detaljer.
6. Finere underdeling enn 2,0 har ikke maskinen minne til (grensen er 14,3 GB). Med mer minne
   eller GPU blir relieffet finere og tiden kortere.
7. Utsiktspunktene. `film.fra-vika` viser for det meste skog, og `film.fugleperspektiv` ser mot kveldssola.
   `viser.fugl` (fra sørvest) gir et bedre oversiktsbilde i kveldslys, se
   `kontroll/faseC-cycles-viser-fugl.jpg`.
8. De andre stillbildene (`fra-parkeringen`, `fra-sor`, planbildene og interiørene) er bare sett i
   forhåndsvisning etter siste runde, ikke rendret i `full`.
9. KI-bearbeiding (egen agent) kan bygge på disse bildene: geometrien er riktig, og masker og
   dybde følger med (`--maske`, `--exr`).
<!-- /GJENSTAR -->
