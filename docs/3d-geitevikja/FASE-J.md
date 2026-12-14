# Fase J: forbedringer før lansering

Åtte avgrensede punkter. Hvert punkt har sin egen commit på grenen `claude/forbedringer`.

## 1. Arealer ut av offentlig data

Før: nettsiden lastet `data/geitevikja.modell.json` direkte. Filen inneholder romarealer
lest av tegningene (`areal_tegning`, `areal_polygon`), selv om `viser.vis_areal` er false
og tallene ikke vises. Alle kunne hente filen og lese arealene.

Nå:

- `docs/3d-geitevikja/tools/lag_offentlig_modell.py` lager `assets/3d/geitevikja-modell.json`.
  Kopien har bare delene viseren leser (`modellorigo`, `bygg`, `typologi.hoyder`,
  `materialer.kledning`, `interior`, `mobler`, `viser`, `kilder`, `tomt.bygg`), uten
  arealfelt, `_merknad`, `kilde` per felt, `antakelse` og `historikk`. Delen `kilder` er
  kildelaget som vises i viseren, og er med som før. Kopien er 34 kB mot 103 kB.
- Begge sidene med viser (`prosjekter/geitevikja/` og `bolig/`) laster kopien.
- `netlify.toml` har en 404-regel for `/data/*`, lik regelen for `/docs/*`. Kildefilen
  ligger der den lå, så byggeskriptene er uendret.
- Utvalget er kontrollert ved å spore hvilke felt viseren faktisk leser i nettleseren
  (alle knapper og lister på begge sidene). Ingen leste felt mangler i kopien.

Kopien må lages på nytt hver gang kildefilen endres:

    python3 docs/3d-geitevikja/tools/lag_offentlig_modell.py
    python3 docs/3d-geitevikja/tools/lag_offentlig_modell.py --sjekk   # feiler hvis kopien er utdatert

Slå på arealer senere: sett `viser.vis_areal` til `true` i kildefilen og kjør skriptet.
Da følger `areal_tegning` med i kopien, og viseren viser arealet i romopplysningene.
`areal_polygon` er et kontrolltall og publiseres aldri.

Merk: 404-regelen virker først når endringen er publisert. Og den gjelder bare nettsiden.
GitHub-repoet er offentlig, så kildefilen med arealene kan fortsatt leses der, også i
historikken. Skal arealene være utilgjengelige, må repoet gjøres privat eller kildefilen
flyttes ut av repoet. Det er ikke gjort her, og må avgjøres av eieren.

## 2. Kontrast

axe-core fant 8 kontrastbrudd (WCAG AA) på forsiden og 5 på Vi kjøper eiendom. Rettet med
tekstfarger, ikke med merkefargen. Sand `#C7B287` er uendret som bakgrunn på knapper og som
dekor.

| Sted | Før | Etter | Forhold |
| --- | --- | --- | --- |
| «Selg til oss» i menyen på forsiden | lys tekst `#F2F0EA` på sand | mørk tekst `#1A1712` på sand, som de andre sidene | 1,8 til 8,6 |
| Etikett «Vi kjøper eiendom» og tallene 1 til 3 i lys seksjon | `#8A6F44` | `#7C6239` | 4,2 til 5,0 |
| Etiketter og personverntekst i det lyse skjemaet | `#6E6A60` | `#666258` | 4,3 til 4,8 |
| Vi kjøper eiendom, nederste blokk: overskrift, ingress og kontaktlinje | mørk tekst på mørk bakgrunn (1,2 til 3,7) | sidens lyse tekstfarger | 7,3 til 17 |

Det siste var en feil, ikke et fargevalg: blokka gjenbrukte klassen for den lyse seksjonen
på mørk bakgrunn, så overskriften var nesten usynlig.

I tillegg, uten synlig endring: forsiden har fått `<main>`, og «Geitevikja» på Prosjekter er
`h2` i stedet for `h3` (overskriftsrekkefølge). Helsidebilder før og etter har samme høyde
og bredde.

