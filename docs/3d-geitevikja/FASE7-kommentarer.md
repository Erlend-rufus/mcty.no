# Fase 7: kommentarer i 3D-modellen

Status: bygget og testet lokalt. Mottaket hos Netlify er ikke prøvd, se «Ikke verifisert».

Testere kan trykke på et punkt i 3D-modellen og skrive hva som er feil eller uklart.
Kommentaren sendes til Netlify Forms sammen med punktet, delen som ble truffet, kameraet
og visningen, og en lenke som åpner modellen i samme visning med markøren satt.

## Slik virker det for testeren

1. Åpne 3D-modellen på `/prosjekter/geitevikja/` eller `/prosjekter/geitevikja/bolig/`.
2. Trykk «Kommenter» under modellen. Kommentering er av til knappen trykkes.
3. Trykk på stedet i modellen. Det settes en markør, og et skjema åpnes under modellen.
   Å dra, rotere eller zoome setter ingen markør. Et nytt trykk flytter markøren, og
   teksten blir stående.
4. Skriv kommentaren, eventuelt navn, og trykk «Send kommentar». Bekreftelsen vises
   under modellen. Siden forlates ikke.
5. Går sendingen galt, står teksten og markøren igjen, og testeren kan prøve på nytt.

Med tastatur: slå på «Kommenter», gå til modellen med Tab, flytt siktet med Shift og
piltastene, og trykk Enter eller mellomrom for å sette markøren. Piltastene alene roterer
som før. Escape slår kommenteringen av.

Kommentarer testeren selv har sendt, vises som nummererte markører i modellen og som en
liste under. De ligger i nettleserens `localStorage` (nøkkel
`mcty-kommentarer:kommentar-geitevikja`) og vises på begge sidene. «Vis i modellen» går
tilbake til visningen kommentaren ble skrevet i. «Fjern markøren» fjerner bare markøren
i nettleseren. Kommentaren er allerede sendt.

Kommentarene vises ikke for andre besøkende. Nettsiden kan ikke lese noe tilbake fra
Netlify. Det står i skjemaet: «Kommentaren sendes til oss. Den vises ikke for andre.»

## Feltene som sendes

Skjemaet heter `kommentar-geitevikja`.

| Felt | Innhold | Eksempel |
|---|---|---|
| `kommentar` | Testerens tekst | |
| `navn` | Valgfritt navn | |
| `punkt` | Punktet i modellens akser, meter. x er øst, y er opp (kote), z er sør | `x=3.65 y=27.11 z=-0.43` |
| `punkt_utm` | Samme punkt regnet om med `modellorigo` i modelldataene | `øst=286188.65 nord=6696655.43 kote=27.11` |
| `del` | Nodenavnet i GLB-filen, `<objekt>__<gruppe>__<materiale>`, og om delen er eksteriør eller interiør | `hus-ovre__e2__mork [eksteriør og terreng]` |
| `rom` | Rommet under punktet når en etasje vises, ellers tomt | `e2-a-soverom (Soverom, bolig A, 2. etasje)` |
| `kamera` | Kameraets posisjon, samme akser | `x=-46.40 y=77.46 z=-35.94` |
| `kamera_mal` | Punktet kameraet ser mot | `x=3.42 y=27.34 z=-0.59` |
| `kamera_retning` | Kompassretning, helning, avstand til punktet og synsvinkel | `kompass 125 grader, 39 grader ned, 79.38 m til punktet, synsvinkel 38 grader` |
| `side` | Siden testeren var på | `/prosjekter/geitevikja/bolig/` |
| `visning` | Valgte knapper i viseren, etasje og valgt rom | `Etasjer: 2. etasje; etasje-id: e2` |
| `skjerm` | Vindu, modellflate, pikseltetthet og berøring | `vindu 390x664, modellflate 343x430, pikseltetthet 3, berøring ja` |
| `lenke` | Adresse som åpner modellen i samme visning med markøren satt | se under |
| `bot-field` | Honeypot. Skal være tom | |
| `form-name` | `kommentar-geitevikja` | |

Ingen persondata utover det valgfrie navnet sendes fra siden. Det er ingen sporing.
Egne kommentarer lagres bare i testerens egen nettleser.

## Lenken til punktet

```
/prosjekter/geitevikja/bolig/?punkt=3.65,27.11,-0.43&kamera=-46.40,77.46,-35.94&sikte=3.42,27.34,-0.59&etasje=e2&rom=e2-a-bad
```

- `punkt`: markøren. `kamera` og `sikte`: kameraets posisjon og målpunkt. Alle i
  modellens akser, meter.
- `etasje`: `alt`, `e1`, `e2` eller `dukkehus`. `rom`: valgt rom, hvis noe var valgt.
- Lenken åpner 3D-modellen uten trykk på startknappen, velger etasjen, setter kameraet
  og viser punktet som en ring. Uten `kamera` og `sikte` vises bare markøren.
- En lenke uten gyldig `punkt` starter ikke modellen.

## Slik finner eieren kommentarene

1. Logg inn på app.netlify.com og velg nettstedet for mcty.no.
2. Gå til «Forms» i menyen. Skjemaet `kommentar-geitevikja` dukker opp etter første
   publisering der skjemaet står i HTML-en.
