# Fase C: KI-bearbeiding av Cycles-renderinger, med målt kontroll

Status: metoden er utviklet, målt og dokumentert. Den er prøvd på tre kameraer og et 360-bilde
i testscenen fra fase B, og på ett kamera i den kanoniske scenen slik den så ut 12. desember.
Ingen bilder på nettsiden er byttet. Alle bilder herfra er illustrasjoner og skal merkes
«Illustrasjon» der de vises.

Verktøyene ligger i `docs/3d-geitevikja/tools/ki/` (bruk: `README.md` der). Alle måltall ligger i
`docs/3d-geitevikja/kontroll/faseC-ki-maaltall.md`.

## Kort

- Stillbildene i `assets/3d/stills/` har fotopreg, men landskapet er diktet. Nabobyggene mangler,
  trærne mangler, og berget har en annen form enn det målte. Kontrollen bekrefter det med tall:
  det gamle stillbildet fra sjøsiden får 13 brudd mot den målte scenen.
- Cycles-renderingene av den målte scenen har alt på rett sted, men ser dataskapte ut.
- Metoden her lar en bildemodell bearbeide Cycles-renderingen, limer husene og murene inn igjen
  fra renderingen, og måler mot hjelpekart fra samme kamera at terreng, nabobygg, trær og
  strandlinje står der de sto. Bilder som flytter noe forkastes automatisk.
- I testscenen ga `nano_banana_3` med ledeteksten P4 bedre forhold mellom fotopreg og geometri
  enn de andre modellene: 6 av 7 kjøringer på tre kameraer ble godkjent. `seedream_5_5` gir mer
  fotopreg, men 4 av 7 ble godkjent. `nano_banana_pro`: 2 av 5. Ingen modell er til å stole på
  uten kontrollen.
- I den kanoniske scenen (ett kamera, åtte kjøringer) ble 4 godkjent. Der kom tre nye funn:
  pipe og ventil satt på nabotak, nabobygg som skiftet farge, og en skjæring som ble til
  betongmur. Det første stoppes nå av kontrollen, det andre av at nabobyggene låses, det tredje
  av en setning i ledeteksten (P7).
- Bearbeidingen lukker en del av gapet, ikke hele. Bakke, berg, trær, himmel og lys blir
  troverdige. Det som skal stå urørt (husene, og nabobyggene i den kanoniske scenen) blir ikke
  bedre av KI. Den delen av gapet må lukkes i scenen.
- 360-bilder går, med `nano_banana_3`, uten oppgitt bildeformat og med hele panoramaet i én
  kjøring. Flere bilder fra samme sted må klippes fra det ene panoramaet. Se eget avsnitt.

## Metoden

1. **Rendering og hjelpekart.** `hjelpekart.py` rendrer bildet og, fra samme kamera, klasse per
   piksel (himmel, hus, mur, nabobygg, tre, tue, terreng, plata, sjø), løpenummer per tre, stamme
   eller krone, dybde og normaler. Kartene er fasiten i kontrollen og maskene i låsingen.
2. **Bearbeiding.** Renderingen sendes til en bildemodell med en ledetekst som sier hva som er
   låst og hva som er fritt. Modellene hos Higgsfield har ingen styrkeparameter og ingen
   strukturkontroll (se under), så «lav styrke» oppnås med ordlyden og med valg av modell.
   Flere kjøringer per kamera, fordi samme oppsett gir ulikt resultat fra gang til gang.
3. **Registrering.** Modellene gir bildet tilbake i annen oppløsning (2720 x 1530 eller
   2752 x 1536 for 1600 x 900 inn) og ofte forskjøvet 0,2 til 4 piksler. Forskyvning og
   målestokk per akse måles og rettes før noe annet.
4. **Kontroll.** `kontroll.py` måler grenser, enkeltobjekter og flater mot hjelpekartet.
   Forkastede bilder brukes ikke.
5. **Låsing.** Husene og murene limes inn fra renderingen med myk maske fra hjelpekartet. I den
   kanoniske scenen limes også nabobyggene inn (`--las hus,nabobygg`). Det
   innlimte får halvparten av tonekurven KI-en la på resten av bildet, så husene ikke står
   igjen med et annet lys enn omgivelsene. Det er én kurve for hele bildet, ikke nytt innhold.
6. **Sammenligning.** `sammenlign.py` lager ark til `docs/3d-geitevikja/kontroll/`.