Før og etter: `docs/kontroll/kontrast-for-etter.jpg`. axe-core 4 med reglene for WCAG 2.0,
2.1 og 2.2 nivå A og AA og «best practice», på alle ti sidene i `sitemap.xml`, i 1280 og
390 bredde: 0 brudd. Det axe ikke kan avgjøre selv (tekst over bilde og video, video uten
teksting) står som før og må vurderes med øynene.

## 3. Ytelse

Lighthouse 13 mot lokal server (`python3 -m http.server`, uten komprimering og HTTP/2, så
tallene er forsiktige sammenlignet med Netlify). Ytelse, og største innholdsbilde (LCP):

| Side | Mobil før | Mobil etter | Desktop før | Desktop etter |
| --- | --- | --- | --- | --- |
| Forsiden | 99 (1,6 s) | 100 (1,5 s) | 100 (0,5 s) | 100 (0,4 s) |
| `/prosjekter/geitevikja/` | 91 (3,4 s) | 98 (2,2 s) | 99 (0,8 s) | 100 (0,8 s) |
| `/prosjekter/geitevikja/bolig/` | 81 (5,1 s) | 95 (2,8 s) | 99 (1,0 s) | 100 (0,8 s) |

Tilgjengelighet og beste praksis er 100 på alle seks før og etter. SEO er 69 fordi sidene
har `noindex` med vilje. Bildeforskyvning (CLS) er 0,00 før og etter.

Gjort:

- Stillbildene og posteren til 3D-visningen har fått en utgave på 800 px ved siden av
  originalen på 1600 px, og sidene bruker `srcset` og `sizes`. Mobil henter rundt 65 kB per
  bilde i stedet for rundt 300 kB. Skjermer som trenger det, får fortsatt originalen, så
  bildekvaliteten er uendret. Originalene er ikke rørt.
- Portrettene har fått en utgave på 320 px, `width` og `height`, og `loading="lazy"`.
  Kontaktkortet (64 px) henter 30 kB i stedet for 173 kB.
- `docs/3d-geitevikja/tools/lag_bildevarianter.py` lager utgavene på nytt når et bilde byttes.
- `netlify.toml`: `Cache-Control` på ett døgn for stillbilder, film, teksturer, himmel og
  delingsbilder. Skript, stilark og JSON er ikke med, så et nytt opplegg ikke blandes med
  gamle filer. Sikkerhetsheaderne er ikke rørt.

Ikke gjort, med vilje:

- Skriftene hentes fra Google Fonts, og stilarket derfra blokkerer første visning i rundt
  0,8 s på treg mobil. Å legge skriftene på eget domene fjerner dette, men er en større
  endring enn «trygt og enkelt». Det gjør også at besøkendes IP-adresse ikke lenger går
  til Google, så det bør vurderes sammen med personvernerklæringen.
- Stilarket `css/site.css` har regler som ikke brukes på alle sider (rundt 24 kB). Det er
  ikke delt opp.
- 360-bildene, modellfilene og three.js har ingen mellomlagring ut over Netlifys standard.

## 4. Safari-motor (WebKit): ikke testet

Playwright WebKit lot seg ikke installere i arbeidsmiljøet. `npx playwright install webkit`
stoppet fordi nedlastingen fra `cdn.playwright.dev` og
`playwright.download.prss.microsoft.com` ble avvist av nettverksreglene (403). Punktet er
derfor hoppet over, og ingenting i denne fasen er kontrollert i Safari-motoren.

Det som bør prøves på en ekte iPhone eller i WebKit før lansering: forsiden,
Geitevikja-sidene, 3D-visningen, 360-omvisningen, sol-glidebryteren, filmen og skjemaene.
Kommandoen når nedlasting er tillatt:

    npx playwright install webkit

