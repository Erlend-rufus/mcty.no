# Fase 7: kildelag i 3D-visningen

Status: klar for gjennomgang hos MCTY. Ikke flettet inn.

En bryter i 3D-visningen, «Vis kilder», farger modellen etter hvor hver del kommer fra.
Et trykk på en del, eller et valg i listen under, viser kilden i klartekst sammen med
det som bør kontrolleres. Målet er at en fagperson raskt ser hva som er målt på
tegningene, og hva som er antatt.

## Hva som er bygget

- `data/geitevikja.modell.json`: ny seksjon `kilder` med klasser, én oppføring per del,
  merknader som gjelder hele modellen, og en liste over verdier uten oppgitt kilde.
- `docs/3d-geitevikja/tools/bygg_modell.py`: hver boks og flate får en del. Delen står
  som fjerde ledd i nodenavnet i GLB-filene: `<objekt>__<gruppe>__<materiale>__<del>`.
  Skriptet avbryter hvis en del mangler i `kilder.deler`.
- `docs/3d-geitevikja/tools/render_film.py`: leser materialet av tredje ledd i navnet,
  ikke av siste.
- `assets/3d/geitevikja.glb` og `geitevikja-interior.glb`: bygget på nytt.
- `assets/3d/viser-kilder.js` og `viser-kilder.css`: bryter, tegnforklaring, liste og
  kildetekst. Filene hentes først etter trykk på «Åpne 3D-modellen».
- `assets/3d/viser.js`: to linjer. Én kobler på kildelaget, én sier fra når interiøret
  er lastet. Sidene og `lag_sider.py` er ikke endret, kontrollene bygges av skriptet.

## Klassene

| Klasse | Navn i visningen | Farge | Betydning |
|---|---|---|---|
| `tegning` | Målt på arkitekttegning | `#56B4E9` | Målsatt, eller målt i tegningens vektorlinjer |
| `kartverket` | Hentet fra Kartverket | `#F0E442` | Høydedata fra Kartverket |
| `antatt` | Antatt eller tolket | `#D55E00` | Står ikke på tegningene, eller er tolket ut fra dem |
| `udokumentert` | Ikke dokumentert | `#CC79A7` | Kilden er ikke oppgitt i modelldataene |

Fargene er hentet fra Okabe og Itos palett, som er laget for å kunne skilles ved
rød-grønn fargeblindhet. Alle fire har kontrast på minst 4,9:1 mot flaten i visningen, `#131110`, og minst
5,1:1 mot sidebakgrunnen `#0B0A09`.
Fargen er aldri eneste bærer av informasjonen: tegnforklaringen har navn og
forklaring, listen er gruppert etter klasse, og kildeteksten navngir klassen.

## Klassifiseringen

Kilden i tabellen er den som står i modelldataene, `FUNN.md` og fasedokumentene.

