# Fase H: omvisning i 360-bilder inne

Gren: `claude/omvisning`, fra `main`.

## Hva

«Gå inn» i 3D-visningen er sanntid i nettleseren og ser flatere ut enn 360-bildene, som er rendret
i Cycles. Eieren har bestemt at hovedopplevelsen inne skal være en omvisning i 360-bilder, og at
«gå inn» blir et nøkternt verktøy for mål og planløsning.

### Omvisningen

14 punkter i to deler, ett hus hver:

| Nedre hus, bolig A | Øvre hus, bolig B |
|---|---|
| Terrassen | Terrassen |
| Stuen | Stuen |
| Kjøkkenet | Kjøkkenet |
| Badet, 2. etasje | Soverommet, 2. etasje |
| Soverommet, 2. etasje | Gangen og trappa, 1. etasje |
| Gangen og trappa, 1. etasje | Soverommet, 1. etasje |
| Soverommet, 1. etasje | |
| Badet, 1. etasje | |

De to terrassene og fire stuer fantes fra før (fase D og G). De ti nye punktene står i
`data/geitevikja.modell.json` under `viser.panorama.inne`, med bygg, bolig, etasje, kamerapunkt i
byggets lokale mm og et punkt kameraet ser mot. Rekkefølgen og naboene står under
`viser.panorama.omvisning` (`deler` og `naboer`, symmetrisk). Bolig B er speilet om x = 14 400 mm.
Alle fire stuebildene er rendret på nytt fra v7-scenen, så vegetasjonen i vinduene er den fra
fase G.

Kameraene står 1,6 m over gulvet. Plasseringen er kontrollert med strålesøk i v7: minst 0,46 m
til nærmeste møbel eller vegg for de nye punktene. De gamle stuepunktene er beholdt som de var,
fordi de deles med utsiktspunktene i 3D-visningen, og ett av dem står 0,2 m fra en stol.

I nettleseren (`assets/3d/viser-360.js`, `viser-360.css`):

- Gruppen «Omvisning i 360-bilder» kommer først blant kontrollene, med en knapp som starter
  omvisningen og en nummerert liste per hus. Punktet som vises, har `aria-current`.
- I panoramaet står en markør (ring og navn) i retning av hvert naborom. Den er en vanlig knapp med
  `aria-label` «Gå til …», nås med Tab og åpnes med Enter eller mellomrom. En markør utenfor
  bildet er skjult, men kan få fokus; da snus bildet mot den. Ved hopp åpnes neste bilde med
  blikket i gangretningen.
- Escape lukker og setter fokus tilbake på knappen i listen.
- Bildene lastes først når et punkt åpnes, som før: forhåndsvisning på 1024, så 2048 eller 4096, og
  fliser på 8192 ved innzooming.
- Bildene er merket «Illustrasjon» som de andre 360-bildene.

### Mål og planløsning

`assets/3d/viser-inne.js` heter nå «Mål og planløsning» i kontrollene og står etter 360-gruppen.
Flatene er jevne farger uten teksturer (Lambert), og rektangulære rom får et merke med navn og
bredde x dybde i meter, med én desimal, når de er innen 9 m. Ingen arealtall vises,
`viser.vis_areal` er fortsatt false.

## Bygge på nytt

Fra repo-roten. Scenen er `geitevikja-v7.blend` (fase G), uendret.

    python3 docs/3d-geitevikja/tools/scene/rendre_360.py liste

Rendringen gikk på en leid L40S, som i fase G (kjørebok i `FASE-C-gpu.md`, pakke fra
`tools/scene/gpuE/`). Den pakkede v7-scenen lå alt i `/workspace/mcty-gpu/faseg/`, så pakken var
uten scene og scenen ble lenket inn:

    MCTY_SEND=send.txt bash docs/3d-geitevikja/tools/scene/gpuE/lag_pakke_e.sh - jobber.txt pakke
    # jobber.txt: én linje per punkt, f.eks.
    # 360 hus-nedre-a-kjokken gpu --straler 256 --terskel 0.02
    # kommandoen fra lag_kommando.sh, med dette foran:
    # mkdir -p /workspace/mcty-gpu/faseh && ln -f /workspace/mcty-gpu/faseg/scene.blend /workspace/mcty-gpu/faseh/scene.blend &&

Først ett bilde i prøvekvalitet (12 s), så alle 14 (rundt 3 min hvert, 43 min i alt). Leien kostet 56,6 kreditter. Jobblistene ligger i
`/home/user/mcty-ressurser/faseH/gpu/`, EXR-filene i `/home/user/mcty-ressurser/faseH/exr/`.
Fremkalling lokalt:

    flock /home/user/mcty-ressurser/render.lock \
      python3 docs/3d-geitevikja/tools/scene/fremkall_360.py fremkall \
      --inn /home/user/mcty-ressurser/faseH/exr --kontroll /home/user/mcty-ressurser/faseH/kontroll

Kontrollarket `kontroll/faseH-omvisning.jpg` viser alle 14 bildene.

## Tester

`test_360.js` har en ny del, «Omvisning inne»: 10 til 15 punkter, alle i manifestet, start,
klikk på en markør, Enter i listen, Tab og Enter på en markør, Escape, og ingen feil i konsollen. Grensen for komprimert kode i test_360.js er hevet fra 17,5 til 20 kB (nå rundt 19,6 kB).

## Svakheter

- Markørene peker mot naborommets kamerapunkt i rett linje. Gjennom en vegg kan det se ut som
  markøren står på veggen, ikke i døra.
- Bare bolig A i nedre hus og bolig B i øvre hus har full omvisning. De speilvendte boligene har
  bare stuebildet.
- Trappa har ikke eget punkt; gangpunktet i 1. etasje ser mot trappa.
- Bildene er rendret med ett tidspunkt for sola. Rom mot nord blir mørkere og er løftet i
  fremkallingen.
- Målene i «Mål og planløsning» er fra romgrensene i modellen (innvendig mål til vegglinjen), ikke
  kontrollert mot arkitektens målsatte tegninger. Rom som ikke er rektangler, får ikke mål.
- Skjermleser er testet med tilgjengelighetstreet i Chromium, ikke med en ekte skjermleser.
