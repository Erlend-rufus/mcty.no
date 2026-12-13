# Fase D: ControlNet på leid skjermkort, med målt kontroll

Status: prøvd på tre kameraer i den kanoniske scenen slik den så ut 13. desember 2026. 87 bilder
er kontrollert: 81 fra ControlNet på leid L40S og 6 fra `nano_banana_3` til sammenligning. Ingen
bilder på nettsiden er byttet. Alle bilder herfra er illustrasjoner og skal merkes «Illustrasjon»
der de vises.

Verktøyene ligger i `docs/3d-geitevikja/tools/controlnet/` (bruk: `README.md` der). Alle måltall
ligger i `docs/3d-geitevikja/kontroll/faseD-controlnet-maaltall.md`.

## Kort

- ControlNet på SDXL, styrt av dybde- og kantkart fra scenen, holder terreng, horisont og
  strandlinje på plass. Uten ControlNet flytter alt seg.
- I 1920 x 1080 er det likevel ikke nøyaktig nok for kontrollen: kantene på trekronene flytter
  seg rundt 1,5 px mot kravet 1,0, og 0 av 39 bilder ble godkjent.
- To grep gir godkjente bilder. Bildemodellen arbeider i 3840 x 2160 og bildet forminskes: 27 av
  27 godkjent over tre frø. Eller trærne låses til renderingen: 15 av 15. Marginen i det første
  er liten, trekantene ligger på 1,0 px, som er akkurat kravet.
- `nano_banana_3` på de samme renderingene: 5 av 6 godkjent, med trekantene på 0,0 px. Den
  modellen endrer lite, og det er både styrken og svakheten.
- Fotopreg: sett fra bakken (`film.fra-sjosiden`) gir ControlNet tydelig mer fotopreg enn
  `nano_banana_3` i lyng, berg og trær. Fra lufta er det blandet: ControlNet er bedre på nært
  hold, `nano_banana_3` har varmere lys og tydeligere skygger i helbildet.
- Begge metodene malte fjernt terreng om til vann i `viser.fugl`, og begge ble godkjent.
  Kontrollen ser ikke det. Ingen bilder kan brukes usett.
- Ingen av metodene når fotopreget i dagens stillbilder. Hus og nabobygg limes inn fra
  renderingen og ser rendret ut. Den delen av gapet ligger i scenen.
- Alle fem modellvektene har lisens som tillater kommersiell bruk (Open RAIL++-M, MIT,
  Apache 2.0). FLUX.1 [dev] og Stable Diffusion 3.5 er ikke brukt.
- Forbruk: 87,05 kreditter av en ramme på 120. Tre leier, alle stoppet.

## Bakgrunn

I fase C ble Cycles-renderingene bearbeidet med bildemodellene hos Higgsfield
(`FASE-C-ki.md`). Ingen av dem tar dybde- eller kantkart som styring, og de har ingen
styrkeparameter. I den kanoniske scenen ble 4 av 8 kjøringer forkastet av kontrollen, og bildene
nådde ikke fotopreget i dagens stillbilder. Neste forsøk sto beskrevet der: en åpen bildemodell
på leid skjermkort, styrt av kart fra scenen selv. Det er gjort her.

Rammen er den samme som før:

- Geometri lages aldri av bildemodellen. Den maler overflater og lys. Hus, murer og nabobygg
  limes inn fra renderingen etterpå (`tools/ki/sett_sammen.py --las hus,nabobygg`).
- Hvert bilde går gjennom `tools/ki/kontroll.py`, som er uendret. Forkastede bilder brukes ikke.
- Alle bilder er illustrasjoner og skal merkes «Illustrasjon».

## Metoden

1. **Rendering og hjelpekart på leid maskin.** `tools/controlnet/rendr_kart.py` kjører
   `tools/ki/hjelpekart.py` og `tools/scene/render_scene.py` uendret i Blender på L40S (OptiX),
   mot en pakket kopi av den låste scenen. Den låste scenen er ikke endret. Tre kameraer i
   1920 x 1080 med full kvalitet og hjelpekart i 3840 x 2160 tok 409 s til sammen, rundt 65 s per
   bilde og 55 til 75 s per kart.
2. **Styrekart.** `kontrollkart.py` lager kartene bildemodellen styres av, fra hjelpekartet:
   dybde, geometriske kanter, normaler og en uskarp utgave av renderingen. Se neste avsnitt.
3. **Bildemodell.** `kjor_controlnet.py` kjører SDXL bilde-til-bilde med renderingen som
   startbilde og ControlNet (union) på kartene. `styrke` sier hvor mye av startbildet som males
   om. Hver innstilling kjøres på alle tre kameraene.
4. **Kontroll og innliming.** `kontroller_alle.py` kjører `tools/ki/sett_sammen.py` på hvert
   bilde: registrering, kontroll mot hjelpekartet, og innliming av hus, murer og nabobygg fra
   renderingen. Resultatet er en tabell med godkjent eller forkastet per bilde.
5. **Sammenligning.** `tools/ki/sammenlign.py` lager arkene i `docs/3d-geitevikja/kontroll/`.

Kameraene er `film.fra-sjosiden` (kveldslys), `film.fugleperspektiv` (morgenlys, klokken 06.30) og
`viser.fugl` (kveldslys). Scenens dato er 15. juni.

## Hva som styrer bildemodellen

ControlNet får inntil fire kart samtidig, med hver sin vekt:

