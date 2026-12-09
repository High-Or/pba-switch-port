#!/bin/bash
# Refaz work/port-v10-mobile a partir de work/port-v9-mobile (clone APFS) e aplica apply_v10.py.
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
src="$base/work/port-v9-mobile"
dst="$base/work/port-v10-mobile"
[ -d "$src" ] || { echo "falta $src"; exit 1; }
case "$dst" in */work/port-v10-mobile) rm -rf "$dst" ;; *) echo "destino inesperado: $dst"; exit 1 ;; esac
cp -cR "$src" "$dst"
python3 -I "$base/tools/apply_v10.py" "$dst"
