# Fase D: 360-bilder i 3D-visningen

En egen modus i 3D-visningen av Geitevikja. Besøkende velger et ståsted og ser seg rundt
i et 360-bilde som er rendret i Cycles fra den kanoniske Blender-scenen
(`FASE-C-scene.md`). Man ser rundt, man går ikke. Bildene er illustrasjoner, og det står
i bildet.

Status for bildene står under «Bildene» lenger ned. Resten av dokumentet beskriver
visningen, renderingen, etterbehandlingen, målingene og kontrollene.

## Filer

| Fil | Hva |
| --- | --- |
| `assets/3d/viser-360.js` | Ny. Hele 360-visningen: listen over ståsteder, lasting, tegning i WebGL, styring med mus, berøring, tastatur og bevegelse, overgangen til og fra 3D-modellen. Kobles på med `koble(rot.viserTillegg)`. |
| `assets/3d/viser-360.css` | Ny. Knapper og tekst i bildet. Bare farger fra `css/site.css`. |
| `assets/3d/viser.js` | To linjer sist i `last()`, en kommentar og én kodelinje: laster `viser-360.js` når modelldataene har `viser.panorama`. |
| `assets/3d/viser-kommentar.js` | Én linje: en kommentar som settes i et 360-bilde får med hvilket bilde som ble vist. |
| `data/geitevikja.modell.json` | Nytt: `viser.panorama` med adressen til manifestet og ståstedene ute. |
| `assets/3d/360/360.json` | Manifestet: ett innslag per ferdig bilde, med ståsted, retning og filene. Skrives av `fremkall_360.py`. |
| `assets/3d/360/<id>-1024.webp`, `-2048.webp`, `-4096.webp` | Bildene, i tre størrelser. |
| `assets/3d/360/<id>-8192-<rad>-<kolonne>.webp` | Detaljnivået: 8192 x 4096 delt i 4 x 2 fliser. Hentes bare ved zoom på store skjermer. Finnes bare for bilder som er rendret i 8192 piksler. |
| `docs/3d-geitevikja/tools/scene/rendre_360.py` | Rendrer bildene fra den kanoniske scenen. |
| `docs/3d-geitevikja/tools/scene/gpu360/` | Rendring på leid skjermkort: `lag_pakke_360.sh` lager pakken, `boks_kjor_360.sh` kjøres på den leide maskinen, og `stedfortredere/` er tomme moduler for pakkene scenekoden importerer uten å bruke. Bygger på `tools/gpu/` i grenen `claude/real-gpu`. |
| `docs/3d-geitevikja/tools/scene/fremkall_360.py` | Etterbehandler: setter sammen strimler, skjærer bort overlappet, jevner ut lyset mellom rom og utsikt, legger på scenens tonekurve, lager WebP i tre størrelser og detaljnivået i fliser, manifestet og kontrollbilder. |
| `docs/3d-geitevikja/tools/test_360.js` | Kontroll i nettleseren. |
| `docs/3d-geitevikja/tools/test_kommentar.js` | Én ventetid økt. Siden er blitt litt høyere, og testen målte markøren mens siden ennå rullet. |

three-bunten (`assets/3d/vendor/three-viser.min.js`) er uendret. 360-bildet tegnes med
ren WebGL på et eget lerret, så ingen nye symboler trengtes. HTML-sidene er uendret:
kontrollene lages av skriptet, slik sol og kildelag gjør.

## Visningen

**Velge ståsted.** Kontrollgruppen «360-bilder» under modellen har en liste med
ståstedene, gruppert på nedre hus, øvre hus og ute. I øyehøyde i 3D-modellen står det
dessuten en knapp i bildet, «Se 360-bilde herfra», når punktet har et bilde.

**Lasting.** Koden for 360 (`viser-360.js` og `viser-360.css`, til sammen 17 kB
komprimert) lastes sammen med resten av viseren, etter at besøkende har trykket på
«Vis 3D-modellen». Manifestet og bildene hentes først når et ståsted velges. Rekkefølgen:

1. Manifestet (`360.json`), én gang.
2. Forhåndsvisningen på 1024 x 512 (under 80 kB). Mens den lastes, flytter 3D-kameraet seg
   til ståstedet.
3. Bildet i full størrelse. På skrivebord 4096 x 2048. På små skjermer (korteste side
   600 CSS-piksler eller mindre) eller med datasparing 2048 x 1024, og 4096 x 2048 først
   når besøkende tar i bildet (drar, zoomer, bruker tastene eller bevegelsesstyring).
   Grafikkortets største tekstur setter taket.
4. Detaljnivået på 8192 x 4096, delt i 4 x 2 fliser, for bilder som har det (se
   «Bildene»). Det hentes bare når skjermen viser
   flere piksler enn 4096-bildet har: etter zoom inn på en vanlig skjerm, eller med en
   gang på en tett skjerm (to piksler per CSS-piksel) i et stort vindu. Det hentes ikke
   på små skjermer, uten fin peker (mus eller styreflate), med datasparing, på enheter
   som oppgir under 4 GB minne, eller når grafikkortet ikke tar så store teksturer.
   Flisene hentes samlet, legges inn i én tekstur med én flis per bilderamme, og tones
   inn som de andre nivåene.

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
- **Lyset** er scenens standard (sommerkveld, sola i nordvest) for alle ståstedene. Har
  scenens kamera i punktet sitt eget tidspunkt for sola (`mcty_soltid`), arver
  360-bildet det. Ingen av de elleve punktene har det i dag.
- **Sømmen**, der bildet møter seg selv, legges midt i den største buen mellom
  blikkretningen og sola. Da krysser verken utsikten eller gløden rundt sola sømmen.
- **Overlapp.** Bildet rendres 1/64 bredere på hver side (128 piksler ved 8192).
  Støyfjerneren ser da over sømmen. Etterpå tones de to versjonene av kolonnene nærmest
  sømmen over i hverandre, og resten av overlappet skjæres bort.
