# Ressursbibliotek for 3D-scenene

Trær, materialer, himmel og terrengoppskrift til Geitevikja-scenen. Samme bibliotek brukes to steder:
i nettleseren (three.js) og i Cycles-renderinger i Blender (stillbilder, 360-bilder, film).
Dette er Fase B i `PLAN-REALISME.md`. Hvordan det er laget og prøvd står i `FASE-B-ressurser.md`.

## Lisens og kilde

Alt i biblioteket er enten hentet fra **Poly Haven** (https://polyhaven.com), som gir ut alle ressursene
sine under **CC0 1.0** (ingen krav om navngivelse, fri bruk også kommersielt), eller **laget her** med
skriptene i `tools/bibliotek/`. Ingen andre kilder er brukt.

Terrengkartene bygger på Kartverkets nasjonale høydemodell (CC BY 4.0), samme data som omgivelsene i
`FASE7-omgivelser.md`. Kartverket skal fortsatt navngis der kartene vises, slik kildelaget i viseren gjør.

## Hvor ting ligger

| Hva | Sted | I git |
| --- | --- | --- |
| Web-ressurser (publiseres) | `assets/3d/bibliotek/` | ja, 2,26 MB totalt, største fil 201 kB |
| Cycles-ressurser i full størrelse | `/home/user/mcty-ressurser/` (valgfri mappe) | nei, rundt 440 MB |
| Skript | `docs/3d-geitevikja/tools/hent_ressurser.py` og `tools/bibliotek/` | ja |

Alt bygges fra bunnen med én kommando fra repo-roten (rundt åtte minutter på fire kjerner):

    docs/3d-geitevikja/tools/bibliotek/bygg_bibliotek.sh /home/user/mcty-ressurser

`assets/3d/bibliotek/bibliotek.json` er inngangen for kode: den peker til oversiktene under og lister
alle filer med størrelse.

## Trær og busker

Poly Haven har ingen bjørk eller einer, og tremodellene der er på 200 til 950 MB per stykk. Derfor er
trærne bygget her: stamme og greinverk er prosedyrisk (`tools/bibliotek/tregen.py`), mens nåler, blad
og bark er fotograferte teksturer fra Poly Haven.

| Art | Fil (web) | Størrelse | Atlas | Trekanter LOD0 / LOD1 / LOD2 | Cycles-varianter (trekanter) | Teksturkilde (Poly Haven, CC0) |
| --- | --- | --- | --- | --- | --- | --- |
| Furu | `traer/furu.glb` | 150 kB | 896 px | 772 / 304 / 8 | 3 (215 000 til 284 000) | `pine_tree_01`: kvist og bark |
| Gran | `traer/gran.glb` | 138 kB | 640 px | 756 / 280 / 8 | 2 (166 000 til 169 000) | `fir_sapling_medium`: kvist. `fir_tree_01`: bark |
| Bjørk | `traer/bjork.glb` | 149 kB | 768 px | 916 / 264 / 8 | 2 (218 000) | `shrub_03`: blad. Bark: prosedyrisk |
| Einer | `traer/einer.glb` | 154 kB | 768 px | 928 / 128 / 8 | 2 (23 000 til 24 000) | `fir_sapling_medium`: kvist. `fir_tree_01`: bark |
| Løvkratt (vier, ung bjørk) | `traer/kratt.glb` | 155 kB | 896 px | 736 / 112 / 8 | 2 (97 000 til 98 000) | `shrub_03`: blad. `fir_tree_01`: bark |
| Lyngtue (røsslyng, krekling) | `traer/lyng.glb` | 158 kB | 768 px | 240 / 80 / 8 | 3 (25 000 til 26 000) | `fir_sapling_medium`: kvist |

Målet var rundt 150 kB per art. Artene ligger mellom 138 og 158 kB, og summen er 0,91 MB.

**Web-utgaven.** Én GLB per art med tre noder: `<art>_LOD0`, `<art>_LOD1` og `<art>_LOD2`.
Treet er 1 m høyt med origo ved stammefoten, så det skaleres rett til målt høyde. LOD0 og LOD1 er
stamme pluss greinkort (to kryssede kort per grein, bilder av en ferdig grein sett ovenfra og fra
siden). LOD2 er to kryssede plan med bilde av hele treet, til bruk langt unna. Ett atlas i WebP
(`EXT_texture_webp`), `alphaMode: MASK` med grense 0,4, og vertexfarger som mørkner innover i krona.
Normalene er bøyd utover så krona får lys som et volum. `traer/traer.json` oppgir typisk høyde,
kroneradius ved 1 m høyde og hvor krona starter, per art. Geometrien er ikke Draco-komprimert.

**Cycles-utgaven.** `<ressurser>/traer/mcty-traer.blend` (67 MB uten teksturene) har alle variantene
som objekter med navn `furu_1`, `furu_2` og så videre, 1 m høye med origo ved foten. Hver nål- og
bladklynge er ekte geometri med 2k-teksturer, gjennomlysning i bladverket og alfa klippet skarpt.
Lenk objektene inn og bruk dem som instanser, slik `tools/bibliotek/testscene.py` gjør.

Valg av art ut fra `data/traer.json` (type bartre, løvtre eller usikker) er foreslått i `testscene.py`:
bartre blir furu (noen få gran, einer under 2,5 m), løvtre blir bjørk (kratt under 3 m), usikker
fordeles med furu som vanligst.

## Materialer

Farge, normal og ruhet for hvert materiale. Web-utgaven er 512 px WebP og flislagt
(`materialer/<navn>_farge.webp`, `_normal.webp`, `_ruhet.webp`), Cycles-utgaven er 2048 px
(`<ressurser>/materialer/mcty/<navn>_farge_2k.jpg`, `_normal_2k.png`, `_ruhet_2k.jpg`). Begge lages
av `tools/bibliotek/lag_materialer.py` med samme regnestykke, så de ser like ut.
`materialer/materialer.json` oppgir tone, flisstørrelse i meter, ruhet og kilde.

Teksturen gir bare struktur. Tonen bestemmes av oss:

    ut = tone * (tekstur / teksturens snitt) ^ styrke        (lineært lys, snittet av ut er tonen)

| Materiale | Brukes til | Tone (lineær RGB) | Flis | Kilde | Web, tre kart |
| --- | --- | --- | --- | --- | --- |
| `berg` | Grå gneis med lav | 0,18 0,18 0,16 | 4,0 m | Poly Haven `rock_boulder_dry`. Laven er prosedyrisk | 44 kB |
| `lyng` | Røsslyng og krekling | 0,098 0,088 0,042 | 2,5 m | Poly Haven `sparse_grass` | 121 kB |
| `gress` | Gress og urter i søkk | 0,115 0,150 0,048 | 2,5 m | Poly Haven `forrest_ground_01` | 131 kB |
| `mose` | Mose i sprekker og skygge | 0,075 0,110 0,030 | 2,0 m | Poly Haven `aerial_grass_rock` | 52 kB |
| `grus` | Pukk og grus på den planerte tomta | 0,270 0,262 0,245 | 1,5 m | Poly Haven `gravel_floor_02` | 187 kB |
| `fjaere` | Tang og vått berg ved sjøen | 0,055 0,047 0,032 | 3,0 m | Poly Haven `coast_land_rocks_01` | 92 kB |
| `kledning` | Stående kledning, 148 mm bord | modellens `kledning` | 1,184 m | Prosedyrisk | 11 kB |
| `mork` | Mørke bånd, gesims, søyler, dører | modellens `mork` | 1,0 m | Prosedyrisk | 11 kB |
| `tak` | Takbelegg | modellens `mork` | 2,0 m | Poly Haven `bitumen` | 5 kB |
| `betong` | Betong, søylefot | modellens `betong` | 2,5 m | Poly Haven `concrete_wall_008` | 4 kB |
| `mur` | Støttemurer | modellens `mur` | 2,0 m | Poly Haven `rough_concrete` | 116 kB |
| `dekke` | Terrassedekke | modellens `dekke` | 2,0 m | Poly Haven `brushed_concrete` | 12 kB |
| `sokkel` | Lyst felt under kledningen | modellens `sokkel` | 2,0 m | Poly Haven `rough_concrete` | 68 kB |
| `sjo` | Sjø | 0,012 0,035 0,045 | 18 m og 5,5 m | Prosedyrisk bølgenormal, resten er tall | 2 kB |
| `glass`, `rekkverk` | Vinduer og glassrekkverk | modellens `glass`, `rekkverk` | | Bare tall: ruhet 0,04, IOR 1,5 | |

**Husfargene er urørt.** Tonene for kledning, mørke bånd, betong, mur, dekke og sokkel leses fra
`data/geitevikja.modell.json` (`materialer`), som er arbeidsfargene MCTY har godkjent. Snittfargen av
hver tekstur er lik arbeidsfargen (kontrollert av skriptet, som skriver snittet til `materialer.json`).
Endres arbeidsfargene, kjøres `lag_materialer.py` på nytt. Fargene er fortsatt arbeidsfarger og ikke
bekreftede kulører: NCS- eller RAL-koder er etterspurt, se merknaden i modellfilen.

Terrengtonene er valgt av oss mot stillbildene i `assets/3d/stills/` og mot kystlynghei om sommeren.
De er ikke målt på stedet.

GLB-filene har verken UV-koordinater eller normaler. Materialene legges derfor ut i meter fra
verdensposisjonen: ovenfra på bakken, fra tre kanter (boksprojeksjon) på vegger og bratt berg.
`tools/bibliotek/webtest/test.js` viser hvordan det gjøres i three.js, `testscene.py` i Cycles.

## Himmel

| Navn | Lys | Kilde (Poly Haven, CC0) | Cycles | Web |
| --- | --- | --- | --- | --- |
| `overskyet` | Helt overskyet, mykt lys uten skygger | `overcast_soil_puresky` | 4k HDR, 17 MB | 73 kB lys + 15 kB bakgrunn |
| `lettskyet` | Lett skyet, sol 48 grader over horisonten | `kloofendal_48d_partly_cloudy_puresky` | 4k HDR, 21 MB | 73 kB lys + 30 kB bakgrunn |
| `ettermiddag` | Lav sol, 19 grader, varmt lys og lange skygger | `qwantani_late_afternoon_puresky` | 4k HDR, 18 MB | 73 kB lys + 10 kB bakgrunn |

Web-utgaven er to filer per himmel: `himmel/<navn>_lys.hdr` (192 x 96, Radiance RGBE) til belysning
gjennom PMREM, og `himmel/<navn>_bakgrunn.webp` (2048 x 1024, tonemappet) til bakgrunn. Sola er
klippet ut av lysfilen og oppgitt i `himmel/himmel.json` som plass i bildet, høyde, farge og styrke,
så den legges inn som retningslys med skarp skygge og kan dreies dit sol-modulen sier.

Himlene er fotografert andre steder i verden (Sør-Afrika). De gir riktig slags lys, men solhøyden
følger bildet: `lettskyet` passer en sommerdag midt på dagen, `ettermiddag` en sommerkveld rundt
klokka 19.30 eller en vår- og høstettermiddag. Til solstudier brukes fortsatt den beregnede sola i viseren.

## Terrengoppskriften

Regelen for hvilket materiale terrenget får. Geometrien røres ikke: oppskriften gir bare vekter per
punkt for berg, lyng, gress, mose og fjære, og vektene summerer til 1.

Inndata: høyde over sjø (kote, m), helning (grader), kurvatur (m: snittet av terrenget i 5 x 5 m rundt
punktet minus punktet selv, på terreng glattet med 2 m. Positiv i søkk, negativ på rygger), støy
(-1 til 1) og trehøyde (m vegetasjon over bakken).

| Trinn | Regel (`ss(a, b, x)` er en myk trapp fra 0 ved a til 1 ved b) | Hvorfor |
| --- | --- | --- |
| fjære | `1 - ss(0,4 , 1,4 , høyde + 0,3 støy)` | Tang og vått berg ved kote 0 |
| strand | `1 - ss(2,0 , 4,5 , høyde + 0,8 støy)` | Bølgevasket sone er bart berg |
| bratt | `ss(18 , 34 , helning + 5 støy)` | Jorda blir ikke liggende |
| rygg | `ss(0,02 , 0,07 , -kurvatur)` | Knauser har tynt eller ikke noe jorddekke |
| skrinn | `ss(0,45 , 0,90 , støy)` | Flekker der berget stikker fram i lyngen |
| skog | `ss(2 , 6 , trehøyde)` | Under trær ligger det strø, lyng og mose |
| **berg** | `maks(maks(bratt, 0,9 rygg, 0,6 skrinn) * (1 - 0,7 skog), strand)` | |
| søkk | `ss(0,02 , 0,08 , kurvatur)` | Her samles jord og vann |
| jord | `1 - berg` | |
| **gress** | `jord * (1 - ss(6 , 16 , helning)) * (0,35 + 0,65 søkk)` | Slakt, helst i søkk |
| **mose** | `(jord - gress) * maks(søkk * ss(10 , 22 , helning), 0,6 skog)` | Fuktige sprekker, og under trær |
| **lyng** | `jord - gress - mose` | Resten: lynghei |
| til slutt | berg, lyng, gress og mose ganges med `1 - fjære` | |

Den planerte tomta (`plata` i modellen) er et eget objekt og får alltid `grus`.

Regelen finnes tre steder, og de skal holdes like:

- `tools/bibliotek/terrengoppskrift.py`: `vekter()` for numpy, og `nodegruppe()` som lager
  Blender-nodegruppa **MCTY_Terrengoppskrift** (inn: Høyde, Helning, Kurvatur, Støy, Trehøyde.
  Ut: Berg, Lyng, Gress, Mose, Fjære).
- `assets/3d/bibliotek/terreng/terrengoppskrift.js`: `terrengvekter()` for ett punkt,
  `vekterForNett()` for et helt terrengnett (fem vekter per hjørne), `vekterFraSplat()` for kartet under.
- `assets/3d/bibliotek/terreng/terreng-splat.png` (201 kB): ferdig utregnet for 400 x 400 m rundt
  tomta, 1 m per piksel. R berg, G gress, B mose, resten lyng. Fjære regnes fra høyden.
  Georeferansen står i `terreng/terreng.json`.

Med dagens regel blir landarealet i utsnittet 29 % berg, 42 % lyng, 17 % gress, 12 % mose og under 1 % fjære.

Grensene er satt etter skjønn og mot stillbildene. De er ikke kalibrert mot flyfoto eller befaring.
Bygninger og veier i høydemodellen er ikke skilt ut: veier blir gress eller berg, og kartet sier «mose»
under nabobygg fordi overflatemodellen er høy der. Det skjules av byggene, men bør ryddes når
flyfoto-klassifiseringen fra Fase 7 kobles på.

## Poly Haven-ressursene som hentes

`tools/hent_ressurser.py` henter disse (2k, og 4k for himlene), kontrollerer md5-summen og skriver
`ressurser.json` med nettadresse, størrelse og lisens per fil. 53 filer, 218 MB.

| Gruppe | Ressurs-id | Kart | Størrelse |
| --- | --- | --- | --- |
| Materialer | `rock_boulder_dry` | farge, normal, ruhet, høyde | 10,2 MB |
| | `sparse_grass` | farge, normal, ruhet, høyde | 13,7 MB |
| | `forrest_ground_01` | farge, normal, ruhet | 9,5 MB |
| | `aerial_grass_rock` | farge, normal, ruhet | 7,9 MB |
| | `gravel_floor_02` | farge, normal, ruhet | 13,3 MB |
| | `coast_land_rocks_01` | farge, normal, ruhet | 11,2 MB |
| | `concrete_wall_008` | farge, normal, ruhet | 6,5 MB |
| | `bitumen` | farge, normal, ruhet | 6,7 MB |
| | `brushed_concrete` | farge, normal, ruhet | 10,3 MB |
| | `rough_concrete` | farge, normal, ruhet | 12,0 MB |
| Trær | `pine_tree_01` | kvist (farge, alfa, normal, ruhet), bark (farge, normal, ruhet) | 32,8 MB |
| | `fir_sapling_medium` | kvist (farge, alfa, normal, ruhet) | 16,1 MB |
| | `fir_tree_01` | bark (farge, normal, ruhet) | 8,6 MB |
| | `shrub_03` | blad (farge, alfa, normal, ruhet) | 4,0 MB |
| Himmel | `overcast_soil_puresky` | HDR 4k | 16,9 MB |
| | `kloofendal_48d_partly_cloudy_puresky` | HDR 4k | 20,7 MB |
| | `qwantani_late_afternoon_puresky` | HDR 4k | 17,7 MB |

Hver ressurs har siden `https://polyhaven.com/a/<ressurs-id>`. Alle er CC0 1.0.

## Egenprodusert

Laget av skriptene i `tools/bibliotek/` og eid av MCTY: greinverk og stammer, bjørkebark, laven på
berget, kledning, mørke flater, bølgenormalen for sjø, terrengoppskriften og kartene den gir.
