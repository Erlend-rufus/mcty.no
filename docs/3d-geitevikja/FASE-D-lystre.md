# Fase D: heng i lystreet ved bytte av soltid

Gren: `claude/laughing-johnson-niv80v`, fra `claude/realisme-samlet`.

## Kort svar

Renderingen hang fordi alle materialer med dis var lyskilder i lystreet i Cycles. Nodegruppen
`MCTY_dis` legger en emisjon sist i 40 materialer. Den gjelder bare kamerastråler, men det kan
ikke Cycles se på forhånd. Med emisjonsprøving `AUTO` ble derfor hver trekant i disse
materialene, også all vegetasjon, lagt inn som lyskilde i lystreet. Oppbyggingen av treet
(`LightTree::build`) kunne da henge eller krasje. Soltidsbyttet endrer disfargene, så treet
bygges på nytt med nye verdier for hvert bilde.

Rettingen: materialene med dis får emisjonsprøving `NONE`. Disen skal ikke lyse opp noe, så
bildet er det samme. Med rettingen gikk tre av tre kjøringer med åtte bilder hver uten heng.
Uten rettingen hang tre av tre kjøringer.

## Gjenskaping

Egen kopi av scenen, bygget med `bygg_scene.py --ut /home/user/mcty-ressurser/feilsok/lystre.blend`.
Ingen andre scenefiler er rørt. All bygging og rendering gikk under
`flock /home/user/mcty-ressurser/render.lock`.

Hver kjøring: én Python-prosess, kvalitet `prove`, 640 x 360, kameraene `film.fra-sor`,
`film.fra-sjosiden`, `film.fugleperspektiv` og `film.fra-vika` med soltidene 06:30, 21:30, 13:00
og 18:00 (15. juni 2027), to runder. Det er åtte bilder og åtte bytter av soltid.

Mens den hang, viste gdb tråder i `LightTree::recursive_build` og `should_split`, og
hovedtråden ventet i `LightTree::build` fra `LightManager::device_update_tree`. Sollampa hadde
vanlige verdier i alle bildene (ingen null, NaN eller uendelig), og det fantes bare én lampe, én
himmel og én scene. Det ble altså ikke liggende igjen lys eller kopier mellom byttene.

Lyskildene i scenen er sollampa, himmelen, solskiva (allerede `NONE`) og de 40 materialene
med dis. Et testbilde (160 x 90, én stråle) tok 35,9 s med dis som lyskilde og 17,2 s uten.
Forskjellen er oppbyggingen av lystreet.

## Kjøringer

| Kjøring | Dis som lyskilde | Bilder ferdige av 8 | Utfall |
|---|---|---|---|
| Første forsøk | ja | 4 | Hang i bilde 5, stoppet etter over 7 min |
| fiks1 | nei | 8 | Ferdig, 528 s |
| fiks2 | nei | 8 | Ferdig, 499 s |
| fiks3 | nei | 8 | Ferdig, 503 s |
| kontroll1 | ja | 6 | Hang i bilde 7, stoppet av tidsgrensen (1200 s) |
| kontroll2 | ja | 4 | Hang i bilde 5, stoppet av tidsgrensen (1200 s) |

Et bilde tok 60 til 80 s med og uten rettingen i disse kjøringene. Ingen segmenteringsfeil ble
sett her, bare heng.

## Rettingen i verktøyene

- `omgivelser.dis_uten_lyskilde()` setter emisjonsprøving `NONE` i alle materialer med
  `MCTY_dis`. Den kalles av `legg_dis_i_materialer()` når scenen bygges.
- `render_scene.apne()` kaller den når en scenefil åpnes. Eldre scenefiler, også
  `geitevikja.blend` og `geitevikja-v2.blend`, blir dermed rettet i minnet uten å bygges på nytt.
  Filene på disk endres ikke. `rendre_360.py` åpner scenen gjennom den samme funksjonen.

Jeg valgte å rette årsaken i stedet for én underprosess per soltid. Omveien med én prosess per
kamera trengs ikke lenger, men er fortsatt trygg å bruke.

## Ikke kontrollert

- Hva i Cycles som gjør at oppbyggingen henger og ikke bare blir treg. Med rettingen er treet
  lite, og feilen er ikke sett igjen.
- Om bildene er like piksel for piksel med og uten rettingen. Disen gjelder bare kamerastråler,
  så de skal være like bortsett fra støy.
- Full kvalitet og panorama er ikke kjørt med rettingen.