- **Strimler.** På prosessoren rendres bilder på 8192 piksler i fire loddrette strimler
  (`--strimmel k/n`, køen gjør det selv), hver med overlapp mot naboene. Låsen tas per
  strimmel, så andre slipper til mellom strimlene, bildebufferne blir en firedel så
  store, og et avbrudd koster én strimmel. `fremkall_360.py` setter strimlene sammen med
  en jevn overgang midt i overlappet. Mindre bilder, og alle bilder på skjermkort,
  rendres i ett stykke.
- **Underdeling.** Scenen forskyver berg og bakke i småflater som måles i piksler i
  kamerabildet (`dicing`). Et 360-kamera ser hele scenen, så scenens tall for
  stillbilder gir mer geometri enn maskinen har minne til. Skriptet holder underdelingen
  på minst 4 piksler ved 4096 piksler bredde (8 ved 8192). `--dicing-gulv` setter et
  annet tall. Relieff som er finere enn det kommer fra normalene i materialet. Se
  målingene under.
- **Minnetak.** Alle prosesser på maskinen deler én minnegrense. Med `--minnetak <MB>`
  stopper renderingen seg selv hvis den ber om mer, i stedet for at grensen rammer
  andres arbeid.
- **Glass.** Rutene er tynne bokser. En Fresnel-node regner baksiden av en slik rute som
  overgang fra glass til luft, med totalrefleksjon over 41,8 grader fra normalen, og
  ruta stenger da alt lys i skrå vinkel: svarte buer i vinduene sett innenfra og en lys
  skive i terrassedøra. Feilen ble funnet i de første 360-bildene innenfra, og er rettet
  i scenen (fra commit 8e394bb). `rendre_360.py` har fortsatt en sikring
  (`--glass symmetrisk`, standard) som bytter ut en slik node hvis den dukker opp igjen.
  Sidefilen sier hvilke materialer som ble endret. Med dagens scene er listen tom.
- **Lineær utfil.** Resultatet lagres som OpenEXR uten tonekurve ved siden av scenens
  eget PNG-bilde, så rom og utsikt kan fremkalles hver for seg.

Kvalitetsnivåene (`--kvalitet`):

| Nivå | Bredde | Stråler per piksel | Støyterskel | Underdeling ved denne bredden | Til |
| --- | --- | --- | --- | --- | --- |
| `prove` | 1024 | høyst 24, minst 8 | 0,1 | 4 piksler | prøver av kjeden og av nye ståsteder |
| `middels` | 2048 | høyst 96, minst 16 | 0,04 | 2,5 piksler | gjennomsyn |
| `reserve` | 4096 | høyst 32, minst 16 | 0,03 | 4 piksler | prosessoren, når 8192 tar for lang tid |
| `full` | 8192 | høyst 32, minst 16 | 0,03 | 8 piksler | prosessoren, i fire strimler |
| `gpu` | 8192 | høyst 128, minst 64 | 0,02 | 8 piksler | leid skjermkort, i ett stykke |

Resten (sprett, lys, tetthet og rekkevidde for bunnvegetasjonen) er scenens tall:
`reserve`, `full` og `gpu` bygger på scenens «full», de to andre på scenens nivå med
samme navn. `--enhet` velger hva Cycles rendrer på: `CPU` (standard), eller `AUTO`, som
tar skjermkort med OptiX, så CUDA, og ellers prosessoren. Sidefilen sier hva som ble
brukt.

Kommandoer, fra repo-roten:

    python3 docs/3d-geitevikja/tools/scene/rendre_360.py liste
    python3 docs/3d-geitevikja/tools/scene/rendre_360.py retningstest
    flock /home/user/mcty-ressurser/render.lock \
      python3 docs/3d-geitevikja/tools/scene/rendre_360.py rendre --punkt hus-nedre-a-stue --kvalitet middels
    python3 docs/3d-geitevikja/tools/scene/rendre_360.py ko --kvalitet full --minnetak 11500 \
      --blend <kopi av scenen> --scenekode <scenekoden fra samme commit>
    flock /home/user/mcty-ressurser/render.lock \
      python3 docs/3d-geitevikja/tools/scene/fremkall_360.py fremkall --inn /home/user/mcty-ressurser/360/exr

`ko` rendrer alle ståstedene, én strimmel om gangen, og tar låsen for hver. Ferdige
strimler fra samme scene hoppes over, så køen kan startes på nytt etter et avbrudd.
Køen går mot en kopi av blend-filen og `kart`-mappen (kopien må ligge i en søskenmappe
av `scene`, for bildestiene i filen er relative), og med scenekoden fra samme commit
(`--scenekode`), så scenen kan bygges videre uten at bildene i køen blandes. EXR-filene
ligger utenfor git: køen skriver til `/home/user/mcty-ressurser/360/exr/`, og bildene fra
det leide skjermkortet ligger i `/home/user/mcty-ressurser/360/exr-gpu/`. Fremkallingen
av bilder på 8192 piksler bruker noen GB minne og rundt to minutter per bilde, og kjøres
derfor også under låsen.

Andre brytere, til målinger: `--utsnitt x0,x1,y0,y1` rendrer en del av bildet,
`--px`, `--straler` og `--terskel` overstyrer nivået, `--kanon navn=verdi` overstyrer
enkelttall i scenens kvalitetsnivå (for eksempel `dicing=6`), `--cycles navn=verdi`
setter enkeltinnstillinger i Cycles, og `--flytt x,y,z` prøver et annet ståsted.

### På leid skjermkort

PR 21 (`claude/real-gpu`, `FASE-C-gpu.md`) viser at en leid L40S hos Higgsfield rendrer
Cycles-bilder flere hundre ganger raskere enn prosessoren her. 360-bildene er lagt til
rette for den veien, med de samme skriptene til opplasting, start og henting:

