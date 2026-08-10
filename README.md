# mcty.no

Nettside for MCTY (MCTY Eiendom AS, org.nr 935 896 134). Statisk site, ingen build.

## Oppsett (engangs)

1. **Netlify:** Koble dette repoet til Netlify-prosjektet (Site configuration → Build & deploy → Link repository). Publish directory: `.` (rot), ingen build-kommando (styrt av `netlify.toml`).
2. **Domene:** Netlify → Domain management → Add domain → `mcty.no` (+ `www.mcty.no`), følg DNS-instruksjonene hos registraren.
3. **Skjemaer:** Netlify → Forms → aktiver form detection. Skjemaene `selg-eiendom` og `kontakt` plukkes opp automatisk. Sett opp e-postvarsling under Forms → Notifications.

## Før lansering (sjekkliste)

- [ ] Fyll alle `[plassholdere]` (søk etter `class="ph"` og `[`)
- [ ] Sett opp e-post på domenet og oppdater footer/kontakt/personvern
- [ ] Ferdigstill personvernerklæringen (lagringstid, databehandlere)
- [ ] Bytt `robots.txt` til Allow (se kommentar i filen) og fjern sperren
- [ ] Legg inn Google Search Console + cookiefri analyse (f.eks. Plausible)
- [ ] Opprett Google Business Profile og LinkedIn-side
- [ ] Erstatt «Etter»-illustrasjonen med ferdigfoto når prosjektet står klart (behold «Illustrasjon»-merking på renders)

## Struktur

Alle sider er selvstendige `index.html` i egne mapper. Delt CSS i `css/site.css`, bilder/video i `assets/`, logo-favicon i `favicon.svg`.
