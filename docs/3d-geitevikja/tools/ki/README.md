# KI-bearbeiding av Cycles-renderinger med målt kontroll

Verktøyene her tar en Cycles-rendering av den målte scenen, lar en bildemodell gi omgivelsene
fotopreg, limer husene og murene inn igjen fra renderingen, og måler at ingenting er flyttet.
Bildene som kommer ut er illustrasjoner og skal merkes «Illustrasjon» der de vises.

Metode, måltall og vurdering står i `docs/3d-geitevikja/FASE-C-ki.md`.

## Rekkefølgen

    Cycles-rendering + hjelpekart      hjelpekart.py
            |
    bildemodell hos Higgsfield         ledetekster/, higgsfield/mk.py, higgsfield/hent.sh
            |
    registrering, kontroll, låsing     sett_sammen.py (bruker kontroll.py)
            |
    sammenligning                      sammenlign.py

### 1. Rendering og hjelpekart

Kartene kommer fra samme kamera som bildet: klasse per piksel (himmel, hus, mur, nabobygg, tre,
tue, terreng, plata, sjø), løpenummer per tre, stamme eller krone, dybde og normaler. De rendres
i dobbel oppløsning med én stråle per piksel, så maskekantene blir myke.

Den kanoniske scenen (klasser etter samling, bildet rendres med hovedscenens eget skript):

    flock /home/user/mcty-ressurser/render.lock python3 docs/3d-geitevikja/tools/ki/hjelpekart.py \
        --blend /home/user/mcty-ressurser/scene/geitevikja.blend --ut /tmp/ki \
        --render --render-modul docs/3d-geitevikja/tools/scene --kvalitet middels \
        --kamera fra-sjosiden=objekt:film.fra-sjosiden

`tools/scene` hører til grenen `claude/real-scene`. Mappen finnes ikke i denne grenen før de to er
slått sammen. Til prøven her ble den lest fra hovedscene-agentens arbeidskopi.

Testscenen fra fase B (klasser etter objektnavn, kamera fra modelldataene):

    flock /home/user/mcty-ressurser/render.lock python3 docs/3d-geitevikja/tools/ki/hjelpekart.py \
        --blend testscene.blend --ut /tmp/ki --render --straler 128 \
        --kamera fra-sjosiden=film:fra-sjosiden --kamera pano=viser:hus-ovre-a-terrasse:pano

Ut kommer `<navn>.png` (bildet), `<navn>-kart.npz` (fasiten til kontrollen), masker,
`<navn>-klasser.png`, `<navn>-dybde.png`, `<navn>-normal.png` og `<navn>-kamera.json`.
Kartene alene tar under ett minutt. Selve bildet tar flere minutter og skal kjøres under låsen.

### 2. Bildemodellen

Higgsfield nås gjennom MCP-verktøyene i Claude Code, ikke fra et skript. Rekkefølgen er:

1. `media_upload` (filnavn `<navn>.jpg`), `curl -X PUT -H "Content-Type: image/jpeg"
   --data-binary @<navn>.jpg '<upload_url>'` fra byggemaskinen, `media_confirm` (type image).
2. I sandkassen (`sandbox_exec`): legg ledeteksten i en fil og lag forespørslene med
   `higgsfield/mk.py`. Send dem med `generate_image_batch`. Høyst åtte jobber går samtidig.
3. `jobs_wait` til jobbene er ferdige. Resultatene ligger på en vert som er sperret fra
   byggemaskinen. Hent dem i sandkassen med `higgsfield/hent.sh`, last arkivet opp med en ny
   adresse fra `media_upload` (filnavn `<navn>.tar`), `media_confirm` (type file), og last det ned
   fra adressen `media_upload` oppga.

Anbefalt oppsett, se måltallene i FASE-C-ki.md:

| Hva | Valg |
| --- | --- |
| Modell | `nano_banana_3` |
| Ledetekst | Den kanoniske scenen: `ledetekster/p7-kanonisk.txt`. Testscenen: `p4-last-og-fritt.txt`. 360-bilder: `p5-panorama.txt` |
| Vanlig bilde | `{"aspect_ratio":"16:9","resolution":"2k"}`, eller `"4k"` |
| 360-bilde | `{"resolution":"2k"}` eller `"4k"` uten `aspect_ratio`, så beholdes 2:1 |
| Antall | minst tre kjøringer per kamera, og bare godkjente brukes |
| Låsing | Den kanoniske scenen: `--las hus,nabobygg`. Testscenen: bare hus og murer |

### 3. Kontroll og låsing

    python3 docs/3d-geitevikja/tools/ki/sett_sammen.py --render /tmp/ki/fra-sjosiden.png \
        --ki ki/fra-sjosiden-a.jpg --kart /tmp/ki/fra-sjosiden-kart.npz --ut ferdig/fra-sjosiden.jpg

`sett_sammen.py` gjør tre ting i fast rekkefølge:

1. Legger KI-bildet oppå renderingen. Modellene gir bildet tilbake i en annen oppløsning og
   ofte forskjøvet noen piksler. Forskyvning og målestokk per akse måles med blokksammenligning
   og rettes med én omsampling fra originalen.
2. Kjører kontrollen. Er bildet forkastet, skrives ingen ferdig fil (avslutningskode 2).
3. Limer inn husene og murene fra renderingen med myk maske fra hjelpekartet, og gir det
   innlimte halvparten av tonekurven KI-en la på resten (`--fargetilpass`, 0 til 1).
   `--las hus,nabobygg` låser også nabobyggene. Det er anbefalt i den kanoniske scenen, der de har
   målte farger og vinduer. `stamme`, `tre` og `sjo` kan også låses.

