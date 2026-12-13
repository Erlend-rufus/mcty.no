#!/usr/bin/env bash
# Skriver kommandoen som startes på den leide maskinen med gpu_rental_exec.
#
#   docs/3d-geitevikja/tools/controlnet/lag_kommando_cn.sh <pakkemappe> <navn på kjøringen> <alt | runde | hent> <jobbliste> <url> [url ...]
#
# Adressene er de bekreftede adressene fra media_upload, i samme rekkefølge som mcty-cn-pakke-NN.tar.
# Kommandoen henter pakken, kontrollerer md5, pakker ut i /workspace/mcty-cn/<navn> og starter
# boks_kjor_cn.sh i bakgrunnen (hent: bare hent og pakk ut). Følg med i
# /workspace/mcty-cn/<navn>/kjor-<jobbliste>.log. Det er slutt når /workspace/mcty-cn/<navn>/FERDIG finnes.
# MCTY_MILJO="MCTY_TID_MIN=25 MCTY_STYRESETT=4k=3840x2160" settes foran boks_kjor_cn.sh på maskinen.
# Hele kjeden har en ytre grense (MCTY_GRENSE_S, standard 45 minutter). Etter den kjører ingenting
# på maskinen, og leien stopper av seg selv etter auto_pause_minutes.
set -euo pipefail
MAPPE="$1"; NAVN="$2"; MODUS="$3"; JOBBER="$4"
shift 4
[[ "$NAVN" =~ ^[a-z0-9_-]+$ ]] || { echo "navnet kan bare ha små bokstaver, tall, strek og understrek" >&2; exit 1; }
antall=$(grep -c 'mcty-cn-pakke-' "$MAPPE/manifest.txt")
[ "$antall" = "$#" ] || { echo "manifestet har $antall filer, men det er oppgitt $# adresser" >&2; exit 1; }
K="/workspace/mcty-cn/$NAVN"
LOGG="kjor-$(basename "$JOBBER" .json).log"
echo "mkdir -p $K/inn && cd $K && rm -f FERDIG && cat > hent.sh <<'MCTYSLUTT'"
echo '#!/usr/bin/env bash'
echo 'set -euo pipefail'
echo "trap 's=\$?; [ \$s = 0 ] || [ -f $K/FERDIG ] || printf \"KODE=hent-%s\\nSLUTT=%s\\n\" \$s \"\$(date -u +%FT%TZ)\" > $K/FERDIG' EXIT"
echo "cd $K/inn"
echo 't0=$(date +%s)'
i=0
for u in "$@"; do
  echo "curl -fL --retry 3 -sS -o mcty-cn-pakke-$(printf %02d $i).tar '$u' &"
  i=$(( i + 1 ))
done
echo 'wait'
echo "md5sum -c <<'SUM'"
grep 'mcty-cn-pakke-' "$MAPPE/manifest.txt"
echo 'SUM'
echo 'for f in mcty-cn-pakke-??.tar; do tar xf "$f" && rm "$f"; done'
echo 'cat pakke.tar.del?? > pakke.tar && rm pakke.tar.del??'
echo "md5sum -c <<'SUM'"
grep '  pakke.tar$' "$MAPPE/manifest.txt"
echo 'SUM'
echo "tar xf pakke.tar -C $K && rm pakke.tar && cd $K && rmdir inn"
echo 'echo "[hent] pakken er på plass etter $(( $(date +%s) - t0 )) s"'
echo '[ -f scene.blend ] || { echo "[hent] FEIL: scene.blend mangler"; exit 1; }'
echo '[ ! -f send_til.ny ] || { mv send_til.ny send_til.txt; rm -f sendt.txt; }'
if [ "$MODUS" != hent ]; then
  echo "${MCTY_MILJO:+$MCTY_MILJO }bash repo/docs/3d-geitevikja/tools/controlnet/boks_kjor_cn.sh $MODUS $JOBBER > $LOGG 2>&1"
fi
echo 'MCTYSLUTT'
GRENSE="${MCTY_GRENSE_S:-2700}"
echo "nohup setsid bash -c 'bash hent.sh > hent.log 2>&1 & k=\$!; ( sleep $GRENSE; echo \"[grense] ytre tidsgrense nådd, alt stoppes\" >> hent.log; echo KODE=grense > FERDIG; pkill -KILL -s 0 ) & wait \$k; pkill -KILL -s 0' > /dev/null 2>&1 & echo startet"
