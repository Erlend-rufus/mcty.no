# Fase 7: omgivelser i webviseren

Status: klar for gjennomgang. Ikke godkjent av MCTY.

Webviseren viste tomta på en mørk flate. Nå ligger tomta i terrenget rundt, med sjøen
på kote 0 og med bygg og vegetasjon som enkle volumer der de står i Kartverkets
laserdata. Ingenting utenfor tomta er tegnet for hånd.

## Kilder

Alt er hentet fra Kartverket, lisens CC BY 4.0. Sidene krediterer «© Kartverket».

| Data | Tjeneste | Brukt til |
|---|---|---|
| Overflatemodell (DOM), 1 m | WCS `wcs.geonorge.no/skwms1/wcs.hoyde-dom-nhm-25832`, dekning `nhm_dom_topo_25832` | Bygg og vegetasjon |
| Terrengmodell (DTM), 1 m | WCS `wcs.geonorge.no/skwms1/wcs.hoyde-dtm-nhm-25832`, dekning `nhm_dtm_topo_25832` | Terreng ut til 200 m |
| Terreng og sjøbunn, 5 m og 50 m | `ws.geonorge.no/hoydedata/v1/punkt`, fra før i `data/hoyde.json` | Sjøbunn, og terreng fra 200 m til 3 km |
| Adressepunkter | `ws.geonorge.no/adresser/v1/punktsok` | Bare kontroll, lagres ikke |

Slik ble tjenestene funnet og prøvd:

- `GetCapabilities` på begge WCS-tjenestene svarer. `GetCoverage` med WCS 1.0.0 og
  `format=GeoTIFF` gir 32-bits flyttall med georeferanse. Svaret har 1 m ruter med
  hjørne i nordvest, slik det ble bestilt. `hent_omgivelser.py` kontrollerer dette.
- `GetCapabilities` oppgir `hoydedata.no` som adresse for `GetCoverage`. Den verten
  slipper ikke gjennom nettverket her (403 fra proxyen). Samme kall mot
  `wcs.geonorge.no` virker, så det var ikke nødvendig.
- Punkt-API-et har også overflatemodellen: `/hoydedata/v1/datakilder/dom1/punkt`.
  Det er ikke brukt, fordi WCS gir hele rutenettet i ett kall.

Skannetidspunktet står ikke i svarene og er ikke funnet. Dataene viser området slik det
var da det ble skannet, ikke slik det er i dag.

## Slik bygges det

```
pip install numpy scipy trimesh matplotlib mapbox_earcut shapely pillow
python3 docs/3d-geitevikja/tools/hent_omgivelser.py data/geitevikja.modell.json -o docs/3d-geitevikja/data
python3 docs/3d-geitevikja/tools/bygg_omgivelser.py data/geitevikja.modell.json --data docs/3d-geitevikja/data \
    -o /tmp/omg.glb --adresser --kart docs/3d-geitevikja/kontroll/fase7-klassifisering.png
npx @gltf-transform/cli@4.5.1 draco /tmp/omg.glb assets/3d/geitevikja-omgivelser.glb
```

Fra fase 8 går filen gjennom `tools/bak_ao.py` før Draco, nabobygg har flatt tak og
vegetasjonen er glattet. Se `FASE8-lys-materialer.md` for gjeldende kommandoer.

Filer:

- `tools/hent_omgivelser.py` henter DOM og DTM for 400 x 400 m rundt modellorigo og
  lagrer dem som 16-bits PNG i cm (`data/omgivelser-dom.png`, `data/omgivelser-dtm.png`,
  med `data/omgivelser.json` som forklarer kodingen).
- `tools/bygg_omgivelser.py` bygger GLB-filen og skriver `data/omgivelser-volumer.json`
  med alle bygg (fotavtrykk, høyder, hvor plant taket er) og kontrolltallene under.
- `assets/3d/geitevikja-omgivelser.glb` har fem nett: `terreng`, `fjernterreng`, `sjo`,
  `vegetasjon` og `nabobygg`. Samme koordinatsystem som `geitevikja.glb`.
- `assets/3d/viser.js`: funksjonen `lastOmgivelser` og ett kall. Filen pekes ut med
  `data-glb-omgivelser` på viseren. Mangler attributtet eller filen, virker viseren som
  før, uten omgivelser.
- `tools/poster.mjs` venter på omgivelsene, og posterbildet er tatt på nytt.

## Metode

**Terreng.** Innenfor 400 x 400 m er terrenget et trekantnett av DTM, med 2 m mellom
punktene ut til 90 m fra tomteutsnittet og 4 m utenfor. Fra 200 m til 350 m brukes
10 m, og derfra til 3 km brukes 50 m, begge fra `hoyde.json`. Det fjerne nettet ligger
0,4 m under det nære i skjøten, så det ikke blir glipe.