1. `tools/gpu/pakk_scene.py --inn /home/user/mcty-ressurser/scene/geitevikja.blend --ut <arbeid>/scene.blend`
   pakker teksturene inn i scenefilen. Skriptet melder at scenen «ikke er selvstendig»,
   fordi 43 datablokker for trærne har en svak henvisning til trebiblioteket de ble
   hentet fra (`library_weak_reference`). Dataene ligger i filen: ingen biblioteker,
   ingen lenkede blokker og ingen bilder utenfor filen er igjen, og bildet blir det samme
   (se under).
2. `tools/scene/gpu360/lag_pakke_360.sh <arbeid>/scene.blend <jobber.txt> <arbeid>/send`
   lager pakken: scenen, jobblisten (én linje per bilde: ståsted og kvalitetsnivå),
   `rendre_360.py` med modelldataene, de åtte filene `render_scene.render()` importerer
   (`MCTY_SCENEROT` peker på utgaven scenen ble bygget med), `stedfortredere/` og
   skriptene som kjøres på maskinen. Pakken har samme form som den fra
   `tools/gpu/lag_pakke.sh`, så `last_opp.sh`, `lag_kommando.sh` og `hent_resultat.sh`
   brukes uendret.
3. På maskinen kjører `boks_kjor_360.sh` (i pakken under navnet `boks_kjor.sh`) ett bilde
   per Blender-prosess: `blender -b --python rendre_360.py -- rendre --punkt <id>
   --kvalitet gpu --enhet AUTO`. Den logger minnet på skjermkortet, begynner ikke på et
   bilde den ikke rekker innen tidsgrensen, stopper et bilde som henger, sender EXR-filene
   og loggene ut selv, og skriver `FERDIG`. `samtidig=2` kjører to bilder side om side,
   og en linje i jobblisten kan ha flere argumenter til `rendre_360.py`, for eksempel
   `--dicing-gulv 2`.
4. EXR-filene hentes hit og fremkalles med `fremkall_360.py` som ellers.

Blender fra blender.org har ikke scipy, Pillow, trimesh og matplotlib. Scenekoden
importerer dem øverst i filene, men bruker dem bare når modellen og scenen bygges.
`stedfortredere/` er tomme moduler med de samme navnene, og de stopper kjøringen med en
tydelig feil hvis noe i dem blir brukt.

Kontrollert her, på prosessoren: hele kjeden (pakke, utpakking, `boks_kjor.sh` med en
stedfortreder for `blender` som starter `python3`, pakking av resultatet) er kjørt med
den pakkede scenen og stedfortrederne. `hus-ovre-a-terrasse` i prøvekvalitet ble likt
bildet fra den opprinnelige scenen: snittavvik 0,012 av 255 etter tonekurve, 0,017 % av
pikslene mer enn 2 av 255 fra hverandre, ingen mer enn 8. Tidsgrensen, bildet som
feiler, bildet som henger og to prosesser side om side er prøvd med en stedfortreder
som bare venter.

**Kjørt 13. desember.** Alle elleve bildene i repoet er rendret slik, på én leid L40S
(49 GB minne på skjermkortet, 4 prosessorkjerner) med OptiX, i to leier:

| Leie | Tid (UTC) | Kreditter | Hva |
| --- | --- | --- | --- |
| 1 | 08.16 til 08.26 | 11,30 | Prøvebilde (25 s), `ute-tomta` og `hus-nedre-a-stue` |
| 2 | 08.32 til 09.03 | 36,38 | De ni andre |

Til sammen 47,68 kreditter, under taket på 50 som var satt for jobben. Begge leiene er
stoppet (`status: ended`), og pakker og resultater ble sendt gjennom opplastingsplassene
med nøytrale filnavn. Det som gikk annerledes enn prøvene her:

- **Blender leser ikke `PYTHONPATH`** uten bryteren `--python-use-system-env`. Første
  kjøring stoppet etter 15 s fordi stedfortrederne ikke ble funnet. Prøven her brukte
  `python3` som stedfortreder for `blender` og fanget det derfor ikke.
  `boks_kjor_360.sh` har bryteren nå.
- **Underdelingen.** Nivået `gpu` hadde først underdeling på 4 piksler ved 8192. Det gikk
  fint for `ute-tomta` og de fire bildene innenfra. Det første bildet fra en terrasse
  sto derimot nesten fire minutter i forberedelsen uten å begynne på selve renderingen
  (geometrien deles opp på maskinens fire prosessorkjerner, og skjermkortet venter), og
  ble avbrutt. Med 8 piksler, som i nivået
  `full`, tar forberedelsen rundt et halvt minutt. Nivået `gpu` har nå 8 piksler som
  standard. De elleve bildene har derfor to ulike underdelinger: 4 piksler i
  `ute-tomta` og de fire bildene innenfra, 8 piksler i de seks andre. Tallet står i
  sidefilen (`kanon.dicing`) og i tabellen under «Bildene».
- **To bilder samtidig.** Skjermkortet har minne til to bilder side om side (høyst
  22 GB brukt), og forberedelsen er det som tar tid, så de seks siste ble kjørt to og
  to. Ett bilde alene bruker rundt 8,5 GB på skjermkortet og opptil 14,3 GB vanlig
  minne.
- **Tidsgrensen.** `boks_kjor_360.sh` begynte ikke på det siste bildet fordi det ikke
  ville rukket innen grensen som var satt for kjøringen. Det ble startet for hånd og
  levert i en egen pakke.

Tallene for tid står under «Målinger og valg».

## Etterbehandling

`fremkall_360.py` gjør dette med hvert bilde:

1. Leser EXR-filen, eller setter sammen strimlene med en jevn overgang midt i
   overlappet mellom dem. Skriptet nekter hvis strimlene ikke er fra samme bygg av
   scenen, samme kvalitet og samme midtretning. Deretter tones de to versjonene av
   kolonnene nærmest sømmen over i hverandre, og resten av overlappet skjæres bort.
