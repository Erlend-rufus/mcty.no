# Fase 7: gå inne i boligen

Status: klar for gjennomgang hos MCTY. Bygget i grenen `claude/ga-inne`, parallelt med
omgivelser, kildelag og kommentarer.

3D-visningen har fått en modus «Gå inn». Kameraet står i øyehøyde, 1,6 m over gulvet,
inne i boligen. Besøkende ser seg rundt, går fra rom til rom gjennom døråpningene og
bytter etasje med en knapp. Modusen finnes på begge sidene som har viseren,
`/prosjekter/geitevikja/` og `/prosjekter/geitevikja/bolig/`.

## Hva som er bygget

- `assets/3d/viser-inne.js`: hele modusen. 28 kB, 9 kB gzippet. Hentes sammen med
  modellen, altså først etter trykk på «Åpne 3D-modellen».
- `assets/3d/viser.js`: ett koblingspunkt på åtte linjer, rett før knappene lages. Det
  importerer `viser-inne.js` og gir den scenen, kameraet og funksjonene den trenger.
  Ingenting annet i filen er endret.
- `assets/3d/geitevikja-interior.glb`: bygget på nytt med himlinger. 53 kB, mot 50 kB.
- `docs/3d-geitevikja/tools/bygg_modell.py`: lager himlingene, i gruppene `himling-e1`
  og `himling-e2`. Himlingen i 1. etasje har hull der trappa går opp.
- `docs/3d-geitevikja/tools/render_film.py`: skjuler himlingene fra GLB-filen.
  Skriptet lager sine egne til interiørbildene, som før.
- `data/geitevikja.modell.json`: `navn` på de to husene i `bygg`, og `viser.inne.start`
  med ståsted og blikkretning når besøkende går inn.
- `css/site.css`: stiler for romnavnet, knappene i bildet og gruppen under. Ingen nye
  farger.

HTML-en på sidene er ikke endret. Knappene lages av `viser-inne.js`, så
`tools/lag_sider.py` trenger ikke kjøres på nytt.

## Slik brukes den

- **Inn:** knappen «Gå inn» i gruppen «Inne i boligen» under modellen. Besøkende starter
  i stue og kjøkken i bolig A i det nedre huset, vendt mot sittegruppen og terrassedøra.
- **Se seg rundt:** dra med mus eller finger. På berøringsskjerm snur vannrett sveip
  blikket, mens loddrett sveip ruller siden, som ellers i viseren.
- **Flytte seg:** trykk på gulvet for å gå dit. Veien legges gjennom døråpningene.
  Pilknappene i bildet går og snur så lenge de holdes. På tastatur: piltastene, eller
  W, A, S og D.
- **Hoppe:** romlisten flytter besøkende rett til et rom. Knappene «1. etasje» og
  «2. etasje» bytter etasje på samme sted i planen, i samme bolig. «Nedre hus» og
  «Øvre hus» bytter hus.
- **Romnavn:** står øverst til venstre i bildet og oppdateres når en går inn i et nytt
  rom. Feltet er merket som statusfelt for skjermleser. Arealer vises ikke, og `viser.vis_areal` er
  ikke rørt.
- **Ut:** «Ut til oversikten» står både i bildet og under modellen. Esc gjør det samme.
  Viseren går da tilbake til hele bygget i standard utsiktspunkt.

## Valg

- **Kollisjon fra modelldataene, ikke fra geometrien.** Der en kan stå, regnes ut av
  `interior` i modelldataene. Kantene på romflatene er vegger. Der en dørflate ligger
  inntil en romkant, er det åpning. Trappehullet, trinnene og møblene i `mobler` er
  hindringer. Kameraet holder 0,2 m avstand til alt dette. Det er valgt fordi
  romflatene allerede er kontrollert mot tegningenes arealer, og fordi det ikke krever
  noe fysikkbibliotek.
- **Veifinning i rutenett.** Etasjen deles i ruter på 0,1 m. Et trykk på gulvet gir
  korteste vei i rutenettet, rettet ut der det er fri sikt. Målet legges i ruta nær
  trykket som har mest plass rundt seg.
- **Snur mot rommet ved ankomst.** Ender en med under 1,2 m fri sikt rett fram,
  dreies blikket mot retningen med lengst fri sikt, så en ikke blir stående med
  nesa i en vegg. Det samme gjelder ved etasjebytte.
- **Etasjebytte med knapp.** Trappa er sperret, fordi antall opptrinn er en antakelse,
  se `FASE3.md`.
- **Himlinger i GLB-filen.** De har samme omriss som romflatene og ligger i egne
  grupper, så etasjevisningen ovenfra ikke viser dem. Viseren tegner dem med jevn lys
  farge uten skygge.
- **Innsiden av ytterveggene.** Ytterveggene i modellen er bokser i kledningsfargen.
  Inne i boligen bytter viseren kledningsmaterialet i huset en står i til fargen på
  innerveggene. Det andre huset beholder kledningen, så det ser riktig ut gjennom
  vinduene.
- **Lys.** Sola fra viseren står som før og gir solflekker gjennom vinduene. Inne
  kommer det i tillegg to svake retningslys og et himmellys, slik at vegger i ulik
  retning får ulik tone og hjørnene blir synlige.
- **Bildevinkel.** 62 grader loddrett, mot 38 i oversikten. På høye, smale skjermer
  økes den så bildet er minst 75 grader bredt.
- **Bakgrunn.** Lys gråblå flate mens en er inne, i stedet for sidens mørke flate.
- **Ingen ny three.js-pakke.** Modusen bruker bare det `vendor/three-viser.min.js`
  allerede eksporterer.
