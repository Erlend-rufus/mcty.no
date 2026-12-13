# Fase F

## Terrengkant

Gren: `claude/f-terrengkant`, fra `main`. Gjelder terrenget på tomta i 3D-visningen i nettleseren
(`assets/3d/geitevikja.glb`) og i AR-filene (`assets/3d/ar/`). Blender-scenene, stillbildene,
filmen, 360-bildene og sidetekstene er ikke rørt.

### Feilen

Terrenget på tomta er et rutenett på 0,5 m (`bygg_modell.terreng`). Murene følger ikke rutene.

- **Muren mellom platåene (mur 2 og 3).** Spranget fra kote 23,30 til 24,30 gikk i trapp langs
  rutene, og de skrå trekantene stakk ut foran muren som sagtenner av grus. På øvre side falt
  grusen ned før den nådde muren. Dette er feilen som ble rettet i renderscenen i fase E
  (`tools/scene/plata_mot_mur.py`), men ikke i nettmodellen.
- **Muren langs nedre platå i vest (mur 4 til 7).** Muren står inntil 1,3 m innenfor
  tomtegrensen, mens platået gikk helt ut til grensen. Platået stakk derfor forbi muren og falt
  ned som en bratt flate utenfor, som skjulte muren. Flaten ble tegnet som berg.
- **Muren langs øvre platå i nord (mur 1).** Samme trapp som mellom platåene, men lavere.

### Løsningen

`bygg_modell.py` har fått `mot_mur()`, som kjøres når terrenget bygges med
`terreng(modell, kant_mot_mur=True)`. `bygg()` (nettmodellen) og `lag_ar.py` bruker den.
Uten argumentet gir `terreng()` nøyaktig samme rutenett som før (kontrollert felt for felt), så
`bygg_omgivelser.py`, `bygg_nabobygg.py`, `finn_traer.py` og `scene/terreng.py` er upåvirket.

1. Punkter på lav side av en mur som har fått murens eget platånivå, regnes som terrenget
   utenfor. Grunnlaget står i modelldataene (`murer`): overkant mur ligger på platånivå, og
   høyden er ned til eksisterende terreng. Hvilken side som er høy, leses av terrenget selv.
   Gjelder 77 punkter, alle i stripen mellom muren i vest og tomtegrensen.
2. Hjørnene i trekanter som går på tvers av et sprang ved en mur, flyttes vannrett inn til murens
   midtlinje (`tomt.murlinjer`, fra A10-01). Det er samme grep som i renderscenen. 322 punkter
   flyttes, lengst 0,94 m. Høyden regnes på nytt i det nye punktet med samme regel som resten av
   terrenget: platåpunkter beholder platånivået, punkter utenfor får eksisterende terreng fra
   profilene der de nå står.
3. Trekantene som da står loddrett inne i muren, fjernes der muren dekker dem i hele høyden
   (305 trekanter). 18 loddrette trekanter står igjen: ved nordenden av mur 1, der det
   interpolerte terrenget utenfor ligger inntil 0,38 m over murkronen, og ved sørenden av mur 7,
   der det ligger noen centimeter under murens underkant.

Ingen nivåer, murer eller hus er endret. Rekkevidden er to ruter for flytting og tre ruter for
stripen utenfor muren, regnet fra `terreng.rutenett_m`. Punkter ved enden av en mur flyttes ikke.

### Bygget på nytt

Som i `FASE8-lys-materialer.md` og `FASE8-ar.md`:

```
python3 docs/3d-geitevikja/tools/bygg_modell.py data/geitevikja.modell.json -o /tmp/raa.glb --interior /tmp/inne.glb
python3 docs/3d-geitevikja/tools/bygg_omgivelser.py data/geitevikja.modell.json --data docs/3d-geitevikja/data -o /tmp/omg.glb --adresser
python3 docs/3d-geitevikja/tools/bak_ao.py --hus /tmp/raa.glb /tmp/hus-ao.glb --inne /tmp/inne.glb /tmp/inne-ao.glb --omgivelser /tmp/omg.glb /tmp/omg-ao.glb
npx @gltf-transform/cli@4.5.1 draco /tmp/hus-ao.glb assets/3d/geitevikja.glb
python3 docs/3d-geitevikja/tools/lag_ar.py data/geitevikja.modell.json
```

Før endringen ga de samme kommandoene filer som var byte for byte like dem i `main` (hus,
interiør og omgivelser). Etter endringen er interiørfilen og omgivelsesfilen fortsatt byte for
byte like, så bare husfilen og AR-filene er byttet.

### Vekt