**Sjø.** DTM ligger på 0,0 til 0,1 over sjø. Sammenhengende flater under 0,3 m som er
større enn 500 m², regnes som sjø. Der senkes terrenget til sjøbunnen fra `hoyde.json`,
minst 0,5 m under kote 0. Havflaten er én flate på kote 0.

**Skjøten mot tomta.** `geitevikja.glb` har sitt eget terreng i et rektangel rundt
tomta. Omgivelsene bruker de samme kantpunktene som det rektangelet, og går en halv
meter inn under det. Utenfor rektangelet går høyden jevnt over til DTM over 12 m, som i
`render_film.py --omgivelser`. Fargen går fra tomtas terrengfarge til en dempet farge
over 40 m.

**Høyde over terreng.** DOM minus DTM. Alt som er 2 m eller høyere regnes som et volum.

**Bygg eller vegetasjon.** Det finnes ikke noe åpent bygningsregister på de vertene
som er tilgjengelige, så skillet er regnet ut av formen:

1. For hver rute måles avviket fra et plan over 3 x 3 m. Tak ligger under 0,20 m,
   trekroner som regel over.
2. Plane ruter som henger sammen i minst 10 m², lukkes og utvides med én rute, fordi
   takkanten sjelden er plan i 1 m ruter.
3. Flaten kalles bygg hvis den er minst 20 m² og minst 35 prosent av den er plan.
4. Resten over 2 m er vegetasjon, etter at striper på én rute er fjernet
   (luftledninger) og flekker under 6 m² er tatt bort.

**Volumene.** Bygg vises med forenklet fotavtrykk (toleranse 1 m) og taket slik
overflatemodellen viser det, i et 2 m rutenett. Vegetasjon vises som kronetaket, i et
2 m rutenett som går ned til bakken i kanten.

**Tomta.** Det som står på selve tomta i dag, vises ikke, fordi tomta bygges ut.

**Farger.** Dempede arbeidsfarger mot sidens mørke flate. Ingen nye farger i CSS.
Kanten av terrenget tones ut mot bakgrunnen med avstanden.

## Målte kontroller

Tallene skrives av `bygg_omgivelser.py` til `data/omgivelser-volumer.json`. Tallene
merket «i nettleseren» er målt på den komprimerte filen etter dekoding, i Chromium.

| Kontroll | Målt | Kjent fra før |
|---|---|---|
| Nærmeste sjø fra nedre hus, i GLB | 55,7 m, retning 261 grader | ca. 57 m, vest (FASE4, 2 m rutenett) |
| Nærmeste sjø fra øvre hus, i GLB | 75,0 m, retning 255 grader | ca. 76 m (FASE4) |
| Samme, målt i nettleseren | 55,7 m og 75,0 m | |
| Samme, målt i DTM-rutene uten trekantnett | 55,2 m og 74,7 m | |
| DTM ved hushjørnene | 23,0 til 23,3 m (nedre), 23,4 til 25,3 m (øvre) | 23 til 25 m (FASE4) |
| DTM langs tomtegrensen | 20,3 til 32,6 m | 20 til 33 m (FASE4), kote 21 til 31 i tegningene |
| Havflaten | kote 0,00 | |
| Sprang i skjøten mot tomtas terreng, før komprimering | 0,000 m | |
| Sprang i skjøten, i nettleseren (286 kantpunkter) | 0,015 m vannrett, 0,014 m loddrett | |
| Avvik fra DTM utenfor overgangen på 12 m | 0,000 m på land | |

Klassifiseringen:

| | |
|---|---|
| Ruter 2 m eller høyere over terreng | 42 301 m² av 160 000 m² |
| Bygg | 45 stykker, 6 498 m² |
| Vegetasjon | 31 490 m² |
| Utelatt (smale striper, små flekker, randen rundt bygg) | 4 065 m² |
| På tomta i dag (1 318 m²) | 248 m² over 2 m, ingen plane flater, altså ingen bygg |

Uavhengig kontroll mot Kartverkets adressepunkter, som ikke er brukt i byggingen:

- 45 adressepunkter ligger i utsnittet, med 15 m rand. 40 av dem ligger på eller innen
  3 m fra et bygg i modellen, 41 innen 10 m.
- 27 bygg på 60 m² eller mer ligger helt innenfor randen. 26 av dem har et
  adressepunkt innen 5 m.

Kontrollen sier at de store plane flatene er bygg. Den sier ikke noe sikkert om små
bygg uten adresse, som naust, garasjer og boder.

Viseren, i Chromium med programvare-GL:

