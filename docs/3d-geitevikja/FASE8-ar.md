# Fase 8: se husene i AR på mobilen

Status: klar for gjennomgang hos MCTY. Ikke flettet inn. **Selve AR-visningen er ikke
testet.** Den finnes bare på en fysisk telefon, og det har ikke byggemiljøet. Alt som
står under «Ikke kontrollert» må prøves på iPhone og Android før funksjonen omtales.

## Hva besøkende får

Under 3D-visningen på `/prosjekter/geitevikja/` og `/prosjekter/geitevikja/bolig/`
står «Se i AR» med to valg:

- **Bordmodell, 1:100.** Husene, murene og terrenget innenfor tomtegrensen på en sokkel,
  57 × 43 cm og 12 cm høy. Kan settes på et bord eller et gulv.
- **Full størrelse, 1:1.** Det samme i virkelig størrelse, 57 × 43 m. Krever at
  brukeren står ute med god plass.

Valgene vises bare på enheter som kan åpne AR. Andre får én setning om at funksjonen
finnes på mobil.

### Hva AR kan og ikke kan her

- Telefonen finner en flate, og brukeren setter modellen på den, flytter den og dreier
  den med fingrene.
- **Modellen havner ikke på riktig sted på tomta av seg selv.** Verken AR Quick Look
  eller Scene Viewer bruker GPS eller kompass til å plassere en modell. Den som står på
  tomta, må selv skyve og dreie modellen til den ser riktig ut. Det blir et øyemål, ikke
  en utstikking.
- Teksten ved knappene sier dette, og sier at modellen er en illustrasjon i
  arbeidsfarger. Den lover ikke mer.

## Hva som er bygget

- `docs/3d-geitevikja/tools/lag_ar.py`: lager AR-filene. Importerer `bygg_modell.py` og
  bruker geometrien derfra, så filene følger nettmodellen.
- `assets/3d/ar/geitevikja-{bord,full}.{usdz,glb}`: fire filer.
- `assets/3d/viser-ar.js` og `viser-ar.css`: knappene. Egen fil, `viser.js` er ikke
  endret.
- `prosjekter/geitevikja/index.html`: markeringen for knappene inne i `<section
  class="viser">`, og én skriptlinje. `lag_sider.py` kopierer seksjonen til boligsiden
  og har fått den samme skriptlinjen.
- `netlify.toml`: to nye regler som bare setter innholdstypen på de to USDZ-filene.
- `docs/3d-geitevikja/tools/test_ar.js`: kontroll i Playwright.

## Slik bygges det på nytt

Kjøres etter hver endring i `data/geitevikja.modell.json` eller `bygg_modell.py`:

```
pip install numpy scipy trimesh matplotlib mapbox_earcut usd-core
python3 docs/3d-geitevikja/tools/lag_ar.py data/geitevikja.modell.json
python3 -m http.server 8791 &
node docs/3d-geitevikja/tools/test_ar.js http://localhost:8791 /tmp/skjermbilder
```

Skriptet leser de ferdige filene inn igjen og avbryter hvis målene ikke stemmer.
GLB-filene blir like byte for byte fra gang til gang. USDZ-filene får nytt tidsstempel
i pakken, geometrien er den samme.

Skriptet leser `materialer` (farge og alfa) og kaller `bm.bygg`, `bm.terreng`,
`bm.til_modell`, `bm.avstand_til_segmenter` og `bm.kontroller`. Endres navnene eller
returverdiene i `bygg_modell.py`, må `lag_ar.py` følge etter. Nye materialegenskaper
utover farge og alfa, for eksempel teksturer, kommer ikke med av seg selv.

## Metode

**Innhold.** Husene og murene er de samme trekantene som i `geitevikja.glb`, slått
sammen per hus og materiale. Terrenget er nytt terreng fra `bm.terreng`, begrenset til
tomtegrensen pluss 1 m, fordi murene står på grensen. Omgivelsene, interiøret og
møblene er ikke med.

**Koordinater.** 1 enhet = 1 m, y opp, x øst, z sør, som i nettmodellen. Origo er midt
i modellen i planet. Målestokken er regnet inn i hjørnene. Filene har ingen
transformasjoner, så en viser kan ikke lese målestokken feil.

**Hva som er y = 0.** Modellen settes på flaten med y = 0 ned, og ingenting ligger
lavere.

- Bordmodellen: underkant av en sokkel, 0,3 m under laveste punkt (kote 20,30).
  Terrenget har loddrette sider ned til sokkelen, som en arkitektmodell.
- Full størrelse: det nedre platået, kote 23,30. Alt som ligger lavere er kuttet bort:
  terrenget vest for murene og den delen av murene som står under platået. Det nedre
  huset står da på bakken der brukeren setter modellen. Det øvre platået ligger 1,0 m
  høyere, som på tegningene.

**Normaler og sider.** Filene har normaler. Hus og murer har kantete flater, terrenget
er mykt. Alle materialer er tosidige.

**Farger.** Arbeidsfargene i `materialer`, med samme ruhet som i `bygg_modell.py`.
Glass og rekkverk er gjennomsiktige.

