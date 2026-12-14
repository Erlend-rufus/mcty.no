#!/usr/bin/env bash
# Lager kodepakken som sendes til den leide maskinen i fase I (Instagram-filmen). Scenen sendes ikke:
# den pakkede scenen fra fase G ligger på maskinens /workspace fra før (faseg/scene.blend).
#
#   docs/3d-geitevikja/tools/reel/lag_pakke_reel.sh <ut-mappe>
#
# Gir <ut-mappe>/mcty-reel-kode.tar. Last den opp med media_upload og tools/gpu/last_opp.sh, bekreft med
# media_confirm, og hent den på maskinen (se FASE-I.md).
set -euo pipefail
HER="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HER/../../../.." && pwd)"
UT="$1"
V=docs/3d-geitevikja/tools
T="$(mktemp -d)"
mkdir -p "$UT" "$T/kode/$V/scene/gpuE" "$T/kode/$V/reel" "$T/kode/$V/bibliotek" "$T/kode/data"
for f in scene/render_scene.py scene/kameraer_pa_nytt.py scene/felles.py scene/vegetasjon.py scene/terreng.py \
         scene/omgivelser.py scene/hus.py scene/gpuE/rendre_e.py bygg_modell.py bibliotek/terrengoppskrift.py \
         reel/tidslinje.py reel/bygg_reel.py reel/rendre_reel.py; do
  cp "$REPO/$V/$f" "$T/kode/$V/$f"
done
cp "$REPO/data/geitevikja.modell.json" "$T/kode/data/"
cp -r "$REPO/$V/scene/gpu360/stedfortredere" "$T/"
cp "$HER/boks_kjor_reel.sh" "$REPO/$V/scene/gpuE/boks_oppsett_e.sh" "$REPO/$V/gpu/boks_send.sh" "$T/"
echo "laget $(date -u +%FT%TZ), git $(git -C "$HER" rev-parse --short HEAD 2>/dev/null || echo ukjent)" > "$T/PAKKE.txt"
tar cf "$UT/mcty-reel-kode.tar" -C "$T" .
rm -rf "$T"
ls -l "$UT/mcty-reel-kode.tar"
md5sum "$UT/mcty-reel-kode.tar"