Testene i `tools/` starter Chromium. Bytt `chromium` med `webkit` i `require('playwright')`
og fjern `ARGS` for å kjøre dem i WebKit.

## 5. «Mål og planløsning» (`viser-inne.js`)

Modusen virket ikke i det hele tatt: «Gå inn» stoppet med
`T.MeshLambertMaterial is not a constructor`, fordi materialet ikke var med i den
skreddersydde three.js-pakken. Det er lagt til i `tools/vendor/entry.js`, og
`assets/3d/vendor/three-viser.min.js` er bygd på nytt med `tools/vendor/bygg.sh`
(657 638 til 659 502 byte).

Gjennomgang med skjermbilder av alle 16 rom på skrivebord og mobil ga disse rettelsene:

- Målmerkene ble vist gjennom vegger, også for rom i naboboligen, så samme romnavn kunne
  stå to ganger i bildet. Et merke vises nå bare for rommet en står i, eller for rom en
  har fri sikt inn i gjennom en døråpning (`siktVegg` i planen, som bare regner vegger
  og ikke møbler).
- Merker som ville blitt kuttet av bildekanten, eller havnet oppå romnavnet, pilknappene
  eller et annet merke, skjules. Det nærmeste merket vinner.
- Rommet en står i hadde ingen mål, fordi merket ligger på gulvet under kameraet. Målene
  står nå sammen med romnavnet øverst til venstre, for eksempel
  «Soverom 1, bolig A, 1. etasje. 2,5 × 3,3 m».

Mål vises bare for rom som er rektangler i planen. Stue/kjøkken og enkelte bad og ganger
har en annen form og vises uten mål. Arealer vises ikke (se punkt 1). Kameraet sto ikke
inne i vegger i noen av rommene. Merket «Illustrasjon» ligger over bildet i hele modusen.

Test: `node docs/3d-geitevikja/tools/test_inne.js http://localhost:8765 <mappe>` går inn,
besøker alle rom på skrivebord og mobil og kontrollerer kameraplass, romnavn, mål, at
merker ikke overlapper eller stikker utenfor, at arealer ikke vises, merkingen og Escape.

## 6. Markørene i 360-omvisningen står i døråpningene

Markørene sto i rett linje mot naborommets kamerapunkt, så de kunne se ut til å stå på en
vegg. Nå regner `passasje` i den nye filen `assets/3d/viser-360-vei.js` ut hvor en faktisk
går, fra modelldataene:

| Vei | Markøren står |
|---|---|
| Dør mellom rommene (`interior.etasjer[].dorer`) | midt i døråpningen, den første døra på veien |
| Mellom etasjene (`interior.trapp`) | på nederste trinn sett nedenfra, øverste trinn sett ovenfra |
| Stue og terrasse (ingen innvendig dør) | der linja mellom punktene går gjennom fasaden, altså i skyvedøra |
| Samme rom, eller hvert sitt hus | i naboens ståsted, som før |

Markøren står 0,9 m over gulvet, men aldri mer enn rundt 15 grader under øyehøyde, så en
åpning tett ved ståstedet ikke havner under bildekanten. To naboer gjennom samme åpning
(stue og kjøkken sett fra soverommet) står over hverandre. Ved hopp åpnes neste bilde med
blikket i gangretningen, som før.

Naboene er rettet ett sted: badet i 2. etasje i bolig A har døra mot soverommet, ikke mot
kjøkkenet, så badet er nå nabo med soverommet.

Veifinneren ligger i egen fil og hentes første gang et bilde har markører, så koden for
360-visningen holder vektgrensen i `test_360.js` (20 kB komprimert). Filen selv er 2,3 kB.

Kontrollert i alle 14 panoramaene, ett skjermbilde per markør:
`kontroll/faseJ-markorer-1.jpg` og `kontroll/faseJ-markorer-2.jpg`. `test_360.js` kontrollerer
i tillegg at hver markør gjennom en dør ligger innenfor en døråpning i modellen, at veien
mellom etasjene går i trappa og at fri sikt bare brukes der det er riktig.