**Android-filen er ukomprimert.** `geitevikja.glb` på nettsiden er Draco-komprimert.
Om Scene Viewer leser Draco er ikke bekreftet herfra, dokumentasjonen er ikke
tilgjengelig i byggemiljøet. AR-filen er derfor skrevet uten Draco og uten utvidelser.
Det koster rundt 0,5 MB, og fjerner spørsmålet.

**To varianter i stedet for én.** Begge viserne lar brukeren skalere modellen med to
fingre. Å dra en bordmodell opp til 100 ganger størrelsen er likevel upraktisk, og
ingen av dem tar imot en startmålestokk i lenken, så vidt vi vet. Derfor to filer per
plattform. I full størrelse er skaleringen slått av (`allowsContentScaling=0` for
iPhone, `resizable=false` for Android), slik at 1:1 forblir 1:1.

**Knappene.**

- iPhone og iPad: `<a rel="ar" href="….usdz">` med ett bilde som eneste barneelement.
  Det er det Safari krever for å åpne AR Quick Look direkte. Bildet er posteren som
  allerede er lastet på siden. Støtten testes med `relList.supports('ar')`.
- Android: lenke med `intent://arvr.google.com/scene-viewer/1.0?file=…&mode=ar_preferred`.
  `ar_preferred` betyr at telefoner uten AR viser modellen i en vanlig 3D-visning.
  Åpner ikke Scene Viewer, sendes nettleseren tilbake til siden, som da viser en
  melding. Android kjennes igjen på nettleserens navn (`Android` i user agent).
- Ingen av delene: knappene blir aldri synlige.
- Skriptet setter bare adresser på lenker. Ingen AR-fil hentes før trykk.

## Filstørrelser

| Fil | Størrelse | Trekanter |
|---|---|---|
| `geitevikja-bord.usdz` | 586 kB | 22 825 |
| `geitevikja-bord.glb` | 699 kB | 22 825 |
| `geitevikja-full.usdz` | 494 kB | 19 943 |
| `geitevikja-full.glb` | 596 kB | 19 943 |
| `viser-ar.js` | 3 kB | |
| `viser-ar.css` | 1 kB | |

Alle fire ligger under målet på 1 MB. Terrenget står for over halvparten av trekantene.
Rutenettet på 0,5 m er beholdt så murene treffer terrenget likt som i nettmodellen.

## Kontrollert

Målt i de ferdige filene, lest inn igjen fra disk:

| Kontroll | Resultat |
|---|---|
| Huskroppen, begge hus, alle fire filer | 14,400 × 8,400 m i full størrelse |
| Topp kledning | Kote 29,19 og 30,19, som i modelldataene |
| Utstrekning, bordmodell | 0,575 × 0,121 × 0,425 m (x, y, z) |
| Utstrekning, full størrelse | 56,572 × 9,125 × 42,500 m |
| Akse opp | y. Laveste punkt ligger på y = 0,000 i alle fire |
| Samme tall med tre uavhengige lesere | Egen GLB-leser, Pixars USD-bibliotek og Blender 5.3 |
| USDZ-pakken | Én fil, USD-roten først, ukomprimert, ukryptert, data justert til 64 byte |
| USD-innholdet | `upAxis = Y`, `metersPerUnit = 1`, `defaultPrim` satt, ingen transformasjoner |
| Pixars valideringsregler (`usd-core` 26.11) | 30 regler kjørt, 0 feil |
| GLB | Åpnes i three.js r187 uten Draco-dekoder, har normaler, ingen utvidelser |

Huskroppen måles i husets egne akser. Retningsvektorene for det øvre huset i
modelldataene er avrundet og 0,02 grader fra vinkelrette. Målt rett i meter er det øvre
huset derfor 14,401 × 8,399 m. Det samme gjelder nettmodellen, og avviket på 1 mm er
ikke rettet her.

Knappene, i Chromium med Playwright, på begge sidene (32 kontroller, alle bestått):

| Kontroll | Resultat |
|---|---|
| Skrivebord | Knappene skjult, setningen om mobil vises |
| iPhone 13-emulering uten støtte for `rel="ar"` | Knappene skjult |
| iPhone 13-emulering med overstyrt `relList.supports('ar')` | To lenker med `rel="ar"`, ett bilde som eneste barneelement, adresser til USDZ |
| Pixel 7-emulering | To intent-lenker med full adresse til GLB |
| Tilbake fra Scene Viewer uten AR | Meldingen vises |
| Trykkflate | 48 px høy, lenkene nås med tastatur |
| AR-filer hentet før trykk | Ingen |
| Feil i konsollen | Ingen |

## Ikke kontrollert

Dette kan bare bekreftes på en fysisk telefon, eller på nettstedet etter utrulling:

1. At AR Quick Look åpner USDZ-filene i det hele tatt. Apples egen kontroll finnes bare
   på Mac. Pixars regler er bestått, men Apple er strengere.
2. At Scene Viewer åpner GLB-filene, og at intent-lenken virker i Chrome, Samsung
   Internet og Firefox. Formatet på lenken er skrevet etter hukommelsen av Googles
   dokumentasjon.