| Kart | Innhold | Hva det holder på plass |
| --- | --- | --- |
| dybde | Invers dybde fra hjelpekartet. Nært er lyst, himmelen er svart | Terrengformen, avstander, horisont |
| kant | Kanter regnet fra geometrien: grenser mellom klassene (himmel, hus, mur, nabobygg, tre, terreng, plate, sjø), sprang i dybde, grensen mellom enkelttrær og mellom stamme og krone, knekker i normalen på bygg | Silhuetter, omriss av trær og bygg, strandlinje |
| normal | Flatenormaler i kamerarommet | Helning på flater. Prøvd i én innstilling |
| flis | Renderingen, gjort uskarp (3 bildepunkter) | Lys, skygger og farger, når styrken er høy |

Kantkartet er ikke Canny av renderingen. Inne i lyng og berg har det ingen streker, så det som er
målt er låst, og overflatene er frie. Bare inne i bygg legges Canny av renderingen til, så
vinduer og kledning følger med.

I tillegg kan deler av bildet holdes som renderingens egne bildepunkter mens modellen arbeider
(maske, `las`): bygg og murer, eller bygg, murer og trær.

Bildemodellen kan arbeide i 1920 x 1080, eller i 3840 x 2160 med forminsking til 1920 x 1080
etterpå (`"sett": "4k"`, `"ned": 2`). Hjelpekartet har allerede den doble størrelsen, så
styrekartene lages da uten forstørring. Startbildet er renderingen forstørret to ganger. Én
piksel usikkerhet i bildemodellen blir en halv piksel i bildet som kontrolleres.

## Modeller og lisenser

Kravet var at vektene skal ha en lisens som tillater kommersiell bruk. `hent_modeller.py` leser
lisensfeltet på modellkortet hos Hugging Face rett før nedlasting, og nekter alt som ikke er
`apache-2.0`, `mit` eller `openrail++`. Tabellen viser det skriptet leste på leid maskin
13. desember 2026. Hele oppføringen, med fullt versjonsnummer og filliste, ligger i
`tools/controlnet/lisenser-kjoring.json`.

| Modell | Rolle | Lisens | Versjon (commit) |
| --- | --- | --- | --- |
| `SG161222/RealVisXL_V5.0` | Grunnmodell: SDXL finjustert mot fotografi. Brukt i alle innstillinger unntatt én | CreativeML Open RAIL++-M | `ac93e0dda1f6` |
| `stabilityai/stable-diffusion-xl-base-1.0` | Grunnmodell uten finjustering. Brukt i én innstilling (`s65`) | CreativeML Open RAIL++-M | `462165984030` |
| `madebyollin/sdxl-vae-fp16-fix` | Bildekoder (VAE) som tåler halv presisjon | MIT | `207b116dae70` |
| `xinsir/controlnet-union-sdxl-1.0` (ProMax) | ControlNet for dybde, kanter, normaler og flis i én modell | Apache 2.0 | `801a4a3fa3d4` |
| `h94/IP-Adapter` (SDXL, ViT-H) | Stil fra referansebilde. Brukt i én innstilling (`u65ip`) | Apache 2.0 | `018e402774ae` |

Alle fem tillater kommersiell bruk. Open RAIL++-M har bruksbegrensninger i vedlegg A (blant annet
ulovlig, villedende og skadelig innhold) som følger med videre. De berører ikke
arkitekturillustrasjoner.

Det som er kontrollert, er lisensfeltet på modellkortet. Hva RealVisXL er finjustert på, er ikke
kjent i detalj, og det er ikke undersøkt her.

Programvare på maskinen: torch 2.15.0, diffusers 0.43.0, transformers 5.27.1, Blender 5.3.1.

Modeller som ikke er brukt:

| Modell | Grunn |
| --- | --- |
| FLUX.1 [dev] og ControlNet-modellene til den (Depth, Canny, Union) | FLUX.1 [dev] Non-Commercial License. Ikke tillatt for kommersiell bruk uten egen avtale |
| Stable Diffusion 3.5 Large og ControlNet-modellene til den | Stability AI Community License. Kommersiell bruk er betinget av omsetning og registrering. Ikke regnet som en ren kommersiell lisens her |
| FLUX.1 [schnell] | Apache 2.0, men ingen ControlNet med kommersiell lisens er trent for den |
| Z-Image-Turbo og Qwen-Image med ControlNet | Apache 2.0 og aktuelle. Ikke prøvd |
| `xinsir/controlnet-depth`, `-canny`, `-tile` for SDXL (én modell per kart) | Apache 2.0. Støttet av skriptet (`modus: multi`), men ikke lastet ned og ikke prøvd |

## Innstillinger

Felles for alle kjøringer: 30 steg (24 i 4K), veiledning (CFG) 5,0, støyplanen modellen leveres
med (DDIM for RealVisXL), ett frø per kjøring. Ledetekstene er på engelsk, én per kamera, og står i jobblistene
(`tools/controlnet/jobber-runde1.json` til `-runde3.json`). Den for `film.fra-sjosiden` i runde 2:

> photograph taken in June of two modern timber-clad houses on a rocky coastal hillside in
> western Norway, weathered grey gneiss bedrock with lichen, heather, juniper and green summer
> grass, scots pine and birch trees in full green leaf, low evening sun, clear sky, natural
> colours, sharp focus, 35mm full-frame photo

Den negative ledeteksten nevner blant annet «cgi, 3d render, plastic, repeating pattern, people,
cars, boats» og, fra runde 2, «autumn, winter, bare trees, dead vegetation». Runde 1 ga nakne
bjørker og brunt gress, fordi ingenting sa hvilken årstid det var.

