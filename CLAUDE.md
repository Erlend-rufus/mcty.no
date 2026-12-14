# CLAUDE.md — mcty.no

Nettside for MCTY (juridisk: MCTY Eiendom AS, org.nr 935 896 134). Eiendomsutvikler som
kjøper tomter og boliger i hele Norge, utvikler dem og selger eller leier ut. Merkenavnet
er **MCTY** (uttales «mektig», av etternavnet McIntyre — gælisk *Mac an t-Saoir*,
«tømrerens sønn»). Bruk aldri «MCTY Eiendom» som merkenavn i løpende tekst; det juridiske
navnet står kun ved org.nr i footer/personvern.

## Teknisk

- **Ren statisk site, ingen build.** Netlify publiserer repo-roten direkte (`netlify.toml`).
  Hver push til `main` deployes automatisk til mcty.no.
- Hver side er `index.html` i egen mappe. Delt CSS i `css/site.css`. Bilder/video i
  `assets/`. Logo/favicon er inline SVG / `favicon.svg` — vektorbaner, ikke fonttekst.
- Skjemaene bruker Netlify Forms (`data-netlify="true"` + skjult `form-name` +
  honeypot `bot-field`, action `/takk/`). Ikke fjern disse attributtene.
- Ikke rør sikkerhetsheaderne i `netlify.toml` eller NS/MX-relaterte ting.

## Redaksjonelle regler (viktig)

- Norsk bokmål. Nøkternt og konkret: **ingen utropstegn, ingen superlativer**
  («unik», «drømmebolig», «skyrocket» o.l. er bannlyst), **ingen lange tankestreker (—)**
  — bruk komma, kolon eller punktum.
- Tall og fakta skal være reelle og godkjente. Plassholdere står i klammer med
  `class="ph"`, f.eks. `[Prosjektnavn]` — fyll dem kun med opplysninger som oppgis
  eksplisitt, aldri gjettede tall, adresser eller sitater.
- 3D-visualiseringer/renders skal alltid merkes «Illustrasjon» (Forbrukertilsynets krav).
- Behold universell utforming: `alt`-tekster på bilder, `label` koblet til skjemafelt,
  tastaturstøtte og `prefers-reduced-motion`-håndtering skal ikke fjernes.

## Design-tokens (endres ikke uten eksplisitt beskjed)

Bakgrunn `#0B0A09` (nesten svart), tekst `#F2F0EA`/`#CBC5B8`, aksent sand `#C7B287`
(brukes sparsomt), Playfair Display til overskrifter, Inter til brødtekst.

## Før lansering

`robots.txt` sperrer indeksering med vilje til plassholderne er fylt. Ikke endre den
uten at eieren ber om det. Sjekkliste i `README.md`.

## Vanlige oppgaver

- **Tekstendring:** finn teksten i riktig `index.html`, endre kun det som er bedt om.
- **Bildebytte:** nytt bilde legges i `assets/` (JPEG, komprimert, maks ~1600 px bredde),
  behold eksisterende filnavn hvis bildet erstatter et gammelt.
- **Nytt prosjekt/case:** lag en ny mappe `prosjekter/<navn>/` med `index.html`, med
  `prosjekter/geitevikja/index.html` som eksempel på oppbygging (header, footer, canonical
  og Open Graph i `<head>`). Legg prosjektet inn på `prosjekter/index.html` og ev. forsiden,
  og legg adressen til i `sitemap.xml`. Ikke publiser tomme prosjektkort med plassholdere.