## Hva som er låst, kontrollert og fritt

Inndelingen følger tabellen «Hva som er målt, og hva som er illustrasjon» i `FASE-C-scene.md`.

| Del | Kilde | Behandling |
| --- | --- | --- |
| Hus og murer | Tegningene | Låst. Limes alltid inn fra renderingen |
| Nabobygg | Kartverkets laserdata | Kontrollert: omrisset måles per bygg, og ett flyttet bygg forkaster bildet. I den kanoniske scenen også låst |
| Trær: plass, høyde, kronebredde | `data/traer.json` | Kontrollert. Omrisset måles per tre |
| Terrengets silhuett, strandlinje, horisont | Kartverkets høydedata | Kontrollert. Grensene måles punkt for punkt |
| Skillet mellom berg og vegetasjon | Terrengoppskriften | Kontrollert grovt (bergkart, grovstruktur) |
| Bunnvegetasjon, tuer, overflaten på berg, bark og løv | Illustrasjon i scenen | Fritt. Det er dette KI-en skal gjøre troverdig |
| Himmel og fjern dis | Illustrasjon | Fritt, innenfor samme horisontlinje |

**Bør nabobygg og trestammer også limes inn?** Begge deler er prøvd (`--las hus,nabobygg,stamme`).

- Trestammer: nei. Innlimte stammer beholder det dataskapte preget midt i et bilde som ellers
  har fått fotopreg, og skjøten mot bearbeidet krone og bakke blir synlig. Kontrollen gjør
  samme jobb uten skjøt: plass og omriss måles per tre.
- Nabobygg i testscenen: nei. De er kasser uten farge og detaljer, og blir ikke riktigere av å
  limes inn.
- Nabobygg i den kanoniske scenen: ja. Der har de målt form, farge, kledning og vinduer, og
  KI-en holdt seg ikke til det. I 3 av 8 kjøringer satte den pipe eller ventil på et tak, og i
  2 av 8 fikk byggene en annen farge (fargeendring 8,2 dE, mot 1,5 til 4,4 i de andre). Omrisset
  sto stille alle gangene unntatt én, så grensemålingene alene stopper ikke dette. Innlimte
  nabobygg ser mer dataskapte ut enn omgivelsene, men de er riktige.

## Modeller hos Higgsfield

Undersøkt med `models_explore`, `apps_search` og GPU-listen.

| Modell | Hva den er | Resultat |
| --- | --- | --- |
| `nano_banana_3` | Redigering med referansebilde | Tro mot geometrien. Anbefalt |
| `nano_banana_pro` (kjøres som `nano_banana_2`) | Redigering | Mer fritt, flytter oftere strandlinje og små bygg |
| `seedream_5_5` | Redigering | Mer fotopreg enn de andre. Flytter strandlinjen i 3 av 7 kjøringer, legger sjø i fjern bakgrunn |
| `gpt_image_2_6` | Redigering | Tegner bildet på nytt. Nabobygg flyttes. Forkastet begge ganger |
| `flux_kontext`, `flux_3_1` | Redigering | `flux_kontext` gir 1392 x 752 ut og 18 px forskyvning. `flux_3_1` flytter nabobygg og trær (4 brudd). Forkastet |
| `nano_banana_2_1`, `seedream_v4_5` | Eldre redigering | Forkastet (2 og 14 brudd) |
| `topaz_image_generative`, Redefine | Oppskalering med «creativity» 1 til 6 | Holder geometrien til og med 4, men endrer nesten ingenting (fargeendring 0,2 til 1,2 dE). På 5 og 6 begynner kantene å flytte seg, og fargeendringen er fortsatt bare 1 til 2,5 dE |
| Topaz, CGI-variant | Oppskalering | Gir bildet uendret tilbake |

**Strukturkontroll finnes ikke som ferdig tjeneste.** Ingen av bildemodellene tar dybdekart,
normaler eller kantkart som styring, og det finnes ingen «relight»-modell for stillbilder.
Dybdekartet er prøvd som bilde nummer to med forklaring i ledeteksten (P3): `seedream_5_5` ble
dårligere (forkastet), `nano_banana_pro` ble mer tro mot renderingen, men ikke bedre enn
`nano_banana_3` uten dybdekart.

