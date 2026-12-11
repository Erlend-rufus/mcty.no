# Plan: 3D-prosjektvisning for Geitevikja

Dette er en arbeidsordre. Den skal kunne utføres av en modell eller en utvikler uten at
noe må gjettes. Les `FUNN.md` først. Alle mål og fakta om prosjektet står der, og ingen
tall skal hentes fra andre steder.

**Mål:** en side på mcty.no der en besøkende kan gå inn i prosjektet i Geitevikja,
se de to tomannsboligene i en målriktig 3D-modell plassert i det virkelige terrenget,
gå inn i boligen, og deretter velge sin egen vei videre avhengig av om vedkommende er
boligkjøper eller grunneier.

**Omfang:** full produksjon. Eksteriør, terreng, interiør, og fotorealistisk film og
stillbilder til markedsføring.

**Eierskap:** MCTY eier og utvikler prosjektet. Fibonacci AS står som tiltakshaver på
tegningene fra byggemeldingsfasen. Avklar med Marie eller Anders hvordan dette skal
omtales før tekst publiseres, og skriv ingenting om forholdet før det er avklart.

---

## 1. Prinsipper som ikke skal fravikes

1. **Målriktighet foran skjønnhet.** Hver dimensjon i modellen skal kunne spores til en
   tegning. Der tegningen ikke sier noe, skal modellen la være å vise det heller enn å
   finne på en løsning som ser bra ut.
2. **Alt visuelt merkes «Illustrasjon».** Krav fra Forbrukertilsynet, og det står
   allerede i `CLAUDE.md`. Merkingen skal være synlig i selve 3D-visningen, ikke bare i
   bildeteksten.
3. **Ingen build.** Siden publiseres fra repo-roten uten byggesteg. Alt som trengs i
   nettleseren legges som statiske filer. Se `netlify.toml`.
4. **Ytelse er en funksjon, ikke en opprydding til slutt.** Budsjettet i avsnitt 7
   gjelder fra første commit.
5. **Husreglene i `CLAUDE.md` gjelder all tekst.** Norsk bokmål, nøkternt, ingen
   utropstegn, ingen superlativer, ingen lange tankestreker, merkenavnet er MCTY.

---

## 2. Sidestruktur og brukerreise

Besøkende kommer inn på prosjektsiden og møter modellen med én gang, ikke et skjema
eller en sperre. Veivalget ligger på siden som to tydelige dører, ikke som et modalt
vindu som må besvares før man slipper inn. Grunnen er enkel: en sperre koster
besøkende, og begge målgruppene har nytte av å se modellen først.

```
/prosjekter/geitevikja/              Inngang. 3D-modellen, kort om prosjektet, to veivalg.
/prosjekter/geitevikja/bolig/        For boligkjøper.
/prosjekter/geitevikja/grunneier/    For grunneier og den som vurderer å selge tomt.
```

### Inngangssiden

Rekkefølge nedover:

1. Hero med 3D-modellen. Posterbilde først, modellen starter når besøkende trykker
   eller ruller ned til den. «Illustrasjon» synlig i hjørnet.
2. Én kort avsnitt om hva prosjektet er. Fire boliger, to tomannsboliger, Geitevikja i
   Øygarden, utsikt vestover mot sjøen.
3. Veivalget. To kort side om side, like store:
   - «Jeg ser på bolig» leder til `/bolig/`.
   - «Jeg har en tomt eller bolig å selge» leder til `/grunneier/`.
   Formuler kortene som MCTY faktisk snakker, og hold dem nøkterne.
4. Nøkkeltall fra `FUNN.md` som er avklart. Ikke pris, ikke ferdigstillelse, før MCTY
   har bekreftet dem.

Valget lagres i `localStorage` slik at gjenbesøk går rett til riktig side, men lenken
til den andre veien skal alltid være synlig. Ingen omdirigering uten at besøkende
selv har trykket.

### Boligkjøpersiden

3D-visningen i full bredde med etasjevelger og klikkbare rom. Planløsning per etasje
med arealer. Sol og utsikt. Beliggenhet. Hva som skjer videre i prosessen.
Interessemeldingsskjema med Netlify Forms, samme mønster som resten av siden:
`data-netlify="true"`, skjult `form-name`, honeypot `bot-field`, `action="/takk/"`.
Skjemanavn: `interesse-geitevikja`.

Arealer skal ikke publiseres her før de er kvalitetssikret mot NS 3940:2023. Se
`FUNN.md`, avsnittet om arealer.

