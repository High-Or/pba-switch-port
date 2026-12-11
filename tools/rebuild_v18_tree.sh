#!/bin/bash
# Refaz work/port-v18-mobile a partir de work/port-v17b-mobile (clone APFS) e aplica apply_v18.py.
# A origem tem de ser a arvore v17b pura (tools/rebuild_v17b_tree.sh). O app original nunca e tocado.
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
src="$base/work/port-v17b-mobile"
dst="$base/work/port-v18-mobile"
[ -d "$src" ] || { echo "falta $src (rode tools/rebuild_v17b_tree.sh)"; exit 1; }
grep -q 'const VERSION: = "v17b"$' "$src/scripts/dbg_v6.gd" || { echo "$src nao e a arvore v17b; rode tools/rebuild_v17b_tree.sh antes"; exit 1; }
if grep -q '^Mac[A-Za-z0-9]*=' "$src/project.godot"; then echo "$src tem autoload de medicao; rode tools/rebuild_v17b_tree.sh antes"; exit 1; fi
case "$dst" in */work/port-v18-mobile) rm -rf "$dst" ;; *) echo "destino inesperado: $dst"; exit 1 ;; esac
cp -cR "$src" "$dst"
python3 -I "$base/tools/apply_v18.py" "$dst"
