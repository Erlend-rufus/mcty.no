# Fase 4: film og stillbilder

Status: første versjon er bygget. Kriteriet i `PLAN.md` er ikke oppfylt, se under.

Film og stillbilder er rendret i Blender (Cycles) fra de samme GLB-filene som
webviseren bruker. Kameraer, dato og klokkeslett ligger i modelldataene.

## Hva som er bygget

- `docs/3d-geitevikja/tools/render_film.py`: importerer GLB-filene i Blender, setter sol
  for tomtas posisjon og rendrer stillbilder og filmbilder.
- `docs/3d-geitevikja/tools/etterarbeid.py`: brenner «Illustrasjon» inn i hvert bilde og
  i filmen, og komprimerer.
- `data/geitevikja.modell.json`: ny seksjon `film` med seks kameraer, kamerabanen og
  tidspunktet for sola.
- `assets/3d/film/geitevikja.mp4`: gjennomflyging, 24 sekunder, 960 x 540, uten lyd.
- `assets/3d/film/geitevikja-poster.jpg`: første bilde i filmen.
- `assets/3d/stills/*.jpg`: seks stillbilder, 1600 x 900.
- `prosjekter/geitevikja/index.html` og `css/site.css`: seksjonene «Film» og «Bilder».

## Slik bygges det på nytt

```
pip install bpy pyproj pillow numpy scipy trimesh mapbox_earcut
cd docs/3d-geitevikja/tools
python3 bygg_modell.py ../../../data/geitevikja.modell.json -o /tmp/raa.glb --interior /tmp/inne.glb
python3 render_film.py ../../../data/geitevikja.modell.json /tmp/raa.glb /tmp/inne.glb /tmp/ut
python3 etterarbeid.py /tmp/ut ../../..
```

`--prove` rendrer små bilder med få stråler, for å se på utsnittene før full rendring.

## Sol

Solretningen er regnet ut med NOAA-formlene for tomtas posisjon, 60,350 N og 5,124 Ø,
den 15. juni 2027 klokka 17.00 norsk sommertid: asimut 245,8 grader, høyde 39,4 grader.
Tidspunktet er valgt fordi ettermiddagssola står på terrassefasadene. Det er ikke en
solstudie.

## Akseptansekriteriene

| Kriterium i `PLAN.md` | Resultat |
|---|---|
| Fotorealistisk film og stillbilder | Ikke oppfylt. Bildene er rene modellrendre med flate arbeidsfarger |
| Filmen ligger i hero | Avvik. Filmen ligger i egen seksjon under 3D-visningen, se under |
| Én gjennomflyging på 20 til 30 sekunder, uten lyd | 24 sekunder, uten lydspor |
| Seks til åtte stillbilder | Seks, men ikke de planen lister, se under |
| Alle merket «Illustrasjon» i selve bildet | Brent inn i alle seks bildene og i hvert filmbilde |
| Reell solvinkel for stedet | Regnet ut, se over |
| Film under 3 MB | Se vekttabellen |

Vekt:

| Ressurs | Størrelse | Tak i planen |
|---|---|---|
| Film, 576 bilder, H.264 | 656 kB | 3 MB |
| Posterbilde til filmen | 24 kB | 150 kB |
| Stillbilder, seks stykker | 42 til 92 kB hver, 360 kB til sammen | ikke satt |

Filmen ble først rendret i 1280 x 720, men det tok 9 sekunder per bilde på fire
prosessorkjerner. Den er derfor rendret i 960 x 540 med 16 stråler, 2,8 sekunder per bilde.

Testet i Chromium: filmen hentes ikke før den rulles inn i synsfeltet, den starter da
av seg selv, pauseknappen virker, og med redusert bevegelse starter den først ved trykk.

## Avvik fra planen

- **Bildene er ikke fotorealistiske.** Det mangler materialer med struktur, vegetasjon,
  omgivelser og himmel. Planen legger dette til Higgsfields Blender-miljø. Det er ikke
  brukt, fordi det koster kreditter og fargene ikke er godkjent.
- **Fargene er ikke godkjent av MCTY.** Risikotabellen i planen sier at fargene skal
  godkjennes før film produseres. Filmen er laget likevel, som en arbeidsversjon.
- **Interiørbildene mangler.** Planen lister stue mot terrassen, kjøkken, soverom og
  bad. Rommene er tomme, uten kjøkken, innredning og møbler, så bildene ville vist bare
  vegger. I stedet er det to bilder som viser planløsningen ovenfra uten tak.
- **Filmen ligger ikke i hero.** Hero på prosjektsiden er 3D-visningen med posterbilde,
  og planen krever at førstevisningen ikke venter på tunge ressurser. Filmen hentes
  først når den kommer i synsfeltet, og starter ikke ved redusert bevegelse.
- **Terrenget er et utsnitt.** Rundt utsnittet ligger en nøytral flate i terrengfargen,
  så kanten ikke står mot åpen himmel. Flaten er ikke terreng fra tegningene.
- **Himmelen er en ensfarget flate.**

## Hva som trengs for å oppfylle kriteriet

1. MCTY godkjenner fargene, eller Aasebø Sag oppgir NCS- eller RAL-koder.
2. Avgjørelse om møblering og kjøkken skal modelleres som illustrasjon.
3. Avgjørelse om Higgsfield skal brukes til materialer, vegetasjon og lys.
4. Kartrettighetene avklares før bakketekstur legges inn.
