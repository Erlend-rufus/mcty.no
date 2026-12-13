#!/usr/bin/env bash
# Kjøres på den leide maskinen. Sender én fil til en opplastingsadresse fra media_upload.
#
#   bash boks_send.sh resultat/20261212T220000-00.tar '<upload_url>' [content-type]
#
# Content-Type må være den media_upload oppga, ellers avviser lagringen opplastingen med 403.
set -euo pipefail
fil="$1"
url="$2"
type="${3:-application/octet-stream}"
kode=$(curl -sS --retry 3 --connect-timeout 30 --max-time 900 -o /tmp/mcty-send.txt -w '%{http_code}' -X PUT -H "Content-Type: $type" --upload-file "$fil" "$url")
if [ "$kode" = 200 ]; then
  echo "[send] $fil sendt: $(stat -c %s "$fil") byte, md5 $(md5sum "$fil" | cut -d' ' -f1)"
else
  echo "[send] FEIL $kode for $fil"; head -c 400 /tmp/mcty-send.txt; exit 1
fi
