#!/usr/bin/env bash
# Kjøres på den leide maskinen, i mappa der pakken er pakket ut (se lag_pakke_360.sh). Rendrer
# 360-bildene i jobber.txt med rendre_360.py, ett bilde per Blender-prosess, og leverer dem.
# I pakken heter skriptet boks_kjor.sh, så startkommandoen fra tools/gpu/lag_kommando.sh virker uendret.
#
#   nohup bash boks_kjor.sh 40 > kjor.log 2>&1 &                 # 40 minutter i alt, så er det slutt
#   nohup bash boks_kjor.sh 40 samtidig=2 per=12 > kjor.log 2>&1 &
#
# jobber.txt har én linje per bilde: <punkt> <kvalitet> [flere argumenter til «rendre_360.py rendre»].
# Bildene havner i ut/<kvalitet>/<punkt>.exr med sidefil. Bilder som finnes, rendres ikke igjen
# (tving=1 rendrer dem likevel). Loggene ligger i ut/logg/ og følger med i leveringen.
#
# Etter tidsgrensen kan det stå navn=verdi (fra MCTY_ARG i lag_kommando.sh):
#   samtidig=2   to Blender-prosesser side om side (standard 1)
#   per=15       hard grense per bilde, i minutter
#   enhet=AUTO   AUTO, OPTIX, CUDA eller CPU
#   tving=1      rendre også bilder som finnes
#
# Tidsgrensen virker i to ledd: det begynnes ikke på et nytt bilde når tida som er igjen er kortere
# enn 1,2 ganger det forrige bildet i samme kvalitet tok, og timeout stopper et bilde som henger. Etterpå pakkes bildene og sendes (boks_lever.sh fra tools/gpu/).
# FERDIG skrives til slutt: KODE=0 er alt rendret, 3 er stoppet av tidsgrensen med bilder igjen,
# 4 er at minst ett bilde feilet. LEVERT=0 er alt sendt.
set -uo pipefail
cd "$(dirname "$0")"
TG="${1:-40}"
shift || true
PER=15
SAMTIDIG=1
ENHET=AUTO
TVING=""
for arg in "$@"; do
  case "$arg" in
    samtidig=*) SAMTIDIG="${arg#*=}" ;;
    per=*) PER="${arg#*=}" ;;
    enhet=*) ENHET="${arg#*=}" ;;
    tving=1) TVING=1 ;;
    *) echo "[360] ukjent argument: $arg" ;;
  esac
done
ROT="${MCTY_ROT:-/workspace/mcty-gpu}"
BLENDER="$(cat "$ROT/blender.sti" 2>/dev/null || true)"
HER="$PWD"
rm -f FERDIG
mkdir -p ut/logg
if [ ! -x "$BLENDER" ]; then
  echo "[360] FEIL: finner ikke Blender. Kjør boks_oppsett.sh først."
  { echo "KODE=1"; echo "LEVERT=nei"; echo "SLUTT=$(date -u +%FT%TZ)"; } > FERDIG
  exit 1
fi
start=$(date +%s)
slutt=$(( start + $(awk -v m="$TG" 'BEGIN { printf "%d", m * 60 }') ))      # tidsgrensen kan ha desimaler
echo "[360] $(date -u +%FT%TZ) start. Tidsgrense $TG min, $PER min per bilde, $SAMTIDIG samtidig, enhet $ENHET. $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | tr '\n' ' ')"

# Minnet på skjermkortet hvert femte sekund, så en ser hva et bilde trenger.
( while :; do
    echo "$(date -u +%T) $(nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits 2>/dev/null | tr '\n' ' ')"
    sleep 5
  done ) > ut/logg/skjermkort.txt 2>/dev/null &
vakt=$!

grep -v '^[[:space:]]*\(#\|$\)' jobber.txt > .jobber
echo "[360] $(wc -l < .jobber) bilder i jobblisten"
: > ut/logg/status.txt