### Grunneiersiden

Samme prosjekt, men fortalt som bevis på gjennomføringsevne. Terrengprofilene er et
sterkt virkemiddel her, fordi de viser eksisterende terreng mot nytt terreng i samme
snitt. Det er nøyaktig det en grunneier lurer på: hva skjer med tomta mi.

Innhold: hva MCTY gjorde med tomta, de tre avtalemodellene som allerede står på
`/vi-kjoper/`, og kontaktskjema. Skjemanavn: `grunneier-geitevikja`. Lenk til
`/vi-kjoper/` framfor å gjenta hele innholdet der.

---

## 3. Teknisk arkitektur

Kjeden har én kilde til sannhet og fire ledd. Hvert ledd har en fil som kan versjoneres
i git, slik at modellen kan bygges på nytt fra tegningene når som helst.

```
PDF-tegninger
    │  tools/uttrekk.py          deterministisk, kjøres på nytt ved revisjon
    ▼
data/geitevikja.raa.json         rå polylinjer i millimeter, per tegning
    │  manuell tolkning + tools/tolk.py
    ▼
data/geitevikja.modell.json      ENESTE kilde til sannhet: mål, rom, åpninger, terreng
    │  tools/bygg_modell.py
    ▼
assets/3d/geitevikja.glb         web (Draco-komprimert)
    │  samme GLB importeres i Blender
    ▼
assets/3d/film/*.mp4, stills     markedsføring
```

At film og nettmodell kommer fra samme geometri er et poeng, ikke en detalj. Da kan de
ikke sprike, og en rettelse i tegningene slår gjennom begge steder.

`geitevikja.raa.json` er et mellomprodukt på rundt 33 MB og skal ikke sjekkes inn. Den
regenereres ved å kjøre `uttrekk.py` på nytt. Se `.gitignore` i denne mappen.
`geitevikja.modell.json` er derimot liten og håndredigert, og hører i git.

### Ledd 1: uttrekk

`tools/uttrekk.py` finnes allerede i denne mappen og er verifisert. Den leser
vektorgeometrien med PyMuPDF og regner om til millimeter med riktig målestokkfaktor.

Krav: skriptet skal avbryte med feil dersom kontrollmålene 14400, 8400, 3000, 4713 og
3687 ikke gjenfinnes innenfor 1 mm. Det er vernet mot at en ny tegningsrevisjon stille
endrer forutsetningene.

### Ledd 2: modelldata

`data/geitevikja.modell.json` skrives for hånd med uttrekket som underlag. Alle tall i
millimeter, alle høyder i tomtas virkelige system (ikke det lokale +39,15-systemet).

Skjema:

```json
{
  "prosjekt": { "navn": "Geitevikja", "kommune": "Øygarden",
                "gnr": 35, "bnr": [765, 766], "koordinatsystem": "EPSG:25832" },
  "georeferanse": { "kontrollpunkt": [ {"pdf": [x, y], "utm": [e, n]}, ... ] },
  "bygg": [ { "id": "hus-ovre", "utm": [e, n], "gulvniva": 24300, "rotasjon": 0.0 },
            { "id": "hus-nedre", "utm": [e, n], "gulvniva": 23300, "rotasjon": 0.0 } ],
  "typologi": { "etasjer": [...], "vegger": [...], "rom": [...], "apninger": [...] },
  "terreng": { "profiler": [...], "koter": [...], "murer": [...] },
  "materialer": { ... }
}
```

To ting må løses manuelt her, én gang:

**Georeferering.** Rutenettetikettene på situasjonsplanen ligger i rasterkartet, ikke i
teksten, så de kan ikke leses programmatisk uten OCR. Løsning, slik `tools/tolk.py` gjør
det: render kartet i 400 dpi, finn de blå rutenettlinjene, og knytt dem til etikettene
som er lest manuelt, E 286100 til E 286250 og N 6696700 til N 6696600. Kontrollen er at
avstanden mellom linjene stemmer med målestokk 1:500, og at husflatene måler
14,40 × 8,40 m etter omregning.

**Byggenes plassering og rotasjon.** Leses fra situasjonsplanens vektorlag, ikke fra
rasteret. Byggene står ikke rett nord og sør, så rotasjonen må måles.

### Ledd 3: geometribygger

`tools/bygg_modell.py`, ren Python med `numpy`, `scipy` og `trimesh`. Ingen Blender i dette
leddet, fordi modellen skal kunne bygges på nytt i et hvilket som helst miljø.