2. **Rom og utsikt.** For ståstedene innenfor glasset er rommet fem til seks blendertrinn
   mørkere enn utsikten. Skriptet lager et glattet kart over lysnivået (kantbevarende,
   og sammenhengende over sømmen). Der nivået etter scenens eksponering ligger under
   mellomgrått, løftes det med en andel av avstanden (0,8 som standard), høyst 3,5
   trinn. Utsikten og solflekkene ligger over mellomgrått og står urørt, så vinduet
   beholder eksponeringen fra scenen mens rommet blir lesbart. Kantene beholdes, så
   vinduskarmen ikke får lysrand.
3. **Fargen i rommet.** Rommet får lyset sitt fra lav kveldssol og fra tregulvet, og
   blir gulbrunt når det løftes. Lysfargen anslås fra de minst fargede av de løftede
   flatene (vegger, tak, innredning), og det meste av fargestikket (0,8) tas bort, bare
   der bildet er løftet. Da leses veggene som hvite, slik et kamera med hvitbalanse for
   rommet ville vist dem. Utsikten og solflekkene beholder fargen fra scenen.
4. **Glød.** Scenens glød rundt det lyseste regnes i bildeplanet og henger ikke sammen
   over sømmen. Den er slått av i renderingen og legges på her, med scenens terskel,
   styrke og størrelse, slik at den går rundt hele bildet.
5. Legger på scenens tonekurve (AgX med scenens eksponering) gjennom Blender, så bildene
   får samme farger som stillbildene.
6. Skalerer med arealmiddel, med bildet lagt rundt sømmen, og legger på svak støy før
   avrunding til 8 bit, så himmelen ikke får striper.
7. Lager WebP i tre størrelser. Kvaliteten velges per bilde med halvering, så filen
   blir så god som mulig innenfor grensen: 980 kB for 4096, 390 kB for 2048 og 70 kB
   for 1024.
8. Er bildet rendret minst 8192 piksler bredt, lagres det også som detaljnivå i 4 x 2
   fliser på 2048 x 2048, med samme kvalitet i alle flisene. Grensene er 760 kB per flis
   og 3 MB til sammen. Ingen fil i repoet blir da over 1 MB.
9. Måler spranget over sømmen mot spranget mellom vanlige nabokolonner, og hvor stor del
   av nabokolonnene som har et større sprang. En synlig søm gir en andel nær null.
   Tallene står i manifestet.
10. Lager to kontrollbilder per ståsted i `docs/3d-geitevikja/kontroll/`:
    `faseD-<id>-flat.jpg` (hele bildet med himmelretninger) og `faseD-<id>-utsnitt.jpg`
    (seks utsnitt: vest, nord, øst, sør, opp og ned).
11. Fjerner bildefiler fra en tidligere fremkalling av samme ståsted som ikke lenger er
    i bruk, og skriver manifestet.

Trinn 2 og 3 gjelder bare ståstedene inne. `--utjevning` og `--hvitbalanse` overstyrer
styrkene, og tallene som ble brukt står i manifestet for hvert bilde. `--test` merker
bildene som foreløpige, og visningen skriver da «Foreløpig testbilde» i bildet.
`--uten-fliser` hopper over detaljnivået.

## Målinger og valg

Maskinen har fire kjerner, ingen GPU, og deles med andre. Alle tider er veggtid under
låsen.

**Tid for ett bilde, første måling.** `hus-nedre-a-terrasse` i 4096 x 2048 (4224 med
overlapp), høyst 128 stråler, minst 64, terskel 0,03, på scenen slik den var 12. desember
kl. 22.48: 53 min 11 s. Prosessortiden var 2 t 18 min, altså 2,6 av 4 kjerner i snitt,
fordi andre brukte maskinen samtidig. Med alle fire kjernene tilsvarer det om lag 35
minutter. Anslaget fra fase B var 45 til 60 minutter.

**Tid for ett bilde i 8192 piksler.** Køen i full kvalitet startet 13. desember kl. 05.26
på den ferdige scenen (commit 5083966 i `claude/real-scene`, bygget kl. 03.37). Første
strimmel av fire av `hus-nedre-a-terrasse` (2304 x 4096 piksler med overlapp, høyst 32
stråler) tok 1261 s rendertid, 21 min 9 s veggtid, med alle fire kjernene (394 %
prosessor) og 5,5 GB minne. Det gir 84 minutter per bilde og rundt 15 timer under låsen
for de elleve. Strimmelen dekket den enkleste firedelen av bildet (veggen og glasset bak
ståstedet), så tallet er trolig for lavt. Hovedøkten stoppet køen kl. 07.13, etter én
strimmel, og ba om leid skjermkort i stedet. Strimmelen er ikke brukt.

**Reserven på prosessoren.** Leien ble først avslått av tillatelsessystemet i økten, og
hovedøkten ba om 4096 piksler med 32 stråler på prosessoren i mellomtiden, ett bilde om
gangen under låsen (nivået `reserve`). Første bilde, `hus-nedre-a-terrasse` (4224 x 2048
med overlapp), tok 1676 s rendertid, 28 min 5 s veggtid, med 7,5 GB toppminne. Da eieren
tillot leien, ble køen stoppet. Det andre bildet ble avbrutt underveis, fordi samme
bilde alt fantes i 8192 piksler fra skjermkortet og andre ventet på låsen. Bildet fra
reserven er erstattet av det fra skjermkortet.

**Leid skjermkort.** En L40S med OptiX, hele bildet i ett stykke: 8448 x 4096 piksler med
overlapp, høyst 128 stråler, minst 64, terskel 0,02. Tiden er fra Blender starter til
EXR-filen er skrevet, og tallet i parentes er selve renderingen.

