#!/usr/bin/env bash
# Kjøres på den leide maskinen, i mappa der kodepakken er pakket ut (se lag_pakke_sol.sh og FASE-I2.md).
# Mappa er den samme som i fase I, så reel.blend ligger der fra før (ellers: bash boks_kjor_reel.sh bygg).
#
#   bash boks_kjor_sol.sh bygg                               # reel-sol.blend av reel.blend, én gang
#   nohup bash boks_kjor_sol.sh rendre <navn> <samtidig> [argumenter til rendre_sol.py] > logg 2>&1 &
#   bash boks_kjor_sol.sh status <navn>
#   bash boks_kjor_reel.sh pakk <navn> / send <navn> ...     # som i fase I
#
# Bildene havner i ut/<navn>/sol/NNNN.jpg, der NNNN er nummeret i soltabellen (0000 er kl. 07.00).
# <samtidig> er antall Blender-prosesser. Ferdige bilder rendres ikke på nytt. En prosess som står
# stille i mer enn STILLE sekunder (Cycles har hengt seg når sola flyttes mange ganger, FASE-D-finpuss),
# stoppes, og bildene som mangler, rendres av en ny prosess. Det gjentas inntil FORSOK ganger.
set -uo pipefail
cd "$(dirname "$0")"
HER="$PWD"
LOKAL="${MCTY_LOKAL:-/opt/mcty}"
BLENDER="$(cat "$LOKAL/blender.sti" 2>/dev/null || true)"
V=kode/docs/3d-geitevikja/tools
STILLE="${STILLE:-420}"
FORSOK="${FORSOK:-6}"
blender() {
  PYTHONPATH="$HER/stedfortredere:$(dirname "$HER")/pyekstra" "$BLENDER" -b --python-use-system-env --python-exit-code 1 --python "$@" < /dev/null
}
antall() { ls "$1" 2>/dev/null | grep -c '^[0-9]\{4\}\.'; }
case "${1:-}" in
  bygg)
    blender "$V/reel/bygg_sol.py" -- --inn reel.blend --ut reel-sol.blend 2>&1 | grep -v "^Read\|^Blender\|Saved:" | tail -n 14
    ;;
  rendre)
    navn="$2"; samtidig="$3"; shift 3
    ut="ut/$navn/sol"
    mkdir -p "ut/$navn/logg" "$ut"
    rm -f "ut/$navn/FERDIG-sol"
    t0=$(date +%s)
    for forsok in $(seq 1 "$FORSOK"); do
      pids=()
      for d in $(seq 0 $(( samtidig - 1 ))); do
        blender "$V/reel/rendre_sol.py" -- --blend reel-sol.blend --ut "$ut" --del "$d" --av "$samtidig" "$@" \
          >> "ut/$navn/logg/sol-$d.log" 2>&1 &
        pids+=($!)
      done
      forrige=$(antall "$ut"); sist=$(date +%s); hengt=0
      while :; do
        levende=0
        for p in "${pids[@]}"; do kill -0 "$p" 2>/dev/null && levende=1; done
        [ "$levende" = 0 ] && break
        sleep 10
        n=$(antall "$ut")
        if [ "$n" != "$forrige" ]; then forrige=$n; sist=$(date +%s); fi
        if [ $(( $(date +%s) - sist )) -gt "$STILLE" ]; then
          echo "forsøk $forsok: ingen nye bilder på $STILLE s, stopper og starter på nytt ($n bilder)"
          for p in "${pids[@]}"; do pkill -9 -P "$p" 2>/dev/null; kill -9 "$p" 2>/dev/null; done
          hengt=1
          break
        fi
      done
      feil=0
      for p in "${pids[@]}"; do wait "$p" 2>/dev/null || feil=1; done
      [ "$hengt" = 0 ] && [ "$feil" = 0 ] && break
      [ "$hengt" = 0 ] && echo "forsøk $forsok: en prosess stoppet med feil, starter på nytt"
    done
    echo "sol $(antall "$ut") bilder, $(( $(date +%s) - t0 )) s, $forsok forsøk" > "ut/$navn/FERDIG-sol"
    cat "ut/$navn/FERDIG-sol"
    ;;
  status)
    navn="$2"
    echo "sol: $(antall "ut/$navn/sol") bilder"
    cat "ut/$navn"/FERDIG-* 2>/dev/null
    grep -h "^sol\|Error\|Traceback\|FEIL" "ut/$navn"/logg/*.log 2>/dev/null | tail -n 8
    nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader 2>/dev/null
    ;;
  *) echo "bruk: bygg | rendre | status (se toppen av filen)"; exit 2 ;;
esac
