# Fase D: 360-bilder i 3D-visningen

En egen modus i 3D-visningen av Geitevikja. Besøkende velger et ståsted og ser seg rundt
i et 360-bilde som er rendret i Cycles fra den kanoniske Blender-scenen
(`FASE-C-scene.md`). Man ser rundt, man går ikke. Bildene er illustrasjoner, og det står
i bildet.

Status for bildene står under «Bildene» lenger ned. Resten av dokumentet beskriver
visningen, renderingen, etterbehandlingen og kontrollene.

## Filer

| Fil | Hva |
| --- | --- |
| `assets/3d/viser-360.js` | Ny. Hele 360-visningen: listen over ståsteder, lasting, tegning i WebGL, styring med mus, berøring, tastatur og bevegelse, overgangen til og fra 3D-modellen. Kobles på med `koble(rot.viserTillegg)`. |
| `assets/3d/viser-360.css` | Ny. Knapper og tekst i bildet. Bare farger fra `css/site.css`. |
| `assets/3d/viser.js` | To linjer sist i `last()`: laster `viser-360.js` når modelldataene har `viser.panorama`. |
| `assets/3d/viser-kommentar.js` | Én linje: en kommentar som settes i et 360-bilde får med hvilket bilde som ble vist. |
| `data/geitevikja.modell.json` | Nytt: `viser.panorama` med adressen til manifestet og ståstedene ute. |
| `assets/3d/360/360.json` | Manifestet: ett innslag per ferdig bilde, med ståsted, retning og filene. Skrives av `fremkall_360.py`. |
| `assets/3d/360/<id>-1024.webp`, `-2048.webp`, `-4096.webp` | Bildene, i tre størrelser. |
| `docs/3d-geitevikja/tools/scene/rendre_360.py` | Rendrer bildene fra den kanoniske scenen. |
| `docs/3d-geitevikja/tools/scene/fremkall_360.py` | Etterbehandler: skjærer bort overlappet, jevner ut lyset mellom rom og utsikt, legger på scenens tonekurve, lager WebP i tre størrelser, manifestet og kontrollbilder. |
| `docs/3d-geitevikja/tools/test_360.js` | Kontroll i nettleseren. |
| `docs/3d-geitevikja/tools/test_kommentar.js` | Én ventetid økt. Siden er blitt litt høyere, og testen målte markøren mens siden ennå rullet. |

three-bunten (`assets/3d/vendor/three-viser.min.js`) er uendret. 360-bildet tegnes med
ren WebGL på et eget lerret, så ingen nye symboler trengtes. HTML-sidene er uendret:
kontrollene lages av skriptet, slik sol og kildelag gjør.

## Visningen

**Velge ståsted.** Kontrollgruppen «360-bilder» under modellen har en liste med
ståstedene, gruppert på nedre hus, øvre hus og ute. I øyehøyde i 3D-modellen står det
dessuten en knapp i bildet, «Se 360-bilde herfra», når punktet har et bilde.

**Lasting.** Koden for 360 (`viser-360.js` og `viser-360.css`, til sammen 16 kB
komprimert) lastes sammen med resten av viseren, etter at besøkende har trykket på
«Vis 3D-modellen». Manifestet og bildene hentes først når et ståsted velges. Rekkefølgen:

1. Manifestet (`360.json`), én gang.
2. Forhåndsvisningen på 1024 x 512 (under 80 kB). Mens den lastes, flytter 3D-kameraet seg
   til ståstedet.
3. Bildet i full størrelse. På skrivebord 4096 x 2048. På små skjermer (korteste side
   600 CSS-piksler eller mindre) eller med datasparing 2048 x 1024, og 4096 x 2048 først
   når besøkende tar i bildet (drar, zoomer, bruker tastene eller bevegelsesstyring).
   Grafikkortets største tekstur setter taket.

Bildet tones fra uskarpt til skarpt uten at retningen endres. Går noe galt, sier
statuslinjen det, og 3D-modellen står urørt.

