# Startprompt for byggingen

Status: fase 0 og 1 er utført. Se `FASE1.md`. Teksten under står som den ble gitt, med
unntak av gesimsmålet, og flere av punktene under «Ting som ikke er avklart» er løst.

Lim inn teksten under i en ny økt, og legg ved de åtte PDF-tegningene i samme melding.
Tegningene ligger ikke i repoet, så uten vedleggene kommer modellen ingen vei.

---

Du skal bygge en 3D-prosjektvisning for MCTYs boligprosjekt i Geitevikja.

Arbeidet er planlagt i detalj på forhånd. Planen er ikke et forslag, den er bestilt og
godkjent. Start med å lese disse to filene i sin helhet, i repoet `mcty.no` på grenen
`claude/3d-geitevikja`:

- `docs/3d-geitevikja/PLAN.md`, gjennomføringsplanen
- `docs/3d-geitevikja/FUNN.md`, det verifiserte datagrunnlaget fra tegningene

Les også `CLAUDE.md` i rota. Husreglene der gjelder: merket heter MCTY og ikke MCTY
Eiendom i løpende tekst, ingen utropstegn, ingen superlativer, ingen em-dasher,
designtokens ligger fast, og Netlify-skjemaenes attributter skal ikke røres.

De åtte arkitekttegningene fra Aasebø Sag er vedlagt denne meldingen. De er ekte
vektorgrafikk, ikke skannede bilder, og `docs/3d-geitevikja/tools/uttrekk.py` leser
målene rett ut av dem. Verktøyet er skrevet og verifisert, og det har innebygde
kontrollmål som får det til å avbryte hvis en tegningsrevisjon endrer geometrien.
Ikke skriv det om uten grunn.

## Hva du skal gjøre nå

Bare fase 0 og fase 1 i planen. Følg avsnitt 10, «Første oppgave for den som utfører»:

1. Kjør `uttrekk.py` på de vedlagte tegningene og kontroller at kontrollmålene stemmer.
2. Les av to rutenettkryss fra rasterkartet i situasjonsplanen og legg inn
   georefereringen. Rutenettetikettene ligger inne i rasterbildet, ikke i vektorlaget,
   så de må leses manuelt fra en fulloppløsningsrender.
3. Fyll ut `data/geitevikja.modell.json` for eksteriør og terreng. Denne filen er den
   eneste kilden til sannhet for alt som kommer etterpå.
4. Bygg geometrien for fase 1: volum, tak, carport, terrasse, vinduer, dører, terreng,
   murer.
5. Stopp. Legg ved en render fra sør, slik at den kan sammenlignes med fasadetegning
   A40-02 før arbeidet går videre.

Fase 1 er ferdig når gesims ligger 6,49 m over planert terreng, fotavtrykket er
14,4 × 8,4 m, og renderen fra sør er visuelt lik A40-02.

Ikke start på webviseren, interiøret, filmen eller de to sidene. De krever at MCTY har
godkjent fase 1 først.

## Forutsetninger du skal arbeide under

- MCTY eier og utvikler prosjektet. Tegningene har Fibonacci AS som tiltakshaver, men
  prosjektet er MCTYs.
- Bygg vegger som sammensatte bokser rundt åpninger. Ikke bruk boolsk CSG. Det er
  skjørt i Python og ødelegger UV-er og normaler.
- Reelle terrenghøyder styrer modellen. Hustegningene bruker et lokalt nullpunkt der
  1. etasje ligger på +39,15, mens terrengtegningene bruker virkelige høyder der
  gulvene ligger på 23,30 og 24,30. Forskjellen er 15,85 m.
- Bruk Blender bare til lys, render og film. Geometrien bygges i kode, slik at den kan
  bygges på nytt fra tegningene.
- `geitevikja.raa.json` er et mellomprodukt på rundt 33 MB og skal ikke sjekkes inn.

## Ting som ikke er avklart

Disse er listet i `FUNN.md` under «Mangler». Ikke gjett på noen av dem, og ikke la dem
stoppe fase 1.

- Mur 6 og Mur 7 er ikke stedfestet. Dette er det eneste uavklarte punktet som
  faktisk treffer fase 1. Begge er oppgitt med høyde på murtegningen A30-03, 2 300 og
  2 400 mm, altså de to høyeste murene på tomta, men de opptrer ikke på
  situasjonsplanen, og Mur 7 mangler lengde. Bygg Mur 1 til 5, som er stedfestet, og
  la 6 og 7 stå igjen med en tydelig merknad i modelldataene om at de mangler. Ikke
  plasser dem etter skjønn. Svar er etterspurt fra Aasebø Sag.
- Carportarealet spriker mellom tegningene, 18,0 m² på planen mot 14,0 m² på
  situasjonsplanen. Bruk målene fra planen til geometrien, og flagg spriket.
- Fargekoder i NCS eller RAL er ikke oppgitt. Fasadene viser lys stående trekledning
  med mørke bånd og mørke vindusrammer. Bygg med nøytrale materialer som er lette å
  bytte når kodene kommer, og ikke oppgi en kulør som om den var bekreftet.
- Kartgrunnlaget i situasjonsplanen er et rasterbilde fra Norkart med egen lisens.
  Bruk det som arbeidsreferanse, ikke publiser det, og noter lisensspørsmålet.
- Kartverket, Geonorge og OpenStreetMap er blokkert av nettverkspolicyen. Terrenget
  skal bygges fra terrengprofilene i tegningene. Ikke bygg inn avhengigheter til
  eksterne karttjenester.

Alt som publiseres senere skal merkes «Illustrasjon». Ikke dikt opp priser, arealer,
kundenavn eller sitater. Manglende innhold markeres med `class="ph"`.

Arbeid på grenen `claude/3d-geitevikja`. Commit underveis.