| Fil | Før | Etter |
|---|---|---|
| `assets/3d/geitevikja.glb` | 106 696 byte | 108 348 byte |
| `assets/3d/geitevikja-interior.glb` | 87 388 byte | uendret |
| `assets/3d/geitevikja-omgivelser.glb` | 130 588 byte | uendret |
| `assets/3d/ar/geitevikja-bord.glb` | 698 764 byte | 708 444 byte |
| `assets/3d/ar/geitevikja-bord.usdz` | 586 028 byte | 597 422 byte |
| `assets/3d/ar/geitevikja-full.glb` | 595 724 byte | 592 268 byte |
| `assets/3d/ar/geitevikja-full.usdz` | 494 358 byte | 492 971 byte |

Husfilen har 305 færre trekanter (56 285 etter baking av omgivelseslys, 56 590 før), men veier
1,7 kB mer fordi punktene langs murene ikke lenger ligger i rutenettet. Bordmodellen i AR har 45
flere trekanter fordi sokkelen følger de nye kantene.

Takene i `FASE-C-web.md` målt av `test_sol_utsikt.js`: 553 kB gzippet før modellen kan brukes
(tak 1 500 kB), 1 862 kB med alle detaljer i profilen viseren valgte selv og 2 316 kB i høy
profil (tak 5 000 kB).

### Kontrollbilder

`tools/faseF_terrengkant.js` tar bilder fra faste kameraer i 3D-visningen, med trær og lav vekst
skjult. Bildene ligger i `kontroll/`, før til venstre og etter til høyre, merket «Illustrasjon».
Alle er under 400 kB.

| Fil | Viser |
|---|---|
| `faseF-terrengkant-nedre-mur3.jpg` | Fra nedre platå mot mur 3 |
| `faseF-terrengkant-nedre-mur2.jpg` | Fra nedre platå mot buen i mur 2 |
| `faseF-terrengkant-ovre-mur3.jpg` | Fra øvre platå ned på mur 3 |
| `faseF-terrengkant-ovre-mur2.jpg` | Fra øvre platå ned på buen i mur 2 |
| `faseF-terrengkant-vest.jpg` | Utenfra mot muren langs nedre platå i vest |
| `faseF-terrengkant-nord.jpg` | Utenfra mot muren langs øvre platå i nord |

### Tester

Kjørt på sluttilstanden med `python3 -m http.server 8791` fra repo-rota. Serveren er stoppet.

| Test | Resultat |
|---|---|
| `test_kommentar.js` | kode 0, 0 feil av 38 |
| `test_ar.js` | kode 0, 32 kontroller, «Alt OK» |
| `test_sol_utsikt.js` | kode 0, 49 kontroller, «Alt stemmer» |
| `test_360.js` | kode 0, 123 kontroller, «Alt i orden» |
| `test_sol.mjs` | kode 0, 42 kontroller, «Alt stemmer» |

### Avvik og svakheter

- Muren i vest vises nå som mur i 3D-visningen og i AR. I stillbildene, filmen og 360-bildene fra
  fase E (scene v4 og v5) står det fortsatt en bergflate foran muren, fordi renderscenen bare ble
  rettet mellom platåene. Skal bildene og 3D-visningen vise det samme, må renderscenen få samme
  retting i vest.
- `tools/scene/terreng.py` er ikke endret. Bygges renderscenen på nytt fra bunnen, trengs fortsatt
  `plata_mot_mur.py`, eller så kan `terreng.py` gå over til `terreng(modell, kant_mot_mur=True)`.
  Det krever at `terreng.py` slutter å forutsette et regelmessig rutenett.
- Der mur 2 forlater tomtegrensen i nord, er en kile av nedre platå smalere enn 1 m trukket inn
  til muren.
- På øvre platå ved buen i mur 2 ligger en liten flekk med gress og en senkning innenfor muren.
  Den var der før og er ikke rettet (synes i `faseF-terrengkant-ovre-mur2.jpg`).
- Kanten mellom grus og lyng der tomtegrensen ikke har mur, følger fortsatt rutenettet.
- `FASE8-ar.md` oppgir filvekter og trekanttall for AR-filene fra fase 8. De nye tallene står her.

### Ikke testet

- 3D-visningen er ikke sett i en nettleser med skjermkort eller av et menneske. Bildene og
  testene er fra hodeløs Chromium med programvaretegning.
- AR-filene er ikke åpnet på en telefon. `lag_ar.py` har lest dem inn igjen og kontrollert mål,
  og `test_ar.js` åpner GLB-filene i three.js.
- Netlify-utrulling er ikke prøvd. Grenen er ikke flettet.
