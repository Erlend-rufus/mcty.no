#!/usr/bin/env bash
# Bygger hele ressursbiblioteket fra bunnen. Kjøres fra repo-roten:
#
#   docs/3d-geitevikja/tools/bibliotek/bygg_bibliotek.sh [/home/user/mcty-ressurser]
#
# Trenger Python med bpy (Blender som modul), numpy, scipy og Pillow, og nett til Poly Haven.
# Tar rundt åtte minutter på fire kjerner. Web-ressursene havner i assets/3d/bibliotek/,
# Cycles-ressursene i mappa som oppgis (utenfor git).
set -euo pipefail
RES="${1:-/home/user/mcty-ressurser}"
HER="docs/3d-geitevikja/tools/bibliotek"
python3 docs/3d-geitevikja/tools/hent_ressurser.py --mappe "$RES"
python3 "$HER/lag_materialer.py" --ressurser "$RES"
python3 "$HER/lag_himmel.py" --ressurser "$RES"
python3 "$HER/terrengoppskrift.py" --ressurser "$RES"
python3 "$HER/lag_traer.py" --ressurser "$RES"
python3 "$HER/lag_manifest.py"