Svakt: terrassemarkøren mot det andre huset peker fortsatt i rett linje, gjennom eget hus.

## 7. Full omvisning i alle fire boligene

Fram til nå hadde bare bolig A i nedre hus og bolig B i øvre hus alle rommene. De to andre
hadde terrasse og stue. Nå har alle fire full omvisning, 28 punkter i fire deler:

| Del | Punkter |
|---|---|
| Nedre hus, bolig A | 8 (som før) |
| Nedre hus, bolig B | 6: terrasse, stue, kjøkken, soverom 2. etasje, gang og trapp, soverom 1. etasje |
| Øvre hus, bolig A | 8: terrasse, stue, kjøkken, bad og soverom 2. etasje, gang og trapp, soverom og bad 1. etasje |
| Øvre hus, bolig B | 6 (som før) |

De ti nye punktene står i `data/geitevikja.modell.json` under `viser.panorama.inne`, med samme
kamerapunkt i byggets lokale mm som samme boligtype i det andre huset. Rekkefølge og naboer står
under `viser.panorama.omvisning`. Terrassene er naboer med stuen i egen bolig, naboterrassen i
samme hus og terrassen rett overfor i det andre huset.

Markørene bruker veifinneren fra punkt 6 uten endringer i reglene. To ting er lagt til fordi
det nå er flere naboer per bilde: markører gjennom samme åpning står over hverandre, og
markørene mot en annen bolig har boligen eller huset i navnet («Bolig B, terrassen»,
«Øvre hus, terrassen»).

### Rendring

Samme oppskrift som fase H (`FASE-H.md`, kjørebok i `FASE-C-gpu.md`): `rendre_360.py` fra
`geitevikja-v7.blend`, 8448 x 4096, 256 stråler, på en leid L40S. Scenen lå alt i
`/workspace/mcty-gpu/faseg/` og ble lenket inn. Først alle ti i prøvekvalitet (11 s hvert) for
å se at kameraene sto riktig og at rommene var møblert, så full kvalitet (rundt 3 min hvert).
Leien kostet 43,3 kreditter (37 min, hvorav 31 min rendring). EXR-filene ligger i `/home/user/mcty-ressurser/faseJ/exr/`.

Fremkalling lokalt, som før, til samme formater (webp i 1024, 2048 og 4096, og fliser i 8192):

    flock /home/user/mcty-ressurser/render.lock \
      python3 docs/3d-geitevikja/tools/scene/fremkall_360.py fremkall \
      --inn /home/user/mcty-ressurser/faseJ/exr --punkt <de ti id-ene> \
      --kontroll /home/user/mcty-ressurser/faseJ/kontroll

Kontrollark: `kontroll/faseJ-omvisning-nye.jpg` (de ti nye bildene) og
`kontroll/faseJ-markorer-3.jpg` til `-5.jpg` (markørene i de to boligene som er nye). `test_360.js` venter nå 28 punkter
i fire lister.

Svakt: de nye bildene er rendret med samme soltidspunkt som resten. Bolig A i øvre hus og
bolig B i nedre hus er speilvendte utgaver av samme plan, så bildene ligner mye på dem som
fantes. Listen i omvisningen er blitt lang på mobil (28 punkter).

## 8. Opprydding etter før/etter-glideren

Den gamle glideren på forsiden ble tatt ut tidligere, men stilene og bildene lå igjen. Fjernet:

- `.sammenlign`-reglene og skriptet for glideren i `index.html`
- `.sammenlign`, `.case-hero .bilde` og `.g-bilde.ekte` i `css/site.css`
- `assets/for.jpg` og `assets/etter.jpg`

Kontrollert med grep at ingen HTML bruker klassene og at ingenting annet viser til bildene.
Helsideskjermbilder av forsiden, prosjektoversikten og «Vi kjøper» er like før og etter.
