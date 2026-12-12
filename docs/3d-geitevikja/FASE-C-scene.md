# Fase C: den kanoniske Blender-scenen

Status: under arbeid. Grensesnittet under er fast. Utseendet (materialer, vegetasjon, lys)
forbedres fortløpende, uten at navn, kameraer eller kommandoer endres.

Én Blender-scene for alt som rendres i fotokvalitet: stillbilder, 360-bilder og film.
Scenen bygges fra de samme kildene som webviseren (modelldataene, Kartverkets høydedata og
`data/traer.json`), av ett skript. Ingen geometri er lagt til for hånd.

Alle bilder fra scenen er illustrasjoner og skal merkes «Illustrasjon» der de vises.

## Filer

| Hva | Sted |
| --- | --- |
| Byggeskript | `docs/3d-geitevikja/tools/scene/bygg_scene.py` (hjelpemoduler i samme mappe) |
| Renderskript | `docs/3d-geitevikja/tools/scene/render_scene.py` |
| Ferdig scene | `/home/user/mcty-ressurser/scene/geitevikja.blend` (utenfor git) |
| Kart som scenen leser | `/home/user/mcty-ressurser/scene/kart/` (utenfor git, lages av byggeskriptet) |
| Byggelogg med tall | `/home/user/mcty-ressurser/scene/scene.json` |

Scenen krever ressursbiblioteket fra Fase B i `/home/user/mcty-ressurser/` (se `RESSURSER.md`).

## Bygge scenen

Fra repo-roten:

    python3 docs/3d-geitevikja/tools/scene/bygg_scene.py

Valg: `--ressurser <mappe>` (standard `/home/user/mcty-ressurser`), `--ut <fil.blend>`
(standard `<ressurser>/scene/geitevikja.blend`), `--nabobygg <fil.glb>` (ekte takformer når
filen finnes, ellers volumene fra `data/omgivelser-volumer.json`).

Bygget er reproduserbart: samme inndata gir samme scene. Alt som er tilfeldig (treslag for
usikre trær, dreining, bunnvegetasjon) har fast frø.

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
| `--exr` | Skriver i tillegg `<ut>.exr` med lineære verdier og dybde |
| `--straler <n>` | Overstyrer antall stråler i kvalitetsnivået |
| `--eksponering <f>` | Legges til scenens eksponering (blendertrinn) |
| `--blend <fil>` | Annen scenefil enn standard |
| `--liste` | Skriver kameraene og samlingene i scenen og avslutter |

Fra Python (i en prosess der `bpy` er lastet):

    import sys; sys.path.insert(0, "docs/3d-geitevikja/tools/scene")
    import render_scene
    render_scene.render("film.fra-sjosiden", px=(1600, 900), kvalitet="full", ut="/tmp/a.png")
    render_scene.render("viser.hus-nedre-a-terrasse", kvalitet="middels", ut="/tmp/p.png", panorama=True)

`render()` åpner scenefilen hvis den ikke alt er åpen, og returnerer rendertiden i sekunder.
Skal du endre noe før rendering (flytte et kamera, lage en kamerabane), åpne filen med
`render_scene.apne()`, gjør endringen og kall `render()`: endringen lagres ikke i scenefilen.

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

Hvert kamera har egenskapene `mcty_kilde`, `mcty_id`, `mcty_navn`, `mcty_type`,
`mcty_eksponering` (tillegg til scenens eksponering, brukes av `render()`) og `mcty_skjul`
(grupper som skjules for dette kameraet, for planbildene). Kameraene ligger i samlingen
`kameraer`. Kamerabanen i `film.bane` ligger som fire tomme objekter `bane.0` til `bane.3`
med ståsted og blikkmål, til bruk for film.

## Samlinger

| Samling | Innhold |
| --- | --- |
| `hus` | De to nye husene, støttemurer og gjerder. Undersamlinger: `hus-nedre`, `hus-ovre`, `murer`. Detaljer som ikke står i tegningene (beslag, vannbrett, gardiner) ligger i `hus-detaljer` |
| `interior` | Innervegger, gulv, trapp og møbler som illustrasjon, fra `bygg_modell.py` |
| `terreng` | `terreng-tomt` og `plata` (tomtas terreng fra tegningene), `terreng-naer` (Kartverket 1 m, 400 x 400 m), `terreng-fjern` (ut til 3 km) |
| `sjo` | Havflaten på kote 0 |
| `traer` | Ett objekt per tre fra `data/traer.json`, og kratt fra krattpunktene. Egenskaper per tre: `mcty_art`, `mcty_type`, `mcty_hoyde`, `mcty_radius` |
| `bunnvegetasjon` | Lyng, gress, einer og stein under 2 m. Finnes ikke i dataene, og er strødd etter terrengoppskriften. Tettheten følger avstanden til det aktive kameraet |
| `nabobygg` | Bygg rundt tomta fra laserdataene |
| `kameraer` | Kameraene over |
| `lys` | Sol og annet lys som ikke ligger i verden |
| `bibliotek` | Kildeobjektene som trær og bunnvegetasjon er instanser av. Skjult i render |

Objektene i `hus` og `interior` har navn `<bygg>__<gruppe>__<materiale>__<del>`, som i
GLB-filene, og egenskapene `mcty_gruppe` (`e1`, `e2`, `tak`, `ute`) og `mcty_del`.

## Lys og fargebehandling

Lyset er en sommerkveld med lav sol: fysisk himmel i Cycles med sola på stedets virkelige
plass for tidspunktet som står i scenens egenskap `mcty_soltid`. Dis legges på etter
avstand. Fargebehandlingen er AgX. Dette er valgt for at bildene skal ligne stillbildene i
`assets/3d/stills/`, og er ikke en solstudie.

## Hva som er målt, og hva som er illustrasjon

| Del | Kilde |
| --- | --- |
| Hus, murer, tomteterreng | Tegningene, via `data/geitevikja.modell.json` og `bygg_modell.py`. Mål er ikke endret |
| Terreng, sjø, nabobygg | Kartverkets høydedata (CC BY 4.0), som i `FASE7-omgivelser.md` |
| Trær og kratt: plass, høyde, kronebredde | `data/traer.json`, se `FASEA-traer.md` |
| Treslag for trær med type usikker | Valgt av byggeskriptet, se under. Illustrasjon |
| Bunnvegetasjon, steiner, relieff i berget, tang | Illustrasjon, lagt oppå målt terreng |
| Kledning i tre, vinduskarmer, beslag, gardiner, møbler | Illustrasjon. Fargen på kledningen er ikke et materialvalg |

Resten av dette dokumentet (metode, treslagsvalg, rendertid, vurdering mot stillbildene)
fylles ut etter hvert som scenen blir ferdig.
