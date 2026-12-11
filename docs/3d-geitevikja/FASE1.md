# Fase 0 og 1: utført

Status: klar for gjennomgang hos MCTY. Ingenting videre er startet.

## Hva som er bygget

- `tools/tolk.py` leser situasjonsplanen og terrengprofilene og skriver seksjonen
  `tomt` i `data/geitevikja.modell.json`: georeferering, tomtegrense, husenes
  fotavtrykk, murenes planlinjer og terrengprofilene i UTM 32N.
- `data/geitevikja.modell.json` er kilden til sannhet. Hver verdi har kilde oppgitt.
- `tools/bygg_modell.py` bygger husene, murene og terrenget og skriver
  `assets/3d/geitevikja.glb`. Skriptet avbryter hvis kontrollmålene ikke stemmer.
- `tools/render.py` lager kontrollbildene i `kontroll/`. Det er en enkel renderer i
  numpy, fordi Blender ikke finnes i byggemiljøet. Bildene er til kontroll, ikke til
  markedsføring.

Slik bygges alt på nytt fra tegningene:

```
pip install pymupdf numpy scipy trimesh matplotlib pillow
python3 docs/3d-geitevikja/tools/uttrekk.py <pdf-mappe>
python3 docs/3d-geitevikja/tools/tolk.py <pdf-mappe> data/geitevikja.modell.json
python3 docs/3d-geitevikja/tools/bygg_modell.py data/geitevikja.modell.json -o assets/3d/geitevikja.glb
python3 docs/3d-geitevikja/tools/render.py data/geitevikja.modell.json <pdf-mappe> -o docs/3d-geitevikja/kontroll
```

## Akseptansekriteriene

| Kriterium | Resultat |
|---|---|
| Kontrollmålene i `uttrekk.py` | Stemmer på alle åtte tegningene |
| Rutenettet mot målestokk 1:500 | Avvik 0,02 % |
| Husflatene i UTM | 14,40 × 8,40 m, begge |
| Fotavtrykk i modellen | 14 400 × 8 400 mm |
| Gesims over planert terreng | 6,49 m, begge hus |
| Gesimskote | 29,79 og 30,79, som på A30-02 |
| Render fra sør mot A40-02 | Se `kontroll/fase1-fasade-sor.png` |
| GLB-størrelse | 729 kB ukomprimert, mot et tak på 1,5 MB |

Alle fire fasadene er lagt ved siden av tegningene i samme målestokk, i `kontroll/`.

## Feil i grunnlaget som ble funnet og rettet

Disse sto i `FUNN.md` og `PLAN.md` fra planleggingen og er rettet der.

1. **Gesimshøyden.** 6 490 er målt fra planert terreng, ikke fra gulv. Over gulv er
   gesimsen 6 240. Gulvene ligger på kote 23,55 og 24,55, ikke 23,30 og 24,30.
2. **Koordinatene.** Rutenettet viser E 286 100 til 286 250, ikke E 298 100.
3. **Tomtegrensen.** 54,87 m er avstanden til strandlinja, ikke en grenseside.
4. **Mur 6 og 7.** Begge ligger på situasjonsplanen. Lengdene i murtabellen var også
   byttet om.
5. **1. etasje.** Den er T-formet, ikke en ren kropp på 8,4 × 8,4 m.
6. **Carporten.** Den har ingen spilevegg. Det mørke feltet er skilleveggen på
   terrassen sett fra siden.

## Hva som er tolkning og ikke måling

- **Terrenget mellom profilene.** Fire profiler er alt som finnes. Flaten mellom dem er
  interpolert. Innenfor tomta er nytt terreng lagt som to platåer på 23,30 og 24,30,
  med skjæring 1,5 m bak øvre hus slik profil 2 og 4 viser.
- **Parkeringen i nordøst.** Profil 5 mangler på A30-02. Modellen viser eksisterende
  terreng der.
- **Terrenget utenfor tomta** er ekstrapolert og kan ikke brukes til noe annet enn
  bakgrunn. Veien, naboene og sjøen er ikke modellert.
- **Farger.** Arbeidsfarger fra tegningenes fyllfarger. Ingen bekreftet kulør.
- **Piper, gjerdehøyde og karmbredde** er avlest fra tegningene, ikke målsatt der.
- **Speiling.** Begge husene er plassert uten speiling.

## Kjente begrensninger i denne fasen

- Ingen innervegger. Man ser tvers gjennom huset gjennom vinduene. Det kommer i fase 3.
- Terrenget har synlige trinn i de bratte skjæringene, på grunn av rutenettet på 0,5 m.
- Dørene er rene flater uten glassfelt.
- GLB-filen er ikke Draco-komprimert. Det gjøres i fase 2.

## Avvik mellom tegningene

Står samlet under `avvik` i modelldataene, og er tatt inn i
`oppfolging-til-anders.md`.