Navnene på innstillingene er satt sammen slik: `u` er ControlNet i 1920 x 1080, `i` er uten
ControlNet, `t` har trærne låst, `x` arbeider i 4K, `g` er 4K med egen ledetekst for glatt berg.
Tallet er styrken i prosent, `f` betyr at flis er med.

| Innstilling | Størrelse | Styrke | Kart (vekt) | Låst under generering | Annet |
| --- | --- | --- | --- | --- | --- |
| `i50` | 1920 | 0,50 | ingen | ingenting | Uten ControlNet, til sammenligning |
| `u35`, `u50`, `u65`, `u80` | 1920 | 0,35 til 0,80 | dybde 0,8, kant 0,6 | ingenting | |
| `u65f`, `u80f`, `u100f` | 1920 | 0,65 til 1,00 | dybde 0,8, kant 0,6, flis 0,5 til 0,7 | ingenting | Flis virker de første 60 til 80 % av stegene |
| `u65n` | 1920 | 0,65 | dybde 0,8, kant 0,6, normal 0,5 | ingenting | |
| `u65l` | 1920 | 0,65 | dybde 0,8, kant 0,6 | bygg | |
| `u65ip` | 1920 | 0,65 | dybde 0,8, kant 0,6 | ingenting | IP-Adapter 0,5 med dagens stillbilde fra samme vinkel som stilbilde |
| `s65` | 1920 | 0,65 | dybde 0,8, kant 0,6 | ingenting | SDXL uten finjustering |
| `b65k` | 1920 | 0,65 | dybde 0,8, kant 1,0, flis 0,5 | bygg | Sterkere kantkart |
| `t50f`, `t65f`, `t80f` | 1920 | 0,50 til 0,80 | dybde 0,8, kant 0,6, flis 0,5 til 0,6 | bygg og trær | |
| `t65` | 1920 | 0,65 | dybde 0,8, kant 0,6 | bygg og trær | |
| `x35f`, `x50f`, `x65f` | 3840, forminsket | 0,35 til 0,65 | dybde 0,8, kant 0,6, flis 0,5 | bygg | Frø 1 i runde 2. `x50f` og `x65f` også med frø 2 og 3 i runde 3 |
| `x65t` | 3840, forminsket | 0,65 | dybde 0,8, kant 0,6, flis 0,5 | bygg og trær | |
| `g65`, `g80` | 3840, forminsket | 0,65 og 0,80 | dybde 0,8, kant 0,6, flis 0,7 | bygg | Flis virker 80 % av stegene. Egen ledetekst |

## Kontrollen

`tools/ki/kontroll.py` og `tools/ki/sett_sammen.py` er brukt uendret, med `--las hus,nabobygg` som i
fase C. Kravene er de samme: median avvik på hver grense høyst 1,0 px, andel grensepunkter som er
flyttet over 2 px under en grense per type (trekrone mot bakgrunn og stamme: 35 %), ingen flyttede
nabobygg, høyst 10 % flyttede trær, grovstruktur og bergkart over sine terskler, og ingen nye
gjenstander mot himmelen.

To ting er annerledes enn i `FASE-C-ki.md`, og begge gjør kravet strengere:

- Kontrollen kjøres i 1920 x 1080, ikke 1600 x 900. Hjelpekartet må ha samme grunnstørrelse som
  renderingen. Tersklene er i absolutte piksler, så de er rundt 20 % strengere målt mot
  bildestørrelsen.
- Renderingene er nye, fra scenen slik den er 13. desember. Tallene kan ikke sammenlignes direkte
  med tabellene i `faseC-ki-maaltall.md`. Derfor er `nano_banana_3` kjørt på nytt på de samme
  renderingene, se under.

Kontrollen feller ikke bilder av seg selv: renderingen, en kopi som er forstørret og forminsket,
og en uskarp kopi ble alle godkjent på alle tre kameraene (9 av 9, alle grenser 0,0 px).

## Resultater

Alle bilder er kontrollert med samme kommando, og «godkjent» betyr null brudd.

| Metode | Bilder | Godkjent |
| --- | --- | --- |
| `nano_banana_3` hos Higgsfield, ledetekst P7, 2K, to kjøringer per kamera | 6 | 5 |
| ControlNet i 1920 x 1080, trærne malt om (runde 1 og `b65k`) | 39 | 0 |
| ControlNet i 1920 x 1080, trærne låst (`t`) | 12 | 12 |
| ControlNet i 4K og forminsket, trærne malt om (`x`, `g`) | 27 | 27 |
| ControlNet i 4K og forminsket, trærne låst (`x65t`) | 3 | 3 |

Kolonnene i tabellene under: median avvik i piksler og andel flyttede punkter for grensen mellom
trekrone og bakgrunn og for stammene, grovstruktur i terrenget (1 er uendret, kravet er 0,35),
overlapp mellom berg i renderingen og i bildet (kravet er 0,35), og fargeendring i terrenget.
Spennet er over de tre kameraene.

### Runde 1: ControlNet i 1920 x 1080

