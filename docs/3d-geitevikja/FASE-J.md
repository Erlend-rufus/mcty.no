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
