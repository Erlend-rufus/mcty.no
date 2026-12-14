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
