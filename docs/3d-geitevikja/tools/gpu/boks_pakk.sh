#!/usr/bin/env bash
# Kjøres på den leide maskinen, i mappa der pakken er pakket ut. Pakker bildene som ikke er sendt før.
#
#   bash boks_pakk.sh [maks MB per fil, standard 400]
#
# Skriver resultat/<tid>-NN.tar og en linje per fil: navn, byte og md5. Hver fil lastes opp med
# boks_send.sh til en adresse fra media_upload. Kjør skriptet igjen senere for å få med nye bilder.
set -euo pipefail
cd "$(dirname "$0")"
MAKS="${1:-400}"
mkdir -p resultat
merke=resultat/.sist_pakket
tid=$(date -u +%Y%m%dT%H%M%S)
liste=$(mktemp)
# Merket settes før lista lages, og ti sekunder tilbake i tid. Et bilde som blir ferdig mens det
# pakkes, kommer da med neste gang. Prisen er at de siste bildene kan bli sendt to ganger.
touch -d "@$(( $(date +%s) - 10 ))" "$merke.ny"
if [ -f "$merke" ]; then
  find ut -type f ! -name '*.del.*' ! -name '*.tmp' -newer "$merke" | sort > "$liste"
else
  find ut -type f ! -name '*.del.*' ! -name '*.tmp' | sort > "$liste"
fi
[ -f kjor.log ] && echo kjor.log >> "$liste"
if [ "$(grep -vc '^kjor.log$' "$liste")" = 0 ]; then
  echo "[pakk] ingen nye bilder"; rm -f "$liste" "$merke.ny"; exit 0
fi
tar cf "resultat/$tid.tar" -T "$liste"
rm -f "$liste"
mv "$merke.ny" "$merke"
cd resultat
if [ "$(stat -c %s "$tid.tar")" -gt $(( MAKS * 1024 * 1024 )) ]; then
  split -b "${MAKS}M" -d -a 2 "$tid.tar" "$tid.tar.del"
  rm "$tid.tar"
  i=0
  for d in "$tid".tar.del??; do
    tar cf "$tid-$(printf %02d $i).tar" "$d" && rm "$d"
    i=$(( i + 1 ))
  done
else
  mv "$tid.tar" "$tid-00.tar"
fi
for f in "$tid"-??.tar; do
  echo "[pakk] resultat/$f $(stat -c %s "$f") $(md5sum "$f" | cut -d' ' -f1)"
done