- **Redusert bevegelse.** Med `prefers-reduced-motion` finnes det ingen animert
  kameraflytting. Trykk på gulvet flytter rett dit, tastene og pilknappene tar ett
  steg per trykk, og veien ut hopper rett til oversikten.

## Kontroll

Kjørt i Chromium med programvare-GL mot en lokal kopi, med Playwright. 42 kontroller,
alle bestått:

- Skrivebord: starter i stue og kjøkken, dra snur blikket, trykk på gulvet gir gange,
  gange gjennom dørene stue, soverom, bad og tilbake uten å stå i vegg, etasjeknappene,
  romlisten, bytte av hus, holdt pilknapp, ut med knapp og med Esc, og at oversikten
  etterpå har riktig kamera, materialer og etasjevisning uten himling.
- Gjennom vegg: 32 forsøk på å gå rett fram i ulike retninger fra fire rom, 256
  målinger. Ingen havnet nærmere vegg enn 0,2 m eller utenfor boligen.
- Bare tastatur, på `/bolig/`: Tab til «Gå inn», Enter, piltaster, Tab videre til
  knappene i bildet, Esc. Piltastene ruller ikke siden mens modellen har fokus.
- Redusert bevegelse: trykk, taster og veien ut skjer uten animasjon.
- iPhone 13-emulering med berøring: trykk på gulvet, vannrett sveip, loddrett sveip
  ruller siden, holdt pilknapp, etasjeknapp, ut. Trykkflatene er minst 44 px, og siden
  ruller ikke sidelengs.
- Ingen feil i konsollen i noen av kjøringene.
- Skjermbilder innenfra er sett over for stue, soverom, bad, gang og sportsbod i begge
  etasjer. De viser rom med gulv, vegger, himling, vinduer og møbler.

**Ikke testet:** fysisk mobil eller nettbrett, Safari og Firefox, skjermleser, og
bildefrekvens på svak maskinvare. Ingen utenfor prosjektet har prøvd om modusen kan
brukes uten forklaring.

## Kjente svakheter

- **Utsikten ut av vinduene er tom.** En ser tomtas terreng, støttemurene og det andre
  huset, og bak det en ensfarget flate. Omgivelsene bygges i en parallell gren. Når de
  er inne, bør bakgrunnsfargen i `viser-inne.js` (`HIMMEL`) vurderes på nytt, og
  ståstedet i `viser.inne.start` kan flyttes mot terrassedøra.
- **Det ser ut som en arbeidsmodell.** Flatene er ensfargede uten tekstur, møblene er
  bokser, og himlingen er en jevn hvit flate. Det finnes ikke lister, dørblad, karmer
  innvendig, lamper eller sanitærutstyr. Badene er tomme rom med én servant.
- **Lyset er forenklet.** Det er ikke regnet indirekte lys. Rom uten sol får jevnt lys,
  og solflekkene er helt hvite. Skyggekartet dekker hele tomta og er grovt inne.
- **Glasset er en halvt gjennomsiktig flate**, så det som er utenfor ser blekt ut.
- **En kan stå med nesa i veggen.** Avstanden til vegg er 0,2 m. Større avstand stenger
  den trangeste døra i 1. etasje. Tett på en vegg fyller den hele bildet.
- **Terrassen og carporten kan en ikke gå ut på.** Skyvedøra er en åpning i
  ytterveggen, og ytterveggene er ikke med i kollisjonsdataene som åpninger.
- **Sportsboden nås bare fra romlisten.** Den har dør utenfra, ikke fra gangen.
- **Loddrett blikk på berøringsskjerm.** Loddrett sveip ruller siden, så på mobil kan
  en i praksis bare snu seg vannrett. Det er valgt for ikke å låse rullingen.
- **Etasjebyttet er et hopp**, uten overgang. Besøkende havner rett over eller under
  der de sto, og blikket snus dit det er lengst fri sikt.
- **Kollisjonen følger møblene i `mobler`.** De er illustrasjon. Flyttes de, flyttes
  hindringene med.
- **Hjelpeteksten nevner tastatur også på mobil.**
- **Innsiden av ytterveggene får innerveggfargen ved materialbytte.** Vindussmyg og
  utsiden av eget hus får derfor samme farge mens en er inne. Det synes bare der en ser
  eget hus utenfra, for eksempel skilleveggen på terrassen.

## Slik bygges interiøret på nytt

Som i `FASE3.md`. Bygget er kontrollert: uten himlingene gir kommandoene nøyaktig den
filen som lå i repoet fra før.

```
python3 docs/3d-geitevikja/tools/bygg_modell.py data/geitevikja.modell.json -o /tmp/raa.glb --interior /tmp/inne.glb
npx @gltf-transform/cli@4.5.1 prune /tmp/inne.glb /tmp/inne-ren.glb
npx @gltf-transform/cli@4.5.1 draco /tmp/inne-ren.glb assets/3d/geitevikja-interior.glb
```

## Ved sammenslåing med de parallelle grenene

- `viser.js`: koblingspunktet står for seg selv rett før kommentaren `/* Knappene */`.
- `geitevikja-interior.glb`: hvis en annen gren også har bygget filen på nytt, bygges
  den en gang til fra sammenslått `bygg_modell.py` og modelldata.
- Hvis en annen gren setter `scene.background` eller legger inn himmel, bør `HIMMEL`
  i `viser-inne.js` fjernes, så omgivelsene vises også innenfra.