| Bilde | Underdeling | Samtidig | Tid |
| --- | --- | --- | --- |
| `ute-tomta` | 4 piksler | 1 | 143 s (140 s) |
| `hus-nedre-a-stue` | 4 piksler | 1 | 235 s (232 s) |
| `hus-ovre-a-stue` | 4 piksler | 1 | 232 s (217 s) |
| `hus-nedre-b-stue` | 4 piksler | 1 | 244 s (240 s) |
| `hus-ovre-b-stue` | 4 piksler | 1 | 231 s (227 s) |
| `ute-sjo` | 8 piksler | 2 | 259 s (254 s) |
| `hus-ovre-a-terrasse` | 8 piksler | 2 | 279 s (274 s) |
| `ute-fugl` | 8 piksler | 2 | 229 s (226 s) |
| `hus-nedre-b-terrasse` | 8 piksler | 2 | 292 s (288 s) |
| `hus-nedre-a-terrasse` | 8 piksler | 2 | 191 s (187 s) |
| `hus-ovre-b-terrasse` | 8 piksler | 2 | 275 s rendertid |

Det er 2 min 20 s til 4 min 50 s per bilde, og rundt 43 minutter rendertid for alle
elleve. Prosessoren her brukte 21 minutter på en firedel av ett bilde med en firedel så
mange stråler. Av de 47,68 kredittene gikk noe til den første kjøringen som feilet, til
bildet som ble avbrutt i forberedelsen, og til opplasting og henting: et nytt sett med
alle elleve bør klare seg med rundt 35.

256 stråler og terskel 0,01, som nivået først var satt opp med, ble ikke prøvd. Med
tidene over ville elleve bilder kostet mer enn taket. 128 stråler ved 8192 piksler er
fire ganger så mange stråler per grad som i sammenligningen under.

**Prøverunde.** Før køen ble alle elleve ståstedene rendret i prøvekvalitet (1024
piksler, 62 til 94 s per bilde), ni fra den ferdige scenen og to fra bygget kl. 02.40, og
sett på som flate bilder: retninger, høyder og vinduer stemte. De lå i repoet som
foreløpige testbilder til de endelige var ferdige.

**Antall stråler.** Utsnitt fra terrassen i 4096 piksler, på den første utgaven av
scenen: 64 stråler (terskel 0,05) tok 127 s, 128 stråler (0,03) tok 198 s og 320
stråler (0,015) tok 526 s. 128 stråler ble valgt. Path guiding og klemming av indirekte
lys ble prøvd og ga ingen gevinst i tid eller støy.

**4096 eller 8192 piksler.** Samme utsnitt rendret to ganger på scenen fra 13. desember
kl. 01.57 og 02.40: 4096 piksler med 128 stråler, og 8192 piksler med 32 stråler. Det
er like mange stråler per grad.

| Utsnitt | 4096, 128 stråler | 8192, 32 stråler | Mer tid |
| --- | --- | --- | --- |
| Fra terrassen, 20 x 22 % av bildet rundt horisonten | 242 s | 284 s | 18 % |
| Fra stua, gjennom glasset, 18 x 34 % av bildet | 282 s | 331 s | 17 % |

Sett side om side i samme forstørrelse er 8192-bildet tydelig skarpere (trær, berg,
vinduer i nabobygg, åsrygger), og det har ikke mer støy, heller ikke i rommet eller
gjennom glasset. Støyfjerneren får fire ganger så mange piksler å arbeide med, og
nedskalert til 4096 er hver piksel middelet av fire. Derfor rendres bildene i 8192, og
4096, 2048 og 1024 lages ved nedskalering.

**Minne og underdeling.** Alle prosesser på maskinen deler én grense på 14,3 GB. Med
scenens underdeling for stillbilder i full kvalitet (1,2 piksler, den gangen) ble to
360-renderinger i 4096 og 8192 stoppet av grensen ved 13 til 14 GB. Målt toppminne
etterpå, i full kvalitet:

| Ståsted | Bredde | Underdeling | Toppminne |
| --- | --- | --- | --- |
| På tomta | 4096 | 6 | 6,0 GB |
| På tomta | 4096 | 3 | 8,8 GB |
| Terrassen, nedre hus | 4096 | 4 | 6,6 GB |
| Terrassen, nedre hus | 8192 | 8 | 6,6 GB |
| Stua, nedre hus | 8192 | 8 | 6,7 GB |

Underdelingen regnes i piksler, så 8 ved 8192 gir samme geometri som 4 ved 4096. I et
utsnitt fra tomta var det ingen synlig forskjell mellom 3 og 6, men utsnittet viste mest
asfalt og mur og sier lite om berg. Valget av 4 (ved 4096) er styrt av minnet: det gir
god avstand til grensen også når andre bruker maskinen.

**Sømmen.** Overtoningen av de to versjonene av kolonnene nærmest sømmen senket
spranget over sømmen fra 0,080 til 0,058 i det første bildet i full kvalitet, der det
vanlige spranget mellom nabokolonner er 0,087.

**Strimlene.** Sammensettingen er prøvd uten rendering: et helt bilde (2112 x 1024,
overlapp 32) ble delt i fire strimler med overlapp og satt sammen igjen av
`fremkall_360.py`, med største avvik 0,0 mot originalen. Den ene strimmelen som ble
rendret i full kvalitet, hadde riktig størrelse og ingen tomme kolonner. Kontrollen i
`rendre_360.py` meldte likevel feil («0 piksler bred»), fordi den leste størrelsen fra
«Render Result», som er 0 x 0 når Blender kjører uten vindu. Den leser nå størrelsen fra
filen. En hel kø med strimler er ikke satt sammen til ferdige bilder, siden køen ble
stoppet.

## Kontroll