**Egen ControlNet på leid GPU** er mulig hos Higgsfield (for eksempel L40S til 71 kreditter i
timen) og ville gitt ekte dybde- og kantstyring med innstillbar styrke. Det er ikke gjort:
leie koster per time til maskinen stoppes, og det krever at eieren godkjenner timeprisen.
Det er det naturlige neste forsøket hvis resultatet her ikke holder.

## Ledetekster

Alle står i `tools/ki/ledetekster/`, på engelsk.

| Fil | Innhold | Resultat |
| --- | --- | --- |
| `p1-streng.txt` | Alt er låst, bare materialer og lys skal bli fotografiske | Godkjent med `nano_banana_3` og `nano_banana_pro`. Omgivelsene får mindre fotopreg enn med P4 |
| `p2-kort.txt` | To setninger | Upålitelig. `nano_banana_pro` gjorde nabobygg om til berg (7 brudd), `seedream_5_5` ble godkjent |
| `p3-dybde.txt` | P1 med dybdekartet som bilde 2 | Se over |
| `p4-last-og-fritt.txt` | Egen liste over hva som er låst, og egen over hva som er fritt og skal forbedres. Sier at nabobyggene er enkle volumer som skal stå som de er, og at det ikke skal legges vann der renderingen viser land | Anbefalt |
| `p5-panorama.txt` | P4 for 360-bilder: behold projeksjonen, kantene skal møtes | Anbefalt for 360 |
| `p6-referansebilde.txt` | P4 med et ferdig nabobilde som referanse for farge og preg | Hjalp ikke. Se «Flere bilder fra samme sted» |
| `p7-kanonisk.txt` | P4 for den kanoniske scenen: nabobyggene er eksisterende hus som skal beholde farge, kledning og vinduer, berget er for lyst og glatt i renderingen, og de bratte flatene under terrassene er sprengt berg, ikke mur | Anbefalt for den kanoniske scenen, sammen med låste nabobygg |

Det som virket: å skille tydelig mellom låst og fritt, å forklare hva kassene er, å nevne
bunnvegetasjonen som det som skal byttes, og å forby vann på land. Korte ledetekster og
generelle ord som «make photorealistic» ga fri diktning. En flate som kan leses på to måter må
navngis: skjæringen under terrassen ble betongmur i én kjøring før ledeteksten sa at den er berg,
og i ingen av tre etterpå. Påbudet om å beholde nabobyggenes farge og detaljer ble derimot ikke
fulgt hver gang.

## Kontrollen

Alt måles i renderingens piksler (1600 x 900), etter at KI-bildet er lagt oppå renderingen.

| Måling | Grense for godkjenning |
| --- | --- |
| Forskyvning, målestokk og rest etter retting | 20 px, 3 %, 1,0 px |
| Grenser: median forskyvning | 1,0 px |
| Grenser: andel punkter flyttet over 2 px eller uten kant | himmel mot nabobygg 10 %, himmel mot terreng 15 %, nabobygg mot terreng, strandlinje og himmel mot sjø 20 %, himmel mot tre 25 %, tre mot bakgrunn og stamme 35 % |
| Nabobygg, per bygg | ingen flyttet over 2 px, ingen uten omriss |
| Trær, per tre | høyst 10 % flyttet over 2 px, høyst 10 % uten omriss |
| Grovstruktur (korrelasjon) | terreng 0,35, nabobygg 0,30, tre 0,30 |
| Bergkart (overlapp) | 0,35 |
| Blått på land | høyst 2 prosentpoeng økning |
| Nytt mot himmelen | ingen mørke gjenstander over 20 px som står mot himmelen i KI-bildet og ikke i renderingen (over 14 L mørkere enn himmelen rundt, og lenger fra trekroner enn 2 % av bildebredden) |
| Farge på nabobygg | ikke brudd. Over 6 dE gir merknad om å låse nabobyggene |

Grensene for trekroner er romsligere enn for bygg fordi en krone er frynsete og KI-en tegner
løvet på nytt. For trær er det objektmålet (plass og omriss per tre) som er strengt.

Målingen «nytt mot himmelen» kom til etter prøven i den kanoniske scenen. Grensemålingene ser
om en kant er flyttet, ikke om noe nytt er satt oppå den: en pipe på et nabotak er 10 til 20
piksler og endrer under 5 % av grensepunktene. Målingen endret ingen dom i testscenen (alle
godkjente bilder der har null funn).

### Kalibrering

Kontrollen er prøvd på åtte bilder der svaret er kjent. Alle åtte ble dømt riktig.

