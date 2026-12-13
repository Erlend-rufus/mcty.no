#!/bin/sh
# Bygger three.js-pakken til 3D-viseren. Kjøres fra hvor som helst:
#   sh docs/3d-geitevikja/tools/vendor/bygg.sh
# Krever node og npm. Avhengighetene installeres i en midlertidig mappe (MCTY_VENDOR_TMP
# eller /tmp/mcty-three-viser), ikke i repoet.
set -e
HER="$(cd "$(dirname "$0")" && pwd)"
ROT="$(cd "$HER/../../../.." && pwd)"
TMP="${MCTY_VENDOR_TMP:-/tmp/mcty-three-viser}"
mkdir -p "$TMP"
cp "$HER/package.json" "$HER/entry.js" "$TMP/"
cd "$TMP"
npm install --no-audit --no-fund --silent
./node_modules/.bin/esbuild entry.js --bundle --minify --format=esm --target=es2020 \
  --outfile="$ROT/assets/3d/vendor/three-viser.min.js"
# Draco-dekoderen følger three.js-versjonen.
cp node_modules/three/examples/jsm/libs/draco/gltf/draco_decoder.wasm \
   node_modules/three/examples/jsm/libs/draco/gltf/draco_wasm_wrapper.js "$ROT/assets/3d/vendor/draco/"
ls -l "$ROT/assets/3d/vendor/three-viser.min.js"
gzip -9 -c "$ROT/assets/3d/vendor/three-viser.min.js" | wc -c