**I nettleseren.** `docs/3d-geitevikja/tools/test_360.js` kjører visningen i Chromium
(Playwright, programvaregrafikk) på skrivebord (1280 x 900), på en tett skjerm og med
iPhone 13-emulering:

    python3 -m http.server 8765 &
    node docs/3d-geitevikja/tools/test_360.js http://localhost:8765 /tmp/skjermbilder

Testen kontrollerer at

- ingenting under `assets/3d/360/` hentes før et ståsted er valgt, og at viseren har ett
  lerret som før
- rekkefølgen er manifest, forhåndsvisning, full størrelse, og at mobil får
  forhåndsvisningen og så 2048-bildet
- detaljnivået i fliser ikke hentes uten zoom på en vanlig skjerm, hentes én gang per
  flis etter zoom eller på en tett skjerm, aldri på mobil, og at et bytte av ståsted
  mens flisene lastes ender i riktig bilde
- et ståsted som velges og velges bort igjen før det er vist, ikke blir vist, og at
  bildet som står, lastes ferdig
- det som tegnes i en gitt retning er det bildefilen har i samme retning (median og
  90-prosentil av avviket i seks retninger), og at det ikke er noen søm i tegningen
- bildet åpner i ståstedets retning, og at 3D-kameraet står i ståstedet (2 cm) og ser
  samme vei, både inn og ut
- overtoningen inn går gjennom mellomverdier, og at «redusert bevegelse» bytter uten
  overtoning og flyging
- piltaster, pluss og minus, Home og Esc, mus, hjul med Ctrl, én og to fingre virker,
  og at grensene for helning og synsfelt holder
- bevegelsesstyringen er av til knappen trykkes, tåler at tillatelsen avslås, og følger
  enheten (med konstruerte hendelser)
- en kommentar satt i 360-bildet får punkt, visning og retning, og at markøren følger
  bildet
- merkingen «Illustrasjon» står i bildet, at tekstene ikke har utropstegn eller lang
  tankestrek, og at listen har merkelapp og beskrivelse
- 3D-visningen virker som før etterpå (styring, synsfelt, grenser, øyehøyde,
  utsiktspunkt), og at konsollen er uten feil og advarsler
- vekten holder: koden under 17,5 kB komprimert, 4096 under 1 MB, 2048 under 400 kB,
  1024 under 80 kB, og ingen flis over 1 MB

Med `PANO_MAPPE=<mappe>` henter testen manifest og bilder fra en annen mappe, så nye
bilder kan prøves i visningen før de legges inn i `assets/3d/360/`.

**Resultat 13. desember**, på den flettede koden med de elleve endelige bildene, mot en
lokal tjener på egen port:

| Test | Resultat |
| --- | --- |
| `test_360.js` | 123 kontroller, ingen feil |
| `test_kommentar.js` | 38 kontroller, ingen feil |
| `test_sol_utsikt.js` | 49 kontroller, ingen feil |

Skjermbilder fra kjøringen ligger i `docs/3d-geitevikja/kontroll/`:
`faseD-skrivebord-360.jpg`, `faseD-skrivebord-detalj.jpg` (zoomet inn, detaljnivået i
fliser), `faseD-skrivebord-som.jpg` (rett mot sømmen), `faseD-skrivebord-kommentar.jpg`,
`faseD-skrivebord-ute-tomta.jpg`, `-ute-sjo.jpg` og `-ute-fugl.jpg`,
`faseD-skrivebord-3d-etter.jpg` og `faseD-skrivebord-fugl-etter.jpg` (3D-visningen
etterpå), `faseD-mobil-360.jpg` og `faseD-mobil-3d-etter.jpg`.

To funn underveis:

- **Raskt bytte av ståsted.** Da alle bildene hadde fått detaljnivå, feilet kontrollen av
  bytte mens flisene lastes: valgte man et annet ståsted og så det første igjen før det
  andre var vist, ble det andre likevel vist, mens listen sa det første. Feilen lå i
  `apne()` i `viser-360.js`, som ikke avbrøt det ventende byttet når ståstedet som alt
  sto, ble valgt på nytt. Den er rettet, bildet som står lastes ferdig etterpå, og
  testen har fått en egen del som gjør byttet i samme øyeblikk.
- **Tidsavhengige kontroller.** Mens en annen rendering brukte alle kjernene, feilet én
  kontroll i `test_360.js` og én i `test_sol_utsikt.js`, begge fordi en flyging i
  3D-visningen ikke var ferdig etter en fast ventetid. Kontrollen i `test_360.js`
  venter nå til kameraet står stille. `test_sol_utsikt.js` er ikke endret her, og gikk
  uten feil da maskinen var ledig.


**Sammen med de andre grenene.** Samlegrenen `claude/realisme-samlet`, med web-, scene-,
nabobygg-, KI- og GPU-grenene, er flettet inn i denne grenen uten konflikter (commit
21c0054). Web-grenen endrer `viser.js` samtidig, og koblingen til 360-visningen er én
kodelinje med en kommentar sist i `last()`. Testene over er kjørt på den flettede koden.

**Bildene.** Hvert ferdig bilde er sett på som flatt bilde med himmelretninger
(`kontroll/faseD-<id>-flat.jpg`), som seks utsnitt (`-utsnitt.jpg`) og som fire
skjermbilder fra visningen i nettleseren (`-visning.jpg`: startretningen, motsatt vei,
zoomet inn og rett mot sømmen): at sjøen ligger i vest, at høyden stemmer med etasjen,
at sømmen ikke synes, og at vinduene ikke er svarte. Det som ble sett, står under
«Bildene».

**Retningen.** `rendre_360.py retningstest` (fargede kuler i kjente retninger, tre
midtretninger) stemmer med formelen i «Retning og koordinater».

## Bildene

