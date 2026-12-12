# Fase 8: lys og materialer i 3D-visningen

Mål: 3D-visningen i nettleseren skal se ut som et sted, ikke en skisse med flate
arbeidsfarger, og henge sammen med stillbildene i `assets/3d/stills/`. Geometrien er
ikke endret på tomta. Alt som er lagt til her, er illustrasjon av lys og overflater.

## Hva som er gjort

| Område | Før | Nå |
|---|---|---|
| Himmel | Svart bakgrunn | Gradert himmel, lysere mot horisonten og varmere ved lav sol. Dis mot horisonten i samme farge. |
| Lys | Hvitt halvkulelys, lineær utskrift | Lys fra himmelen farget etter himmelen, nøytral tonemapping. Sollyset er urørt. |
| Omgivelseslys | Ingen | Bakt per hjørne (attributtet `_AO`) i alle tre GLB-filene. Demper bare lyset fra himmelen, aldri sollyset. |
| Tomta | Lys grønn flate mot mørkere omland | Samme terrengfarge på og utenfor tomta: lyng og gress etter støy, berg der terrenget er bratt. Planert flate vises som grus i bergets gråtone. |
| Vegetasjon | Mørke, spisse topper | Kronetaket er glattet over 2,5 m og kanten rundet over 3 m. Lysere og mindre mettet grønn. |
| Nabobygg | Grå blokker med takform fra punktskyen | Flatt tak på medianhøyden, lys vegg og mørkere tak. 2 157 trekanter mot 5 897. |
| Sjø | Flat mørk flate | Krusninger i normalen, speiling av himmelen etter innfallsvinkel, mørkere bunn inn mot land. |
| Hus | Flate farger | Samme arbeidsfarger. Kledningen har stående bord med fuge, glass og rekkverk speiler himmelen. |
| Kildelag | Omgivelsene uten kildeklasse | Omland, sjø, vegetasjon og nabobygg står som «Hentet fra Kartverket». |

Før- og etterbilder ligger i `kontroll/fase8-for-*.jpg` og `kontroll/fase8-etter-*.jpg`.

## Filer

- `assets/3d/viser-lys.js` (ny): materialer, bakt omgivelseslys, himmel, lyset fra
  himmelen, tonemapping og sjø. Lastes først etter trykk på «Åpne 3D-modellen».
- `assets/3d/viser.js`: tre små koblingspunkt (import, `koble(...)` etter at sola er lagt
  til, `lys.utstyr(...)` for omgivelser og interiør). Ellers urørt.
- `assets/3d/viser-kilder.js`: lytter på `viser:omgivelser`, så delene fra Kartverket
  kommer med når omgivelsesfilen er lastet.
- `docs/3d-geitevikja/tools/bak_ao.py` (ny): baker omgivelseslyset.
- `docs/3d-geitevikja/tools/bygg_omgivelser.py`: flate tak, glattet vegetasjon, fjerde
  ledd i nodenavnene, ingen fargedemping i selve filen (fargene settes i viseren).
- `data/geitevikja.modell.json`: fire nye oppføringer i `kilder.deler` (`omland`, `sjo`,
  `vegetasjon`, `nabobygg`). `materialer` er ikke endret.

## Koblingspunkt for sola

Retningslyset `sol` i `viser.js` eies ikke av denne fasen og står som før. `viser-lys.js`
finner retningslyset i scenen og leser retningen før hver tegning. Flyttes sola, følger
himmelfargen, disen, speilingen i sjøen og styrken på himmellyset med av seg selv.
Trengs en eksplisitt oppdatering, finnes `rot.viserLys.synk()`, der `rot` er
`[data-viser]`-elementet. `rot.viserLys.innstilling` og `rot.viserLys.palett` viser
tallene som er brukt.

Det bakte omgivelseslyset inneholder ikke sol og ikke skygger fra sol. Det sier bare
hvor inneklemt et hjørne er, og virker likt for alle klokkeslett.

