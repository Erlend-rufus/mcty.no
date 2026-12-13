#!/usr/bin/env bash
# Kjøres på den leide maskinen. Setter opp det ControlNet-kjøringen trenger, og bare det som mangler.
#
#   bash boks_oppsett_cn.sh
#
# Alt legges i /workspace/mcty-cn, som følger kontoen og overlever at leien stoppes:
#   venv/   Python-miljøet til bildemodellen (krav.txt)
#   blpy/   pakkene render_scene.py og hjelpekart.py trenger, til Blenders egen Python
# Blender selv ligger i /workspace/mcty-gpu (tools/gpu/boks_oppsett.sh) og røres ikke.
# Systembibliotekene til Blender må installeres på nytt i hver leie. Det gjør boks_oppsett.sh.
set -euo pipefail
ROT="${MCTY_CN_ROT:-/workspace/mcty-cn}"
GPU_ROT="${MCTY_ROT:-/workspace/mcty-gpu}"
HER="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$ROT"
t0=$(date +%s)
echo "[oppsett-cn] $(date -u +%FT%TZ) $(nproc) kjerner, $(free -g | awk '/^Mem/{print $2}') GB minne, $(nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader 2>/dev/null || echo 'nvidia-smi svarer ikke')"

# 1. uv: rask installasjon av Python-pakker, og egen Python 3.12 om maskinen mangler den
export PATH="$HOME/.local/bin:$PATH"
if ! command -v uv >/dev/null; then
  curl -LsSf --retry 2 https://astral.sh/uv/install.sh 2>/dev/null | sh >/dev/null 2>&1 || true
  command -v uv >/dev/null || python3 -m pip install -q --break-system-packages uv 2>/dev/null || pip3 install -q uv
fi
echo "[oppsett-cn] $(uv --version)"
export UV_LINK_MODE=copy

# 2. Blender og systembibliotekene (felles med tools/gpu)
bash "$HER/../gpu/boks_oppsett.sh" > "$ROT/oppsett-blender.log" 2>&1 || { tail -8 "$ROT/oppsett-blender.log"; echo "[oppsett-cn] FEIL: Blender"; exit 1; }
grep "Cycles" "$ROT/oppsett-blender.log" | sed 's/^\[oppsett\]/[oppsett-cn]/' || true
BLENDER="$(cat "$GPU_ROT/blender.sti")"

# 3. pakkene scenekoden trenger, i en egen mappe. numpy følger med Blender og installeres ikke på nytt.
#    render_scene.py henter inn omgivelser, terreng og bygg_modell, som bruker trimesh, shapely og matplotlib.path.
#    Pakkene installeres uten avhengigheter (ellers følger numpy med), så matplotlib sine står her for seg
BPY="$(ls -d "$(dirname "$BLENDER")"/*/python/bin/python3* | grep -v config | head -1)"
if [ ! -f "$ROT/blpy/.ferdig2" ]; then
  uv pip install -q --python "$BPY" --target "$ROT/blpy" --no-deps scipy Pillow pyproj certifi OpenEXR \
    trimesh shapely mapbox_earcut matplotlib contourpy cycler kiwisolver pyparsing python-dateutil six packaging fonttools
  touch "$ROT/blpy/.ferdig2"
fi
TOOLS="$(cd "$HER/.." && pwd)"
"$BLENDER" -b --factory-startup --python-expr "
import sys; sys.path[:0] = ['$ROT/blpy', '$TOOLS/scene', '$TOOLS/ki', '$TOOLS']
import numpy, scipy, PIL, pyproj, OpenEXR, trimesh, shapely
import render_scene, omgivelser, vegetasjon, felles, terreng, hus, hjelpekart
from etterarbeid import merke
print('[oppsett-cn] Blender-Python', sys.version.split()[0], 'numpy', numpy.__version__, 'scipy', scipy.__version__, 'pyproj', pyproj.__version__, 'trimesh', trimesh.__version__, 'scenekoden lar seg importere')
" > "$ROT/oppsett-import.log" 2>&1 || true
grep "^\[oppsett-cn\]" "$ROT/oppsett-import.log" || { tail -5 "$ROT/oppsett-import.log"; echo "[oppsett-cn] FEIL: scenekoden eller pakkene til Blender-Python lar seg ikke importere"; exit 1; }

# 4. miljøet til bildemodellen
if [ ! -f "$ROT/venv/.ferdig" ]; then
  uv venv -q --python 3.12 "$ROT/venv"
  uv pip install -q --python "$ROT/venv/bin/python" -r "$HER/krav.txt"
  touch "$ROT/venv/.ferdig"
fi
"$ROT/venv/bin/python" -c "
import torch, diffusers, transformers
print('[oppsett-cn] torch', torch.__version__, 'diffusers', diffusers.__version__, 'transformers', transformers.__version__, 'cuda', torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else '')
assert torch.cuda.is_available()
" 2>&1 | grep "^\[oppsett-cn\]\|Error" || { echo "[oppsett-cn] FEIL: torch ser ikke skjermkortet"; exit 1; }
echo "[oppsett-cn] ferdig på $(( $(date +%s) - t0 )) s"
echo OPPSETT_CN_FERDIG