| Del | Klasse | Tegning | Grunnlag | Bør kontrolleres |
|---|---|---|---|---|
| Yttervegger | tegning | A20-02, A20-03, A30-01 | Ytre mål 14 400 × 8 400 er målsatt, høydene er fra snitt | |
| Vinduer og ytterdører | tegning | A20-02, A20-03, A40-01, A40-02 | BxH er påskrevet, plasseringen er lest av fasadene | Karmbredden er ikke målsatt. Ett vindu er tegnet 44 mm høyere enn de andre |
| Sokkel | tegning | A40-02, A30-01 | Lyst felt på fasaden, gulv og planert terreng fra snitt | Underkanten har ingen kilde |
| Carport: søyle og dekke | tegning | A20-02, A40-01 | 3 000 bred, 4 713 pluss 1 357 dyp | Tykkelsen på dekket. Arealet er oppgitt ulikt på A10-01 og A20-02 |
| Terrasse | tegning | A20-03, A40-02 | Dybden 1 257 er målsatt, resten er lest av fasaden | Rekkverk, skillevegg og søyler er ikke målsatt |
| Etasjeskiller med mørkt bånd | tegning | A40-01, A40-02, A30-01 | 400 høyt bånd, høyde fra snitt | |
| Hjørnebord og midtfelt | tegning | A40-01 | 300 brede felt lest av fasaden | Ikke målsatt, tykkelsen har ingen kilde |
| Tak og gesims | tegning | A40-01, A40-02, A30-01, A30-02 | Gesimskasse 600 høy, gesimskoten kontrolleres av byggeskriptet | Takfall og sluk står ikke på tegningene |
| Lufterør på taket | tegning | A40-01, A40-02 | Lest av fasadene | Diameter og høyde er ikke målsatt |
| Støttemurer | tegning | A30-03, A10-01 | Høyder fra murtegningen, plassering fra situasjonsplanen | Avvik på Mur 2 og 6, Mur 5 er ikke målsatt, tykkelsen har ingen kilde |
| Gjerde på murene | tegning | A30-03 | Tegningen viser spilegjerde | Høyden 1 000 er ikke målsatt |
| Innervegger | tegning | A20-02, A20-03, A30-01 | Veggflatene er maskinlest, takhøyder fra snitt | Veggene rundt trapperommet i 2. etasje er bygget i full høyde |
| Romflater | tegning | A20-02, A20-03 | Soneflatene fra plantegningene, kontrollert mot påskriften | Terrassen er noe større enn på tegningen |
| Planert terreng på tomta | antatt | A30-02 | Kotene 23,30 og 24,30 står på tegningen, utstrekningen er tolket | Grensen mellom platåene og skjæringen bak husene |
| Terreng rundt platåene | antatt | A30-02 | Interpolert mellom fire profiler, ekstrapolert utenfor tomta | Profil 5 mangler |
| Møbler og kjøkkeninnredning | antatt | A20-02, A20-03 | Plassering fra symbolene, høydene er standardmål | Illustrasjon, ikke leveranse |
| Trapp | antatt | A20-03, A20-02 | 16 opptrinn à 180,4 mm er en antakelse, inntrinn 198 mm er lest av planen | Antall opptrinn, inntrinn, vanger og rekkverk |

Tre forhold gjelder hele modellen og vises under tegnforklaringen:

- **Farger, antatt.** Fargene i vanlig visning er arbeidsfarger fra fyllfargene på
  fasadetegningene. NCS- eller RAL-koder er ikke oppgitt.
- **Speiling, antatt.** Begge husene er plassert uten speiling. Tegningene avgjør det ikke.
- **Plassering og høyde, tegning.** Plassering og dreining er lest av A10-01, gulvkotene
  følger av A30-02.

«Målt på arkitekttegning» dekker både mål som er påskrevet, og mål som er lest av
vektorlinjene i PDF-en. Forskjellen står i teksten på hver del, og i kolonnen «Bør
kontrolleres» over.

## Omgivelsene er fra Kartverket

Oppdatert i fase 8: omgivelsesfilen `geitevikja-omgivelser.glb` har nå fjerde ledd i
nodenavnene (`omland`, `sjo`, `vegetasjon`, `nabobygg`), og de fire delene står i
`kilder.deler` med klassen `kartverket`. Viseren sender hendelsen `viser:omgivelser`
når filen er lastet, og kildelaget tar da delene med. Terrenget på selve tomta er
fortsatt regnet ut fra profilene på A30-02 og står som «antatt eller tolket».
Se `FASE8-lys-materialer.md`.

## Udokumentert

Ingen hel del mangler kilde, så klassen `udokumentert` er tom. Disse enkeltverdiene
inngår i geometrien uten at modelldataene eller fasedokumentene oppgir noen kilde. De
står også i `kilder.udokumenterte_verdier`:

| Del | Verdi | Står i |
|---|---|---|
| Støttemurer | Murtykkelse 150 mm | `murer.tykkelse` |
| Støttemurer | Muren går 0,3 m under eksisterende terreng | `bygg_modell.py`, `murer()` |
| Gjerde | Tett plate, 40 mm tykk | `bygg_modell.py`, `murer()` |
| Sokkel | Underkant 310 mm under gulv | `typologi.hoyder.underkant_sokkel` |
| Carport | Dekket er 30 mm tykt | `bygg_modell.py`, `bygg_hus()` |
| Hjørnebord | Står 15 mm ut fra kledningen | `bygg_modell.py`, `bygg_hus()` |
| Vinduer og dører | Karm 40 til 140 mm og glass 80 til 100 mm innenfor kledningsflaten | `bygg_modell.py`, `vegg()` |
| Terreng | Overgangssone 2 m og margin 8 m | `terreng.overgang_ved_grense_m`, `terreng.margin_m` |
| Farger | Dekke, mur, terreng og platå har ingen kilde per farge | `materialer` |

De fleste er små tekniske valg. Murtykkelsen og sokkelen er synlige mål og bør enten
få en kilde eller bekreftes av Aasebø Sag.