Viktig teknisk valg: **bygg vegger som sammensatte bokser rundt åpningene, ikke som
boolske subtraksjoner.** En vegg med vindu blir fire segmenter: brystning under,
overdekning over, og en pilar på hver side. Boolske operasjoner i Python er skjøre, gir
rotete UV-kart og ødelagte normaler, og de er den vanligste grunnen til at slike
modeller ser feil ut. Segmentmetoden er mer kode, men den virker hver gang.

Byggrekkefølge:

1. Dekker og etasjeskiller fra høydetabellen i `FUNN.md`.
2. Ytterveggene i 1. etasje, kroppen på 8 400 × 8 400.
3. Carportene: søyler, dekke over, og de mørke spileveggene på gavlene.
4. Ytterveggene i 2. etasje over hele 14 400 × 8 400, altså utkraget over carportene.
5. Innervegger per rom, fra plantegningenes vektorlag.
6. Flatt tak med gesimskasse, 650 mm oppbygg, og de to gjennomføringene.
7. Terrasse med 1 257 mm utkraging og glassrekkverk.
8. Vinduer og dører: karm som ramme, glass som eget materiale med gjennomsiktighet.
9. Trapp mellom etasjene. Forenklet, men med riktig plassering og stigning.
10. Terreng, murer og bakkeflate.

Begge husene bygges fra samme typologi og plasseres to ganger med ulik høyde og
rotasjon. Ikke modeller dem hver for seg.

### Ledd 4: terreng

Terrengflaten bygges som et rutenett på 0,5 m, interpolert fra:

- De fire terrengprofilene, som gir både eksisterende og nytt terreng i snitt.
- Kotelinjene i situasjonsplanens vektorlag.
- De planerte platåene rundt hvert bygg, på 23,30 og 24,30.

Lag to varianter av terrengflaten, eksisterende og nytt. Det gir grunneiersiden en
før-og-etter-visning som er hentet rett fra godkjente tegninger, og det er mer
overbevisende enn noe vi kan illustrere selv.

Støttemurene ekstruderes langs planlinjene fra situasjonsplanen, med høydene fra
tabellen i `FUNN.md`.

Bakketekstur: bruk rasterkartet fra situasjonsplanen, 4678 × 3001 px over 197,9 × 127,0 m.
**Avklar rettigheter før dette publiseres.** Kartet tilhører Norkart, Geovekst og
kommunene. Alternativet er ortofoto og høydedata fra Kartverket under åpen lisens. Merk
at `hoydedata.no`, `ws.geonorge.no` og `wms.geonorge.no` i dag er sperret av
nettverkspolicyen i utviklingsmiljøet, så den som utfører må be om at vertene åpnes før
Kartverket-sporet kan brukes.

### Ledd 5: webviser

Ligger i `/assets/3d/`, lastes av prosjektsidene.

- three.js, låst versjon, lagt lokalt i `/assets/3d/vendor/`. Ikke CDN. Siden har ingen
  build, og en lokal kopi fjerner avhengigheten til en tredjepart.
- Lasteren er `GLTFLoader` med `DRACOLoader`.
- Modellen lastes først når besøkende ruller til visningen eller trykker på
  posterbildet. Førstevisningen skal aldri vente på 3D.

Funksjoner, i prioritert rekkefølge:

1. Rotere, zoome og panorere. Begrenset slik at man ikke havner under terrenget.
2. Faste utsiktspunkter: «Fra sjøen», «Fra veien», «Fugleperspektiv», «Fra terrassen».
3. Etasjevelger: hele bygget, 1. etasje, 2. etasje, dukkehus med taket av.
4. Klikkbare rom som viser navn, areal og takhøyde fra modelldataene.
5. Solstudie. Breddegrad og lengdegrad regnes ut fra UTM-senterpunktet, ikke gjettes.
   Skyveknapp for dato og klokkeslett, med skygger. Dette er sterkt på en vestvendt
   tomt, fordi ettermiddagssol er et reelt salgsargument.
6. «Illustrasjon» alltid synlig i visningen.

Tilgjengelighet og robusthet:

- Alt skal kunne styres fra tastatur, og knappene skal ha synlig fokusmarkering.
- `prefers-reduced-motion` slår av automatisk rotasjon og demper overganger.
- Uten WebGL vises posterbildet og de ferdige stillbildene i stedet, med en setning som
  forklarer det. Siden skal fungere helt uten 3D.
- Berøringsstyring på mobil, og visningen skal ikke stjele rullingen på siden.

