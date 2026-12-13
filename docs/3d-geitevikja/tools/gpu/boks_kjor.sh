#!/usr/bin/env bash
# Kjøres på den leide maskinen, i mappa der pakken er pakket ut. Rendrer jobblisten med en tidsgrense.
#
#   nohup bash boks_kjor.sh 50 > kjor.log 2>&1 &        # 50 minutter, så er det slutt
#   nohup bash boks_kjor.sh 50 --kun film > kjor.log 2>&1 &
#
# Tidsgrensen virker i to ledd: render_gpu.py begynner ikke på et nytt bilde når tida er ute, og
# timeout dreper Blender hvis et bilde likevel henger. Etterpå pakkes bildene og sendes til
# adressene i send_til.txt (boks_lever.sh). Når skriptet er ferdig, kjører ingenting på maskinen.
# Da stopper leien av seg selv etter auto_pause_minutes, også om ingen følger med.
# Bildene ligger dessuten i ut/ under /workspace og overlever at leien stoppes.
set -uo pipefail
cd "$(dirname "$0")"
TG="${1:-50}"
shift || true
ROT="${MCTY_ROT:-/workspace/mcty-gpu}"
BLENDER="$(cat "$ROT/blender.sti" 2>/dev/null || true)"
rm -f FERDIG
if [ ! -x "$BLENDER" ]; then
  echo "[kjor] FEIL: finner ikke Blender. Kjør boks_oppsett.sh først."
  echo "KODE=1" > FERDIG
  exit 1
fi
echo "[kjor] $(date -u +%FT%TZ) start. Tidsgrense $TG min. $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | tr '\n' ' ')"
t0=$(date +%s)
myk=$(awk "BEGIN{print ($TG > 3) ? $TG - 1.5 : $TG * 0.6}")
timeout -k 30 "${TG}m" "$BLENDER" -b scene.blend --python render_gpu.py -- \
  --jobber jobber.json --ut ut --tidsgrense-min "$myk" "$@"
kode=$?
[ "$kode" = 124 ] && echo "[kjor] Blender ble stoppet av den harde tidsgrensen på $TG min"
echo "[kjor] $(date -u +%FT%TZ) slutt med kode $kode etter $(( $(date +%s) - t0 )) s"
timeout -k 30 20m bash boks_lever.sh          # leveringen får heller ikke henge
lever=$?
{ echo "KODE=$kode"; echo "LEVERT=$lever"; echo "SLUTT=$(date -u +%FT%TZ)"; } > FERDIG
exit "$kode"