| kjøring | godkjent | tre-bakgrunn px / flyttet | stamme px / flyttet | struktur terreng | berg IoU | dE terreng | brudd |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `i50` | 0 av 3 | 2,0 til 2,5 / 63 til 81 % | 2,0 til 2,5 / 56 til 76 % | 0,46 til 0,52 | 0,63 til 0,72 | 1,8 til 2,2 | registrering (3), grense nabobygg-terreng (3), grense tre-bakgrunn (3), grense stamme (3) |
| `s65` | 0 av 3 | 1,5 / 46 til 62 % | 1,0 til 1,5 / 31 til 60 % | 0,44 til 0,50 | 0,63 til 0,71 | 3,3 til 4,1 | grense tre-bakgrunn (3), objekter nabobygg (2), grense stamme (2), objekter tre (2) |
| `u100f` | 0 av 3 | 1,5 / 31 til 34 % | 1,0 til 1,5 / 24 til 30 % | 0,34 til 0,52 | 0,36 til 0,44 | 8,3 til 9,6 | grense tre-bakgrunn (3), blått på land (2), grense stamme (2), grovstruktur tre (2) |
| `u35` | 0 av 3 | 1,5 / 33 til 45 % | 1,0 til 1,5 / 26 til 45 % | 0,65 til 0,68 | 0,69 til 0,79 | 2,5 til 2,6 | grense tre-bakgrunn (3), objekter nabobygg (2), grense stamme (2) |
| `u50` | 0 av 3 | 1,5 / 36 til 49 % | 1,0 til 1,5 / 29 til 45 % | 0,52 til 0,56 | 0,65 til 0,75 | 3,1 til 4,2 | grense tre-bakgrunn (3), objekter nabobygg (2), grense stamme (2), objekter tre (2) |
| `u65` | 0 av 3 | 1,5 / 38 til 50 % | 1,0 til 1,5 / 26 til 43 % | 0,40 til 0,48 | 0,62 til 0,68 | 2,9 til 5,7 | grense tre-bakgrunn (3), grense stamme (2), grense nabobygg-terreng (1), objekter nabobygg (1) |
| `u65f` | 0 av 3 | 1,5 / 32 til 43 % | 1,0 til 1,5 / 25 til 39 % | 0,58 til 0,61 | 0,63 til 0,71 | 3,5 til 6,1 | grense tre-bakgrunn (3), grense stamme (2), objekter nabobygg (1) |
| `u65ip` | 0 av 3 | 1,5 / 41 til 47 % | 1,0 til 1,5 / 29 til 40 % | 0,41 til 0,47 | 0,61 til 0,67 | 3,5 til 7,0 | grense tre-bakgrunn (3), grense stamme (2), grense nabobygg-terreng (1), objekter nabobygg (1) |
| `u65l` | 0 av 3 | 1,5 / 37 til 49 % | 1,0 til 1,5 / 26 til 41 % | 0,41 til 0,48 | 0,64 til 0,71 | 3,1 til 5,2 | grense tre-bakgrunn (3), grense stamme (2), objekter tre (1) |
| `u65n` | 0 av 3 | 1,5 / 33 til 40 % | 1,0 til 1,5 / 27 til 36 % | 0,57 til 0,61 | 0,61 til 0,68 | 4,1 til 6,8 | grense tre-bakgrunn (3), objekter nabobygg (2), grense stamme (2) |
| `u80` | 0 av 3 | 1,5 / 39 til 56 % | 1,0 til 1,5 / 27 til 46 % | 0,19 til 0,37 | 0,43 til 0,47 | 5,4 til 7,9 | grense tre-bakgrunn (3), objekter nabobygg (2), grense stamme (2), objekter tre (2) |
| `u80f` | 0 av 3 | 1,5 / 31 til 42 % | 1,0 til 1,5 / 25 til 35 % | 0,51 til 0,57 | 0,51 til 0,60 | 3,9 til 8,5 | grense tre-bakgrunn (3), grense stamme (2), grense himmel-tre (1), objekter nabobygg (1) |

Ingen av 36 bilder ble godkjent. Uten ControlNet (`i50`) flytter alt seg, også terrengsilhuetten
og nabobyggene, med 6 til 10 brudd per bilde. Med ControlNet står terreng, horisont og strandlinje
stille, og bruddene faller til 1 til 6. Det som feller alle bildene, er det samme hver gang:
grensen mellom trekroner og bakgrunn har median avvik 1,5 px mot kravet 1,0, og 31 til 62 % av
punktene er flyttet. Det gjelder ved alle styrker fra 0,35 til 1,00, med og uten flis, normaler,
låste bygg og IP-Adapter. Uten låste bygg flytter også ett nabobygg seg i flere av bildene. Høy
styrke uten flis (`u80`) mister i tillegg grovstrukturen i terrenget.

Årsaken er oppløsningen. SDXL arbeider i et rom som er åtte ganger grovere enn bildet. Kantkartet
holder trærne på rett sted, men ikke så nøyaktig som kravet på 1,0 px.

### Runde 2: to grep mot trekantene