Det ferdige bildet har renderingens størrelse. Rendre derfor i den størrelsen bildet skal brukes i.

Ut kommer det ferdige bildet, `<ut>-kontroll.jpg` (grensepunktene tegnet inn: grønt står stille,
rødt er flyttet over 2 piksler, magenta er uten kant, grått kan ikke måles, gule ringer er nye
gjenstander mot himmelen) og `<ut>.json` med alle tallene.

Kontrollen alene, og mange varianter i én tabell:

    python3 docs/3d-geitevikja/tools/ki/kontroll.py --render r.png --ki ki.jpg --kart r-kart.npz --ut rapport/a
    python3 docs/3d-geitevikja/tools/ki/maal_flere.py --render r.png --kart r-kart.npz --ut rapport/ ki/*.jpg

### 4. Sammenligning

    python3 docs/3d-geitevikja/tools/ki/sammenlign.py --ut docs/3d-geitevikja/kontroll/faseC-ki-fra-sjosiden.jpg \
        --merk Illustrasjon "KI-stillbildet i dag=assets/3d/stills/fra-sjosiden.jpg" \
        "Cycles=/tmp/ki/fra-sjosiden.png" "Cycles + KI, hus og murer låst=ferdig/fra-sjosiden.jpg"

Fila holdes under 950 kB.

## Hva kontrollen måler

Alt måles mot hjelpekartet, i piksler i renderingens oppløsning (1600 x 900 i testene).
Tersklene står i `TERSKLER` i `kontroll.py` og kan overstyres med `--terskler fil.json`.

| Måling | Hvordan | Grense |
| --- | --- | --- |
| Registrering | Forskyvning og målestokk for hele bildet, og det som står igjen etter retting | forskyvning 20 px, målestokk 3 %, rest 1,0 px |
| Grenser | Punkter langs grensene i kartet (himmel mot terreng, himmel mot nabobygg, nabobygg mot terreng, himmel mot tre, tre mot bakgrunn, stamme, strandlinje, himmel mot sjø). I hvert punkt finnes kanten langs normalen i renderingen og i KI-bildet. Et punkt er flyttet når kanten ligger over 2 px unna eller er borte | median 1,0 px. Andel flyttet: 10 til 35 % etter grense |
| Enkeltobjekter | For hvert tre og hvert nabobygg: felles forskyvning av omrisset. Er over halve omrisset uten kant, regnes objektet som borte | nabobygg: ingen flyttet over 2 px og ingen borte. Trær: høyst 10 % flyttet, høyst 10 % borte |
| Grovstruktur | Korrelasjon mellom renderingen og KI-bildet i de grove lysforskjellene, per klasse | terreng 0,35, nabobygg 0,30, tre 0,30 |
| Bergkart | Overlapp mellom berg og vegetasjon i renderingen og i KI-bildet | 0,35 |
| Blått på land | Økning i andelen blå piksler der kartet sier land | 2 prosentpoeng |
| Nytt mot himmelen | Flater i himmelen som er over 14 L mørkere enn himmelen rundt i KI-bildet og ikke i renderingen. Sonen nærmere trekroner enn 2 % av bildebredden telles ikke | ingen over 20 px (ved 1600 px bredde) |
| Farge på nabobygg | Middels fargeendring på nabobyggene | over 6 dE gir merknad om å låse dem, ikke brudd |

Husene måles også, men gir bare merknad: de limes inn fra renderingen uansett.

Kontrollen er kalibrert mot åtte prøvebilder med kjent fasit, se FASE-C-ki.md. Den måler
plassering og omriss, og nye gjenstander mot himmelen. Den måler ikke om en flate har fått
riktig innhold innenfor omrisset. En fjern ås som blir til en fjord med samme horisontlinje
går gjennom, og det gjør også en skjæring som blir til betongmur og en ny gjenstand som står
mot terreng i stedet for mot himmel. Se derfor alltid på bildet og på `-kontroll.jpg` før noe
tas i bruk.

## Prøvene bak tallene

`prover/lag_kontroller.py` lager prøvebildene med kjent fasit som kontrollen er kalibrert mot
(renderingen selv, fargegradert, skalert og flyttet, lokal fortegning, flyttet nabobygg, fjernede
trær, pipe på nabotak). `prover/pano_maal.py` regner ut tallene i 360-avsnittet. Kjør
kalibreringen på nytt hvis tersklene endres.

## 360-bilder

`pano.py` har verktøyene: `rull` (flytter sømmen), `utsnitt` og `tilbake` (perspektivflater ut av
og tilbake i panoramaet), `bland` (flerbåndsblanding med omløp) og `som` (måler sømmen).

Framgangsmåte: bearbeid hele panoramaet i én kjøring med `nano_banana_3` uten `aspect_ratio`,
kjør `sett_sammen.py` mot panoramaets hjelpekart, og klipp alle utsnitt fra det ferdige
panoramaet. Ligger bildekanten i landskapet: kjør også en utgave som er rullet 180 grader
(`pano.py rull`), rull den tilbake og bland de to (`pano.py bland`). Tallene står i FASE-C-ki.md.

## Avhengigheter

Python 3 med `bpy` (bare `hjelpekart.py`), `numpy`, `opencv-python-headless`, `OpenEXR` og `Pillow`.