| Prøvebilde | Skal bli | Ble | Tall |
| --- | --- | --- | --- |
| Renderingen selv | godkjent | godkjent | alt 0 |
| Fargegradert, støy, skalert til 2752 x 1536 | godkjent | godkjent | forskyvning 0,06 px, grovstruktur 0,999 |
| Fargegradert, skalert 1,2 og 0,6 %, flyttet (5, -3) px | godkjent | godkjent | fant 14,6 px forskyvning, rest 0,15 px |
| Lokal fortegning på 5 px | forkastet | forkastet, 10 brudd | himmel mot terreng 3,5 px og 69 %, 7 av 14 trær og 3 av 5 nabobygg flyttet |
| Ett nabobygg flyttet 6 px | forkastet | forkastet, 1 brudd | 1 av 5 nabobygg flyttet |
| Tre trær fjernet | forkastet | forkastet, 3 brudd | himmel mot tre 78 %, 3 av 14 trær uten omriss |
| En pipe på 10 x 16 px malt på et nabotak | forkastet | forkastet, 1 brudd | nytt mot himmelen: 1 gjenstand, 147 px. Alle grenser og objekter innenfor |
| Dagens KI-stillbilde mot renderingen | forkastet | forkastet, 13 brudd | himmel mot nabobygg 9,5 px og 100 %, 7 av 14 trær uten omriss, grovstruktur 0,11 |

### Hva kontrollen ikke ser

Den måler plass og omriss. Den måler ikke om en flate har riktig innhold innenfor omrisset.
Eksempel fra testen: den fjerne åsen til venstre i bildet fra sjøsiden ble hos `seedream_5_5` og
`nano_banana_pro` til fjell bak en fjordarm, med samme horisontlinje. Det gikk gjennom, fordi
økningen i blått var under grensen.

Fra den kanoniske scenen, alle i bilder som kontrollen godkjente eller ville godkjent uten den
nye målingen:

- Materialet på en flate. Skjæringen under terrassen er terreng i hjelpekartet. I én kjøring
  ble den til forskalt betongmur med samme omriss.
- Fargen på nabobygg. Den gir merknad, ikke brudd.
- Nye gjenstander som står mot terreng i stedet for mot himmel. I én kjøring kom det en liten
  lys gjenstand ved grunnmuren på et nabobygg, og `nano_banana_pro` la en bergknaus foran
  skjæringen. Ingen av delene ble fanget.
- Kroneformen på et tre innenfor sonen rundt kronen. Furua på toppen fikk bredere krone i flere
  kjøringer. Grensen himmel mot tre viste 6 til 17 % flyttede punkter, under grensen på 25 %.

Slikt må ses med øynene. Derfor skrives `-kontroll.jpg` for hvert bilde, og derfor står det i
README at bildet skal ses på før bruk.

## Resultater i testscenen

Testscenen fra fase B (`tools/bibliotek/testscene.py`): husene, tomteterrenget, 14 til 72 trær
i bildet, nabobygg som kasser. Tall for de tre bildene som er brukt i sammenligningene, alle
med `nano_banana_3` og P4:

| Kamera | Forskjøvet, rest | Grenser, størst avvik | Trær flyttet / borte / målt | Nabobygg | Grovstruktur | Bergkart |
| --- | --- | --- | --- | --- | --- | --- |
| fra-sjosiden | 0,21 px, 0,14 px | 0,0 px, 2 % (stamme) | 0 / 0 / 14 | 0 / 0 / 5 | 0,94 | 0,80 |
| fra-vika | 0,30 px, 0,09 px | 0,0 px, 4 % (stamme, strandlinje) | 0 / 0 / 72 | 0 / 0 / 11 | 0,91 | 0,92 |
| fugleperspektiv | 0,26 px, 0,09 px | 0,5 px, 5 % (strandlinje) | 0 / 0 / 59 | 0 / 0 / 12 | 0,97 | 0,94 |

Godkjent av kjørt, ledetekst P4, alle tre kameraer:

| Modell | Godkjent | Hva som felte de andre |
| --- | --- | --- |
| `nano_banana_3` | 6 av 7 | ett nabobygg flyttet 2 px (fra-sjosiden) |
| `seedream_5_5` | 4 av 7 | strandlinjen flyttet 2,5 til 4 px (fra-vika, begge), 25 % av strandlinjen (fugleperspektiv) |
| `nano_banana_pro` | 2 av 5 | strandlinjen (fra-vika, fugleperspektiv), 12 trær og 7 nabobygg uten omriss (fugleperspektiv) |

