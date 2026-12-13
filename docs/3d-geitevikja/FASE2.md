# Fase 2: webviser

Status: klar for gjennomgang hos MCTY. Fase 3 er bygget oppå, se `FASE3.md`.

Siden ligger på `/prosjekter/geitevikja/`. Den er ikke lenket fra andre sider og har
`noindex`, fordi tekst, farger og avklaringene med Aasebø Sag ikke er godkjent.

## Hva som er bygget

- `assets/3d/viser.js`: viseren. Prosjektuavhengig, alt leses fra modelldataene og GLB-filen.
- `assets/3d/vendor/`: three.js r187 med OrbitControls, GLTFLoader og DRACOLoader i én
  fil, og Draco-dekoderen. Ligger lokalt, ingen CDN.
- `assets/3d/geitevikja.glb`: samme geometri som i fase 1, nå delt i gruppene `e1`,
  `e2` og `tak` per hus, og Draco-komprimert. 49 kB, mot 729 kB før.
- `assets/3d/geitevikja-poster.jpg`: posterbildet, tatt fra viseren selv med `tools/poster.mjs`.
- `data/geitevikja.modell.json`: ny seksjon `viser` med utsiktspunktene.
- `css/site.css`: stiler for viseren lagt til nederst. Ingen nye farger.

## Slik bygges det på nytt

```
python3 docs/3d-geitevikja/tools/bygg_modell.py data/geitevikja.modell.json -o /tmp/raa.glb
npx @gltf-transform/cli@4.5.1 prune /tmp/raa.glb /tmp/ren.glb
npx @gltf-transform/cli@4.5.1 draco /tmp/ren.glb assets/3d/geitevikja.glb
python3 -m http.server 8765 &
node docs/3d-geitevikja/tools/poster.mjs http://localhost:8765/prosjekter/geitevikja/ assets/3d/geitevikja-poster.jpg
```

three.js-pakken er bygget slik, med `three@0.187.0` og `esbuild@0.28.2`:

```
// entry.js
export { Scene, PerspectiveCamera, WebGLRenderer, Color, HemisphereLight, DirectionalLight,
  Vector3, Box3, Spherical, MeshBasicMaterial, DoubleSide, Raycaster, Vector2, REVISION } from 'three';
export { OrbitControls } from 'three/addons/controls/OrbitControls.js';
export { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
export { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';

npx esbuild entry.js --bundle --minify --format=esm --target=es2020 --outfile=assets/3d/vendor/three-viser.min.js
```

Dekoderen er `draco_decoder.wasm` og `draco_wasm_wrapper.js` fra
`three/examples/jsm/libs/draco/gltf/`. Trenger viseren flere three.js-symboler, må de
legges til i `entry.js` og pakken bygges på nytt.

## Akseptansekriteriene

| Kriterium | Resultat |
|---|---|
| Rotasjon, zoom og flytting | Virker med mus, berøring og tastatur |
| Faste utsiktspunkter | Tre: fugleperspektiv, fra sjøsiden, fra parkeringen |
| Etasjevelger | Hele bygget, 1. etasje, 2. etasje, uten tak |
| Fungerer uten WebGL | Posterbildet blir stående med forklarende tekst. Testet |
| Kameraet havner ikke under terrenget | Testet, laveste vinkel er 87 grader fra loddlinja |
| Førstevisning venter ikke på 3D | Ingenting av 3D lastes før besøkende trykker på knappen |

Vekt, målt som filstørrelse og gzip:

| Ressurs | Rå | Gzip | Tak i planen |
|---|---|---|---|
| GLB | 49 kB | 24 kB | 1,5 MB |
| three.js og lastere | 650 kB | 163 kB | 600 kB gzippet |
| Draco-dekoder | 251 kB | 75 kB | inngår i taket over |
| Posterbilde | 52 kB | | 150 kB |
| viser.js | 11 kB | 4 kB | |
| Modelldata | 28 kB | 6 kB | |

Før trykk laster siden HTML, CSS, posterbildet og `viser.js`, til sammen rundt 110 kB.
Etter trykk hentes rundt 270 kB gzippet.

**Ikke målt:** lastetid på en fysisk mobil over 4G. Kriteriet er vurdert ut fra vekten,
ikke fra en måling på enhet. Testene er kjørt i Chromium med programvare-GL, på
skrivebord og med iPhone 13-emulering.

## Avvik fra planen

1. **«Fra terrassen» er utelatt.** Omgivelsene utenfor tomta er ikke modellert, så
   utsikten fra terrassen var en tom flate. Viseren støtter kameratypen, og punktet
   kan legges inn i `viser.utsiktspunkt` når sjø og omgivelser finnes.
   Lagt inn i fase 8, se `FASE8-sol-utsikt.md`.
2. **«Fra veien» heter «Fra parkeringen».** Tegningene dokumenterer parkeringen i
   nordøst, ikke hvor veien går.
3. **«Fra sjøen» heter «Fra sjøsiden»**, og kameraet står på kote 31, ikke ved
   vannflaten. Terrenget mellom tomta og sjøen er ikke modellert.
4. **Modellen starter ved trykk, ikke ved rulling.** Viseren ligger øverst på siden,
   så start ved rulling ville lastet 3D for alle med én gang.
5. **Musehjulet zoomer bare med Ctrl eller Cmd.** Ellers ville viseren stjålet
   rullingen på siden. På berøringsskjerm ruller loddrett sveip siden, vannrett sveip
   roterer, og to fingre zoomer.
6. **Ingen automatisk rotasjon.** Viseren tegner bare når noe endres. Med
   `prefers-reduced-motion` hopper kameraet rett til nytt utsiktspunkt.
7. **JavaScript-reserven for Draco er ikke lagt ved** (512 kB). Nettlesere med WebGL
   har WebAssembly.

## Kjente begrensninger

- Etasjevelgeren viser tomme skall. Innervegger og rom kommer i fase 3. Gulvet i
  2. etasje er den mørke etasjeskilleren sett ovenfra.
- Terrenget har fortsatt synlige trinn i skjæringene.
- Fargene er arbeidsfarger og er ikke godkjent.
- Bakgrunnen er sidens mørke flate. Himmel, sjø og naboer finnes ikke i modellen.
- Hjelpeteksten under viseren nevner Ctrl og høyreklikk også på mobil.
- Teksten på siden er et utkast. Forholdet til Fibonacci AS er ikke omtalt.