| kjøring | godkjent | tre-bakgrunn px / flyttet | stamme px / flyttet | struktur terreng | berg IoU | dE terreng | brudd |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `b65k` | 0 av 3 | 1,5 / 31 til 46 % | 1,0 til 1,5 / 27 til 40 % | 0,60 til 0,62 | 0,64 til 0,71 | 5,8 til 6,3 | grense tre-bakgrunn (3), grense stamme (2) |
| `t50f` | 3 av 3 | 0,0 / 0 % | 0,0 / 0 % | 0,70 til 0,72 | 0,68 til 0,77 | 1,5 til 3,4 |  |
| `t65` | 3 av 3 | 0,0 / 0 % | 0,0 / 0 % | 0,47 til 0,50 | 0,63 til 0,64 | 4,0 til 5,7 |  |
| `t65f` | 3 av 3 | 0,0 / 0 % | 0,0 / 0 % | 0,62 til 0,65 | 0,64 til 0,74 | 5,2 til 6,0 |  |
| `t80f` | 3 av 3 | 0,0 / 1 til 2 % | 0,0 / 0 til 1 % | 0,55 til 0,58 | 0,56 til 0,67 | 11,6 til 16,7 |  |
| `x35f` | 3 av 3 | 0,5 til 1,0 / 19 til 29 % | 0,5 / 16 til 30 % | 0,85 til 0,86 | 0,78 til 0,85 | 1,3 til 2,1 |  |
| `x50f` | 3 av 3 | 1,0 / 20 til 31 % | 0,5 til 1,0 / 16 til 35 % | 0,77 til 0,79 | 0,75 til 0,82 | 1,2 til 3,3 |  |
| `x65f` | 3 av 3 | 1,0 / 22 til 30 % | 1,0 / 17 til 29 % | 0,70 til 0,72 | 0,71 til 0,77 | 1,2 til 3,6 |  |
| `x65t` | 3 av 3 | 0,0 / 0 % | 0,0 / 0 % | 0,73 til 0,74 | 0,72 til 0,78 | 1,8 til 3,3 |  |

24 av 27 ble godkjent.

- **Trærne låst** (`t50f`, `t65`, `t65f`, `t80f`): trærne holdes som renderingens egne
  bildepunkter, slik byggene blir. Trekantene står da stille (0,0 px), og alle 12 bilder ble
  godkjent. Prisen er at trærne beholder det dataskapte preget.
- **Dobbel oppløsning** (`x35f`, `x50f`, `x65f`): bildemodellen arbeider i 3840 x 2160, og bildet
  forminskes. Trærne males om og får fotopreg, og alle 9 bilder ble godkjent. Marginen er liten:
  median avvik på trekantene er 1,0 px, som er akkurat kravet, og andelen flyttede stammepunkter
  var 35 % i ett bilde, som også er akkurat kravet.
- **Sterkere kantkart** (`b65k`, vekt 1,0 i 1920 x 1080) hjalp ikke: 0 av 3, samme avvik som i
  runde 1.
- `x65t` (dobbel oppløsning og låste trær) ble godkjent 3 av 3 med 0,0 px på trekantene.

### Runde 3: flere frø, og glatt berg

| kjøring | godkjent | tre-bakgrunn px / flyttet | stamme px / flyttet | struktur terreng | berg IoU | dE terreng | brudd |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `x50f-s2` | 3 av 3 | 1,0 / 21 til 30 % | 0,5 til 1,0 / 18 til 30 % | 0,77 | 0,75 til 0,82 | 1,1 til 2,5 |  |
| `x50f-s3` | 3 av 3 | 1,0 / 20 til 30 % | 0,5 til 1,0 / 18 til 29 % | 0,76 til 0,79 | 0,76 til 0,82 | 1,3 til 3,0 |  |
| `x65f-s2` | 3 av 3 | 1,0 / 23 til 28 % | 1,0 / 19 til 28 % | 0,70 til 0,71 | 0,73 til 0,79 | 1,3 til 2,8 |  |
| `x65f-s3` | 3 av 3 | 1,0 / 21 til 28 % | 1,0 / 18 til 30 % | 0,70 til 0,72 | 0,72 til 0,79 | 1,4 til 3,0 |  |
| `g65` | 3 av 3 | 1,0 / 22 til 31 % | 0,5 til 1,0 / 17 til 32 % | 0,76 til 0,80 | 0,74 til 0,81 | 1,8 til 4,6 |  |
| `g80` | 3 av 3 | 1,0 / 24 til 27 % | 1,0 / 17 til 27 % | 0,61 til 0,69 | 0,68 til 0,71 | 2,3 til 5,6 |  |

18 av 18 ble godkjent. Runden hadde to formål:

- **Holder godkjenningen over flere frø?** `x50f` og `x65f` ble kjørt med frø 2 og 3 i tillegg til
  frø 1 fra runde 2. Alle 12 nye bilder ble godkjent. Trekantene har median avvik 1,0 px i hvert
  eneste bilde, så resultatet er stabilt, men det ligger på grensen.
- **Kan berget bli glattere og skyggene tydeligere?** I runde 2 gjorde `x50f` og `x65f` glatte
  svaberg oppsprukne og blokkete, og slagskyggene ble svakere. `g65` og `g80` har en ledetekst
  som ber om glatt, isskurt gneis med få sprekker og tydelige slagskygger, en negativ ledetekst
  som nevner ur og steinblokker, og flis med vekt 0,7 i 80 % av stegene. Begge ble godkjent 3 av 3.
  `g65` har høyere grovstruktur i terrenget enn `x65f` ved samme styrke (0,76 til 0,80 mot 0,70
  til 0,72).

Samlet for ControlNet i 4K med trærne malt om: 27 av 27 bilder godkjent, over frø 1 til 3 og
styrke 0,35 til 0,80. I ingen av de 78 bildene med ControlNet er det satt nye gjenstander mot
himmelen. Det var den feilen som felte `nano_banana_3` i fase C og én gang her.

### nano_banana_3 på de samme renderingene

For at sammenligningen skal være rettferdig, er `nano_banana_3` kjørt på de tre nye renderingene
med oppskriften fra fase C: ledetekst P7 (`tools/ki/ledetekster/p7-kanonisk.txt`), 2K, 16:9, to
kjøringer per kamera. For `film.fugleperspektiv` er «late afternoon» byttet med «early morning».