På fra-sjosiden er 27 varianter målt i alt (modell, ledetekst, oppløsning): 15 godkjent, 12
forkastet. 4K-utgaver (`"resolution":"4k"`, 5440 x 3060 fra `nano_banana_3`) holdt geometrien like
godt som 2K i testscenen.

Sammenligninger, «KI-stillbildet i dag | Cycles | Cycles + KI»:

- `docs/3d-geitevikja/kontroll/faseC-ki-fra-sjosiden.jpg`
- `docs/3d-geitevikja/kontroll/faseC-ki-fra-vika.jpg`
- `docs/3d-geitevikja/kontroll/faseC-ki-fugleperspektiv.jpg`
- `docs/3d-geitevikja/kontroll/faseC-ki-varianter-fra-sjosiden.jpg` (tre modeller side om side)
- `docs/3d-geitevikja/kontroll/faseC-ki-kontroll.jpg` (kontrollbildet for et godkjent og et forkastet bilde)

## Resultater i den kanoniske scenen

Scenen er `/home/user/mcty-ressurser/scene/geitevikja.blend` slik hovedscene-agenten hadde bygget
den 12. desember kl. 22.15. Den er under arbeid, så dette er et øyeblikksbilde. Ett kamera er
prøvd: fra-sjosiden, rendret med scenens eget `render_scene.py` i kvaliteten «middels»
(96 stråler, 1600 x 900, 713 sekunder under renderlåsen). Hjelpekartene er laget fra samme
øyeblikksbilde med `hjelpekart.py --render-modul`, med klasser etter samling. I bildet er
17 trær og 8 nabobygg store nok til å måles enkeltvis.

Åtte kjøringer. De fem første brukte en første utgave av P7, uten setningen om skjæringen.

| Nr | Modell | Ledetekst | Dom | Sett på bildet |
| --- | --- | --- | --- | --- |
| 80 | `nano_banana_3`, 2K | P7, første utgave | godkjent | skjæringen er berg |
| 81 | `nano_banana_3`, 2K | P7, første utgave | forkastet: 2 nye gjenstander mot himmelen | pipe og ventil på nabotak, skjæringen ble betongmur |
| 82 | `nano_banana_3`, 4K | P7, første utgave | forkastet: ett nabobygg flyttet 2,3 px | nabobygg skiftet farge (8,2 dE) |
| 83 | `seedream_5_5` | P7, første utgave | godkjent | nabobygg mørkere |
| 84 | `nano_banana_pro` | P7, første utgave | godkjent | ny bergknaus foran skjæringen |
| 85 | `nano_banana_3`, 2K | P7 | godkjent | nabobygg skiftet farge (8,2 dE). Brukt i sammenligningen, med nabobygg låst |
| 86 | `nano_banana_3`, 2K | P7 | forkastet: 2 nye gjenstander mot himmelen | pipe og ventil på nabotak |
| 87 | `nano_banana_3`, 4K | P7 | forkastet: 2 nye gjenstander mot himmelen | rør og ventil på nabotak, ett tre flyttet |

Tall for nr. 85: forskjøvet 0,31 px, rest 0,20 px. Grenser: median 0,0 til 0,5 px, størst andel
flyttede punkter 12 % (nabobygg mot terreng) og 8 % (himmel mot tre). Trær 0 flyttet, 0 borte,
17 målt (største forskyvning 1,2 px). Nabobygg 0 / 0 / 8 (største 0,4 px). Grovstruktur 0,90,
bergkart 0,72, null nye gjenstander mot himmelen.

Tre funn som ikke kom fram i testscenen:

1. **Pipe og ventil på nabotak** i 3 av 6 kjøringer med `nano_banana_3`. Alle grenser og objekter
   var innenfor tersklene. Kontrollen har derfor fått målingen «nytt mot himmelen», som forkaster
   disse tre.
2. **Nabobygg skiftet farge** i 2 av 8, fra grågrønt og beige mot gult. Ledeteksten sa at fargen
   skulle stå. Løsningen er å låse nabobyggene, slik at de er renderingens egne piksler.
3. **Skjæringen under terrassen ble betongmur** i 1 av 5 kjøringer med første utgave av
   ledeteksten (1 av 3 med `nano_banana_3`). Flaten er terreng i scenen og har samme omriss etterpå, så ingen måling slår ut.
   Med setningen om at flaten er sprengt berg ble den berg i 3 av 3 kjøringer. Hvis det skal stå en mur
   der, må den modelleres i scenen. Da får den klassen mur og låses.

