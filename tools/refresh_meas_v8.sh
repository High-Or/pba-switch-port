#!/bin/bash
# Refaz work/meas-v8/after a partir de work/port-v8-mobile (clone APFS) e instala os harnesses de medicao.
# before = v7b + harnesses (so cria se faltar). Nenhuma das duas e pasta de entrega.
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
m="$base/work/meas-v8"
mkdir -p "$m"
case "$m/after" in */work/meas-v8/after) rm -rf "$m/after" ;; *) exit 1 ;; esac
cp -cR "$base/work/port-v8-mobile" "$m/after"
if [ ! -d "$m/before" ]; then
  cp -cR "$base/work/port-v7b-mobile" "$m/before"
fi
for h in "mac_boot.gd MacBoot" "test_input.gd TestInput" "test_glyphs.gd TestGlyphs" "check_scripts.gd CheckScripts" "mac_soak.gd MacSoak" "mac_cost.gd MacCost" "test_patch.gd TestPatch"; do
  set -- $h
  [ -f "$base/tools/$1" ] || continue
  for v in after before; do
    python3 -I "$base/tools/mac_harness_install.py" "$m/$v" "$base/tools/$1" "$2" > /dev/null 2>&1 || true
    cp "$base/tools/$1" "$m/$v/scripts/$1"
  done
done
echo "meas-v8 pronto"
