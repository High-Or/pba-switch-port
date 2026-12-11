#!/bin/bash
# Refaz work/port-v16-mobile a partir de work/port-v15b-mobile (clone APFS) e aplica apply_v16.py.
# A origem tem de ser a arvore v15b pura (tools/rebuild_v15b_tree.sh). O app original nunca e tocado.
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
src="$base/work/port-v15b-mobile"
dst="$base/work/port-v16-mobile"
[ -d "$src" ] || { echo "falta $src (rode tools/rebuild_v15b_tree.sh)"; exit 1; }
grep -q 'const VERSION: = "v15b"$' "$src/scripts/dbg_v6.gd" || { echo "$src nao e a arvore v15b; rode tools/rebuild_v15b_tree.sh antes"; exit 1; }
if grep -q '^Mac[A-Za-z0-9]*=' "$src/project.godot"; then echo "$src tem autoload de medicao; rode tools/rebuild_v15b_tree.sh antes"; exit 1; fi
case "$dst" in */work/port-v16-mobile) rm -rf "$dst" ;; *) echo "destino inesperado: $dst"; exit 1 ;; esac
cp -cR "$src" "$dst"
python3 -I "$base/tools/apply_v16.py" "$dst"