en_rekke() {            # $1: nummeret på rekka (0 til SAMTIDIG - 1). Tar hver SAMTIDIG-te linje.
  local nr=0 punkt kvalitet rest igjen grense t0 k logg trengs brukt
  local -A sist=()
  while read -r punkt kvalitet rest; do
    nr=$(( nr + 1 ))
    [ $(( (nr - 1) % SAMTIDIG )) = "$1" ] || continue
    logg="ut/logg/$kvalitet-$punkt.log"
    if [ -z "$TVING" ] && [ -s "ut/$kvalitet/$punkt.exr" ] && [ -s "ut/$kvalitet/$punkt.json" ]; then
      echo "[360] $punkt $kvalitet: fantes"
      echo "$punkt $kvalitet fantes" >> ut/logg/status.txt
      continue
    fi
    igjen=$(( slutt - $(date +%s) ))
    trengs=$(( ${sist[$kvalitet]:-38} * 12 / 10 ))
    if [ "$igjen" -lt "$trengs" ]; then
      echo "[360] $punkt $kvalitet: $igjen s igjen, trenger rundt $trengs. Ikke påbegynt"
      echo "$punkt $kvalitet ikke-pabegynt" >> ut/logg/status.txt
      continue
    fi
    grense=$(awk -v m="$PER" 'BEGIN { printf "%d", m * 60 }')
    [ "$grense" -gt "$igjen" ] && grense=$igjen
    t0=$(date +%s)
    # shellcheck disable=SC2086
    PYTHONPATH="$HER/stedfortredere" timeout -k 20 "${grense}s" "$BLENDER" -b --python-use-system-env --python-exit-code 1 \
      --python "$HER/mitt/docs/3d-geitevikja/tools/scene/rendre_360.py" -- rendre \
      --punkt "$punkt" --kvalitet "$kvalitet" --enhet "$ENHET" --blend "$HER/scene.blend" \
      --ut "$HER/ut/$kvalitet" --scenekode "$HER/kanon/docs/3d-geitevikja/tools/scene" $rest \
      < /dev/null > "$logg" 2>&1
    k=$?
    brukt=$(( $(date +%s) - t0 ))
    if [ "$k" = 0 ] && [ -s "ut/$kvalitet/$punkt.exr" ] && [ -s "ut/$kvalitet/$punkt.json" ]; then
      sist[$kvalitet]=$brukt
      echo "[360] $punkt $kvalitet: ferdig på $brukt s. $(grep -a '^rendret ' "$logg" | tail -1 | sed 's/^rendret [^:]*: //')"
      echo "$punkt $kvalitet ferdig $brukt" >> ut/logg/status.txt
    else
      [ "$k" = 124 ] && echo "[360] $punkt $kvalitet: stoppet av grensen på $grense s"
      echo "[360] $punkt $kvalitet: FEIL, kode $k etter $brukt s. Siste linjer:"
      tail -n 6 "$logg" | cut -c 1-300 | sed 's/^/[360]   /'
      echo "$punkt $kvalitet feil-$k $brukt" >> ut/logg/status.txt
      rm -f "ut/$kvalitet/$punkt.exr" "ut/$kvalitet/$punkt.json"
    fi
    # Mellomfilene fra render_scene.render() trengs ikke videre.
    rm -f "ut/$kvalitet/$punkt.kanon.png" "ut/$kvalitet/$punkt.kanon.json"
  done < .jobber
}

rekker=()
i=0
while [ "$i" -lt "$SAMTIDIG" ]; do
  en_rekke "$i" &
  rekker+=($!)
  i=$(( i + 1 ))
done
wait "${rekker[@]}"
kill "$vakt" 2>/dev/null

kode=0
grep -q ' ikke-pabegynt' ut/logg/status.txt && kode=3
grep -q ' feil-' ut/logg/status.txt && kode=4
echo "[360] $(date -u +%FT%TZ) slutt med kode $kode etter $(( $(date +%s) - start )) s: $(grep -c ' ferdig ' ut/logg/status.txt) rendret, $(grep -c ' fantes' ut/logg/status.txt) fantes, $(grep -c ' feil-' ut/logg/status.txt) feilet, $(grep -c ' ikke-pabegynt' ut/logg/status.txt) ikke påbegynt"
echo "[360] størst minnebruk på skjermkortet: $(awk '{ if ($2 + 0 > m) m = $2 + 0 } END { print m + 0 }' ut/logg/skjermkort.txt) MiB"
timeout -k 30 20m bash boks_lever.sh          # leveringen får heller ikke henge
lever=$?
{ echo "KODE=$kode"; echo "LEVERT=$lever"; echo "SLUTT=$(date -u +%FT%TZ)"; } > FERDIG
exit "$kode"