Tallene er små. Åtte kjøringer av ett kamera sier at feilene finnes og hvordan de ser ut, ikke
hvor ofte de kommer.

Hva KI-en endret her, sett på nr. 85:

- Berget går fra nesten hvitt og glatt til grått, forvitret berg med sprekker, på samme sted.
- Himmelen har fått tynne skyer, og de fjerne åsene dis og bergstruktur innenfor samme linje.
- Løvet på trærne er tegnet på nytt. Furua på toppen har fått bredere krone enn i renderingen.
- Bunnvegetasjonen er lite endret. Scenens egen bunnvegetasjon ligger allerede nær.
- Husene, murene og nabobyggene er renderingens egne piksler.

Avstanden mellom Cycles og KI-utgaven er mindre her enn i testscenen, fordi renderingen selv
er kommet lenger. Det KI-en tilfører er i hovedsak berget, himmelen, disen og løvet.

Sammenligninger:

- `docs/3d-geitevikja/kontroll/faseC-ki-kanon-fra-sjosiden.jpg` («KI-stillbildet i dag | Cycles | Cycles + KI»)
- `docs/3d-geitevikja/kontroll/faseC-ki-kanon-varianter.jpg` (de tre funnene, og med og uten låste nabobygg)

## Hva KI-en endret i testscenen

Sett på de godkjente bildene, ikke bare på tallene.

Endret, og ment å endres:

- Bunnvegetasjonen. Fargen går fra jevn grønn til lyng, strå og mose. Hos `nano_banana_3` står
  tuene i hovedsak der de sto (grovstruktur 0,91 til 0,97). Hos `seedream_5_5` og
  `nano_banana_pro` er flekkene av berg og vegetasjon fordelt friere (0,58 til 0,90).
- Berget: sprekker, lav og fargevariasjon.
- Trærne: bark og løv er tegnet på nytt innenfor samme omriss.
- Lyset: lysere skygger og varmere sol. Skyggene ligger der de lå.
- Vannet: krusninger og speiling.

Endret uten at det var bedt om:

- Himmelen har fått tynne skyer som ikke er i renderingen. Ledeteksten åpner for det.
- Fjern bakgrunn er gjort om til disige åser, og hos to av modellene til sjø og fjell, innenfor
  samme horisontlinje. I testscenen er den fjerne åsen en enkel flate. I den kanoniske scenen
  er fjernterrenget og sjøen målt, og sjøen har egen klasse i kontrollen.
- Nabobyggene er malt lysere. De står som enkle volumer, slik ledeteksten sier.
- Fargetonen i hele bildet er endret (4 til 13 dE i middel på terrenget).

Ikke endret i de godkjente bildene: plassen til noe tre, noe nabobygg, terrengets silhuett,
strandlinjen. Husene og murene er renderingens egne piksler, med tonekurve.

## 360-bilder

Prøvd på ett panorama fra testscenen: 2048 x 1024, likesidet projeksjon, fra terrassen på øvre
hus. Ti varianter er målt mot panoramaets eget hjelpekart, 5 godkjent og 5 forkastet.

| Variant | Ut | Dom |
| --- | --- | --- |
| `nano_banana_3`, uten `aspect_ratio` | 2880 x 1440 | godkjent (forskjøvet 0,26 px, 1 av 40 trær flyttet, grovstruktur 0,93, bergkart 0,94) |
| Samme, ny kjøring | 2880 x 1440 | godkjent (0 av 40 trær flyttet, grovstruktur 0,89) |
| Samme, 4K | 5760 x 2880 | godkjent (grovstruktur 0,91) |
| Samme, panoramaet rullet 180 grader før bearbeiding og rullet tilbake etterpå | 2880 x 1440 | godkjent (grovstruktur 0,92) |
| De to blandet med `pano.py bland` | 2048 x 1024 | godkjent (grovstruktur 0,93) |
| `nano_banana_3` med `aspect_ratio` «2:1» (to forsøk, ett av dem rullet) | 16:9 | forkastet, 10 brudd, 24 px forskyvning |
| `seedream_5_5`, med og uten `aspect_ratio` | 16:9 og 4:3 | forkastet, 10 og 9 brudd |
| `nano_banana_pro` | 16:9 | forkastet, 10 brudd, nedre hus fjernet |

