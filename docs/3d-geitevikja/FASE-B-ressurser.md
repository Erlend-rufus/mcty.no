# Fase B: ressursbibliotek og testscene

Fase B i `PLAN-REALISME.md`. Leveransen er et bibliotek med trær, materialer, himmel og en
terrengoppskrift, brukt både i nettleseren og i Cycles, og en testscene som viser hva det gir.
Hva som finnes, med kilde, lisens og størrelse, står i `RESSURSER.md`.

Ingenting i viseren, GLB-filene eller nettsidene er endret. Integrasjonen er neste bølge.

## Hva som er laget

| Del | Web (`assets/3d/bibliotek/`) | Cycles (`/home/user/mcty-ressurser/`) |
| --- | --- | --- |
| Trær: furu, gran, bjørk, einer, løvkratt, lyngtue | `traer/*.glb`, 138 til 158 kB per art, tre LOD-nivåer | `traer/mcty-traer.blend`, 14 varianter |
| Materialer: berg, lyng, gress, mose, grus, fjære, sjø, kledning, mørke flater, tak, betong, mur, dekke, sokkel, glass | `materialer/`, 512 px WebP, 0,86 MB | `materialer/mcty/`, 2k |
| Himmel: overskyet, lettskyet, ettermiddag | `himmel/`, 0,28 MB | `himmel/`, 4k HDR |
| Terrengoppskrift | `terreng/terrengoppskrift.js`, `terreng-splat.png` | nodegruppa MCTY_Terrengoppskrift, `terreng/terrengkart.png` |

Web-biblioteket er 2,26 MB totalt (målet var under 3 MB). Største fil er 201 kB.

## Skriptene

Alle ligger i `docs/3d-geitevikja/tools/` og kjøres fra repo-roten.

| Skript | Gjør |
| --- | --- |
| `hent_ressurser.py` | Henter 2k-teksturer og 4k-himler fra Poly Haven, med md5-kontroll |
| `bibliotek/bygg_bibliotek.sh` | Kjører alt under i riktig rekkefølge |
| `bibliotek/lag_materialer.py` | Materialene, web og Cycles, med tonen låst til arbeidsfargene |
| `bibliotek/lag_himmel.py` | Web-utgavene av himlene, måler sola i hver |
| `bibliotek/terrengoppskrift.py` | Regelen, nodegruppa og kartene |
| `bibliotek/tregen.py`, `bibliotek/lag_traer.py` | Trærne: prosedyrisk greinverk, Cycles-bibliotek, web-LOD og atlas |
| `bibliotek/lag_manifest.py` | `assets/3d/bibliotek/bibliotek.json` |
| `bibliotek/dedraco.mjs` | Pakker ut Draco og fjerner `_AO` fra en kopi av GLB-filene, så Blender kan lese dem |
| `bibliotek/testscene.py` | Testscenen i Cycles |
| `bibliotek/webtest.mjs`, `bibliotek/webtest/` | Testbildet i three.js |
| `bibliotek/sammenlign.py` | Setter bildene side om side i `kontroll/` |

## Testscenen

`testscene.py` leser de ekte filene (`geitevikja.glb` og `geitevikja-omgivelser.glb`) uten å endre dem og gjør dette:

1. Terrenget (tomta, 400 x 400 m rundt og fjernterrenget) får ett materiale som blander berg, lyng,
   gress, mose og fjære etter terrengoppskriften. Helning, kurvatur og trehøyde leses fra et kart laget
   av Kartverkets 1 m-modell. Geometrien er urørt: ingen forskyvning, bare farge, ruhet og normaler.
2. Den planerte tomta får grus. Huset får struktur på arbeidsfargene: stående kledning med 148 mm bord,
   mørke bånd, takbelegg, betong, mur, dekke og sokkel. Vinduene er mørke og blanke, rekkverket klart glass.
