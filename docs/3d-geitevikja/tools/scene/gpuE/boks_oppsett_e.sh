#!/usr/bin/env bash
# Kjøres på den leide maskinen. Legger Blender på maskinens egen disk, så oppstarten blir kort.
#
#   bash boks_oppsett_e.sh
#
# /workspace er nettlagring. Den leser store filer fort (målt 890 MB/s), men tusenvis av små filer tok
# opptil 25 minutter i en kald leie (FASE-D-controlnet.md). Blender er rundt 6000 små filer. Derfor
# ligger Blender på /workspace som én fil (blender-<versjon>-lokal.tar), og pakkes ut på maskinens egen
# disk (/opt/mcty) i starten av hver leie. Første gang hentes Blender fra nettet og tar-filen lages.
# Systembibliotekene Blender trenger, legges ved i samme fil (lib-ekstra), så apt-get også slipper å gå.
# OptiX holder sine ferdig oversatte kjerner i OPTIX_CACHE_PATH, som legges på /workspace (få filer).
set -euo pipefail
VERSJON="${BLENDER_VERSJON:-5.3.1}"
ROT="${MCTY_ROT:-/workspace/mcty-gpu}"
LOKAL="${MCTY_LOKAL:-/opt/mcty}"
NAVN="blender-$VERSJON-linux-x64"
TAR="$ROT/blender-$VERSJON-lokal.tar"
B="$LOKAL/$NAVN"
mkdir -p "$ROT" "$LOKAL" "$ROT/optix-cache"
t0=$(date +%s)
echo "[oppsett] $(date -u +%FT%TZ) maskin: $(nproc) kjerner, $(free -g | awk '/^Mem/{print $2}') GB minne, lokal disk: $(df -h "$LOKAL" | awk 'NR==2{print $4}') ledig"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader || echo "[oppsett] ADVARSEL: nvidia-smi svarer ikke"

mangler() { LD_LIBRARY_PATH="$B/lib-ekstra${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" ldd "$B/blender" | awk '/not found/{print $1}' | tr '\n' ' '; }

if [ -x "$B/blender" ]; then
  echo "[oppsett] Blender ligger på den lokale disken fra før"
elif [ -s "$TAR" ]; then
  tar xf "$TAR" -C "$LOKAL"
  echo "[oppsett] Blender pakket ut fra $TAR på $(( $(date +%s) - t0 )) s"
else
  kort="${VERSJON%.*}"
  fil="/tmp/$NAVN.tar.xz"
  ok=0
  for kilde in "https://download.blender.org/release/Blender$kort/$NAVN.tar.xz" \
               "https://mirrors.ocf.berkeley.edu/blender/release/Blender$kort/$NAVN.tar.xz" \
               "https://mirror.clarkson.edu/blender/release/Blender$kort/$NAVN.tar.xz"; do
    echo "[oppsett] henter $kilde"
    if curl -fL --retry 2 --connect-timeout 20 -sS -o "$fil" "$kilde"; then ok=1; break; fi
  done
  [ "$ok" = 1 ] || { echo "[oppsett] FEIL: fikk ikke hentet Blender $VERSJON"; exit 1; }
  command -v xz >/dev/null || { apt-get update -qq && apt-get install -y -qq xz-utils; }
  tar xf "$fil" -C "$LOKAL"
  rm -f "$fil"
  echo "[oppsett] Blender hentet og pakket ut etter $(( $(date +%s) - t0 )) s"
  mkdir -p "$B/lib-ekstra"
  if [ -n "$(mangler)" ]; then
    echo "[oppsett] mangler: $(mangler)"
    for=$(mktemp); etter=$(mktemp)
    find /usr/lib/x86_64-linux-gnu /lib/x86_64-linux-gnu -maxdepth 1 \( -type f -o -type l \) 2>/dev/null | sort -u > "$for"
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y -qq --no-install-recommends libx11-6 libxi6 libxxf86vm1 libxfixes3 libxrender1 libxext6 \
      libxkbcommon0 libsm6 libice6 libgl1 libegl1 >/dev/null
    find /usr/lib/x86_64-linux-gnu /lib/x86_64-linux-gnu -maxdepth 1 \( -type f -o -type l \) 2>/dev/null | sort -u > "$etter"
    # Alt apt la til, følger med til neste leie
    comm -13 "$for" "$etter" | while read -r f; do cp -a "$f" "$B/lib-ekstra/" 2>/dev/null || true; done
    echo "[oppsett] $(ls "$B/lib-ekstra" | wc -l) bibliotekfiler lagt ved"
  fi
  tar cf "$TAR.tmp" -C "$LOKAL" "$NAVN" && mv "$TAR.tmp" "$TAR"
  echo "[oppsett] lagret $TAR ($(du -h "$TAR" | cut -f1)) til neste leie"
fi
if [ -n "$(mangler)" ]; then
  echo "[oppsett] biblioteker mangler fortsatt: $(mangler). Installerer med apt"
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  apt-get install -y -qq --no-install-recommends libx11-6 libxi6 libxxf86vm1 libxfixes3 libxrender1 libxext6 \
    libxkbcommon0 libsm6 libice6 libgl1 libegl1 >/dev/null
fi
[ -z "$(mangler)" ] || { echo "[oppsett] FEIL: biblioteker mangler fortsatt"; exit 1; }
# Startskript som setter biblioteksstien og OptiX-mellomlageret. Stien til det er det resten bruker.
cat > "$LOKAL/blender.sh" <<SLUTT
#!/usr/bin/env bash
export LD_LIBRARY_PATH="$B/lib-ekstra\${LD_LIBRARY_PATH:+:\$LD_LIBRARY_PATH}"
export OPTIX_CACHE_PATH="$ROT/optix-cache"
exec "$B/blender" "\$@"
SLUTT
chmod +x "$LOKAL/blender.sh"
echo "$LOKAL/blender.sh" > "$LOKAL/blender.sti"
"$LOKAL/blender.sh" -b --version | head -1
"$LOKAL/blender.sh" -b --factory-startup --python-expr '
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
# pyproj trengs når et kamera har egen soltid (solas retning regnes fra tomtas koordinater). Blender har
# den ikke med. Den legges i $ROT/pyekstra under /workspace, så den finnes ved neste leie også.
PYE="$ROT/pyekstra"
if [ ! -d "$PYE/pyproj" ]; then
  py=$(ls "$B"/*/python/bin/python3* 2>/dev/null | head -1)
  "$py" -m pip install --quiet --disable-pip-version-check --target "$PYE" pyproj 2>&1 | tail -n 2 || true
fi
PYTHONPATH="$PYE" "$LOKAL/blender.sh" -b --factory-startup --python-use-system-env --python-expr 'import pyproj; print("[oppsett] pyproj", pyproj.__version__)' 2>&1 \
  | grep "^\[oppsett\]" || { echo "[oppsett] FEIL: pyproj mangler. Kameraer med soltid kan ikke rendres"; exit 1; }
echo "[oppsett] ferdig på $(( $(date +%s) - t0 )) s"
echo OPPSETT_FERDIG
