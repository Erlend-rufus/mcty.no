#!/usr/bin/env bash
# Laster opp én fil til en opplastingsadresse fra media_upload, herfra.
#
#   docs/3d-geitevikja/tools/gpu/last_opp.sh <fil> '<upload_url>' [content-type]
#
# Bare upload.higgsfield.ai er åpen for opplasting fra denne maskinen. Content-Type må være den
# media_upload oppga (application/octet-stream for .tar), ellers svarer lagringen 403.
# Etter 200 herfra: kall media_confirm med type file og media_id.
set -euo pipefail
fil="$1"
url="$2"
type="${3:-application/octet-stream}"
svar=$(mktemp)
ut=$(curl -sS --retry 2 -o "$svar" -w '%{http_code} %{time_total} %{speed_upload}' -X PUT \
  -H "Content-Type: $type" --upload-file "$fil" "$url")
set -- $ut
if [ "$1" = 200 ]; then
  awk -v f="$fil" -v t="$2" -v s="$3" 'BEGIN{printf "200 %s: %.0f s, %.1f MB/s\n", f, t, s / 1e6}'
else
  echo "FEIL $1 for $fil"; head -c 500 "$svar"; echo; exit 1
fi