### Ledd 6: film og stillbilder

Samme GLB importeres i Blender. Higgsfield har et Blender-miljø med Python
(`scene_builder_3d_*`) som kan brukes til dette, og det er riktig sted å bruke
AI-verktøy i denne kjeden: på lyssetting, vegetasjon og render, ikke på geometri.

Geometri skal aldri genereres av bildemodeller. En modell som ser plausibel ut, men har
feil mål, er verre enn ingen modell, fordi den brukes til å selge boliger.

Leveranse:

- Én gjennomflyging på 20 til 30 sekunder, uten lyd, til hero-seksjonen. Samme mønster
  som forsiden: `autoplay muted loop playsinline` med pauseknapp.
- Seks til åtte stillbilder: eksteriør fra to vinkler, stue mot terrassen, kjøkken,
  soverom, bad, fugleperspektiv med terrenget, og ett bilde som viser begge husene.
- Alle merkes «Illustrasjon» i selve bildet, ikke bare i bildeteksten.
- Lyssetting med reell solvinkel for stedet, og en dato som gir et troverdig lys.

---

## 4. Faser og akseptansekriterier

Hver fase er ferdig når kriteriet er oppfylt. Ikke gå videre før det er det.

### Fase 0: grunnlag

Uttrekk kjørt, `data/geitevikja.modell.json` fylt ut, georeferering på plass.

*Ferdig når:* rutenettet i rasterkartet stemmer med målestokk 1:500 innenfor 0,2 %,
begge husflatene måler 14,40 × 8,40 m i UTM, og byggene står med gulv på 23,55 og 24,55
over planert terreng på 23,30 og 24,30.

Rettet i fase 0: det opprinnelige kriteriet viste til 54,87 m og 53,85 m som sider i
tomtegrensen. 54 866 er en målsatt avstand fra huset til strandlinja, ikke en
grenseside. Den lengste grensesiden er 29,9 m.

### Fase 1: eksteriør og terreng

Volum, tak, carport, terrasse, vinduer, dører, terreng, murer.

*Ferdig når:* gesims ligger 6,49 m over planert terreng (6,24 m over gulv 1. etasje),
fotavtrykket er 14,4 × 8,4 m, og en render fra sør er visuelt lik fasadetegning A40-02.

### Fase 2: webviser

Visningen virker på `/prosjekter/geitevikja/` med rotasjon, faste utsiktspunkter og
etasjevelger.

*Ferdig når:* siden laster under ytelsesbudsjettet i avsnitt 7 på en vanlig mobil over
4G, og fungerer uten WebGL.

### Fase 3: interiør

Innervegger, rom, trapp, klikkbare rom, dukkehusvisning.

*Ferdig når:* alle rom i `FUNN.md` finnes i modellen med riktig areal, og
dukkehusvisningen kan leses uten forklaring.

### Fase 4: film og stillbilder

*Ferdig når:* filmen ligger i hero, stillbildene er merket, og alt er komprimert innen
budsjett.

### Fase 5: de to sidene

Inngang, boligkjøperside, grunneierside, begge skjemaene.

*Ferdig når:* begge skjemaene gir en innsending som havner i Netlify Forms og lander på
`/takk/`.

### Fase 6: lansering

QA på innhold, arealer, rettigheter til kartet, tilgjengelighet og ytelse.

*Ferdig når:* ingen plassholdere står igjen, arealene er kvalitetssikret, kartlisensen
er avklart, og `robots.txt` er byttet til `Allow: /`.

---

## 5. Gjenbruk til eiendom nummer to

MCTY har to eiendommer. Alt i denne planen skal derfor bygges som et mønster, ikke som
en engangsside.

Konkret: `/prosjekter/<tomtenavn>/` med sine egne `modell.json` og `.glb`, mens
viseren, CSS og sidemalene er felles. Når prosjekt nummer to skal inn, skal arbeidet
være å fylle ut en datafil og kjøre byggeskriptet, ikke å skrive en ny side.

Legg derfor ingen prosjektspesifikke tall i HTML eller JavaScript. Alt leses fra
datafilen.

---

## 6. Filer som opprettes