Alle elleve ståstedene har endelige bilder, rendret 13. desember på leid skjermkort fra
scenen som ble bygget samme dag kl. 03.37 (commit 5083966 i `claude/real-scene`).
Lyset er scenens standard: sommerkveld 15. juni kl. 21.30, med sola lavt i nordvest.
Hvert bilde finnes i 1024, 2048 og 4096 piksler og som detaljnivå på 8192 piksler i
åtte fliser. Til sammen 122 filer og 25 MB i `assets/3d/360/`. Største fil er 974 kB.

| Ståsted | Rendret | Tid | Minne | Søm: sprang, nabokolonner, andel større | Fliser 8192 | 4096 / 2048 / 1024 |
| --- | --- | --- | --- | --- | --- | --- |
| `hus-nedre-a-terrasse` | 8192 piksler, 128 stråler, underdeling 8, skjermkort | 3 min 07 s | 9,5 GB | 0,0194, 0,0456, 75 % | 1,8 MB, største 643 kB | 727 kB / 183 kB / 30 kB |
| `hus-nedre-a-stue` | 8192 piksler, 128 stråler, underdeling 4, skjermkort | 3 min 52 s | 12,7 GB | 0,0065, 0,0044, 33 % | 0,4 MB, største 86 kB | 190 kB / 59 kB / 13 kB |
| `hus-nedre-b-terrasse` | 8192 piksler, 128 stråler, underdeling 8, skjermkort | 4 min 48 s | 9,6 GB | 0,0804, 0,0456, 14 % | 2,0 MB, største 643 kB | 787 kB / 195 kB / 31 kB |
| `hus-nedre-b-stue` | 8192 piksler, 128 stråler, underdeling 4, skjermkort | 4 min 00 s | 12,6 GB | 0,0021, 0,0039, 100 % | 0,4 MB, største 119 kB | 174 kB / 54 kB / 12 kB |
| `hus-ovre-a-terrasse` | 8192 piksler, 128 stråler, underdeling 8, skjermkort | 4 min 34 s | 9,6 GB | 0,0099, 0,0441, 98 % | 1,8 MB, største 563 kB | 718 kB / 178 kB / 28 kB |
| `hus-ovre-a-stue` | 8192 piksler, 128 stråler, underdeling 4, skjermkort | 3 min 37 s | 12,9 GB | 0,0023, 0,0042, 100 % | 0,4 MB, største 96 kB | 179 kB / 57 kB / 13 kB |
| `hus-ovre-b-terrasse` | 8192 piksler, 128 stråler, underdeling 8, skjermkort | 4 min 35 s | 9,5 GB | 0,0080, 0,0316, 98 % | 1,7 MB, største 567 kB | 676 kB / 171 kB / 29 kB |
| `hus-ovre-b-stue` | 8192 piksler, 128 stråler, underdeling 4, skjermkort | 3 min 47 s | 12,9 GB | 0,0020, 0,0042, 100 % | 0,4 MB, største 81 kB | 166 kB / 54 kB / 13 kB |
| `ute-fugl` | 8192 piksler, 128 stråler, underdeling 8, skjermkort | 3 min 46 s | 8,9 GB | 0,0685, 0,0574, 26 % | 2,3 MB, største 749 kB | 908 kB / 229 kB / 37 kB |
| `ute-sjo` | 8192 piksler, 128 stråler, underdeling 8, skjermkort | 4 min 14 s | 9,1 GB | 0,0766, 0,0774, 51 % | 2,2 MB, største 728 kB | 974 kB / 295 kB / 50 kB |
| `ute-tomta` | 8192 piksler, 128 stråler, underdeling 4, skjermkort | 2 min 20 s | 14,3 GB | 0,0989, 0,0796, 30 % | 2,9 MB, største 609 kB | 933 kB / 293 kB / 39 kB |

