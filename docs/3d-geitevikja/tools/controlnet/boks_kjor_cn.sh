#!/usr/bin/env bash
# Kjøres på den leide maskinen, fra mappa der pakken er pakket ut (se lag_pakke_cn.sh).
#
#   nohup bash repo/docs/3d-geitevikja/tools/controlnet/boks_kjor_cn.sh alt jobber-runde1.json > kjor.log 2>&1 &
#   nohup bash .../boks_kjor_cn.sh runde jobber-runde2.json > kjor2.log 2>&1 &
#
# alt:    oppsett, så modellnedlasting og rendring av bilde og kart samtidig (nettet og skjermkortet),
#         så styrekart, bildemodellen og utsending.
# runde:  oppsett (går fort når /workspace har alt), bildemodellen og utsending. Kartene må finnes.
#
# Miljø: MCTY_KAMERAER (standard de tre kameraene), MCTY_PX (1920x1080), MCTY_KVALITET (full),
#        MCTY_TID_MIN (tidsgrense for bildemodellen, standard 20), MCTY_RESERVE=1 (hent også modellene
#        til modus multi), MCTY_STYRESETT (ekstra sett styrekart, "navn=BxH ...", til jobber med valget sett).
# Kontrollen (kontroll.py) kjøres ikke her. Den bruker bare prosessoren og kjøres hjemme, uten leie.
# Når skriptet er slutt, står FERDIG i mappa og ingenting kjører på maskinen.
set -uo pipefail
MODUS="${1:-alt}"
JOBBER="${2:-jobber-runde1.json}"
KJORING="$(pwd)"
HER="$(cd "$(dirname "$0")" && pwd)"
ROT="${MCTY_CN_ROT:-/workspace/mcty-cn}"
GPU_ROT="${MCTY_ROT:-/workspace/mcty-gpu}"
PX="${MCTY_PX:-1920x1080}"
KVALITET="${MCTY_KVALITET:-full}"
KAMERAER="${MCTY_KAMERAER:-fra-sjosiden=objekt:film.fra-sjosiden fugleperspektiv=objekt:film.fugleperspektiv viser-fugl=objekt:viser.fugl}"
PY="$ROT/venv/bin/python"
export HF_HOME="$ROT/hf" HF_HUB_DISABLE_TELEMETRY=1 PYTHONUNBUFFERED=1
[ -f "$HER/$JOBBER" ] && JOBBER="$HER/$JOBBER"
rm -f FERDIG
mkdir -p logg kart styr ut
T0=$(date +%s)
tid() { echo "$(( $(date +%s) - T0 )) s"; }
slutt() { { echo "KODE=$1"; echo "SLUTT=$(date -u +%FT%TZ)"; echo "TID_S=$(( $(date +%s) - T0 ))"; } > FERDIG; echo "[kjor-cn] slutt med kode $1 etter $(tid)"; exit "$1"; }

echo "[kjor-cn] $(date -u +%FT%TZ) $MODUS $JOBBER"
bash "$HER/boks_oppsett_cn.sh" 2>&1 | tee logg/oppsett.log | grep "^\[oppsett-cn\]"
grep -q OPPSETT_CN_FERDIG logg/oppsett.log || slutt 10
BLENDER="$(cat "$GPU_ROT/blender.sti")"
echo "[kjor-cn] oppsett ferdig etter $(tid)"

if [ "$MODUS" = alt ]; then
  # modellene lastes ned mens skjermkortet rendrer
  ( "$PY" "$HER/hent_modeller.py" --ut "$ROT/modeller" --gruppe hoved > logg/modeller.log 2>&1; echo "MODELLER_KODE=$?" >> logg/modeller.log ) &
  hentepid=$!
  kam=()
  for k in $KAMERAER; do kam+=(--kamera "$k"); done
  timeout -k 30 40m "$BLENDER" -b --python "$HER/rendr_kart.py" -- --pylib "$ROT/blpy" --enhet gpu \
    --blend scene.blend --ut kart --px "$PX" --kvalitet "$KVALITET" "${kam[@]}" > logg/kart.log 2>&1
  kode=$?
  grep -a "^\[rendr_kart\]\|^\[render_scene\]\|^kart \|Error\|FEIL" logg/kart.log | cut -c1-300
  echo "[kjor-cn] kart ferdig med kode $kode etter $(tid)"
  # feiler rendringen, får nedlastingen likevel gå ferdig, så neste forsøk slipper den
  [ "$kode" = 0 ] || { tail -15 logg/kart.log; wait "$hentepid"; slutt 20; }
  for k in $KAMERAER; do
    n="${k%%=*}"
    "$PY" "$HER/kontrollkart.py" --kart "kart/$n-kart.npz" --kamera "kart/$n-kamera.json" --render "kart/$n.png" --ut "styr/$n" || slutt 21
  done
  # renderingene og kartene sendes ut med en gang, én fil per kamera. Da er de sikret om resten feiler
  bash "$HER/boks_send_cn.sh" kart 2>&1 | tee -a logg/send.log
  wait "$hentepid"
  grep "^\[modell\]" logg/modeller.log
  grep -q "MODELLER_KODE=0" logg/modeller.log || { tail -5 logg/modeller.log; slutt 30; }
  echo "[kjor-cn] modellene på plass etter $(tid)"
fi
if [ -n "${MCTY_RESERVE:-}" ]; then
  # modellene til modus multi (én ControlNet per kart). Bare nødvendig hvis jobblisten bruker modus multi
  "$PY" "$HER/hent_modeller.py" --ut "$ROT/modeller" --gruppe reserve 2>&1 | tee logg/modeller-reserve.log | grep "^\[modell\]"
fi

# Styrekartene i renderingens størrelse (styr/) og ekstra sett i andre arbeidsstørrelser, for eksempel
# MCTY_STYRESETT="4k=3840x2160" (styr-4k/). Sideforholdet må være renderingens, og sidene delelige med 8.
# Et sett som mangler masken med trærne (fra en eldre utgave av kontrollkart.py), lages på nytt.
for sett in "=$PX" ${MCTY_STYRESETT:-}; do
  navn="${sett%%=*}"; mappe="styr${navn:+-$navn}"
  for k in $KAMERAER; do
    n="${k%%=*}"
    [ -f "$mappe/$n-cn-fri-tre.png" ] || "$PY" "$HER/kontrollkart.py" --kart "kart/$n-kart.npz" --kamera "kart/$n-kamera.json" \
      --render "kart/$n.png" --ut "$mappe/$n" --px "${sett#*=}" | cut -c1-160 || slutt 23
  done
done
ls styr/*-cn-start.png >/dev/null 2>&1 || { echo "[kjor-cn] FEIL: styrekartene mangler"; slutt 22; }
"$PY" "$HER/kjor_controlnet.py" --jobber "$JOBBER" --styr styr --modeller "$ROT/modeller" --ut ut --stil stil \
  --tidsgrense-min "${MCTY_TID_MIN:-20}" 2>&1 | tee logg/bildemodell-$(basename "$JOBBER" .json).log | grep --line-buffered "^\[cn\]"
kode=${PIPESTATUS[0]}
echo "[kjor-cn] bildemodellen ferdig med kode $kode etter $(tid)"
cp "$ROT/modeller/lisenser.json" ut/lisenser.json 2>/dev/null
bash "$HER/boks_send_cn.sh" bilder 2>&1 | tee -a logg/send.log
slutt "$kode"
