#!/usr/bin/env bash
# Kjøres på den leide maskinen, i mappa der pakken er pakket ut (se lag_pakke_e.sh). Rendrer jobbene i
# jobber.txt og leverer resultatet. I pakken heter skriptet boks_kjor.sh.
#
#   nohup bash boks_kjor.sh 40 > kjor.log 2>&1 &                    # 40 minutter i alt, så er det slutt
#   nohup bash boks_kjor.sh 40 samtidig=2 per=12 > kjor.log 2>&1 &
#
# jobber.txt har én linje per jobb:
#   still <kamera> [flere argumenter til «rendre_e.py still»]         -> ut/stills/<id>.png
#   360 <punkt> <kvalitet> [flere argumenter til «rendre_360.py rendre»] -> ut/<kvalitet>/<punkt>.exr
#   film <navn> [flere argumenter til «rendre_e.py film»]             -> ut/film-<navn>/NNNN.png
# Jobber som er ferdige (merket i ut/logg/ferdig/), kjøres ikke igjen (tving=1 kjører dem likevel).
# Etter tidsgrensen kan det stå navn=verdi (fra MCTY_ARG i lag_kommando.sh):
#   samtidig=2   to Blender-prosesser side om side (standard 1). Film deler bildene mellom prosessene selv
#   per=15       hard grense per stillbilde og 360-bilde, i minutter
#   enhet=AUTO   AUTO, OPTIX, CUDA eller CPU
#   tving=1      kjør også jobber som er ferdige
#   maks=800     største resultatfil i MB (standard 400). Større filer gir færre opplastingsadresser
# FERDIG skrives til slutt: KODE=0 er alt rendret, 3 er stoppet av tidsgrensen med jobber igjen,
# 4 er at minst én jobb feilet. LEVERT=0 er alt sendt.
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
    maks=*) MAKS="${arg#*=}" ;;
    *) echo "[e] ukjent argument: $arg" ;;
  esac
done
LOKAL="${MCTY_LOKAL:-/opt/mcty}"
BLENDER="$(cat "$LOKAL/blender.sti" 2>/dev/null || true)"
HER="$PWD"
V=docs/3d-geitevikja/tools
rm -f FERDIG
mkdir -p ut/logg/ferdig
if [ ! -x "$BLENDER" ]; then
  echo "[e] FEIL: finner ikke Blender. Kjør boks_oppsett.sh først."
  { echo "KODE=1"; echo "LEVERT=nei"; echo "SLUTT=$(date -u +%FT%TZ)"; } > FERDIG
  exit 1
fi
start=$(date +%s)
slutt=$(( start + $(awk -v m="$TG" 'BEGIN { printf "%d", m * 60 }') ))
echo "[e] $(date -u +%FT%TZ) start. Tidsgrense $TG min, $PER min per bilde, $SAMTIDIG samtidig, enhet $ENHET. $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | tr '\n' ' ')"
( while :; do
    echo "$(date -u +%T) $(nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits 2>/dev/null | tr '\n' ' ') $(awk '{print $1}' /proc/loadavg) $(free -g | awk '/^Mem/{print $3}')"
    sleep 5
  done ) > ut/logg/skjermkort.txt 2>/dev/null &
vakt=$!
grep -v '^[[:space:]]*\(#\|$\)' jobber.txt > .jobber
echo "[e] $(wc -l < .jobber) jobber i listen"
: > ut/logg/status.txt

blender() {            # $1: grense i sekunder, $2: loggfil, resten: skript og argumenter
  local grense="$1" logg="$2"
  shift 2
  PYTHONPATH="$HER/stedfortredere:$(dirname "$HER")/pyekstra" timeout -k 20 "${grense}s" "$BLENDER" -b --python-use-system-env --python-exit-code 1 \
    --python "$@" < /dev/null > "$logg" 2>&1
}