3. De flate vegetasjonskronene fra Fase 7 skjules og erstattes av trær fra biblioteket. Trærne står på
   lokale topper i kronehøyden (overflatemodell minus terrengmodell), med målt høyde. Art velges etter
   høyde og tilfeldighet. Når `data/traer.json` fra laserdataene finnes, brukes den i stedet (`--traer`).
4. Rundt 27 000 lyngtuer og småbusker strøs der oppskriften sier lyng, mose eller gress, innenfor 120 m.
5. Himmelen er `ettermiddag` (sol 19 grader over horisonten), dreid så sola står i asimut 255 grader.
   Det er valgt for lesbarhet, som i filmen: ikke en solstudie.

Kameraene er de samme som før: filmens «fra-sjosiden» og «fra-vika», og viserens «Fugleperspektiv».

Alle bildene er illustrasjoner og skal merkes «Illustrasjon» der de vises.

## Rendertid

Målt på denne maskinen: 4 CPU-kjerner, ingen GPU, 15 GB minne. Cycles, 1600 x 900, 128 stråler med
adaptiv sampling (terskel 0,02) og støyfjerning, 8 sprett, 24 gjennomsiktige sprett.

| Bilde | Tid | Merknad |
| --- | --- | --- |
| Fra sjøsiden | 7 min 31 s (451 s) | Første bilde: inkluderer bygging av scenen i Cycles (25 000 instanser, teksturer) |
| Fugleperspektiv | 10 min 29 s (629 s) | Flest trær og mest bladverk i bildet |
| Fra vika | 9 min 25 s (565 s) | Sjø i forgrunnen, husene lenger unna |
| three.js, begge bildene | 18 til 19 s per bilde | Programvarerendring (SwiftShader), mest lasting. Ikke et mål på bildefrekvens |

Oppsett før første bilde (import, materialer, plassering av trær og tuer): rundt 20 sekunder.
En prøve i 800 x 450 med 48 stråler tar 60 til 70 sekunder per bilde.

**For 360-bildene:** et likesidet 360-bilde i 4096 x 2048 har 5,8 ganger så mange piksler som
testbildene. Med samme innstillinger blir det 45 til 60 minutter per bilde på denne maskinen, og hele kula har
bladverk i seg, så regn heller med den øvre enden. Minnebruken er ikke flaskehalsen. Tiltak som
hjelper mest, i rekkefølge: færre stråler (64 holder med støyfjerning ute, se under), lavere grense
for gjennomsiktige sprett (12), tuer bare innenfor 60 m fra kameraet, og en maskin med GPU eller
flere kjerner. Film i 24 bilder per sekund er ikke realistisk på fire kjerner med disse
innstillingene: 24 sekunder film ville tatt flere døgn.

## Vurdering mot stillbildene

Sammenligningene ligger i `kontroll/`:

- `faseB-sammenligning-fra-sjosiden.jpg`: dagens stillbilde og Fase B i Cycles, samme kamera
- `faseB-sammenligning-fugleperspektiv.jpg`: det samme for fugleperspektivet (kameraene er ulike:
  stillbildet er filmens, Fase B er viserens)
- `faseB-sammenligning-cycles-web.jpg`: Cycles og three.js med de samme ressursene
- `faseB-cycles-fra-sjosiden.jpg`, `faseB-cycles-fugleperspektiv.jpg`, `faseB-cycles-fra-vika.jpg`
- `faseB-web-fra-sjosiden.jpg`, `faseB-web-fugleperspektiv.jpg`

Det som er blitt bedre enn dagens rene modellbilder:

- Landskapet leses som kystlynghei: svaberg med lav, lyng i tuer, gress i søkkene, og fordelingen
  følger terrengformen i stedet for én grønn flate.
- Trærne står der overflatemodellen sier det står trær, med målt høyde, og furuene leses som furu.
- Lyset kommer fra en ekte himmel, med myke skygger og riktig forhold mellom sol og himmellys.
- Geometrien er den målte. Ingenting er flyttet eller pyntet på.