```
prosjekter/geitevikja/index.html              inngang med veivalg
prosjekter/geitevikja/bolig/index.html        boligkjøper
prosjekter/geitevikja/grunneier/index.html    grunneier
assets/3d/vendor/                             three.js, låst versjon
assets/3d/viser.js                            visningslogikk, prosjektuavhengig
assets/3d/geitevikja.glb                      modellen
assets/3d/geitevikja-poster.jpg               førstevisning
assets/3d/film/geitevikja.mp4                 gjennomflyging
assets/3d/stills/*.jpg                        stillbilder
data/geitevikja.modell.json                   kilde til sannhet
docs/3d-geitevikja/tools/*.py                 uttrekk og bygg
css/site.css                                  utvides, ikke erstattes
```

Nye farger skal ikke innføres. Bruk variablene som allerede ligger i `:root`:
`--bakgrunn #0B0A09`, `--lys #F2F0EA`, `--dus #CBC5B8`, `--sand #C7B287`, `--linje #292520`.
3D-visningens grensesnitt skal se ut som resten av siden, ikke som et innebygd verktøy.

---

## 7. Ytelsesbudsjett

Siden veier i dag 848 kB med alle bilder og video. En 3D-modell kan lett ødelegge det.
Budsjettet er absolutt.

| Ressurs | Tak | Merknad |
|---|---|---|
| GLB eksteriør og terreng | 1,5 MB | Draco-komprimert |
| GLB interiør | 2,5 MB | lastes først ved valg av interiørvisning |
| Bakketekstur | 800 kB | KTX2 |
| three.js og lastere | 600 kB | minifisert og gzippet |
| Posterbilde | 150 kB | vises før modellen lastes |
| Film | 3 MB | samme nivå som dagens hero |

Krav til førstevisning: LCP skal ikke vente på noen av 3D-ressursene. Posterbildet er
LCP-elementet. 3D lastes etter interaksjon eller når visningen kommer i synsfeltet.

---

## 8. Juss og etterrettelighet

1. **Illustrasjonsmerking.** Alt som viser prosjektet merkes «Illustrasjon». Dette er et
   krav fra Forbrukertilsynet ved markedsføring av bolig som ikke er bygget.
2. **Arealer.** Tegningenes BRA er ført etter gammel standard. Før arealer brukes i
   salgsmarkedsføring må de regnes om til BRA-i, BRA-e og BRA-b etter NS 3940:2023, med
   åpent areal oppgitt for seg. Dette gjøres av megler eller takstmann.
3. **Bustadoppføringslova.** Nettsiden er markedsføring og kan ikke si noe som avviker
   fra salgsoppgaven. Når salgsoppgaven foreligger, skal sidene kontrolleres mot den.
4. **Kartgrunnlaget.** Norkart-kartet er lisensiert materiale. Avklar bruk eller bytt
   til Kartverkets åpne data før publisering.
5. **Ingen oppfunne opplysninger.** Pris, ferdigstillelse, energimerke og adresse skal
   stå tomt til MCTY har bekreftet dem. Plassholdere merkes med `class="ph"` slik
   resten av siden gjør det.
6. **Personvern.** Begge skjemaene skal være dekket av `/personvern/`. Oppdater den
   siden når skjemaene kommer til.

---

## 9. Risikoer

| Risiko | Virkning | Håndtering |
|---|---|---|
| IFC-filen kommer ikke | Mer håndarbeid på interiør | Planen forutsetter ikke IFC. Tegningene er nok. |
| Tegningene revideres | Modellen blir utdatert | Uttrekket kjøres på nytt, kontrollmålene avslører avvik |
| Kartlisensen avslås | Bakketeksturen må byttes | Kartverkets ortofoto som reserve |
| Modellen blir for tung | Mobil blir ubrukelig | Budsjettet i avsnitt 7, målt i hver fase |
| Materialvalg ikke bekreftet | Feil uttrykk i render | Fargene godkjennes av MCTY før film produseres |
| Møblering oppfattes som leveranse | Forventningsbrudd hos kjøper | Møblering merkes tydelig som illustrasjon |
| De to husene er speilvendte | Feil plassering av inngang | Bekreftes mot situasjonsplanen i fase 0 |

---

## 10. Første oppgave for den som utfører

1. Les `FUNN.md` i sin helhet.
2. Kjør `tools/uttrekk.py` og kontroller at kontrollmålene stemmer.
3. Les av to rutenettkryss fra rasterkartet og legg inn georefereringen.
4. Fyll ut `data/geitevikja.modell.json` for eksteriør og terreng.
5. Bygg fase 1 og legg ved en render fra sør, slik at den kan sammenlignes med
   fasadetegning A40-02 før arbeidet går videre.

Ikke start på sidene eller filmen før fase 1 er godkjent av MCTY.