**Bildeformatet avgjør.** «2:1» er ikke et gyldig valg hos Higgsfield og gjøres stille om til
16:9. Da tegner modellen panoramaet på nytt i et annet utsnitt. Bare `nano_banana_3` beholder
formatet på bildet som sendes inn når `aspect_ratio` utelates.

**Sømmen ved 0/360.** Målt som forholdet mellom forskjellen over sømmen og forskjellen mellom
nabokolonner like ved (`pano.py som`). 1 betyr at sømmen ikke skiller seg ut, og i landskap uten
søm ligger tallet på 1,4 til 1,6.

| Hvor | Rendering | KI, én kjøring | KI, rullet kjøring | Blandet |
| --- | --- | --- | --- | --- |
| Ved 0/360 (her: inne i huset) | 0,80 | 1,22, etter låsing 0,64 | 0,69 | 0,70 |
| Midt i landskapet, der den rullede kjøringen har bildekanten | 1,40 | 1,62 | 2,21 | 1,81 |

Bildekanten gir altså en målbar søm når den ligger i landskapet (2,21 mot 1,62). Fra dette
ståstedet ligger kanten inne i huset, som limes inn, så sømmen forsvinner av seg selv. For et
ståsted der kanten ligger i landskapet: kjør også en utgave rullet 180 grader og bland de to
med flerbåndsblanding, slik at hver utgave brukes der den andre har kanten. Det ga 1,81 og 0,70.

**Polene.** Fargespredning langs øverste og nederste 2 % av bildet (lav i et riktig
panorama, fordi øverste og nederste rad er ett punkt): rendering 1,0 og 1,1 dE, KI 0,9 og 1,7 dE, etter låsing 1,3 og 1,3 dE. Fra
dette ståstedet er både sonen rett opp og sonen rett ned en del av huset og blir limt inn.
Et ståsted ute i terrenget, med himmel rett opp og bakke rett ned, er ikke prøvd.

**Kubeflater hver for seg anbefales ikke.** Se neste avsnitt: flater som bearbeides hver for seg
får ulik farge og ulike detaljer, og da må hver flatekant blandes. Hele panoramaet i én kjøring
har ingen slike kanter. Grensen er oppløsningen: 4K gir 5760 x 2880. Større panoramaer enn det
ville kreve oppdeling, og det er ikke løst her.

**Det som begrenser prøven.** 72 % av dette panoramaet er huset selv, som limes inn. Landskapet
er 28 %. Metoden er vist å gå gjennom, men landskapsdelen er liten, og prøven er gjort i
testscenen. Sammenligning: `docs/3d-geitevikja/kontroll/faseC-ki-360.jpg`.

## Flere bilder fra samme sted

Spørsmålet er om to bilder som viser det samme stykket terreng blir like. Målt i overlappet
mellom to perspektivflater fra panoramaet (90 graders synsfelt, 50 grader mellom synsretningene),
og mellom hele panoramaer. Farge er middels forskjell etter utjevning, detalj er korrelasjonen
i findetaljene (1 er samme tuer og sprekker).

| Sammenligning | Farge, bakke | Detalj, bakke |
| --- | --- | --- |
| To utsnitt klippet fra samme bearbeidede panorama | 0,0 dE | 1,00 |
| To kjøringer av hele panoramaet | 4,0 dE | 0,78 |
| Hele panoramaet og den rullede kjøringen | 6,7 dE | 0,80 |
| To flater bearbeidet hver for seg | 6,3 dE | 0,83 |
| En flate mot samme område i det bearbeidede panoramaet | 9,2 dE | 0,69 |
| To flater, den andre med den første som referansebilde (P6), to forsøk | 6,9 og 10,3 dE | 0,77 og 0,61 |

Bilder som bearbeides hver for seg spriker: fargen skiller seg med 4 til 10 dE, og den samme
tua ser ikke lik ut i to bilder. Et referansebilde hjalp ikke. Det eneste som ga like bilder
var å bearbeide panoramaet én gang og klippe alle utsnitt fra det (`pano.py utsnitt`).

Følgen for stillbilder fra ulike ståsteder (fra-sjosiden, fra-vika, fugleperspektiv) er at de
får hver sin fargetone og hver sin lyng. Det er som med fotografier tatt på ulike dager, og
det er ikke prøvd om en felles fargegradering etterpå er nok til at de oppleves som én serie.