| kjøring | godkjent | tre-bakgrunn px / flyttet | stamme px / flyttet | struktur terreng | berg IoU | dE terreng | brudd |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `nb3-a` | 2 av 3 | 0,0 / 1 til 2 % | 0,0 til 0,5 / 1 til 7 % | 0,89 til 0,96 | 0,89 til 0,94 | 1,5 til 3,8 | nytt mot himmelen (1) |
| `nb3-b` | 3 av 3 | 0,0 / 1 % | 0,0 / 1 % | 0,91 til 0,96 | 0,84 til 0,95 | 1,0 til 4,3 |  |

5 av 6 ble godkjent. Den ene som ble forkastet, satte en ny mørk gjenstand mot himmelen ved et
nabotak i `film.fra-sjosiden`, samme type feil som i fase C. Avvikene ellers er små:
trekantene står på 0,0 px, grovstrukturen i terrenget er 0,89 til 0,96, og bergkartet overlapper
0,84 til 0,95. Det sier også hvor lite modellen endret.

I fase C ble 4 av 8 godkjent på ett kamera. Scenen er endret siden da, og seks kjøringer er få,
så forskjellen mellom 4 av 8 og 5 av 6 skal ikke leses som en forbedring av modellen.

## Fotopreg: hva bildene viser

Dette er vurdert med øynene, på oversiktsark for hvert kamera, på utsnitt i full størrelse og på
de ferdige sammenligningsarkene. Det finnes ikke noe måltall for fotopreg her.

**Fra bakken (`film.fra-sjosiden`).** `nano_banana_3` leverer et bilde som er nesten likt
renderingen: tuene ser dataskapte ut, og sprekkene i berget ser påmalte ut. ControlNet (`g65`)
gir sammenhengende lyng, glatt berg med fine sprekker, en skjæring under terrassen som ser ut som
fjell, og furuer som er malt om. De disige åsene i bakgrunnen er beholdt. Her har ControlNet
tydelig mer fotopreg.

**Fra lufta (`film.fugleperspektiv`, `viser.fugl`).** På nært hold har ControlNet mer troverdig
berg, lyng og trær. I helbildet har `nano_banana_3` varmere lys og mer kontrast, beholder
slagskyggene, og bytter de plastgrønne flatene i renderingen med gress. ControlNet-bildene er
flatere og gråere, med svakere skygger. Hvilket av dem som ligner et foto, kommer an på hvor
stort bildet vises.
I `viser.fugl` gjorde `nano_banana_3` terrassen og plata hvite. ControlNet beholdt dem grå.

**Forskjellen mellom innstillingene.** `x50f` og `x65f` gjør glatt berg blokkete. I skjæringen
under terrassen ligner resultatet en tørrmur. `g65` gir glattere berg med skrå sprekker og holder
bedre på skyggene. `g80` endrer mer, og skyggen på venstre del av skjæringen blir svakere.
`g65` er innstillingen som er brukt i sammenligningsarkene.

**Låste trær.** Bildene med låste trær (`t`) består kontrollen med god margin, men trærne ser
dataskapte ut mot ommalt bakke, og berget ligner steinrøys i 1920 x 1080. De er svakere enn
4K-bildene.

**Det ingen av metodene løser.** Hus, murer og nabobygg limes inn fra renderingen og ser rendret
ut. Nabobyggene er enkle hvite volumer. Dagens stillbilder har et fotopreg ingen av bildene her når, og
en del av det kommer av at landskapet der er diktet fritt.

Sammenligningsark, alle merket «Illustrasjon» og under 400 kB:

- `docs/3d-geitevikja/kontroll/faseD-controlnet-fra-sjosiden.jpg` («KI-stillbildet i dag | Cycles | nano_banana_3 | ControlNet»)
- `docs/3d-geitevikja/kontroll/faseD-controlnet-fugleperspektiv.jpg` (samme fire ruter, morgenlys)
- `docs/3d-geitevikja/kontroll/faseD-controlnet-viser-fugl.jpg` («Cycles | nano_banana_3 | ControlNet». Det finnes ikke noe stillbilde fra dette kameraet)
- `docs/3d-geitevikja/kontroll/faseD-controlnet-utsnitt.jpg` (utsnitt i full størrelse: forgrunnen i `film.fra-sjosiden` og berget i `film.fugleperspektiv`)
- `docs/3d-geitevikja/kontroll/faseD-controlnet-traer.jpg` (trærne: Cycles, `nano_banana_3`, låst til renderingen, malt om i 4K)
- `docs/3d-geitevikja/kontroll/faseD-controlnet-fjernt-terreng.jpg` (funnet under)

`nano_banana_3`-ruten er kjøring `nb3-b`, ControlNet-ruten er `g65`. Begge er godkjent av
kontrollen på alle tre kameraene.

## Funn: fjernt terreng ble til vann, og kontrollen så det ikke

Øverst i `viser.fugl` ligger terreng mer enn 250 m unna. Det dekker 3,2 % av bildet. I scenen er
det land: kameraet har ingen sjø i klassekartet, og flatenormalene der varierer slik et terreng
gjør.

- `nano_banana_3` malte lyst vann der i begge kjøringene. Lysheten gikk fra 39,7 til rundt 56,
  og fargeendringen i feltet er 22,5 og 22,3 (dE). Begge bildene ble godkjent.