**Overgangen.** 3D-kameraet flyr til ståstedet og ser i samme retning som bildet åpner
i. Deretter tones bildet inn over 3D-bildet mens synsfeltet går til 65 grader. Fordi
bildet er rendret fra nøyaktig samme punkt, ligger hus og terreng på samme sted i de to
bildene gjennom overtoningen. Åpnes bildet fra øyehøyde i samme punkt, beholdes
retningen besøkende hadde. Ut igjen: bildet tones ut, og 3D-kameraet står i samme punkt
og ser i retningen besøkende så sist. Fra punktene i husene havner man i øyehøyde i
3D-modellen. Fra punktene ute går kameraet tilbake til det tilsvarende utsiktspunktet.
Med «redusert bevegelse» i systemet skjer byttene uten overtoning og uten flyging.

Mens bildet vises følger 3D-kameraet blikket i bildet, usynlig bak bildet. Det er
grunnen til at retningen er riktig når man går tilbake, og til at kommentarer virker.

**Styring.**

| Inndata | Virkning |
| --- | --- |
| Dra med mus, eller sveip med en finger | Bildet følger pekeren, vannrett og loddrett. Litt glid etter et raskt drag |
| To fingre | Zoom |
| Ctrl eller Cmd og musehjul | Zoom. Uten Ctrl ruller siden som ellers |
| Piltaster | 7,5 grader per trykk |
| Pluss og minus, og knappene i bildet | Zoom. Synsfeltet går fra 35 til 90 grader, og starter på 65 |
| Home | Tilbake til startretningen |
| Esc, eller «Tilbake til 3D-modellen» | Lukker bildet |
| «Styr med bevegelse» (bare på enheter med berøring) | Bildet følger telefonen eller nettbrettet. Nettleseren spør om tillatelse der det kreves. Uten tillatelse sier statuslinjen det, og bildet styres med fingeren som før |

Blikket kan løftes og senkes til 85 grader. Alle andre valg i viseren (etasjer,
utsiktspunkt, sol, «Gå inn») lukker bildet og gjør det de pleier.

**Merking.** Merket «Illustrasjon» fra viseren står øverst til høyre hele tiden. Nederst
i bildet står «Illustrasjon. Rendret fra målte data og tegninger.» Under listen står en
lengre tekst: hva som er målt, og at vegetasjon, materialer og møbler er illustrasjon.

**Universell utforming.** Listen har merkelapp og beskrivelse. Lerretet får et eget
navn mens bildet vises («360-bilde, illustrasjon: ...»). Statuslinjen (`aria-live`)
sier hva som vises og hvilken himmelretning man ser mot når den skifter. Knappene i
bildet har navn og er minst 44 piksler høye. Fokus flyttes til lerretet når bildet
åpnes fra knappen i bildet, og tilbake når det lukkes. `prefers-reduced-motion`
respekteres. Uten WebGL sier statuslinjen fra, og listen blir stående.

**Kommentarer.** Kommentarfunksjonen virker i 360-bildet. Punktet finnes ved å sikte
gjennom bildet mot 3D-modellen bak, som står i samme punkt og retning, så kommentaren
får et punkt i modellen som ellers. Feltet `visning` får med «360-bilde: <ståsted>»,
og kameraet og retningen som sendes er bildets. Markøren følger bildet når man ser seg
rundt. Esc slår først av kommenteringen, deretter lukker Esc bildet. Én begrensning:
lenken i kommentaren åpner 3D-modellen i samme punkt og retning, ikke selve 360-bildet.

## Retning og koordinater

Bildet er likesidet (ekvirektangulært), 2:1. Øverste rad er rett opp. Kompassretningen
øker mot høyre, og kolonnen for retning r er `(0,5 + (r - midt_retning) / 360) * bredden`.
`midt_retning` står i manifestet for hvert bilde, i rutenettets retninger (0 er
rutenettets nord, 90 er øst), som i modellen ellers. `start_retning` og `start_helning`
er retningen bildet åpner i. Ståstedet (`pos`) er x øst, y nord og kote, i meter fra
modellorigo.

Himmelretningen som vises og leses opp («Ser mot vest») er regnet mot sann nord, med
meridiankonvergensen fra `viser-sol.js` (−3,37 grader).