en_jobb() {            # $1: type, $2: navn, $3: resten av linja
  local type="$1" navn="$2" rest="$3" merke="ut/logg/ferdig/$1-$2" logg="ut/logg/$1-$2.log" igjen grense t0 k brukt
  if [ -z "$TVING" ] && [ -e "$merke" ]; then
    echo "[e] $type $navn: fantes"; echo "$type $navn fantes" >> ut/logg/status.txt; return
  fi
  igjen=$(( slutt - $(date +%s) ))
  if [ "$igjen" -lt 45 ]; then
    echo "[e] $type $navn: $igjen s igjen. Ikke påbegynt"; echo "$type $navn ikke-pabegynt" >> ut/logg/status.txt; return
  fi
  grense=$(awk -v m="$PER" 'BEGIN { printf "%d", m * 60 }')
  [ "$type" = film ] && grense=$igjen
  [ "$grense" -gt "$igjen" ] && grense=$igjen
  t0=$(date +%s)
  case "$type" in
    still)
      # shellcheck disable=SC2086
      blender "$grense" "$logg" "$HER/mitt/$V/scene/gpuE/rendre_e.py" -- still --kamera "$navn" --enhet "$ENHET" \
        --blend "$HER/scene.blend" --ut "$HER/ut/stills" --scenekode "$HER/kanon/$V/scene" $rest ;;
    360)
      local kvalitet="${rest%% *}" mer=""
      [ "$kvalitet" != "$rest" ] && mer="${rest#* }"
      # shellcheck disable=SC2086
      blender "$grense" "$logg" "$HER/mitt/$V/scene/rendre_360.py" -- rendre --punkt "$navn" --kvalitet "$kvalitet" \
        --enhet "$ENHET" --blend "$HER/scene.blend" --ut "$HER/ut/$kvalitet" --scenekode "$HER/kanon/$V/scene" $mer
      rm -f "ut/$kvalitet/$navn.kanon.png" "ut/$kvalitet/$navn.kanon.json" ;;
    film)
      # Bildene deles mellom SAMTIDIG prosesser. Tidsgrensen i skriptet stopper før et nytt bilde påbegynnes.
      local i=0 pids=() min
      min=$(awk -v s="$igjen" 'BEGIN { printf "%.1f", (s - 30) / 60 }')
      while [ "$i" -lt "$SAMTIDIG" ]; do
        # shellcheck disable=SC2086
        blender "$grense" "ut/logg/film-$navn-$i.log" "$HER/mitt/$V/scene/gpuE/rendre_e.py" -- film --enhet "$ENHET" \
          --blend "$HER/scene.blend" --ut "$HER/ut/film-$navn" --scenekode "$HER/kanon/$V/scene" \
          --del "$i" --av "$SAMTIDIG" --tidsgrense-min "$min" $rest &
        pids+=($!)
        i=$(( i + 1 ))
      done
      k=0
      for p in "${pids[@]}"; do wait "$p" || k=$?; done
      cat ut/logg/film-"$navn"-*.log > "$logg" 2>/dev/null
      ( exit "$k" ) ;;
    *) echo "[e] ukjent jobbtype: $type"; false ;;
  esac
  k=$?
  brukt=$(( $(date +%s) - t0 ))
  if [ "$k" = 0 ]; then
    touch "$merke"
    echo "[e] $type $navn: ferdig på $brukt s. $(grep -a '^rendret \|^film: ferdig' "$logg" | tail -1 | cut -c 1-200)"
    echo "$type $navn ferdig $brukt" >> ut/logg/status.txt
  elif [ "$k" = 3 ]; then
    echo "[e] $type $navn: stoppet av tidsgrensen etter $brukt s. $(grep -a '^film: ' "$logg" | tail -1 | cut -c 1-200)"
    echo "$type $navn ikke-pabegynt $brukt" >> ut/logg/status.txt
  else
    [ "$k" = 124 ] && echo "[e] $type $navn: stoppet av grensen på $grense s"
    echo "[e] $type $navn: FEIL, kode $k etter $brukt s. Siste linjer:"
    tail -n 8 "$logg" | cut -c 1-300 | sed 's/^/[e]   /'
    echo "$type $navn feil-$k $brukt" >> ut/logg/status.txt
  fi
}

en_rekke() {            # $1: nummeret på rekka. Tar hver SAMTIDIG-te linje. Film kjøres av rekke 0 alene.
  local nr=0 type navn rest
  while read -r type navn rest; do
    [ "$type" = film ] && continue
    nr=$(( nr + 1 ))
    [ $(( (nr - 1) % SAMTIDIG )) = "$1" ] || continue
    en_jobb "$type" "$navn" "$rest"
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
while read -r type navn rest; do
  [ "$type" = film ] && en_jobb "$type" "$navn" "$rest"
done < .jobber
kill "$vakt" 2>/dev/null

kode=0
grep -q ' ikke-pabegynt' ut/logg/status.txt && kode=3
grep -q ' feil-' ut/logg/status.txt && kode=4
echo "[e] $(date -u +%FT%TZ) slutt med kode $kode etter $(( $(date +%s) - start )) s: $(grep -c ' ferdig ' ut/logg/status.txt) kjørt, $(grep -c ' fantes' ut/logg/status.txt) fantes, $(grep -c ' feil-' ut/logg/status.txt) feilet, $(grep -c ' ikke-pabegynt' ut/logg/status.txt) ikke ferdige"
echo "[e] størst minnebruk på skjermkortet: $(awk '{ if ($2 + 0 > m) m = $2 + 0 } END { print m + 0 }' ut/logg/skjermkort.txt) MiB"
timeout -k 30 25m bash boks_lever.sh "${MAKS:-400}"
lever=$?
{ echo "KODE=$kode"; echo "LEVERT=$lever"; echo "SLUTT=$(date -u +%FT%TZ)"; } > FERDIG
exit "$kode"