| | |
|---|---|
| Konsollfeil, skrivebord og iPhone 13-emulering | Ingen |
| 3D lastet før trykk | Ingenting (bare posterbildet og `viser.js`) |
| Etasjevelger og romvalg | Virker som før, også med redusert bevegelse |
| Uten omgivelsesfilen (forespørselen avbrutt) | Viseren virker, én advarsel i konsollen |
| Kameraene | Alle står fritt, se under |

Kameraene står over alt som ligger innen 3 m: fugleperspektiv kote 64 mot 21,9,
fra sjøsiden kote 31 mot 17,4, fra parkeringen kote 35 mot 31,9, etasjevisning kote 72
mot 28,9. Kamerabanene i `viser` er ikke endret. To merknader i modelldataene som sa at
omgivelsene ikke er modellert, er rettet.

Vekt:

| Ressurs | Rå | Gzip |
|---|---|---|
| `geitevikja-omgivelser.glb` | 121 kB | 111 kB |
| `geitevikja.glb` | 49 kB | 24 kB |
| three.js og lastere | 651 kB | 163 kB |
| Draco-dekoder | 251 kB | 75 kB |
| Modelldata | 69 kB | 11 kB |
| `viser.js` | 18 kB | 6 kB |
| Sum etter trykk | | 390 kB |
| Interiør, når en etasje velges | 50 kB | 15 kB |
| Posterbilde | 86 kB | |

Taket i planen er 600 kB gzippet. Omgivelsene har 96 812 trekanter.

Kontrollbilder ligger i `kontroll/` med navn som starter på `fase7-`.

## Kjente svakheter

1. **Tomtas eget terreng stemmer ikke med DTM i kanten.** Rektangelet i
   `geitevikja.glb` går 8 m utenfor tomtegrensen, og terrenget der er regnet ut fra
   arkitektens profiler, ikke målt. Langs kanten av rektangelet ligger det fra 7,2 m
   under til 5,9 m over DTM, med median 1,2 m over. Overgangen på 12 m skjuler
   spranget, men terrenget i dette beltet er verken tegningenes eller Kartverkets.
   Nærmeste nabobygg står 5,8 m fra tomtegrensen, altså i dette beltet. Takhøydene på
   byggene er absolutte koter og påvirkes ikke. Rettes ved å klippe tomtas terreng ved
   grensen i `bygg_modell.py` og la DTM ta over. Det krever ny `geitevikja.glb`.
2. **Bygg og vegetasjon er skilt ut fra form, ikke fra et register.** Et bygg med
   ujevnt tak eller under trær kan vises som vegetasjon. En tett, flat hekk kan i
   prinsippet vises som bygg. Ni flater har mellom 35 og 50 prosent plane ruter og er
   de mest usikre. De står i `omgivelser-volumer.json` med feltet `planandel`.
3. **Bygg som står tett, smelter sammen** til ett volum.
4. **Alt under 2 m mangler:** veier, biler, gjerder, hekker, murer, brygger.
   Luftledninger og annet som er smalere enn 2 m, er fjernet.
5. **Vegetasjonen er et kronetak, ikke trær.** Stammer og rom under kronene vises som
   massivt volum. Høyden er glattet litt (1 m), så enkelttopper er noe lavere enn målt.
6. **Skannetidspunktet er ukjent.** Trær kan være felt og bygg kommet til siden.
7. **Strandlinjen er kote 0 i høydemodellen.** Flo, fjære og bølger er ikke med.
   Strandlinjen har 2 m oppløsning nær tomta og 4 m lenger ut.
8. **Volumer finnes bare innen 200 m.** Utenfor vises bare terreng og sjø, med 10 m og
   50 m oppløsning.
9. **Kameraet kan føres inn i terreng eller volumer** utenfor tomta når en roterer
   selv. Sperren mot å komme under terrenget gjelder bare vinkelen.
10. **Skyggene** fra omgivelsene er ikke med. Terrenget nær tomta tar imot skygge fra
    de nye husene.
11. **Filmen og stillbildene** er ikke laget på nytt og viser ikke nabobygg.

## Ikke testet

- Fysisk mobil, ekte skjermkort og lastetid over mobilnett. Alt er kjørt i Chromium
  med programvare-GL.
- Safari og Firefox.
- Netlify-forhåndsvisningen. Sidene er åpnet fra en lokal webserver.
- Om volumene stemmer med stedet i dag. Det krever befaring eller ferske flyfoto.

## Antakelser

- Tersklene i klassifiseringen (2 m, 0,20 m, 20 m², 35 prosent, 6 m²) er valgt ved å
  se på kartet i `kontroll/fase7-klassifisering.png` og på adressekontrollen. De er
  ikke hentet fra en standard.
- Kote 0 i NN2000 er brukt som havflate.
- Det som står på tomta i dag, er antatt fjernet ved utbygging.