Laster ikke `viser-lys.js`, virker viseren som før fase 8 (kontrollert).

## Bygge på nytt

```
pip install numpy scipy trimesh matplotlib mapbox_earcut shapely pillow bpy
python3 docs/3d-geitevikja/tools/bygg_modell.py data/geitevikja.modell.json -o /tmp/raa.glb --interior /tmp/inne.glb
python3 docs/3d-geitevikja/tools/bygg_omgivelser.py data/geitevikja.modell.json --data docs/3d-geitevikja/data \
    -o /tmp/omg.glb --adresser
python3 docs/3d-geitevikja/tools/bak_ao.py --hus /tmp/raa.glb /tmp/hus-ao.glb --inne /tmp/inne.glb /tmp/inne-ao.glb \
    --omgivelser /tmp/omg.glb /tmp/omg-ao.glb
npx @gltf-transform/cli@4.5.1 draco /tmp/hus-ao.glb assets/3d/geitevikja.glb
npx @gltf-transform/cli@4.5.1 draco /tmp/inne-ao.glb assets/3d/geitevikja-interior.glb
npx @gltf-transform/cli@4.5.1 draco /tmp/omg-ao.glb assets/3d/geitevikja-omgivelser.glb
node docs/3d-geitevikja/tools/poster.mjs http://localhost:8765/prosjekter/geitevikja/ assets/3d/geitevikja-poster.jpg
```

Dette erstatter kommandoene i FASE2, FASE3 og FASE7. `prune` trengs ikke lenger:
`bak_ao.py` skriver bare data som er i bruk. Bakingen tar omtrent et halvt minutt og gir
samme resultat hver gang (32 faste retninger per hjørne, rekkevidde 12 m ute og 2,2 m
inne). Store flater deles i trekanter på høyst 1,6 m så lyset kan variere over flaten.
Rekkefølgen er viktig for andre som eksporterer fra byggeskriptene: råfilene fra
`bygg_modell.py` er uendret i form, og `_AO` er et tilleggsattributt som programmer
uten støtte ser bort fra.

## Illustrasjon, ikke fakta

Dette er lagt til for at bildet skal være lesbart, og har ingen kilde i tegninger eller
måledata:

- Bordbredden i kledningen (148 mm), fugene og toneforskjellen mellom bordene.
  Tegningene oppgir ikke bordbredde. Snittfargen er arbeidsfargen fra A40-02.
- Speilingen i glass og rekkverk, og gjennomsikten i dem.
- Fargespillet i terrenget (lyng, gress, berg). Bergfargen følger helningen i
  høydemodellen og et støymønster, ikke kartlagt berg i dagen.
- Grusfargen på den planerte flaten. Dekke på uteplass og parkering er ikke bestemt.
- Fargen på vegetasjon, nabobygg og sjø. Krusningene på sjøen står stille.
- Himmelen, disen og lysstyrken. Været er ikke hentet fra noe sted.
- Det bakte omgivelseslyset. Det er en regnet tilnærming, ikke en lysmåling.

Husfargene er fortsatt arbeidsfargene MCTY har godkjent. NCS- eller RAL-koder finnes
ikke, og ingen overflate i modellen er et produktvalg. Siden sier dette i hjelpeteksten
under modellen: «Farger, overflater, himmel og lys i modellen er illustrasjon, ikke
materialvalg.»

Avvik fra modelldataene, som bør godkjennes:

- Terrenget på tomta og den planerte flaten har i `materialer` egne arbeidsfarger
  (lys grønn). Viseren ser bort fra dem og bruker fargene over, for at tomta ikke skal
  stå som en lys flekk. `materialer` i `modell.json` er ikke endret, så stillbilder og
  andre uttrekk bruker de gamle.
- Nabobygg har flatt tak på medianen av de plane rutene i overflatemodellen
  (`topp_kote` i `data/omgivelser-volumer.json`). Høyeste målte punkt står ved siden av
  (`hoyeste_kote`). Takform vises ikke.
