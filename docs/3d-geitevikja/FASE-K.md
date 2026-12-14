# Fase K: mobil

Gren: `claude/mobil-ux`, fra `main`. To endringer på Geitevikja-sidene. HTML-sidene er uendret:
begge deler bygges av skriptene i `assets/3d/`, og `lag_sider.py` ga ingen endring.

## 1. Sol-glidebryteren under 3D-vinduet på mobil

Før: på iPhone 13 sto glidebryteren for klokkeslett rundt 2650 px under 3D-vinduet. Skyggene og
bryteren kunne ikke ses samtidig.

Nå (`assets/3d/viser-sol.js`, regler sist i `css/site.css`):

- På skjerm til og med 700 px bred flyttes radene for dato og klokkeslett til et kompakt felt
  rett under 3D-vinduet, «Dato og klokkeslett for sola». Det er de samme elementene som flyttes,
  så id, `label`, `aria-valuetext` og piltaster virker som før. Feltet er en gruppe med navn.
- Når sol slås på, rulles siden slik at vinduet og feltet står i bildet, og fokus settes på
  glidebryteren. Med `prefers-reduced-motion: reduce` hopper siden dit uten myk rulling.
- Feltet ligger under vinduet, ikke over det, så merket «Illustrasjon» dekkes aldri.
- I kontrollene står en kort forklaring og knappen «Gå til klokkeslettet», som gjør det samme.
  Hurtigvalgene for dato, statuslinjen og terrassetidene står der de sto.
- Feltet skjules når sol slås av. Endres skjermbredden, flyttes radene tilbake.
- Bred skjerm er uendret: radene står i kontrollene som før, og siden ruller ikke.
- Er et 360-bilde åpent, lukkes det når feltet brukes, som for de andre valgene for 3D-modellen.

## 2. Omvisningslisten kan legges sammen

Før: 28 punkter i fire boliger, rundt 1080 px høy på mobil.

Nå (`assets/3d/viser-360.js`, `viser-360.css`):

- Hver bolig er `<details>` med `<summary>` (navn og antall punkter). Listen `ol` har
  boligens navn som `aria-labelledby`, som før. Enter og mellomrom åpner og lukker.
- Bred skjerm: alle boligene er åpne fra start. Smal skjerm: bare den første.
- Når et punkt åpnes, åpnes boligen det hører til. På smal skjerm legges de andre sammen, men
  aldri en bolig som har fokus.
- Escape i listen lukker bildet og setter fokus på punktet som ble vist, som før. Er boligen
  lagt sammen i mellomtiden, åpnes den først.
- Rekkefølgen er uendret. Mobil: 631 px høy med første bolig åpen.

## Kontroll

`docs/3d-geitevikja/kontroll/faseK-mobil.jpg`: før og etter, iPhone 13-emulering og 1280 bredde.

Nye kontroller:

- `test_sol_utsikt.js`: feltet under vinduet på mobil, at vinduet og glidebryteren er synlige
  samtidig, at «Illustrasjon» ikke dekkes, fokus, label, gruppenavn, piltast, knappen
  «Gå til klokkeslettet», at feltet skjules når sol slås av, redusert bevegelse, og at bred
  skjerm er som før.
- `test_360.js`: fire `details` som alle er åpne på bred skjerm, rekkefølgen mot dataene,
  og på mobil: bare første åpen, høyde under 700 px, Enter og mellomrom, Tab inn i listen,
  aktiv bolig åpen og andre lagt sammen, Escape med fokus tilbake, ingen sidelengs rulling.
- Grensen for komprimert størrelse på 360-koden er hevet fra 20 til 21 kB. Endringen la til
  rundt 0,6 kB (19 657 til 20 274 byte).

axe-core (WCAG 2.0, 2.1, 2.2 A og AA og «best practice») på de tre Geitevikja-sidene, mobil og
1280, med 3D-modellen åpen og sol slått på: 0 brudd.

## Svakheter

- Ikke prøvd på ekte telefon eller i Safari-motoren (se fase J, punkt 4).
- På mobil står hurtigvalgene for dato og terrassetidene fortsatt langt nede. Dato kan velges
  i feltet under vinduet.
- At fokus flyttes til glidebryteren når sol slås på, gjelder bare smal skjerm.
