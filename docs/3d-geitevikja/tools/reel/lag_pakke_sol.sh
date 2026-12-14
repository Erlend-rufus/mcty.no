#!/usr/bin/env bash
# Lager kodepakken som sendes til den leide maskinen for sol-versjonen av filmen (FASE-I2). Scenen
# sendes ikke: reel.blend fra fase I ligger på maskinens /workspace fra før (mcty-gpu/reel/reel.blend).
#
#   docs/3d-geitevikja/tools/reel/lag_pakke_sol.sh <ut-mappe>
#
# Gir <ut-mappe>/mcty-sol-kode.tar. Last den opp med media_upload og tools/gpu/last_opp.sh, bekreft med
# media_confirm, og pakk den ut i /workspace/mcty-gpu/reel på maskinen (se FASE-I2.md).
set -euo pipefail
HER="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HER/../../../.." && pwd)"
UT="$1"
V=docs/3d-geitevikja/tools
T="$(mktemp -d)"
mkdir -p "$UT" "$T/kode/$V/scene/gpuE" "$T/kode/$V/reel" "$T/kode/$V/bibliotek" "$T/kode/data"
for f in scene/render_scene.py scene/kameraer_pa_nytt.py scene/felles.py scene/vegetasjon.py scene/terreng.py \
         scene/omgivelser.py scene/hus.py scene/gpuE/rendre_e.py bygg_modell.py bibliotek/terrengoppskrift.py \
         reel/tidslinje.py reel/bygg_reel.py reel/rendre_reel.py \
         reel/tidslinje_sol.py reel/soltabell.json reel/solmaaling.json reel/sol_scene.py reel/bygg_sol.py reel/rendre_sol.py reel/sol_snitt.py; do
  cp "$REPO/$V/$f" "$T/kode/$V/$f"
done
cp "$REPO/data/geitevikja.modell.json" "$T/kode/data/"
cp -r "$REPO/$V/scene/gpu360/stedfortredere" "$T/"
cp "$HER/boks_kjor_reel.sh" "$HER/boks_kjor_sol.sh" "$REPO/$V/scene/gpuE/boks_oppsett_e.sh" "$REPO/$V/gpu/boks_send.sh" "$T/"
echo "laget $(date -u +%FT%TZ), git $(git -C "$HER" rev-parse --short HEAD 2>/dev/null || echo ukjent)" > "$T/PAKKE.txt"
tar cf "$UT/mcty-sol-kode.tar" -C "$T" .
rm -rf "$T"
ls -l "$UT/mcty-sol-kode.tar"
md5sum "$UT/mcty-sol-kode.tar"
