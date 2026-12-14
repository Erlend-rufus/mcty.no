#!/usr/bin/env bash
# Kjøres på den leide maskinen, i mappa der kodepakken er pakket ut (se lag_pakke_reel.sh og FASE-I.md).
#
#   bash boks_kjor_reel.sh bygg                              # reel.blend av scene.blend, én gang
#   nohup bash boks_kjor_reel.sh rendre <navn> <opptak> <samtidig> [argumenter til rendre_reel.py] > logg 2>&1 &
#   bash boks_kjor_reel.sh status <navn>
#   bash boks_kjor_reel.sh pakk <navn> [maks MB per fil]     # ut/<navn> -> resultat/<navn>-NN.tar
#   bash boks_kjor_reel.sh send <navn> '<url>' ['<url>' ...] # én opplastingsadresse per fil, i rekkefølge
#
# <navn> er en fritt valgt kjøring (prove, full). Bildene havner i ut/<navn>/<opptak>/NNNN.jpg.
# <samtidig> er antall Blender-prosesser som deler bildene mellom seg. Ferdige bilder rendres ikke på nytt.
set -uo pipefail
cd "$(dirname "$0")"
HER="$PWD"
LOKAL="${MCTY_LOKAL:-/opt/mcty}"
BLENDER="$(cat "$LOKAL/blender.sti" 2>/dev/null || true)"
V=kode/docs/3d-geitevikja/tools
blender() {
  PYTHONPATH="$HER/stedfortredere:$(dirname "$HER")/pyekstra" "$BLENDER" -b --python-use-system-env --python-exit-code 1 --python "$@" < /dev/null
}
case "${1:-}" in
  bygg)
    [ -f scene.blend ] || ln ../faseg/scene.blend scene.blend || cp ../faseg/scene.blend scene.blend
    blender "$V/reel/bygg_reel.py" -- --inn scene.blend --ut reel.blend 2>&1 | grep -v "^Read\|^Blender" | tail -n 12
    ;;
  rendre)
    navn="$2"; opptak="$3"; samtidig="$4"; shift 4
    mkdir -p "ut/$navn/logg"
    rm -f "ut/$navn/FERDIG-$opptak"
    t0=$(date +%s)
    for d in $(seq 0 $(( samtidig - 1 ))); do
      blender "$V/reel/rendre_reel.py" -- --blend reel.blend --opptak "$opptak" --ut "ut/$navn/$opptak" --del "$d" --av "$samtidig" "$@" \
        > "ut/$navn/logg/$opptak-$d.log" 2>&1 &
    done
    wait
    echo "$opptak $(ls "ut/$navn/$opptak" | grep -c '^[0-9]\{4\}\.') bilder, $(( $(date +%s) - t0 )) s" > "ut/$navn/FERDIG-$opptak"
    cat "ut/$navn/FERDIG-$opptak"
    ;;
  status)
    navn="$2"
    for m in ut/"$navn"/*/; do echo "$(basename "$m"): $(ls "$m" | grep -c '^[0-9]\{4\}\.') bilder"; done
    cat ut/"$navn"/FERDIG-* 2>/dev/null
    grep -h "^reel\|Error\|Traceback\|FEIL" ut/"$navn"/logg/*.log 2>/dev/null | tail -n 8
    nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader 2>/dev/null
    ;;
  pakk)
    navn="$2"; maks="${3:-400}"
    mkdir -p resultat; rm -f resultat/"$navn"-*.tar resultat/"$navn".tar.del*
    tar cf - -C ut "$navn" | split -b "${maks}M" -d -a 2 - "resultat/$navn.tar.del"
    i=0
    for d in resultat/"$navn".tar.del??; do mv "$d" "resultat/$navn-$(printf %02d $i).tar"; i=$(( i + 1 )); done
    ls -l resultat/"$navn"-*.tar | awk '{printf "%s %.1f MB\n", $NF, $5 / 1e6}'
    md5sum resultat/"$navn"-*.tar
    ;;
  send)
    navn="$2"; shift 2
    i=0
    for u in "$@"; do
      bash boks_send.sh "resultat/$navn-$(printf %02d $i).tar" "$u" || exit 1
      i=$(( i + 1 ))
    done
    ;;
  *) echo "bruk: bygg | rendre | status | pakk | send (se toppen av filen)"; exit 2 ;;
esac