Det som fortsatt skiller bildene fra stillbildene i `assets/3d/stills/`, og fra et foto:

- **Husene er for rene.** Kledningen er nesten hvit fordi arbeidsfargen er det (lineært 0,94 0,80 0,67),
  og bordstrukturen drukner i sollyset på 55 m avstand. Stillbildene har varmere tre og mer liv i
  fasaden. Det mangler vindusdetaljer (karmer, sprosser, speiling av landskapet), beslag, takrenner,
  lamper og innredning bak glasset. Dette er detaljer som ikke finnes i modellen ennå.
- **Bakken er for jevn mellom tuene.** Lyngtuene hjelper, men underlaget er en flate med tekstur.
  På nært hold (under 15 m) vil det synes. Ekte lynghei er sammenhengende og ujevn.
- **Berget er litt for likt overalt.** Det mangler sprekker, våte striper, løse steiner og
  overgang med mose i kantene. Kantene mellom berg og lyng er støystyrte og ser stedvis ut som flekker.
- **Bjørka er den svakeste arten.** Krona er for åpen og ryddig. Furu, gran, einer og lyng
  holder bedre. Enkelte høye punkter i overflatemodellen (master, bygningsdeler) er blitt trær.
- **Nabobyggene er grå klosser.** De er volumer uten tak, vinduer eller farge.
- **Ingen dybde i lufta.** Fjernterrenget står like skarpt som forgrunnen. Litt dis ville hjulpet.
- **Sjøen** er en blank flate med bølgenormal: ingen grunne partier, skum eller overgang i fjæra.
- **Web-utgaven** har samme materialer, trær og lyngtuer, men enklere lys (ett retningslys pluss
  himmellys), skygger fra skyggekart og flat skyggelegging av huset. Lyngtuene ser piggete ut på nært
  hold, og trær i LOD1 (110 til 220 m) er grove. Testbildet tegner rundt én million trekanter, mest
  lyngtuer: det er for mye for mobil og må begrenses til området nær kameraet ved integrasjon.

Ærlig oppsummert: bildene er et tydelig steg fra modellbilde mot foto i landskapet, og omtrent
uendret for husene. De er ikke fotorealistiske. Stillbildene i `assets/3d/stills/` ser fortsatt mer
ferdige ut i lys og fasade, men de har ikke målt terreng, målte trær eller riktig plassert vegetasjon.

## Hva som mangler

1. Kobling til `data/traer.json` fra laserdataene (parallell jobb). `testscene.py --traer` er klar, men
   formatet er antatt (`traer: [{x, y, hoyde, type}]` i modellens akser) og må sjekkes mot den ferdige filen.
2. Integrasjon i `viser.js`: verdensprojiserte materialer, splat-terreng, instansierte trær med LOD-bytte,
   himmel som lys. `webtest/test.js` er et arbeidende eksempel, men bruker full three.js. Den slanke
   utgaven i `assets/3d/vendor/` mangler blant annet `TextureLoader`, `InstancedMesh`, `PMREMGenerator`
   og `RGBELoader`, og må bygges på nytt med dem.
3. KTX2 for teksturene. Verktøyene (`toktx`, `basisu`) finnes ikke på maskinen, så alt er WebP.
   WebP dekodes til ukomprimert minne på skjermkortet: 512 px-teksturene er små nok til at det går bra,
   men KTX2 bør vurderes for mobil.
4. Draco eller meshopt på tre-GLB-ene (rundt 30 kB å hente per art).
5. Husdetaljer og innredning bak glass (Fase C og D i planen), nabobygg med tak og farge.
6. Løse steiner, strandsone og dis. Bedre bjørk. Høstfarger og vinter er ikke laget.
7. 360-rendering: oppsettet er det samme som testscenen med panoramakamera, men er ikke kjørt.
8. Terrengtonene og grensene i oppskriften er satt etter skjønn. De bør holdes mot flyfoto eller bilder
   fra befaring før noe publiseres som mer enn illustrasjon.