`rendre_360.py retningstest` kontrollerer konvensjonen uavhengig av scenen: fem fargede
kuler i nord, øst, sør, vest og rett opp rendres med tre ulike midtretninger, og
kolonnene og radene sammenlignes med formelen over. `test_360.js` kontrollerer den
andre halvdelen: at det viseren tegner i en gitt retning er det bildefilen har i samme
retning.

## Rendering

`rendre_360.py` rendrer ett bilde per ståsted. Selve renderingen gjør
`render_scene.render()` i den kanoniske scenen, så lys, dis, materialer, tetthet i
bunnvegetasjonen og eksponering er de samme som i stillbildene. Skriptet legger til det
et 360-bilde trenger:

- **Ståstedet** regnes fra modelldataene med samme formel som `fraBygg` i `viser.js`.
  Scenens eget kamera for utsiktspunktet brukes til eksponeringen, og skriptet varsler
  hvis det står mer enn 2 cm fra punktet. Kameraet står vannrett.
- **Sømmen**, der bildet møter seg selv, legges midt i den største buen mellom
  blikkretningen og sola. Da krysser verken utsikten eller gløden rundt sola sømmen.
- **Overlapp.** Bildet rendres 1/64 bredere på hver side (64 piksler ved 4096).
  Støyfjerneren ser da over sømmen, og overlappet skjæres bort etterpå.
- **Lineær utfil.** Resultatet lagres som OpenEXR uten tonekurve ved siden av scenens
  eget PNG-bilde, så rom og utsikt kan fremkalles hver for seg.

Kommandoer, fra repo-roten:

    python3 docs/3d-geitevikja/tools/scene/rendre_360.py liste
    python3 docs/3d-geitevikja/tools/scene/rendre_360.py retningstest
    flock /home/user/mcty-ressurser/render.lock \
      python3 docs/3d-geitevikja/tools/scene/rendre_360.py rendre --punkt hus-nedre-a-stue --kvalitet full
    python3 docs/3d-geitevikja/tools/scene/rendre_360.py ko --kvalitet full
    python3 docs/3d-geitevikja/tools/scene/fremkall_360.py fremkall --inn /home/user/mcty-ressurser/360/exr

`ko` rendrer alle ståstedene, ett om gangen, og tar låsen for hvert bilde, så andre
slipper til mellom bildene. Ferdige bilder fra samme scene hoppes over. EXR-filene
ligger utenfor git, i `/home/user/mcty-ressurser/360/exr/`.

## Etterbehandling

`fremkall_360.py` gjør dette med hvert bilde:

1. Leser EXR-filen og skjærer bort overlappet.
2. **Rom og utsikt.** For ståstedene innenfor glasset er rommet flere blendertrinn
   mørkere enn utsikten. Skriptet lager et glattet kart over lysnivået (kantbevarende,
   og sammenhengende over sømmen) og løfter de mørke områdene mot nivået ute. Kantene
   beholdes, så vinduskarmen ikke får lysrand. Løftet er begrenset til 3,5 trinn.
   Styrken settes per bilde.
3. Legger på scenens tonekurve (AgX med scenens eksponering) gjennom Blender, så bildene
   får samme farger som stillbildene.
4. Skalerer med arealmiddel, med bildet lagt rundt sømmen, og legger på svak støy før
   avrunding til 8 bit, så himmelen ikke får striper.
5. Lager WebP i tre størrelser. Kvaliteten velges per bilde med halvering, så filen
   blir så god som mulig innenfor grensen: 980 kB for 4096, 390 kB for 2048 og 70 kB
   for 1024.
6. Måler spranget over sømmen mot spranget mellom vanlige nabokolonner, og skriver
   tallet i manifestet.
7. Lager to kontrollbilder per ståsted i `docs/3d-geitevikja/kontroll/`:
   `faseD-<id>-flat.jpg` (hele bildet med himmelretninger) og `faseD-<id>-utsnitt.jpg`
   (seks utsnitt: vest, nord, øst, sør, opp og ned).
