# Plan: realisme i 3D-modellen for Geitevikja

Mål: 3D-visningen og alle bilder skal se så ekte ut som mulig, og alt som vises skal
fortsatt kunne spores til tegninger eller målte data. Modellen skal kunne brukes som
showcase for 3D-tjenesten.

## Utgangspunkt

- Stillbildene ser ekte ut fordi KI har malt omgivelsene. Det som er malt, er ikke målt,
  og kan ikke dreies på.
- 3D-visningen er målt, men ser ut som klosser. Det skyldes tre ting: vegetasjonen er
  kronetaket som en sammenhengende flate, terreng og hus har ensfargede flater uten
  struktur, og lyset er enkelt.
- Bygg, murer og terreng på tomta er målt på tegning. Terreng, sjø, bygg og vegetasjon
  rundt er målt av Kartverket. Det skal ikke endres.

## Prinsipp

Én scene, to visninger. Samme Blender-scene med samme trær, materialer og terreng
brukes til:

1. **Sanntid i nettleseren**: lettere utgave, lastes stegvis.
2. **Fotokvalitet**: rendret med strålesporing (Cycles), som 360-bilder fra
   utsiktspunktene og som stillbilder og film.

Da henger 3D-visningen og bildene sammen, og bildene blir både realistiske og
etterprøvbare. KI brukes bare til overflater og lys, aldri til hva som står hvor.

## Faser

### Fase A: Trær fra laserdata (data)

- Finn enkelttrær i overflatemodellen minus terrengmodellen: toppunkter, kronehøyde og
  kroneradius (segmentering av kronetaket).
- Klassifiser grovt bartre eller løvtre ut fra kroneform. Usikker klasse skal stå som
  usikker, ikke gjettes.
- Kontroll: antall trær per arealenhet, høydefordeling, og visuell kontroll mot
  klassifiseringskartet.
- Resultat: `docs/3d-geitevikja/data/traer.json` med posisjon, høyde, kronebredde, type
  og sikkerhet.
- Status: gjort, se `FASEA-traer.md`. 933 trær og 1 715 krattpunkter. 78 prosent av
  trærne har type usikker.

### Fase B: Ressursbibliotek (utseende)

- Tremodeller: furu, gran, bjørk og einer, i flere størrelser, med enklere utgaver
  (LOD) for nettleseren.
- Materialer: berg (gneis), lyng, gress, mose, grus, sjø, og husets kledning, glass,
  tak og betong.
- Himmel: HDRI for norsk kystlys.
- Kilde: CC0-ressurser (Poly Haven) der nettverket tillater det, ellers prosedyrisk i
  Blender. Alt dokumenteres med lisens.
- Husfargene er de MCTY-godkjente arbeidsfargene. Struktur legges på uten å endre tone.

### Fase C: Sanntid i nettleseren (etter A og B)

- Trær som instanser med LOD, plassert fra `traer.json`. Erstatter dagens kronetak.
- Teksturert terreng: materiale etter helning, høyde og fuktighet (berg i bratt
  terreng, lyng og gress i slakt).
- Bakt lys fra Blender på hus og terreng, PBR-materialer, HDRI-himmel.
- Stegvis lasting: grovmodell først, detaljer etterpå.
- Vekt: inntil 1,5 MB før modellen kan brukes, inntil 5 MB med alle detaljer.
  Må fortsatt gå på en vanlig mobil.

### Fase D: 360-bilder i fotokvalitet (etter A og B)

- 360-bilder rendret i Cycles fra de åtte utsiktspunktene og tre punkter ute.
- Ingen KI på geometrien. En eventuell KI-bearbeiding av overflater prøves på ett bilde
  først, og brukes bare hvis bygg og terreng er uendret i kantkontrollen.
- Vises i 3D-visningen som egen modus: se rundt, ikke gå.
- Merkes «Illustrasjon».

### Fase E: Stillbilder og film på nytt (etter D)

- Lages fra samme scene, så de viser målte trær og nabobygg i stedet for oppdiktet natur.
- Sammenlignes side om side med dagens stillbilder før de byttes.
- Status: gjort, se `FASE-E-endelig.md`. Ti stillbilder, elleve 360-bilder og filmen er rendret
  på nytt fra scenen, med nye kameraer og lav sol. Ingen KI-bilder er brukt.

### Fase F: Samlet kontroll

- Alle tester på nytt, vekt, mobil, kildelag, kommentarer, sol og AR.
- Kontrollbilder side om side: før, etter, og dagens KI-stillbilder.

## Rekkefølge

- Bølge 1: A og B parallelt.
- Bølge 2: C og D parallelt.
- Bølge 3: E og F.

Alt bygges på grenen `claude/bolge1-samlet` eller grener fra den. Ingenting merges til
`main` uten at eieren sier fra.

## Åpne valg for eieren

- Flybilder (ortofoto) som tekstur på terrenget gir mest realisme, men krever lisens fra
  Norge i bilder. Ikke med i planen før det er avklart.
- Trearten er en tolkning fra kroneform. Det bør sies på siden.
- Høyere vekt gir tregere lasting på mobil. Grensene over er forslag.

## Kjente grenser

- Trær under 2 m, busker og bakkevegetasjon finnes ikke i dataene. De legges på som
  materiale, ikke som målte objekter.
- Skannetidspunktet er ukjent. Trær kan være hogd eller vokst.
- Sanntidsvisningen blir ikke like god som 360-bildene. 360-bildene er der
  fotokvaliteten skal ligge.
