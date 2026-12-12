#!/usr/bin/env bash
# Kjøres på den leide maskinen. Installerer Blender og sjekker at Cycles ser skjermkortet.
#
#   bash boks_oppsett.sh
#
# Blender legges i /workspace/mcty-gpu. /workspace er lagringen som følger kontoen og overlever at
# leien stoppes, så neste leie slipper nedlastingen. Systempakker må installeres på nytt hver gang.
set -euo pipefail
VERSJON="${BLENDER_VERSJON:-5.3.1}"
ROT="${MCTY_ROT:-/workspace/mcty-gpu}"
mkdir -p "$ROT"
cd "$ROT"
t0=$(date +%s)
echo "[oppsett] $(date -u +%FT%TZ) maskin: $(nproc) kjerner, $(free -g | awk '/^Mem/{print $2}') GB minne"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader || echo "[oppsett] ADVARSEL: nvidia-smi svarer ikke"

B="$ROT/blender-$VERSJON-linux-x64"
if [ ! -x "$B/blender" ]; then
  kort="${VERSJON%.*}"
  fil="blender-$VERSJON-linux-x64.tar.xz"
  ok=0
  for kilde in "https://download.blender.org/release/Blender$kort/$fil" \
               "https://mirrors.ocf.berkeley.edu/blender/release/Blender$kort/$fil" \
               "https://mirror.clarkson.edu/blender/release/Blender$kort/$fil"; do
    echo "[oppsett] henter $kilde"
    if curl -fL --retry 2 --connect-timeout 20 -o "$fil" "$kilde"; then ok=1; break; fi
  done
  [ "$ok" = 1 ] || { echo "[oppsett] FEIL: fikk ikke hentet Blender $VERSJON"; exit 1; }
  command -v xz >/dev/null || { apt-get update -qq && apt-get install -y -qq xz-utils; }
  tar xf "$fil"
  rm -f "$fil"
  echo "[oppsett] Blender pakket ut etter $(( $(date +%s) - t0 )) s"
else
  echo "[oppsett] Blender $VERSJON ligger der fra før"
fi
echo "$B/blender" > "$ROT/blender.sti"

# Blender trenger noen få systembiblioteker, også uten skjerm
if ldd "$B/blender" | grep -q "not found"; then
  echo "[oppsett] mangler: $(ldd "$B/blender" | awk '/not found/{print $1}' | tr '\n' ' ')"
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  apt-get install -y -qq --no-install-recommends libx11-6 libxi6 libxxf86vm1 libxfixes3 libxrender1 libxext6 \
    libxkbcommon0 libsm6 libice6 libgl1 libegl1 >/dev/null
fi
if ldd "$B/blender" | grep "not found"; then
  echo "[oppsett] FEIL: biblioteker mangler fortsatt"; exit 1
fi

"$B/blender" -b --version | head -1
"$B/blender" -b --factory-startup --python-expr '
import bpy
p = bpy.context.preferences.addons["cycles"].preferences
for typ in ("OPTIX", "CUDA"):
    try:
        p.compute_device_type = typ
    except TypeError:
        print("[oppsett] Cycles", typ, ": ikke støttet"); continue
    p.refresh_devices() if hasattr(p, "refresh_devices") else p.get_devices()
    print("[oppsett] Cycles", typ, ":", [d.name for d in p.devices if d.type == typ] or "ingen")
' 2>&1 | grep "^\[oppsett\]" || true
echo "[oppsett] ferdig på $(( $(date +%s) - t0 )) s"
echo OPPSETT_FERDIG
