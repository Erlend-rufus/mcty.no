# Fase 5: de to sidene

Status: bygget og testet lokalt. Skjemaene er ikke prøvd mot Netlify, se under.

## Hva som er bygget

- `prosjekter/geitevikja/index.html`: inngangen har fått veivalget, to like store kort,
  og nøkkeltall fra tegningene.
- `prosjekter/geitevikja/bolig/index.html`: for boligkjøper. 3D-visningen, planløsning
  per etasje, stue og kjøkken, sol og utsikt, beliggenhet, veien videre og skjemaet
  `interesse-geitevikja`.
- `prosjekter/geitevikja/grunneier/index.html`: for grunneier. Terrenget før og etter,
  de tre avtalemodellene med lenke til `/vi-kjoper/`, og skjemaet `grunneier-geitevikja`.
- `docs/3d-geitevikja/tools/lag_sider.py`: skriver de to undersidene på nytt fra hode,
  bunn og 3D-seksjon på inngangssiden. Kjøres når menyen eller bunnen endres.
- `css/site.css`: stiler for veivalg, nøkkeltall og tekstblokker.
- `assets/3d/viser.js` og `data/geitevikja.modell.json`: `viser.vis_areal` styrer om
  romarealene vises. Den står på `false`.

## Valg som avviker fra planen

- **Veivalget omdirigerer ikke.** Planen sier både at gjenbesøk skal gå rett til riktig
  side og at ingen skal omdirigeres uten å ha trykket. Valget lagres i `localStorage`,
  og kortet merkes «Sist besøkt». Ingenting skjer automatisk.
- **Arealene er skjult, også i 3D-visningen.** Planen sier at arealer ikke skal
  publiseres før de er kontrollert mot NS 3940:2023. Fase 3 viste dem ved trykk på et
  rom. Det er slått av med `viser.vis_areal`. Tallene ligger fortsatt i modelldataene,
  som publiseres sammen med siden.
- **Terrengprofilene er gjengitt som tekst og tall**, ikke som tegning. Tegningene er
  ikke i repoet, og profilenes lengdemål er ikke lest ut, så et snitt i målestokk kan
  ikke tegnes ærlig.
- **Sol og utsikt er tynt.** Utsikten er ikke modellert. Siden oppgir terrassenes
  himmelretning fra situasjonsplanen og ett utregnet soltidspunkt.

## Tekst

All tekst er utkast. Plassholdere står med `class="ph"` eller `ph-note`: adresse og
nærområde, framdrift, salgsstart og pris, arealer, solforhold og utsikt. Forholdet til
tiltakshaver er ikke omtalt.

## Test

Kjørt i Chromium mot en lokal kopi, i 1280 x 900 og med iPhone 13-emulering:

- Alle tre sidene svarer, uten vannrett rulling og uten feil i konsollen.
- Begge skjemaene har `data-netlify`, skjult `form-name` med riktig navn, `bot-field`,
  `action="/takk/"` og `label` på hvert felt. Tomt skjema stoppes av påkrevde felt.
- Veivalget lagres, og kortet merkes ved gjenbesøk uten omdirigering.
- 3D-visningen virker på boligsiden. Romvalg viser navn og takhøyde, ikke areal.

Ikke testet: innsending til Netlify Forms. Kriteriet i planen er at begge skjemaene
sender og lander på `/takk/`. Det kan bare prøves på en publisert side, og nettverket i
byggemiljøet når ikke Netlify. Send én prøve fra hvert skjema etter publisering og se
at de dukker opp under Forms i Netlify.