- ControlNet i 4K holdt fargen (dE 4,0 til 6,5, fordi flis styrer den), men overflaten leses som
  vann: grå sjø med skjær (`x65f`), mørke striper (`x65f-s2`, `x50f-s2`) eller en mørk vannflate
  (`g65`). `g80` har dE 9,8, og `t80f` 19,6. Alle ble godkjent.

Kontrollen fanger det ikke av tre grunner. «Blått på land» krever en tydelig blå farge, og grått
eller hvitt vann er ikke blått. Grovstruktur og bergkart måles over hele terrenget, der 3,2 % veier
lite. Og omrisset av feltet er uendret.

For ControlNet er årsaken trolig en feil i ledeteksten: den for `viser.fugl` nevner «calm sea»,
og «calm flat empty sea» i `g65` og `g80`, selv om kameraet ikke ser sjø. En ledetekst uten sjø
er ikke prøvd. For `nano_banana_3` sier P7 uttrykkelig at det ikke skal legges vann der
renderingen viser land. Modellen gjorde det likevel.

Følgen er den samme som i fase C: et godkjent bilde er ikke et kontrollert bilde før noen har
sett på det. En måling av fargeendring i terreng bortenfor en gitt avstand ville tatt begge
tilfellene. Den er ikke lagt inn, fordi kontrollen skulle stå uendret i denne oppgaven.

Ark: `docs/3d-geitevikja/kontroll/faseD-controlnet-fjernt-terreng.jpg`.

## Tid og kreditter

Én L40S (46 GB), 71 kreditter per time, avregnet per sekund. `auto_pause_minutes` var 5 i alle
leiene. Hver leie ble stoppet med `gpu_rental_stop` straks kjøringen var ferdig.

| Leie | Tid (UTC, 13. desember) | Varighet | Innhold | Kreditter |
| --- | --- | --- | --- | --- |
| 1 | 08.06 til 08.20 | 841 s | Oppsett, nedlasting av modeller, rendering og kart (409 s), runde 1 (36 bilder) | 16,60 |
| 2 | 08.37 til 08.51 | 829 s | Runde 2 (27 bilder). Oppsett 216 s | 16,34 |
| 3 | 08.56 til 09.38 | 2516 s | Runde 3 (18 bilder). Oppsett 1501 s | 49,61 |
| `nano_banana_3` | | | 6 bilder i 2K, 0,75 kreditter per bilde | 4,50 |
| **Sum** | | | | **87,05** |

Rammen var 120 kreditter. Etter siste leie viste `gpu_my` ingen leier som går.

Målte tider på L40S:

| Hva | Tid |
| --- | --- |
| Rendering i 1920 x 1080, full kvalitet, OptiX | rundt 65 s per bilde |
| Hjelpekart i 3840 x 2160 | 55 til 75 s per kart |
| Bildemodell i 1920 x 1080 | 6 til 9 s per bilde |
| Bildemodell i 3840 x 2160, styrke 0,50 / 0,65 / 0,80 | 29 / 35 / 43 s per bilde, 15,4 GB minne |
| Runde 3 samlet, med lasting av modellene | 886 s for 18 bilder, rundt 49 s per bilde |

Pris per bilde: `nano_banana_3` koster 0,75 kreditter. Et ControlNet-bilde i 4K koster 0,6 til 1,0
kreditter i maskintid. I tillegg kommer oppstarten av hver leie.

Oppstarten er den usikre posten. Blender og Python-miljøet ligger på `/workspace` som tusenvis av
små filer, og de leses over nett første gang i hver leie. Det tok 216 s i leie 2 og 1501 s i
leie 3, med samme innhold. I leie 3 gikk rundt 30 av 49,61 kreditter til å vente på dette. Store
filer gikk fort (890 MB/s), så det er antallet filer som koster. Et miljø pakket som én fil og
pakket ut på maskinens egen disk ville trolig fjernet ventetiden. Det er ikke prøvd.

## Vurdering

**Slår ControlNet `nano_banana_3` på fotopreg?** Ja på overflatene, og tydelig sett fra bakken.
Lyng, berg og trær blir malt om og ser fotografert ut, der `nano_banana_3` stort sett leverer
renderingen tilbake. Fra lufta er svaret blandet: ControlNet vinner på nært hold og taper på lys
og skygger i helbildet. Ingen av dem når dagens stillbilder.

**Slår ControlNet `nano_banana_3` på kontrollen?** Med oppskriften, ja i antall: 27 av 27 i 4K og
15 av 15 med låste trær, mot 5 av 6. Uten oppskriften, nei: 0 av 39 i 1920 x 1080. Tallene bak
godkjenningen går den andre veien. `nano_banana_3` har trekantene på 0,0 px og grovstruktur 0,89
til 0,96. ControlNet i 4K har trekantene på 1,0 px i 26 av 27 bilder, som er akkurat kravet, og
grovstruktur 0,61 til 0,86. ControlNet endrer mer og består med mindre margin. Seks kjøringer med
`nano_banana_3` er også for få til å si noe sikkert om andelen.

Det som holder:

- Styring med kart fra scenen virker. Uten ControlNet (`i50`) flyttet terrengsilhuett, strandlinje
  og nabobygg seg, med 6 til 10 brudd per bilde. Med ControlNet står terreng og strandlinje
  innenfor 0,5 px. Nabobyggene limes inn fra renderingen.
