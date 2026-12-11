# Fase 3: interiør

Status: klar for gjennomgang hos MCTY. Fase 4 er ikke startet.

Innervegger, rom og trapp er lest maskinelt ut av plantegningene A20-02 og A20-03 og
lagt inn i modellen. I viseren kan besøkende velge etasje og trykke på et rom for å se
navn, areal og takhøyde.

## Hva som er bygget

- `docs/3d-geitevikja/tools/interior.py`: leser soneflater, veggflater og trappelinjer
  fra de to plantegningene og skriver seksjonen `interior` i modelldataene.
- `data/geitevikja.modell.json`: ny seksjon `interior` med 20 rom, innervegger,
  innerdører og trapp. Nye materialer `innervegg` og `trapp`. Nytt kamera
  `viser.etasjevisning`.
- `docs/3d-geitevikja/tools/bygg_modell.py`: bygger interiøret til en egen fil med
  `--interior`, kontrollerer romarealene, og skjærer trappehullene ut av etasjeskilleren.
- `assets/3d/geitevikja-interior.glb`: innervegger, romgulv og trapp for begge husene.
  40 kB, lastes først når besøkende velger en etasje.
- `assets/3d/geitevikja.glb`: bygget på nytt med trappehull i dekket. 49 kB.
- `assets/3d/viser.js`: laster interiøret ved behov, viser romliste og rominformasjon,
  og velger rom ved trykk i modellen.
- `assets/3d/vendor/three-viser.min.js`: bygget på nytt med `Raycaster` og `Vector2`.
- `docs/3d-geitevikja/kontroll/fase3-*.jpg`: begge etasjene sett ovenfra i viseren.

## Slik bygges det på nytt

Tegningene ligger ikke i repoet. De åtte PDF-ene fra Aasebø Sag AS må ligge i en mappe.

```
pip install pymupdf shapely numpy scipy trimesh matplotlib mapbox_earcut
python3 docs/3d-geitevikja/tools/interior.py <mappe-med-pdf-er> data/geitevikja.modell.json
python3 docs/3d-geitevikja/tools/bygg_modell.py data/geitevikja.modell.json -o /tmp/raa.glb --interior /tmp/inne.glb
npx @gltf-transform/cli@4.5.1 prune /tmp/raa.glb /tmp/ren.glb
npx @gltf-transform/cli@4.5.1 draco /tmp/ren.glb assets/3d/geitevikja.glb
npx @gltf-transform/cli@4.5.1 prune /tmp/inne.glb /tmp/inne-ren.glb
npx @gltf-transform/cli@4.5.1 draco /tmp/inne-ren.glb assets/3d/geitevikja-interior.glb
```

## Hvordan geometrien er hentet

- **Rom:** ArchiCAD har lagt hvert rom som en farget soneflate i PDF-en. Flaten brukes
  direkte som romgulv. Navn og areal er påskriften som står inni flaten.
- **Innervegger:** de grå fyllflatene innenfor innsiden av ytterveggene. Ytterveggene
  ligger allerede i eksteriørmodellen.
- **Innerdører:** arealet som verken er vegg eller rom. Der står det et veggfelt fra
  2 100 og opp til himling. Høyden er påskriften `9x21` på alle innerdørene.
- **Trapp:** trinnlinjene og de fem svingtrinnlinjene på A20-03. Bolig B leses speilet.
- **Høyder:** himling 2 414 og 2 700 fra A30-01. Gulv 2. etasje 2 886.

## Akseptansekriteriene

| Kriterium | Resultat |
|---|---|
| Alle rom i `FUNN.md` finnes i modellen | 20 rom: 12 i 1. etasje, 8 i 2. etasje, begge boliger |
| Riktig areal | Bygget flate avviker høyst 0,05 m2 fra påskriften på alle innvendige rom og carport. Terrassen avviker 0,40 m2, se under |
| Dukkehusvisningen kan leses uten forklaring | Ikke prøvd på noen utenfor prosjektet. Se kontrollbildene |
| Klikkbare rom med navn, areal og takhøyde fra modelldata | Testet med mus, berøring og romlisten |
| Interiøret under 2,5 MB, lastet ved behov | 40 kB, hentes ikke før en etasje velges. Testet |

Byggeskriptet avbryter hvis et rom avviker mer enn 0,06 m2 fra påskriften.

| Rom | Tegning | Bolig A | Bolig B |
|---|---|---|---|
| Bad, 1. etasje | 8,8 og 9,0 | 8,82 | 9,04 |
| Gang | 7,7 | 7,72 | 7,73 |
| Soverom, 1. etasje | 8,3 | 8,29 og 8,30 | 8,30 og 8,29 |
| Sportsbod | 5,0 | 5,01 | 5,01 |
| Carport | 18,0 | 18,04 | 17,97 |
| Stue/kjøkken | 35,8 | 35,82 | 35,82 |
| Soverom, 2. etasje | 12,0 | 12,05 | 12,04 |
| Bad og toalett, 2. etasje | 4,8 | 4,82 | 4,82 |
| Terrasse | 8,6 | 9,00 | 9,00 |

Testet i Chromium, på skrivebord og med iPhone-emulering: lasting ved behov, trykk på
rom, drag uten romvalg, romlisten, bytte av etasje og redusert bevegelse. Ingen feil i
konsollen.

## Tolkninger og avvik

- **Antall opptrinn i trappa er en antakelse.** Tegningene målsetter det ikke, og
  snittene skjærer ikke gjennom trappa. Plantegningen viser 16 inntrinn. Modellen har
  16 opptrinn à 180,4 mm, der det siste inntrinnet ligger i plan med gulvet i
  2. etasje. Alternativet er 17 opptrinn à 169,8 mm.
- **Inntrinnene er 198 mm dype i de rette løpene.** Det er lest av tegningen og bygget
  slik. Det er grunnere enn vanlig for en boligtrapp, og bør bekreftes med Aasebø Sag.
- **Trinnene er bygget som massive blokker.** Tegningene viser ikke vanger, rekkverk
  eller om trappa har åpne opptrinn.
- **Terrassen er 9,00 m2 i modellen, 8,6 på tegningen.** Modellflaten er hele dekket
  mellom skillevegg og gavl. Tegningens areal er trolig målt innenfor rekkverket.
  Viseren oppgir tegningens tall.
- **Veggene rundt trapperommet i 2. etasje er bygget i full høyde.** Tegningen viser
  dem som vegg, men oppgir ikke om de er lave rekkverksvegger.
- **Det som heter Bad i bolig A i 2. etasje, heter Toalett i bolig B.** Modellen følger
  påskriften på A20-03. Planen er lik i begge.
- **Bakveggen i 1. etasje er 233 mm innenfor mållinja, de andre ytterveggene 209.**
  Forskjellen på 24 mm ligger som en tynn veggflate i interiøret.
- **Fast innredning, møbler og sanitærutstyr er ikke med.** De står på tegningene som
  symboler uten høyder.
- **«Uten tak» viser 2. etasje ovenfra med hele bygget rundt.** 1. etasje ligger under
  dekket og vises med valget «1. etasje».

## Må avklares før publisering

- **Arealene vises til besøkende.** `PLAN.md` sier at arealer ikke skal publiseres før
  de er kontrollert mot NS 3940:2023. Viseren merker dem som arkitektens påskrift, men
  kontrollen er ikke gjort.
- **Fargene på innervegger og trapp er arbeidsfarger.** Gulvfargene er sonefargene fra
  plantegningene, ikke materialvalg.
- Punktene i `FASE2.md` står fortsatt: teksten på siden, fargene og avklaringene med
  Aasebø Sag.
