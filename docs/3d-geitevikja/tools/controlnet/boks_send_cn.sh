#!/usr/bin/env bash
# Kjøres på den leide maskinen, fra kjøringens mappe. Pakker og sender resultater til adressene i send_til.txt.
#
#   bash boks_send_cn.sh kart      én fil per kamera: rendering, hjelpekart (npz) og kamera
#   bash boks_send_cn.sh bilder    bildene fra bildemodellen som ikke er sendt før, logger og lisenser
#
# send_til.txt har én opplastingsadresse per linje (upload_url fra media_upload). Hver brukes én gang,
# i rekkefølge. sendt.txt forteller hvilken fil som gikk til hvilken linje.
set -uo pipefail
HVA="${1:-bilder}"
mkdir -p resultat
touch sendt.txt
send() {
  local fil="$1" nr url kode
  nr=$(( $(wc -l < sendt.txt) + 1 ))
  url="$(sed -n "${nr}p" send_til.txt 2>/dev/null)"
  if [ -z "$url" ]; then echo "[send-cn] ingen ledig adresse til $fil. Den ligger i $(pwd)/$fil"; return 1; fi
  kode=$(curl -sS --retry 3 --connect-timeout 30 --max-time 600 -o /tmp/mcty-send.txt -w '%{http_code}' -X PUT \
    -H "Content-Type: application/octet-stream" --upload-file "$fil" "$url")
  echo "$nr $fil $(stat -c %s "$fil") $(md5sum "$fil" | cut -d' ' -f1) $kode" >> sendt.txt
  if [ "$kode" = 200 ]; then echo "[send-cn] linje $nr: $fil sendt, $(stat -c %s "$fil") byte"
  else echo "[send-cn] FEIL $kode for $fil (linje $nr)"; head -c 300 /tmp/mcty-send.txt; return 1; fi
}
if [ "$HVA" = kart ]; then
  for npz in kart/*-kart.npz; do
    n="$(basename "$npz" -kart.npz)"
    tar cf "resultat/kart-$n.tar" "kart/$n.png" "kart/$n.json" "kart/$n-kart.npz" "kart/$n-kamera.json" kart/enhet.txt logg/kart.log
    send "resultat/kart-$n.tar"
  done
else
  tid=$(date -u +%Y%m%dT%H%M%S)
  merke=resultat/.sist_sendt
  if [ -f "$merke" ]; then find ut -type f -newer "$merke" | sort > /tmp/mcty-liste.txt
  else find ut -type f | sort > /tmp/mcty-liste.txt; fi
  touch "$merke"
  ls logg/*.log styr/*-cn.json styr/*-cn-ark.jpg kjor*.log 2>/dev/null >> /tmp/mcty-liste.txt
  tar cf "resultat/bilder-$tid.tar" -T /tmp/mcty-liste.txt
  send "resultat/bilder-$tid.tar"
fi