3. Hver innsending viser feltene i tabellen over. Kopier verdien i `lenke` og lim den
   inn i nettleseren. Modellen åpnes slik testeren så den, med ring på punktet.
4. Finner du ikke en kommentar en tester sier er sendt, se under «Spam submissions» i
   samme skjema.
5. Varsling på e-post settes opp under «Forms» og «Form notifications» i Netlify.

## Teknisk

- `assets/3d/viser-kommentar.js`: hele funksjonen. Lastes med egen `<script>` etter
  `viser.js`. `assets/3d/viser-kommentar.css` hentes av skriptet når modellen er åpnet.
- `assets/3d/viser.js`: tre nye linjer nederst i `last()`. De legger `rot.viserTillegg`
  på elementet og sender hendelsen `viser:klar`. Ingenting annet er endret.
- Skjemaet står i HTML-en inne i `<section class="viser">` på inngangssiden, med
  `data-netlify`, skjult `form-name`, honeypot og alle feltnavn. Boligsiden får det
  samme via `docs/3d-geitevikja/tools/lag_sider.py`, som også legger inn skripttaggen.
  Rediger skjemaet på inngangssiden og kjør generatoren.
- Innsendingen er en `POST` til sidens egen adresse med
  `application/x-www-form-urlencoded` og `form-name`.
- Markørene er HTML-elementer lagt over lerretet. three.js-pakken i `vendor/` er ikke
  endret. Markørene vises også når punktet ligger bak en vegg eller i en skjult etasje.
- Treffet er nærmeste synlige flate under pekeren. Nedtonede etasjer hoppes over hvis
  noe annet ligger bak.
- Et trykk på en romflate velger fortsatt rommet, som før. Lenken tar med valgt rom.

## Test

`docs/3d-geitevikja/tools/test_kommentar.js`, kjørt i Chromium mot en lokal kopi, i
1280 x 900 og med iPhone 13-emulering. 38 kontroller, alle bestått:

- Skjemaet står i statisk HTML på begge sidene, med `data-netlify`, honeypot og `label`
  på begge synlige felt.
- Kommentering er av ved start. Trykk i modellen gjør da ingenting nytt.
- Dra roterer modellen og setter ingen markør. Sveip på mobil setter ingen markør.
- Trykk setter markøren på punktet, åpner skjemaet og flytter fokus til tekstfeltet.
- Nettverksfeil og svar 500: feilmelding, tekst og markør står igjen.
- Vellykket sending: POST går til sidens adresse, `form-name` er
  `kommentar-geitevikja`, og feltnavnene i kroppen er de samme som i det statiske
  skjemaet. Bekreftelsen vises uten at siden forlates.
- Innendørs: rom, etasje og nodenavn følger med.
- Egne kommentarer vises som markører ved nytt besøk, også på den andre siden.
- Lenken åpner modellen med samme etasje og kamera (avvik under 1 cm) og markøren på
  samme sted i bildet.
- Tastatur alene: slå på, flytte siktet, sette markør, skrive, sende og avbryte.
- Ingen feil i konsollen, bortsett fra de to sendefeilene testen selv framprovoserer.

## Ikke verifisert

- **Mottaket hos Netlify.** Kan bare prøves på en publisert side. Send én prøve fra
  hver side etter publisering og se at den kommer inn under «Forms».
- **Netlifys regler for skjemaer.** docs.netlify.com var sperret i byggemiljøet. Dette
  er arbeidsantakelser som ikke er kontrollert mot dokumentasjonen: at skjemaer oppdages
  ved å lese statisk HTML ved publisering, at en JavaScript-innsending skal være en
  urlencoded POST med `form-name` til en side på nettstedet, at skjemadeteksjon må være
  slått på for nettstedet under «Forms», at det finnes en månedlig grense for antall
  innsendinger i gratisplanen, og hvor spamfilteret legger det den stopper.
- **Om de eksisterende skjemaene virker.** `FASE5.md` sier at heller ikke
  `interesse-geitevikja` og `grunneier-geitevikja` er prøvd mot Netlify. Virker ikke de,
  virker ikke dette.
- **Forhåndsvisning av grener.** Om skjemaer på en forhåndsvisning (deploy preview) tar
  imot innsendinger, er ikke kontrollert.
- **Hva Netlify selv lagrer** om avsenderen, for eksempel IP-adresse og nettleser.
  Personvernsiden nevner ikke kommentarskjemaet. Vurder om den skal oppdateres før
  lenken sendes til flere enn de to testerne.
- **Skjermleser.** Skjemaet har `label`, statusmeldinger med `role="status"` og
  tastaturstøtte, men er ikke prøvd med en skjermleser.
- **Fysisk mobil.** Bare emulering.
- **Samspill med endringer som bygges parallelt** (omgivelser, kildelag,
  førstepersonsvisning). Lenken gjenskaper etasje, rom og kamera slik viseren er i dag.
  Nye visningsmoduser kommer med i feltet `visning` hvis de bruker knapper med
  `aria-pressed` i en `viser-gruppe`, men lenken gjenskaper dem ikke.