3. At modellen får riktig størrelse i AR: 57 cm bred på bordet, 14,4 m langt hus i
   full størrelse.
4. At modellen står på flaten og ikke svever eller synker. Vi vet ikke sikkert om
   viserne setter origo eller underkanten av modellen på flaten. Filene er laget slik
   at det er det samme.
5. At skaleringen er låst i full størrelse, og at dobbelttrykk ikke endrer den.
6. Farger, gjennomsiktig glass og lys i AR. Viserne har sitt eget lys.
7. At en modell på 57 × 43 m lar seg plassere og holder seg i ro ute. Sporingen i AR
   blir dårligere jo lenger unna telefonen modellen står.
8. At Netlify serverer `.usdz` som `model/vnd.usdz+zip`. Se under.
9. At Scene Viewer får hentet filen. Den hentes av Google-appen på telefonen, ikke av
   nettleseren, så adressen må være åpent tilgjengelig. Det gjelder også forhåndsvisninger
   hos Netlify hvis de er passordbeskyttet.
10. Knappene i ekte Safari. iPhone-grenen er bare testet med overstyrt svar i Chromium.
11. Nettbrett i skrivebordsmodus og nettlesere inne i apper (Facebook, Instagram).

## Netlify og innholdstype

Safari åpner AR Quick Look bare når filen serveres som `model/vnd.usdz+zip`. Hva
Netlify gjør med `.usdz` uten regel er ikke bekreftet herfra. `netlify.toml` har derfor
fått to nye regler, én per fil, som bare setter `Content-Type`. Sikkerhetsheaderne i
`/*`-regelen er ikke endret, og Netlify legger header fra alle regler som treffer
sammen. Reglene bruker hele filnavnet, ikke `/*.usdz`, fordi vi ikke fikk bekreftet at
Netlify tillater jokertegn midt i et filnavn. Et nytt prosjekt med AR trenger egne
linjer.

Kontroll etter utrulling:

```
curl -sI https://mcty.no/assets/3d/ar/geitevikja-bord.usdz | grep -i -E "content-type|x-frame|x-content"
```

Svaret skal vise `content-type: model/vnd.usdz+zip` og sikkerhetsheaderne som før.

Siden har ingen Content-Security-Policy. `Permissions-Policy` har `camera=()`. Det
stenger kamera for nettsiden selv, og dermed AR i nettleseren (WebXR). Det berører ikke
denne løsningen: AR Quick Look og Scene Viewer er egne apper som åpnes utenfor siden.
Headeren er ikke endret.

## Testoppskrift for eieren

Bruk forhåndsvisningen fra Netlify eller mcty.no etter utrulling. Siden er
`/prosjekter/geitevikja/`.

**iPhone eller iPad, i Safari**

1. Åpne siden. Under 3D-bildet skal det stå «Se i AR» med to knapper, hver med et lite
   bilde.
2. Trykk «Bordmodell, 1:100». Kameraet skal åpne seg. Beveg telefonen over et bord til
   modellen dukker opp.
3. Sjekk: modellen står på bordet, er rundt en halv meter bred, har to hus med lys
   kledning og mørkt tak, og kan flyttes med én finger og dreies med to.
4. Gå tilbake og trykk «Full størrelse, 1:1» ute, på en åpen plass. Sjekk: huset er
   like høyt som et virkelig hus i to etasjer, det står på bakken, og det lar seg ikke
   krympe med to fingre.
5. Åpner knappen i stedet en side med et filnavn og «Last ned», er innholdstypen feil.
   Kjør `curl`-linjen over og send svaret videre.

**Android, i Chrome**

1. Åpne siden. «Se i AR» skal stå under 3D-bildet med to knapper.
2. Trykk «Bordmodell, 1:100». Google sin 3D-visning skal åpne seg. Trykk «Se i rommet»
   om den ikke går rett til kameraet.
3. Sjekk det samme som på iPhone.
4. Prøv «Full størrelse, 1:1» ute.
5. Skjer det ingenting, eller kommer du tilbake til siden med meldingen «AR kunne ikke
   åpnes på denne enheten», noter telefonmodell og nettleser.

**På PC**

Knappene skal ikke vises. Under 3D-bildet står én setning om at modellen kan vises i AR
på mobil.

Meld tilbake for hvert punkt: virket, virket ikke, eller så rart ut. Et skjermbilde
fra AR er nyttig.

## Kjente begrensninger

- «Illustrasjon» står ved knappene på siden og i tittelen Scene Viewer viser på
  Android. Inne i AR Quick Look på iPhone står det ingen merking. Apple har en
  mulighet for et eget felt nederst i visningen. Det er ikke lagt inn, fordi det ikke
  kan prøves herfra.
- Fargene er arbeidsfarger og er ikke godkjent.
- Husene er tomme skall. Gjennom vinduene ser man innsiden av ytterveggene.
- I full størrelse står modellen på det nedre platået. Den som står på det øvre, må
  senke modellen 1 m i tankene. AR-viserne kan ikke flytte en modell loddrett.
- Terrenget har synlige trinn langs tomtegrensen, 0,5 m i virkeligheten.
- Teksten på siden er et utkast.
