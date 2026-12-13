#!/usr/bin/env bash
# Kjøres på den leide maskinen, i mappa der pakken er pakket ut. Pakker bildene som ikke er sendt
# før, og sender dem til opplastingsadressene i send_til.txt (én adresse per linje, fra media_upload).
#
#   bash boks_lever.sh [maks MB per fil, standard 400]
#
# boks_kjor.sh kjører dette selv når rendringen er slutt, så bildene er sendt før maskinen blir
# stående ledig og leien stopper av seg selv. Skriptet kan også kjøres for hånd underveis.
# resultat/sendt.txt får én linje per sendt fil: linjenummeret i send_til.txt, filnavn, byte og md5.
# Linjenummeret sier hvilken media_id filen havnet på. Uten send_til.txt, eller når adressene tar
# slutt, blir filene liggende i resultat/ under /workspace og kan sendes fra en senere leie.
set -uo pipefail
cd "$(dirname "$0")"
MAKS="${1:-400}"
# Opplastingen avviser filer over omtrent 500 MB (svar 413). En fil på 735 MB ble avvist i fase E,
# 472 MB gikk gjennom. Større verdier enn 450 settes derfor ned.
[ "$MAKS" -gt 450 ] && MAKS=450
mkdir -p resultat
bash boks_pakk.sh "$MAKS"
if [ ! -s send_til.txt ]; then
  echo "[lever] ingen send_til.txt: ingenting sendes. Bildene ligger i ut/ og resultat/ under /workspace"
  exit 0
fi
touch resultat/sendt.txt
rest=0
for fil in $(ls resultat/*-??.tar 2>/dev/null | sort); do
  grep -q " $fil " resultat/sendt.txt && continue
  nr=$(( $(cat resultat/.brukt 2>/dev/null || echo 0) + 1 ))
  url=$(sed -n "${nr}p" send_til.txt)
  if [ -z "$url" ]; then
    echo "[lever] ingen ledig adresse igjen: $fil blir liggende"
    rest=$(( rest + 1 ))
    continue
  fi
  echo "$nr" > resultat/.brukt          # en adresse brukes bare én gang, også når sendingen feiler
  if bash boks_send.sh "$fil" "$url"; then
    echo "$nr $fil $(stat -c %s "$fil") $(md5sum "$fil" | cut -d' ' -f1)" >> resultat/sendt.txt
  else
    rest=$(( rest + 1 ))
  fi
done
echo "[lever] sendt i alt: $(wc -l < resultat/sendt.txt) filer. Ikke sendt: $rest"
[ "$rest" = 0 ]