## Kreditter

Saldo før: 1172,75. Saldo etter: 1055,95. Brukt: 116,8 kreditter på 60 bilder, i snitt 1,9
kreditter per bilde. Det dekker modellvalg (10 modeller), ledetekster, tre kameraer, 360-prøvene
og den kanoniske scenen. Ingen GPU er leid.

Med snittprisen koster tre til fire kjøringer per kamera 6 til 8 kreditter. 4K-kjøringer koster
mer enn snittet. Prisen per oppløsning er ikke skilt ut her.

## Vurdering

Det som holder:

- Metoden gjør det oppgaven ba om. Bildet får fotopreg i omgivelsene uten at noe målt flytter
  seg, og det siste er målt, ikke antatt. De gamle stillbildene består ikke samme prøve.
- Kontrollen er verdt mer enn modellvalget. Samme modell og samme ledetekst ga både godkjente
  og forkastede bilder. Uten måling ville en flyttet strandlinje eller et forsvunnet nabobygg
  ikke blitt oppdaget.
- Rørledningen er reproduserbar fram til bildemodellen. Selve bearbeidingen er ikke det: to
  kjøringer gir to bilder. Det som kan gjentas er kravet de må bestå.

Det som ikke holder, eller ikke er vist:

- Gapet er ikke lukket. Bildene er bedre enn Cycles alene, men de når ikke fotopreget i dagens
  stillbilder. En del av det preget kom nettopp av at modellen fikk dikte landskapet fritt.
  Når landskapet skal stå som målt, blir det mindre å hente.
- Nabobyggene kan ikke overlates til KI-en. Som kasser (testscenen) ser de uferdige ut uansett
  bearbeiding. Med form og materialer (den kanoniske scenen) legger KI-en til piper og bytter
  farge. De må være riktige i scenen og limes inn, og får da samme rendrede preg som husene.
- Husene selv blir ikke bedre, fordi de limes inn. Kvaliteten på dem er scenens ansvar.
- Kontrollen ser ikke innhold innenfor et omriss, se over. Den nye målingen mot himmelen tetter
  ett hull, ikke alle.
- Den kanoniske scenen er prøvd på ett kamera og i et øyeblikksbilde av en scene under arbeid.
  Ledeteksten P7 og tersklene bør prøves på nytt når scenen er ferdig, på alle kameraene.
- Halvparten av kjøringene i den kanoniske scenen ble forkastet. Det koster lite i kreditter,
  men det betyr at ingen enkeltkjøring kan brukes usett.
- Strukturstyring med dybde- og kantkart er ikke prøvd, fordi det krever leid GPU.

Anbefaling:

1. Bruk `nano_banana_3` med P7 i den kanoniske scenen (P4 i testscenen), tre til fire kjøringer
   per kamera i 4K, og ta bare godkjente. Lås hus, murer og nabobygg (`--las hus,nabobygg`).
   Rendre i den størrelsen bildet skal brukes i: det ferdige bildet får renderingens størrelse.
2. Se på hvert bilde og på kontrollbildet før det tas i bruk. Se særlig etter nye gjenstander
   ved nabobygg og etter flater som har byttet materiale.
3. Legg innsatsen i scenen for det KI-en ikke skal røre: husenes materialer og nabobyggene.
4. For 360-bilder: bearbeid hele panoramaet i ett, uten `aspect_ratio`, og klipp alle utsnitt
   fra det. Prøv et ståsted ute i terrenget før metoden tas i bruk på alle 360-punktene.
5. Hvis fotopreget må lenger: be eieren godkjenne leie av GPU, og prøv ControlNet med dybde og
   kanter fra hjelpekartene. Kontrollen her kan brukes uendret på resultatet.

## Filer

| Hva | Sted |
| --- | --- |
| Verktøy og bruksanvisning | `docs/3d-geitevikja/tools/ki/` |
| Ledetekster | `docs/3d-geitevikja/tools/ki/ledetekster/` |
| Måltall, alle varianter | `docs/3d-geitevikja/kontroll/faseC-ki-maaltall.md` |
| Sammenligninger | `docs/3d-geitevikja/kontroll/faseC-ki-*.jpg` (tre kameraer i testscenen, varianter, kontrollbilde, den kanoniske scenen, 360) |

Renderinger, hjelpekart og KI-bildene i full størrelse ligger utenfor git.
