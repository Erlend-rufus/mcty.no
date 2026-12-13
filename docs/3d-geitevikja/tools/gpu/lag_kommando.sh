#!/usr/bin/env bash
# Skriver kommandoen som startes på den leide maskinen med gpu_rental_exec.
#
#   docs/3d-geitevikja/tools/gpu/lag_kommando.sh <pakkemappe> <navn på kjøringen> <tidsgrense i minutter> <url> [url ...]
#
# Adressene er de bekreftede adressene fra media_upload (d2ol7oe51mr4n9.cloudfront.net/...), i samme
# rekkefølge som filene mcty-gpu-pakke-NN.tar. Kommandoen henter pakken, kontrollerer md5, pakker ut
# i /workspace/mcty-gpu/<navn>, installerer Blender og starter rendringen med tidsgrensen.
# Tidsgrense 0: bare hent og installer, ikke rendre.
#
# Miljøvariabel: MCTY_ARG="..." gir ekstra argumenter til render_gpu.py, f.eks. "--kun film".
# Opplastingsadressene som maskinen sender bildene til, ligger i pakken (se lag_pakke.sh), så
# kommandoen her blir kort nok til å sendes som den er.
# Alt går i bakgrunnen på maskinen. Følg med i /workspace/mcty-gpu/hent-<navn>.log og <navn>/ut/status.json.
# Det er slutt når <navn>/FERDIG finnes: KODE er 0 (alt rendret), 3 (tidsgrensen, kjør på nytt for
# resten), 124 (Blender hang og ble stoppet), hent-N (henting eller oppsett feilet) eller grense
# (den ytre grensen slo til).
# Hele kjeden har en ytre grense på tidsgrensen pluss 25 minutter (MCTY_GRENSE_S overstyrer, i
# sekunder). Etter den kjører ingenting på maskinen, og leien stopper av seg selv etter
# auto_pause_minutes.
set -euo pipefail
MAPPE="$1"
NAVN="$2"
TG="$3"
shift 3
[[ "$NAVN" =~ ^[a-z0-9_-]+$ ]] || { echo "navnet kan bare ha små bokstaver, tall, strek og understrek" >&2; exit 1; }
antall=$(grep -c 'mcty-gpu-pakke-' "$MAPPE/manifest.txt")
[ "$antall" = "$#" ] || { echo "manifestet har $antall filer, men det er oppgitt $# adresser" >&2; exit 1; }
# FERDIG fra en tidligere kjøring med samme navn fjernes først, så den ikke leses som denne kjøringens.
echo "mkdir -p /workspace/mcty-gpu/inn-$NAVN && cd /workspace/mcty-gpu && rm -f $NAVN/FERDIG && cat > hent-$NAVN.sh <<'MCTYSLUTT'"
echo '#!/usr/bin/env bash'
echo 'set -euo pipefail'
# Feiler hentingen eller oppsettet, skrives FERDIG likevel, så den som følger med ser at det er slutt.
echo "trap 's=\$?; [ \$s = 0 ] || [ -f /workspace/mcty-gpu/$NAVN/FERDIG ] || { mkdir -p /workspace/mcty-gpu/$NAVN; printf \"KODE=hent-%s\\nLEVERT=nei\\nSLUTT=%s\\n\" \$s \"\$(date -u +%FT%TZ)\" > /workspace/mcty-gpu/$NAVN/FERDIG; }' EXIT"
echo "cd /workspace/mcty-gpu/inn-$NAVN"
echo 't0=$(date +%s)'
i=0
for u in "$@"; do
  echo "curl -fL --retry 3 -sS -o mcty-gpu-pakke-$(printf %02d $i).tar '$u' &"
  i=$(( i + 1 ))
done
echo 'wait'
echo "md5sum -c <<'SUM'"
grep 'mcty-gpu-pakke-' "$MAPPE/manifest.txt"
echo 'SUM'
echo 'for f in mcty-gpu-pakke-??.tar; do tar xf "$f" && rm "$f"; done'
echo 'cat pakke.tar.del?? > pakke.tar && rm pakke.tar.del??'
echo "md5sum -c <<'SUM'"
grep '  pakke.tar$' "$MAPPE/manifest.txt"
echo 'SUM'
echo "mkdir -p ../$NAVN && tar xf pakke.tar -C ../$NAVN && rm pakke.tar"
echo 'echo "[hent] pakken er på plass etter $(( $(date +%s) - t0 )) s"'
echo "cd ../$NAVN && rmdir ../inn-$NAVN"
echo '[ -f scene.blend ] || { echo "[hent] FEIL: scene.blend mangler. Pakken er uten scene, og kjøringen har ingen fra før"; exit 1; }'
echo '[ ! -f send_til.ny ] || { mv send_til.ny send_til.txt; rm -f resultat/.brukt; }'
echo 'bash boks_oppsett.sh'
if [ "$TG" != 0 ]; then
  echo "bash boks_kjor.sh $TG ${MCTY_ARG:-} > kjor.log 2>&1"
fi
echo 'MCTYSLUTT'
# Ytre grense for alt som startes: henting, oppsett, rendring og levering. Kjeden går i sin egen
# sesjon. Når den er ferdig, eller når grensen er nådd, stoppes alt som er igjen i sesjonen.
GRENSE="${MCTY_GRENSE_S:-$(( (TG + 25) * 60 ))}"
echo "nohup setsid bash -c 'bash hent-$NAVN.sh > hent-$NAVN.log 2>&1 & k=\$!; ( sleep $GRENSE; echo \"[grense] ytre tidsgrense nådd, alt stoppes\" >> hent-$NAVN.log; echo KODE=grense > $NAVN/FERDIG; pkill -KILL -s 0 ) & wait \$k; pkill -KILL -s 0' > /dev/null 2>&1 & echo startet"
