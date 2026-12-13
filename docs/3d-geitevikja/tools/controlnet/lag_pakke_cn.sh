#!/usr/bin/env bash
# Lager pakken som sendes til den leide maskinen: scenen, koden fra dette repoet og stilbildene.
#
#   docs/3d-geitevikja/tools/controlnet/lag_pakke_cn.sh <scene.blend | -> <ut-mappe> [maks MB per fil]
#
# Scenen skal være pakket med tools/gpu/pakk_scene.py først (en selvstendig kopi. Den låste scenen
# røres ikke). Med - i stedet for scenen lages en liten pakke uten scene, til en ny runde i en
# kjøring som alt har scenen og kartene på /workspace.
#
# Miljøvariabel: MCTY_SEND=<fil> med opplastingsadresser (upload_url fra media_upload), én per linje.
# Maskinen sender resultatene dit selv (boks_send_cn.sh). Første runde bruker fire: tre kart og ett bildesett.
#
# I pakken: scene.blend, repo/ (data/geitevikja.modell.json og docs/3d-geitevikja/data og tools, i samme
# plassering som i repoet, fordi scenekoden finner filene sine relativt), stil/<kamera>.jpg (dagens
# stillbilder, til IP-Adapter) og send_til.ny.
# Resultatet er mcty-cn-pakke-NN.tar og manifest.txt. Hver fil lastes opp for seg:
# media_upload (filnavnet), tools/gpu/last_opp.sh <fil> <upload_url>, media_confirm (type file).
set -euo pipefail
HER="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HER/../../../.." && pwd)"
SCENE="$1"
UT="$2"
MAKS="${3:-180}"
mkdir -p "$UT"
rm -rf "$UT/trinn" "$UT"/mcty-cn-pakke-??.tar "$UT/manifest.txt"
mkdir -p "$UT/trinn/repo/docs/3d-geitevikja" "$UT/trinn/repo/data" "$UT/trinn/stil"
[ "$SCENE" = - ] || cp "$SCENE" "$UT/trinn/scene.blend"
cp "$REPO/data/geitevikja.modell.json" "$UT/trinn/repo/data/"
cp -r "$REPO/docs/3d-geitevikja/data" "$UT/trinn/repo/docs/3d-geitevikja/"
( cd "$REPO/docs/3d-geitevikja" && tar cf - --exclude=__pycache__ --exclude=vendor --exclude=node_modules tools ) | tar xf - -C "$UT/trinn/repo/docs/3d-geitevikja"
S="$REPO/assets/3d/stills"
cp "$S/fra-sjosiden.jpg" "$UT/trinn/stil/fra-sjosiden.jpg"
cp "$S/fugleperspektiv.jpg" "$UT/trinn/stil/fugleperspektiv.jpg"
cp "$S/fugleperspektiv.jpg" "$UT/trinn/stil/viser-fugl.jpg"      # viser.fugl har ikke eget stillbilde
if [ -n "${MCTY_SEND:-}" ]; then
  grep -v '^[[:space:]]*$' "$MCTY_SEND" > "$UT/trinn/send_til.ny"
  echo "maskinen sender resultatet selv til $(wc -l < "$UT/trinn/send_til.ny") adresser"
fi
{
  echo "laget $(date -u +%FT%TZ)"
  if [ "$SCENE" = - ]; then echo "scene ikke med: bruker den som ligger på maskinen"
  else echo "scene $(md5sum "$SCENE" | cut -d' ' -f1) $(stat -c %s "$SCENE") byte"; fi
  echo "git $(git -C "$REPO" rev-parse --short HEAD 2>/dev/null || echo ukjent) $(git -C "$REPO" status --porcelain | wc -l) endrede filer"
} > "$UT/trinn/PAKKE.txt"
tar cf "$UT/pakke.tar" -C "$UT/trinn" .
rm -rf "$UT/trinn"
helmd5=$(md5sum "$UT/pakke.tar" | cut -d' ' -f1)
( cd "$UT" && split -b "${MAKS}M" -d -a 2 pakke.tar pakke.tar.del && rm pakke.tar
  i=0
  for d in pakke.tar.del??; do
    n="mcty-cn-pakke-$(printf %02d $i).tar"
    tar cf "$n" "$d" && rm "$d"
    echo "$(md5sum "$n" | cut -d' ' -f1)  $n" >> manifest.txt
    i=$(( i + 1 ))
  done
  echo "$helmd5  pakke.tar" >> manifest.txt )
echo "Pakken ligger i $UT:"
ls -l "$UT"/mcty-cn-pakke-??.tar | awk '{printf "  %s  %.1f MB\n", $NF, $5 / 1e6}'
