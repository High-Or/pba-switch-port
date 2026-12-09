#!/bin/bash
# Mede o overworld no Mac com o harness mac_ow10.gd (copia de medicao, HOME isolado, renderer mobile sobre Vulkan/MoltenVK).
# Uso: tools/run_ow10.sh <pasta-do-projeto> <rotulo> [args do harness...]
# Saida: /tmp/pba-v10-<rotulo>.log. Cap de saida: so as linhas [OW10] e [DBG6] relevantes.
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
proj="$1"; label="$2"; shift 2
home=/tmp/pba-v10-home
ud="$home/Library/Application Support/Godot/app_userdata/Pokémon Battle Advanced"
mkdir -p "$ud"
printf '[options]\nquality=0\nresolution=1\n' > "$ud/settings.cfg"
if [ -n "${PROF:-}" ]; then touch "$ud/prof_scripts"; else rm -f "$ud/prof_scripts"; fi
cp "$base/tools/mac_ow10.gd" "$proj/scripts/mac_ow10.gd"
timeout 600 env HOME="$home" godot --path "$proj" --rendering-driver "${DRV:-vulkan}" --rendering-method mobile --disable-vsync --max-fps 1000 ${XARGS:-} -- --macow10 --nolimit "$@" > "/tmp/pba-v10-$label.log" 2>&1 || echo "rc=$?"
grep -a '^\[OW10\]' "/tmp/pba-v10-$label.log" | cut -c1-600