- Geometriske kanter fra hjelpekartet er nok. Kantkartet har ingen streker inne i lyng og berg,
  så modellen maler overflatene fritt uten å flytte omrissene.
- Kontrollen fant ingen nye gjenstander mot himmelen i noen av de 78 bildene med ControlNet. Det
  var den feilen som felte `nano_banana_3` i fase C og én gang her.
- Rørledningen kan gjentas: scenen pakkes, kartene rendres på leid maskin, jobblisten kjøres, og
  kontrollen er den samme som før.

Det som ikke holder, eller ikke er vist:

- Marginen mot kontrollen er liten. En strengere terskel, en annen scene eller et kamera med
  flere trær mot himmelen kan gi forkastede bilder.
- Godkjent er ikke det samme som riktig. Fjernt terreng ble til vann i begge metodene.
- Lyset blir flatere. ControlNet-bildene mangler noe av varmen og skyggene `nano_banana_3`
  beholder fra renderingen.
- Hus og nabobygg blir ikke bedre, fordi de limes inn. Det er scenens ansvar, som i fase C.
- Prisen er ikke lavere. Per bilde er de to metodene omtrent like, og leien har en oppstart som
  kostet 4 til 30 kreditter per gang.
- Tre kameraer, tre frø og en scene under arbeid er et lite grunnlag.

Anbefaling:

1. For stillbilder sett fra bakken: bruk ControlNet med `g65` (4K, forminsket, flis 0,7), to til
   tre frø per kamera, og ta bare godkjente bilder.
2. For bilder fra lufta: lag begge, og velg per bilde. Rett ledeteksten for `viser.fugl` først,
   slik at den ikke nevner sjø.
3. Se på hvert bilde og på kontrollbildet før det tas i bruk. Se særlig på fjernt terreng, på
   berget inntil murer og på skyggene.
4. Legg en måling av fjernt terreng inn i kontrollen i en egen oppgave, og kjør de godkjente
   bildene herfra gjennom den.
5. Legg innsatsen i scenen for det bildemodellen ikke skal røre: husenes materialer og
   nabobyggene. Mye av avstanden til dagens stillbilder ligger der.

Ingen bilder herfra er lagt på nettsiden. Det er eierens avgjørelse.

## Ikke prøvd

- FLUX.1 [dev] og Stable Diffusion 3.5 med ControlNet. De er utelatt på grunn av lisensen.
- Z-Image-Turbo og Qwen-Image med ControlNet (Apache 2.0). Nyere modeller som kan gi mer fotopreg.
- Én ControlNet-modell per kart (`modus: multi`) i stedet for union-modellen.
- IP-Adapter med ekte fotografier fra stedet som stilbilde. Den ene prøven (`u65ip`) brukte dagens
  stillbilde, i 1920 x 1080, og ble forkastet som resten av runde 1.
- En ledetekst for `viser.fugl` uten sjø.
- En kombinasjon av de to metodene, for eksempel lyset fra `nano_banana_3` og overflatene fra
  ControlNet.
- Normalkartet i 4K. Det er prøvd i én innstilling i 1920 x 1080 (`u65n`).
- Flere kameraer, 360-bilder og bilder til film. Sammenheng fra bilde til bilde i en film er ikke
  undersøkt, og hvert bilde males for seg.
- Om samme frø gir samme bilde i en ny leie.
- Et miljø pakket som én fil, mot den lange oppstarten.
- En måling av fjernt terreng i kontrollen. Kontrollen skulle stå uendret.

## Funn underveis

- `tools/gpu/pakk_scene.py` melder «scenen er ikke selvstendig» for den kanoniske scenen, på grunn
  av 86 svake bibliotekreferanser til `mcty-traer.blend`. Den pakkede filen har ingen biblioteker
  og ingen upakkede bilder, og den rendret riktig på leid maskin. Meldingen er en falsk alarm.
- `render_scene.py` henter inn moduler som trenger trimesh, shapely og matplotlib i Blenders
  Python. `boks_oppsett_cn.sh` installerer dem og prøver importen før noe rendres.
- `gpu_rental_exec` må svare innen rundt ett minutt. Kjeden startes derfor løsrevet, skriver
  `FERDIG` når den er i mål, og følges med korte kall.
- Runde 1 ga nakne bjørker og brunt gress, fordi ledeteksten ikke sa hvilken årstid det var. Fra
  runde 2 står «June» i ledeteksten og «autumn, winter, bare trees» i den negative.
- `huggingface.co` nås ikke fra utviklingsmaskinen. Lisensene er derfor lest på leid maskin, av
  `hent_modeller.py`, rett før nedlasting.

## Filer

| Hva | Sted |
| --- | --- |
| Verktøy og oppskrift | `docs/3d-geitevikja/tools/controlnet/` |
| Jobblister med ledetekster | `docs/3d-geitevikja/tools/controlnet/jobber-runde1.json` til `-runde3.json` |
| Lisenser slik de ble lest | `docs/3d-geitevikja/tools/controlnet/lisenser-kjoring.json` |
| Måltall, alle 96 kontroller | `docs/3d-geitevikja/kontroll/faseD-controlnet-maaltall.md` |
| Sammenligninger | `docs/3d-geitevikja/kontroll/faseD-controlnet-*.jpg` |

Renderinger, hjelpekart og bildene i full størrelse ligger utenfor git. Miljøet, modellene,
kartene og alle 81 bildene ligger igjen på `/workspace/mcty-cn/` hos Higgsfield og kan brukes av
neste leie. Slett mappen når arbeidet er avsluttet.