Klassifiseringen bygger på det som står skrevet i modelldataene og dokumentene. Den
er ikke kontrollert på nytt mot PDF-tegningene, som ikke ligger i repoet.

## Slik merkes nye deler

1. I `bygg_modell.py`: sett `d.kilde = "<del>"` før boksene eller flatene legges til.
   Alt som bygges etterpå får den delen, til den byttes.
2. I `data/geitevikja.modell.json`: legg delen inn i `kilder.deler` med `navn`,
   `klasse`, `tegning` (liste med tegningsnummer), `tekst`, `begrunnelse` og eventuelt
   `merknad`. `tekst` vises til besøkende og skal følge språkreglene i `CLAUDE.md`.
3. Finnes det ingen dokumentert kilde, er klassen `udokumentert`. En del skal aldri
   stå som `tegning` uten tegningsnummer. Byggeskriptet stopper hvis det mangler.
4. Enkeltverdier uten kilde føres i `kilder.udokumenterte_verdier`.
5. Geometri som lages i nettleseren, uten å gå gjennom GLB-filene, setter
   `userData.kilde = "<del>"` på nettet etter at `viser.js` har lest det inn, og må
   ligge i listen `deler` eller `inne` som `viser.js` sender til kildelaget.
   Uten oppføring vises delen som «Ikke dokumentert».
6. Teksten om trappa gjengir tall fra `interior.trapp`. Kjøres `interior.py` på nytt
   med et annet antall opptrinn, må `kilder.deler.trapp` rettes for hånd.

## Slik bygges det på nytt

Som i `FASE3.md`. Tegningene trengs ikke for dette steget.

```
python3 docs/3d-geitevikja/tools/bygg_modell.py data/geitevikja.modell.json -o /tmp/raa.glb --interior /tmp/inne.glb
npx @gltf-transform/cli@4.5.1 prune /tmp/raa.glb /tmp/ren.glb
npx @gltf-transform/cli@4.5.1 draco /tmp/ren.glb assets/3d/geitevikja.glb
npx @gltf-transform/cli@4.5.1 prune /tmp/inne.glb /tmp/inne-ren.glb
npx @gltf-transform/cli@4.5.1 draco /tmp/inne-ren.glb assets/3d/geitevikja-interior.glb
```

## Kontroll av geometri og vekt

Før endringen ga byggeskriptet på `main` filer som var byte for byte like dem i
repoet. Etter endringen er trekantene de samme: mengden av trekanter med koordinater
og materiale er identisk i de ukomprimerte filene, 43 038 i eksteriøret og 3 298 i
interiøret. Det som er endret, er hvordan trekantene er delt på nett.

| Fil | Før | Etter | Nett før | Nett etter |
|---|---|---|---|---|
| `geitevikja.glb` | 49 092 B | 58 444 B | 26 | 40 |
| `geitevikja-interior.glb` | 49 776 B | 50 772 B | 56 | 56 |

Eksteriøret er altså 9 kB tyngre, fordi mørke deler som før lå i ett nett per etasje
nå er delt etter kilde. Taket i planen er 1,5 MB.

## Testet

Chromium med Playwright mot lokal kopi, på `/prosjekter/geitevikja/` og `/bolig/`, på
skrivebord og med iPhone 13-emulering:

- Ingenting av 3D-visningen eller kildelaget hentes før trykk på «Åpne 3D-modellen».
- Bryteren av og på med mus, berøring, Enter og mellomrom. Vanlige materialer er
  tilbake når den slås av.
- Trykk på en del i modellen gir kildetekst. Listen kan brukes med Tab og piltaster.
- Etasjevalg, dusing av 1. etasje og romvalg virker i kildemodus. Interiør som lastes
  etter at bryteren er slått på, får kildefarger.
- Ingen feil i konsollen, ingen vannrett rulling på mobil.
- Skjermbilder i begge modi er sett gjennom.

## Ikke testet

- Skjermleser. Kildeteksten ligger i et felt med `role="status"`, men er ikke prøvd.
- Fysisk mobil, Safari og Firefox.
- Fargene er ikke prøvd i en simulator for fargeblindhet.
- `render_film.py` er ikke kjørt i sin helhet etter navneendringen. Det er bare
  kontrollert at de nye filene lar seg importere med `bpy`, og at navnene deles riktig.
- Samspill med de andre endringene som gjøres i `viser.js` parallelt.
