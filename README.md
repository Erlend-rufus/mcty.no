# mcty.no

Nettside for MCTY (MCTY Eiendom AS, org.nr 935 896 134). Statisk site, ingen build.

## Oppsett (engangs)

1. **Netlify:** Koble dette repoet til Netlify-prosjektet (Site configuration → Build & deploy → Link repository). Publish directory: `.` (rot), ingen build-kommando (styrt av `netlify.toml`).
2. **Domene:** Netlify → Domain management → Add domain → `mcty.no` (+ `www.mcty.no`), følg DNS-instruksjonene hos registraren.
3. **Skjemaer:** Netlify → Forms → aktiver form detection. Skjemaene `selg-eiendom` og `kontakt` plukkes opp automatisk. Sett opp e-postvarsling under Forms → Notifications.

## Før lansering (sjekkliste)

Gjort:

- [x] Domenet `mcty.no` er koblet til Netlify (`www.mcty.no` er alias)
- [x] Egen 404-side (`404.html`)
- [x] `sitemap.xml` med alle offentlige sider
- [x] Canonical, Open Graph og `meta description` på alle offentlige sider. Delingsbilder i `assets/og/` (Geitevikja-bildet er merket «Illustrasjon»)
- [x] Tomme prosjektkort og malen `prosjekter/prosjekt-1/` er fjernet. Geitevikja står alene på Prosjekter og forsiden
- [x] Personvernerklæringen beskriver alle skjemaene, kommentarfunksjonen i 3D-visningen, lokal lagring og Netlify som databehandler

Gjenstår (MCTY må levere eller bestemme):

- [ ] Fyll alle `[plassholdere]` (søk etter `class="ph"` og `[`)
- [x] Daglig leder (Anders McIntyre) og kreativ leder (Marie Pamer McIntyre) på Om oss. Telefon og e-post til Anders på forsiden, Vi kjøper eiendom og Kontakt
- [x] Kontakt-e-post anders@mcty.no i footer, kontakt og personvern. Forretningsadresse på Om oss og i personvern. Instagram-lenke i footer. Organization-data (JSON-LD) på forsiden
- [ ] Kontroller at e-posten anders@mcty.no tar imot post, og sett opp Netlify-varsling for skjemaene dit
- [ ] Personvern: e-postleverandør, lagringstid for henvendelser og kommentarer, dato for sist oppdatert. Les gjennom teksten før publisering
- [ ] Bytt `robots.txt` til Allow (se kommentar i filen), fjern `noindex` i `<meta name="robots">` på forsiden og `prosjekter/geitevikja/index.html` (kjør deretter `python3 docs/3d-geitevikja/tools/lag_sider.py` så undersidene følger med), og legg til linjen `Sitemap: https://mcty.no/sitemap.xml` i `robots.txt`
- [ ] Legg inn Google Search Console (send inn `sitemap.xml`) og cookiefri analyse (f.eks. Plausible). Oppdater personvern hvis analyseverktøyet behandler personopplysninger
- [ ] Opprett Google Business Profile og LinkedIn-side
- [ ] Legg inn ferdige prosjekter med før- og etterbilder når de er klare (behold «Illustrasjon»-merking på renders)
- [ ] Geitevikja: gå gjennom listen «Det som gjenstår før lansering» i `docs/3d-geitevikja/FASE6.md`

## Struktur

Alle sider er selvstendige `index.html` i egne mapper. Delt CSS i `css/site.css`, bilder/video i `assets/`, logo-favicon i `favicon.svg`.

Modelldataene for 3D-visningen har to filer. `data/geitevikja.modell.json` er kildefilen med alle mål, kilder, notater og romarealer. Den serveres ikke (404-regel for `/data/*` i `netlify.toml`). Nettsiden laster `assets/3d/geitevikja-modell.json`, en kopi uten arealer og interne felt. Kopien lages med `python3 docs/3d-geitevikja/tools/lag_offentlig_modell.py` og må lages på nytt hver gang kildefilen endres. Arealer slås på ved å sette `viser.vis_areal` til `true` i kildefilen og kjøre skriptet.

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