- `hus-nedre-a-terrasse`: Fjorden ligger i vest og sørvest, sola står lavt i nordvest, og nabohusene og det hvite nabobygget ses i nord. Rekkverk og terrassegulv stemmer med 2. etasje. Glassveggen bak speiler kveldshimmelen og åsene, og rommet innenfor ses gjennom glasset. Sømmen ligger i glassveggen mot øst-sørøst og synes ikke i visningen.
- `hus-nedre-a-stue`: Stua i 2. etasje med glassdøra mot vest midt i bildet. Åsene og nabohusene ses gjennom glasset, sola står lavt i nordvest, og terrassen med glassrekkverk ligger utenfor. Ingen svarte vinduer. Rommet har enkle møbler og ensfargede flater fra modellen. De gule feltene i ruta er speilbilder av solflekkene på veggene bak. Utsikten gjennom glasset er litt mykere enn i utebildene, fordi støyfjerningen har mer å rette på der.
- `hus-nedre-b-terrasse`: Som bolig A, lenger sør: fjorden ses mellom trærne i vest og sørvest, nabohusene i nord, skråningen med trær i sør. Sola står lavt i nordvest. Sømmen ligger i glassveggen mot øst-sørøst. Tallet for spranget over sømmen er det høyeste av de elleve målt mot nabokolonnene, men sømmen synes ikke i visningen.
- `hus-nedre-b-stue`: Stua i 2. etasje med glassdøra mot vest. Åsene, fjorden og trærne ses gjennom glasset, og et vindu mot sør viser skråningen. Ingen svarte vinduer. Solflekker på veggene i øst, og speilbilder av dem som gule felt i ruta. Rommet har enkle møbler og ensfargede flater fra modellen, og utsikten gjennom glasset er mykere enn i utebildene.
- `hus-ovre-a-terrasse`: Øvre hus, 2. etasje, blikket mot nordvest. Det hvite nabobygget står nærmest, berget ligger i nord, nedre hus i vest-sørvest med åsene bak, og sola står lavt i nordvest. Fjorden ses bare som en stripe bak nedre hus og nabohusene. Glassveggen bak speiler himmelen og nabobygget. Sømmen ligger i glassveggen mot øst-sørøst og synes ikke.
- `hus-ovre-a-stue`: Stua i øvre hus med glassdøra mot nordvest. Nabobygget, terrassen med glassrekkverk og sola ses gjennom glasset, og et smalt vindu mot nord viser berget. Ingen svarte vinduer. Solflekker på skapene i sørøst, og speilbilder av dem som gule felt i ruta. Enkle møbler og ensfargede flater, og utsikten gjennom glasset er mykere enn i utebildene.
- `hus-ovre-b-terrasse`: Øvre hus, bolig B. Nedre hus ligger rett i vest og dekker det meste av fjorden, nabohusene og det hvite nabobygget ses i nordvest og nord, og sola står lavt i nordvest. Kjørearealet mellom husene ligger nedenfor terrassen. Sømmen ligger i glassveggen mot øst-sørøst og synes ikke.
- `hus-ovre-b-stue`: Stua i øvre hus, bolig B. Gjennom glassdøra ses nedre hus, takene på nabohusene, åsene og sola i nordvest. Ingen svarte vinduer. Gardinene ved døra er solbelyste, og solflekkene på skapene speiles som gule felt i ruta. Enkle møbler og ensfargede flater, og utsikten gjennom glasset er mykere enn i utebildene.
- `ute-fugl`: Fugleperspektiv fra sørvest, i kote 64. Husene på tomta ligger i nordøst, vika og fjorden i vest og sør, en lys bergvegg i øst, og sola står lavt i nordvest. Bygninger og terreng er lesbare helt ut til åsene. Sømmen ligger over fjorden mot sør og synes ikke.
- `ute-sjo`: Ståstedet svever over berget vest for tomta, i kote 31. Fjorden ligger i vest og sør, små bygg ved sjøen i nordvest, og husene på tomta står i øst med det hvite nabobygget til venstre. Sola står lavt i nordvest. Berget rett under ståstedet har tydelige mørke sprekklinjer fra materialet. Sømmen ligger over fjorden mot sør-sørvest og synes ikke.
- `ute-tomta`: Står på gårdsplassen mellom husene og ser mot nord. Nedre hus til venstre, øvre hus med rekkverk og støttemur til høyre, nabobygget i hvitt bak, berget i øst og skråningen med trær i sør. Kledning, rekkverk og vinduer er skarpe i full oppløsning, og det er ikke synlig støy. Sømmen ligger i skråningen mot sør-sørøst og synes ikke.

Tid er rendertiden for bildet. Minne er toppen i vanlig minne på den leide maskinen.
Underdelingen er i piksler ved 8192 piksler bredde. Sømmen: spranget i lyshet over
sømmen, det vanlige spranget mellom nabokolonner i samme bilde, og hvor stor del av
nabokolonnene som har et større sprang enn sømmen. EXR-filene ligger utenfor git, i
`/home/user/mcty-ressurser/360/exr-gpu/`, med en sidefil per bilde som sier hvordan det
ble rendret.

Bildene er rendret fra scenen slik den var 13. desember kl. 03.37. Endres scenen
etterpå (for eksempel nabobyggene), må bildene rendres og fremkalles på nytt for å
stemme med stillbildene.

## Kjente svakheter

Bildene:

- **Bildene innenfra er de svakeste.** Rommene er modellens vegger, gulv og enkle møbler
  med ensfargede flater. De er lesbare, men ser ut som en modell og ikke som et
  fotografi. Utsikten gjennom glasset er mykere enn i bildene ute, fordi støyfjerneren
  har mest å rette på der lyset har gått gjennom glass. De gule feltene i rutene er
  speilbilder av solflekkene på veggene. De er riktige, men de trekker blikket.
- **To ulike underdelinger.** `ute-tomta` og de fire bildene innenfra har underdeling på
  4 piksler, de seks andre 8 piksler, se «På leid skjermkort». Forskjellen gjelder berg
  og bakke nær ståstedet. Den er ikke synlig i kontrollbildene, men bildene er ikke
  rendret helt likt.
- **128 stråler, ikke 256.** Flere stråler ville gitt støyfjerneren mindre å gjøre
  gjennom glasset. Det ble ikke prøvd, fordi elleve bilder da ville kostet mer enn
  kredittene som var satt av.
- Underdelingen av berg og bakke er grovere enn i stillbildene (1,2 piksler der). Fint
  relieff kommer fra normalene. I `ute-sjo` har berget rett under ståstedet tydelige
  mørke sprekklinjer fra materialet.
- Bildene viser scenen slik den var 13. desember kl. 03.37. En ny utgave av scenen
  krever ny rendering (rundt 35 kreditter og en time med opplasting, rendering, henting
  og fremkalling).
- KI-bearbeidingen fra `claude/real-ki` er ikke brukt. Den er ikke godkjent for
  360-bilder, og den sender bildene til en ekstern tjeneste.

Visningen:

- Lenken i en kommentar åpner 3D-modellen i samme punkt og retning, ikke 360-bildet.
- Bevegelsesstyringen er prøvd med konstruerte hendelser i emulering, ikke på en
  fysisk telefon.
- Bildene finnes bare som WebP. Alle nettlesere som kjører viseren ellers, leser WebP.
- Detaljnivået hentes samlet (åtte fliser, opptil 3 MB), ikke bare flisene i synsfeltet.
  Det hentes derfor bare på store skjermer med fin peker og uten datasparing.
- Testene kjører i Chromium med programvaregrafikk. Safari og Firefox er ikke prøvd.

Leien:

- Pakken med scenen og resultatpakkene ble sendt gjennom tjenestens opplastingsplasser.
  Lenkene til dem er lange og tilfeldige, men åpne for den som har dem, og de kan ikke
  slettes herfra. Filnavnene sier ikke hva prosjektet er.
- Første kjøring feilet, og ett bilde ble avbrutt i forberedelsen. Det kostet rundt ti
  av de 47,68 kredittene.
