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
- [ ] Geitevikja: gå gjennom listen «Det som gjenstår før lansering» i `docs/3d-geitevikja/FASE6.md`

## Struktur

Alle sider er selvstendige `index.html` i egne mapper. Delt CSS i `css/site.css`, bilder/video i `assets/`, logo-favicon i `favicon.svg`.

## Endringer via @claude (for Marie og Anders)

Repoet har en Claude-integrasjon: skriv hva du vil endre, så gjør Claude det.

1. Gå til fanen **Issues** øverst → **New issue**
2. Skriv hva du vil, på vanlig norsk, og start med `@claude`. Eksempler:
   - `@claude Endre teksten under Om oss til: «...»`
   - `@claude Bytt svartiden på Vi kjøper-siden til 3 virkedager`
   - `@claude Legg inn dette som biografi for Marie: «...»`
3. Claude svarer i saken og lager en **pull request** med endringen
4. Erlend (eller den som har tilgang) godkjenner, og endringen går live på mcty.no automatisk

Claude følger husreglene i `CLAUDE.md` (tone, design, hva som ikke skal røres).
