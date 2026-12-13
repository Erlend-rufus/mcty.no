#!/usr/bin/env bash
# Lager pakken som sendes til den leide maskinen: scenen, jobblisten og skriptene som kjøres der.
#
#   docs/3d-geitevikja/tools/gpu/lag_pakke.sh <scene.blend> <jobber.json> <ut-mappe> [maks MB per fil]
#
# Scenen skal være pakket med pakk_scene.py først. Med - i stedet for scenen lages en liten pakke
# uten scene: ny jobbliste og nye skript til en kjøring som alt har scenen liggende på /workspace
# (samme navn på kjøringen i lag_kommando.sh).
#
# Miljøvariabel: MCTY_SEND=<fil> med opplastingsadresser (upload_url fra media_upload), én per linje.
# De følger med i pakken, og maskinen sender bildene dit selv når rendringen er slutt (boks_lever.sh).
# Adressene gjelder i 24 timer og brukes én gang hver.
#
# Resultatet er én eller flere filer
# mcty-gpu-pakke-NN.tar og manifest.txt i ut-mappa. Hver fil lastes opp for seg (media_upload,
# last_opp.sh, media_confirm). Store scener deles, så ingen opplasting blir større enn grensen.
set -euo pipefail
HER="$(cd "$(dirname "$0")" && pwd)"
SCENE="$1"
JOBBER="$2"
UT="$3"
MAKS="${4:-400}"
python3 -c "import json,sys; j=json.load(open(sys.argv[1])); print('jobber:', ', '.join(x['navn'] for x in j['jobber']))" "$JOBBER"
mkdir -p "$UT"
rm -rf "$UT/trinn" "$UT"/mcty-gpu-pakke-??.tar "$UT/manifest.txt"
mkdir -p "$UT/trinn"
[ "$SCENE" = - ] || cp "$SCENE" "$UT/trinn/scene.blend"
cp "$JOBBER" "$UT/trinn/jobber.json"
cp "$HER/render_gpu.py" "$HER"/boks_*.sh "$UT/trinn/"
if [ -n "${MCTY_SEND:-}" ]; then
  grep -v '^[[:space:]]*$' "$MCTY_SEND" > "$UT/trinn/send_til.ny"
  echo "sender resultatet selv til $(wc -l < "$UT/trinn/send_til.ny") adresser"
fi
{
  echo "laget $(date -u +%FT%TZ)"
  if [ "$SCENE" = - ]; then echo "scene ikke med: bruker den som ligger på maskinen"
  else echo "scene $(md5sum "$SCENE" | cut -d' ' -f1) $(stat -c %s "$SCENE") byte"; fi
  echo "git $(git -C "$HER" rev-parse --short HEAD 2>/dev/null || echo ukjent)"
} > "$UT/trinn/PAKKE-$(date -u +%Y%m%dT%H%M%S).txt"
tar cf "$UT/pakke.tar" -C "$UT/trinn" .
rm -rf "$UT/trinn"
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
echo "Last opp hver fil: media_upload (filnavnet over), last_opp.sh <fil> <upload_url>, media_confirm."
