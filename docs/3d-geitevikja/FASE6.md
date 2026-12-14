# Fase 6: lansering

Status: kvalitetskontrollen er gjort. Lanseringskriteriet i `PLAN.md` er ikke oppfylt,
og kan ikke oppfylles uten MCTY. `robots.txt` er ikke endret.

## Kriteriet i planen

| Krav | Status |
|---|---|
| Ingen plassholdere står igjen | Ikke oppfylt. Fem plassholdere på Geitevikja-sidene, se under |
| Arealene er kvalitetssikret | Ikke gjort. Arealene er skjult på sidene til det er gjort |
| Kartlisensen er avklart | Ikke avklart. Kartet er ikke brukt noe sted på sidene |
| `robots.txt` byttet til `Allow: /` | Ikke gjort. Filen skal bare endres når eieren ber om det |

## Kontrollert

Kjørt i Chromium mot en lokal kopi av de tre Geitevikja-sidene.

- **Tilgjengelighet:** axe-core med reglene for WCAG 2.1 A og AA gir ingen brudd. To
  kontrastfeil ble funnet og rettet i `css/site.css`: menyknappen «Selg til oss» hadde
  lys tekst på sandfarget bunn på alle sider, og personvernlinjen i mørke skjema var
  for mørk. Alle bilder har `alt`, alle skjemafelt har `label`. 3D-visningen kan styres
  med tastatur, og film og kamera følger `prefers-reduced-motion`. Det siste er testet
  i fase 2 og 4.
- **Ytelse:** posterbildet er LCP-elementet på inngangen og boligsiden. three.js,
  Draco-dekoderen og GLB-filene hentes først etter trykk på «Åpne 3D-modellen».
  Filmen hentes først når den rulles inn.
- **Lenker:** ingen døde interne lenker på de tre sidene.
- **Språkregler:** ingen utropstegn, lange tankestreker eller superlativer i teksten.
  Det juridiske navnet står bare ved organisasjonsnummeret i bunnen.
- **Illustrasjonsmerking:** brent inn i alle åtte stillbildene og i filmen, og vist som
  merke på 3D-visningen.
- **Indeksering:** sidene har `noindex, nofollow`, og `robots.txt` sperrer fortsatt.

Vekt mot budsjettet i planen:

| Ressurs | Størrelse | Tak |
|---|---|---|
| GLB eksteriør og terreng | 49 kB | 1,5 MB |
| GLB interiør med møbler | 50 kB | 2,5 MB |
| three.js-pakken, gzippet | 164 kB | 600 kB sammen med lastere |
| Draco-dekoder, ukomprimert | 251 kB | regnes inn i taket over |
| Posterbilde | 52 kB | 150 kB |
| Film | 656 kB | 3 MB |
| Bakketekstur | ikke brukt | 800 kB |

## Ikke kontrollert

- **Innsending av skjemaene til Netlify.** Må prøves på publisert side.
- **Fysisk mobil over 4G.** Ytelsen er vurdert ut fra filvekt og emulering.
- **Skjermleser.** Bare automatisk kontroll er kjørt.
- **Den publiserte siden.** Byggemiljøet når ikke Netlify, så alt er testet lokalt.

## Det som gjenstår før lansering

MCTY må gjøre eller bekrefte dette:

1. Pris, ferdigstillelse, framdrift og salgsstart.
2. Adresse, avstander og nærområde.
3. Arealer regnet om etter NS 3940:2023 av megler eller takstmann. Sett deretter
   `viser.vis_areal` til `true` i `data/geitevikja.modell.json`, og kjør
   `python3 docs/3d-geitevikja/tools/lag_offentlig_modell.py` så arealene kommer med i den
   offentlige kopien `assets/3d/geitevikja-modell.json`. Se `FASE-J.md`.
4. Solforhold og utsikt dokumentert på stedet.
5. Forholdet mellom MCTY og tiltakshaver, og hvordan det skal omtales.
6. Svar fra Aasebø Sag på spørsmålene i `oppfolging-til-anders.md`, blant annet antall
   opptrinn i trappa og fargekoder.
7. Gjennomlesing av all tekst på de tre sidene. Den er skrevet som utkast.
8. Kontroll av sidene mot salgsoppgaven når den foreligger.
9. Kartlisens fra Norkart hvis kartet skal brukes som bakketekstur.
10. Én prøveinnsending fra hvert skjema.
11. Punktene i sjekklisten i `README.md`, og til slutt `robots.txt`.
12. Eksteriørbildene: om avstanden til sjøen kan oppgis (57 m fra det nedre huset og
    76 m fra det øvre, målt i Kartverkets høydemodell), og om nabobebyggelse, veier og
    industriområdet i nærheten skal vises eller omtales. Bildene viser i dag bare
    terreng og sjø. Se `FASE4.md`.

To ting bør avgjøres uavhengig av lansering:

- `docs/3d-geitevikja/` publiseres sammen med nettsiden, med e-postutkast og
  arbeidsnotater. En regel i `netlify.toml` kan sperre mappen.
- `data/geitevikja.modell.json` må være offentlig for at 3D-visningen skal virke, og
  den inneholder romarealene fra tegningene selv om sidene ikke viser dem.
