#!/usr/bin/env bash
# Henter resultatfilene fra den leide maskinen hit, og pakker dem ut.
#
#   docs/3d-geitevikja/tools/gpu/hent_resultat.sh <mappe> <url> [url ...]
#
# Adressene er de bekreftede adressene fra media_upload (d2ol7oe51mr4n9.cloudfront.net/...), som er
# åpen herfra. Filer som ble delt på maskinen, settes sammen igjen. Bildene havner i <mappe>/ut/.
# En adresse som ikke finnes (en plass maskinen ikke brukte), hoppes over.
set -euo pipefail
M="$1"
shift
mkdir -p "$M/inn"
i=0
for u in "$@"; do
  f="$M/inn/$(printf %03d $i)-$(basename "${u%%\?*}")"
  if svar=$(curl -fL --retry 3 -sS -o "$f" -w "hentet %{size_download} byte på %{time_total} s" "$u" 2>/dev/null); then
    echo "$svar"
    tar xf "$f" -C "$M"
  else
    echo "finnes ikke, hopper over: $(basename "${u%%\?*}")"
  fi
  i=$(( i + 1 ))
done
shopt -s nullglob
for forste in "$M"/*.tar.del00; do
  hel="${forste%.del00}"
  cat "$hel".del?? > "$hel" && rm "$hel".del??
  tar xf "$hel" -C "$M" && rm "$hel"
done
rm -rf "$M/inn"
echo "Bilder i $M/ut:"
find "$M/ut" -type f \( -name '*.png' -o -name '*.jpg' -o -name '*.exr' \) | sort | sed 's/^/  /' | head -40
echo "  i alt $(find "$M/ut" -type f \( -name '*.png' -o -name '*.jpg' -o -name '*.exr' \) | wc -l) bilder"