- Vegetasjonen er glattet, så enkelttrær er lavere og bredere enn i laserdataene.
  Den kan ikke brukes til å vurdere utsikt eller skygge fra enkelttrær.

## Vekt

Gzip -9, byte. Alt lastes etter trykk på «Åpne 3D-modellen».

| Fil | Før | Nå |
|---|---|---|
| `vendor/three-viser.min.js` | 163 052 | 163 071 |
| `vendor/draco/` (to filer) | 74 723 | 74 764 |
| `geitevikja.glb` | 25 357 | 67 327 |
| `geitevikja-interior.glb` (ved etasjevalg) | 16 056 | 36 871 |
| `geitevikja-omgivelser.glb` | 110 554 | 121 259 |
| `geitevikja.modell.json` | 14 631 | 15 153 |
| `viser-lys.js` | 0 | 5 713 |
| `viser-kilder.js` og to stilark | 5 120 | 5 229 |
| Sum etter trykk | 409 493 | 489 387 |

Rammen er 600 kB. Økningen er omgivelseslyset: flatene er delt i flere trekanter, og
hvert hjørne har ett tall til. `viser.js` (6,8 kB) og `viser-kommentar.js` lastes med
siden som før. Vendor-pakken er ikke bygget på nytt. `viser-lys.js` bruker bare
symbolene som allerede er der, og kobler seg på standardmaterialet med
`onBeforeCompile`. Posterbildet er tatt på nytt (100 kB mot 86 kB).

## Kontroll

Chromium med programvaretegning (SwiftShader), Playwright, lokal webserver:

- Tre utsiktspunkt og 2. etasje, før og etter, 1280 px bredde. iPhone 13-emulering for
  de tre utsiktspunktene.
- Kildelag av og på: 13 deler fra tegning, 4 fra Kartverket, 4 antatt. Bildet etter at
  laget er slått av, er piksel for piksel likt bildet før det ble slått på.
- `tools/test_kommentar.js`: 38 av 38 kontroller går, også på iPhone-emulering.
- Etasjevalg og romvalg virker med omgivelseslys i interiøret.
- Viseren starter uten feil når `viser-lys.js` blokkeres.
- Ingen 3D-ressurs utover poster, `viser.js` og `viser-kommentar.js` lastes før trykk.
- Ingen feil i konsollen. Eneste varsler er SwiftShaders egne om skjermbildelesing.

## Svakheter

- Bare testet i Chromium med programvaretegning. Ikke testet på en fysisk telefon, i
  Safari eller i Firefox. Skyggeleggingen bruker `fwidth`, som finnes i WebGL 2.
  Bildefrekvens på telefon er ikke målt.
- Visningen er fortsatt en enkel modell, ikke et fotorealistisk bilde. Stillbildene har
  detaljert berg, lyng og kveldslys. Visningen har fargefelt etter støy og middagslys.
  Slektskapet er tydeligere enn før, men bildene er ikke like.
- Vegetasjonen står som store, glatte hauger. De er roligere enn før, men ligner ikke
  trær, og de er mer framtredende enn i stillbildene.
- Kanten på den planerte flaten følger rutenettet i terrenget og er hakkete på nært hold.
- Oppdelingen av flater gir T-kryss i trekantnettet. Det er ikke sett sprekker, men det
  kan gi enkeltpiksler med lys i kanter.
- Omgivelseslyset er per hjørne. Kontaktskygger smalere enn 1,6 m blir uskarpe.
- USDZ og andre uttrekk fra byggeskriptene får ikke med omgivelseslys, himmel eller
  overflatestruktur. De ligger i `_AO` og i `viser-lys.js`.
- `render_film.py` og stillbildene er ikke kjørt på nytt og bruker egne materialer.
- Klasseforklaringen i kildelaget sier «Høydedata fra Kartverket». Det dekker også
  nabobygg og vegetasjon, som er regnet ut fra de samme høydedataene.
