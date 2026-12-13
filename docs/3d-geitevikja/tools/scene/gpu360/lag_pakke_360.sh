#!/usr/bin/env bash
# Lager pakken som sendes til den leide maskinen for 360-bildene: den pakkede scenen, jobblisten,
# rendre_360.py med modelldataene, scenekoden som render_scene.render() trenger, og skriptene som
# kjøres der. Pakken har samme form som den fra tools/gpu/lag_pakke.sh, så resten av kjøreboka i
# FASE-C-gpu.md (last_opp.sh, lag_kommando.sh, hent_resultat.sh) brukes uendret.
#
#   docs/3d-geitevikja/tools/scene/gpu360/lag_pakke_360.sh <scene.blend> <jobber.txt> <ut-mappe> [maks MB per fil]
#
# Scenen skal være pakket med tools/gpu/pakk_scene.py først. Med - i stedet for scenen lages en
# liten pakke uten scene, til en kjøring som alt har scenen liggende (samme navn i lag_kommando.sh).
#
# Miljøvariabler:
#   MCTY_SEND=<fil>        opplastingsadresser fra media_upload, én per linje. Maskinen sender bildene dit selv
#   MCTY_GPU=<mappe>       tools/gpu fra grenen claude/real-gpu (standard: ../../gpu ved siden av denne mappa)
#   MCTY_SCENEROT=<mappe>  repo-roten scenekoden hentes fra (standard: dette repoet). Bruk utgaven scenen
#                          ble bygget med, f.eks. git archive av den innsjekkingen
set -euo pipefail
HER="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HER/../../../../.." && pwd)"
SCENE="$1"
JOBBER="$2"
UT="$3"
MAKS="${4:-400}"
GPU="${MCTY_GPU:-$HER/../../gpu}"
SCENEROT="${MCTY_SCENEROT:-$REPO}"
V=docs/3d-geitevikja/tools
for f in boks_oppsett.sh boks_send.sh boks_pakk.sh boks_lever.sh; do
  [ -f "$GPU/$f" ] || { echo "finner ikke $GPU/$f. Sett MCTY_GPU til tools/gpu fra claude/real-gpu" >&2; exit 1; }
done
echo "bilder: $(grep -vc '^[[:space:]]*\(#\|$\)' "$JOBBER")"
mkdir -p "$UT"
rm -rf "$UT/trinn" "$UT"/mcty-gpu-pakke-??.tar "$UT/manifest.txt"
T="$UT/trinn"
mkdir -p "$T/mitt/$V/scene" "$T/mitt/data" "$T/kanon/$V/scene" "$T/kanon/$V/bibliotek" "$T/kanon/data"
[ "$SCENE" = - ] || cp "$SCENE" "$T/scene.blend"
cp "$JOBBER" "$T/jobber.txt"
cp "$GPU/boks_oppsett.sh" "$GPU/boks_send.sh" "$GPU/boks_pakk.sh" "$GPU/boks_lever.sh" "$T/"
cp "$HER/boks_kjor_360.sh" "$T/boks_kjor.sh"
cp -r "$HER/stedfortredere" "$T/"
cp "$REPO/$V/scene/rendre_360.py" "$T/mitt/$V/scene/"
cp "$REPO/data/geitevikja.modell.json" "$T/mitt/data/"
# Det render_scene.render() importerer, og ikke mer. Mangler noe, feiler prøven lokalt (se FASE-D-360.md).
for f in scene/render_scene.py scene/felles.py scene/vegetasjon.py scene/terreng.py scene/omgivelser.py \
         scene/hus.py bygg_modell.py bibliotek/terrengoppskrift.py; do
  cp "$SCENEROT/$V/$f" "$T/kanon/$V/$f"
done
cp "$SCENEROT/data/geitevikja.modell.json" "$T/kanon/data/"
if [ -n "${MCTY_SEND:-}" ]; then
  grep -v '^[[:space:]]*$' "$MCTY_SEND" > "$T/send_til.ny"
  echo "sender resultatet selv til $(wc -l < "$T/send_til.ny") adresser"
fi
{
  echo "laget $(date -u +%FT%TZ)"
  if [ "$SCENE" = - ]; then echo "scene ikke med: bruker den som ligger på maskinen"
  else echo "scene $(md5sum "$SCENE" | cut -d' ' -f1) $(stat -c %s "$SCENE") byte"; fi
  echo "git $(git -C "$HER" rev-parse --short HEAD 2>/dev/null || echo ukjent)"
  echo "scenekode $SCENEROT"
} > "$T/PAKKE-$(date -u +%Y%m%dT%H%M%S).txt"
tar cf "$UT/pakke.tar" -C "$T" .
rm -rf "$T"
helmd5=$(md5sum "$UT/pakke.tar" | cut -d' ' -f1)
( cd "$UT" && split -b "${MAKS}M" -d -a 2 pakke.tar pakke.tar.del && rm pakke.tar
  i=0
  for d in pakke.tar.del??; do
    n="mcty-gpu-pakke-$(printf %02d $i).tar"
    tar cf "$n" "$d" && rm "$d"
    echo "$(md5sum "$n" | cut -d' ' -f1)  $n" >> manifest.txt
    i=$(( i + 1 ))
  done
  echo "$helmd5  pakke.tar" >> manifest.txt )
echo "Pakken ligger i $UT:"
ls -l "$UT"/mcty-gpu-pakke-??.tar | awk '{printf "  %s  %.1f MB\n", $NF, $5 / 1e6}'
echo "Last opp hver fil: media_upload (med et nøytralt filnavn som slutter på .tar), tools/gpu/last_opp.sh, media_confirm."
