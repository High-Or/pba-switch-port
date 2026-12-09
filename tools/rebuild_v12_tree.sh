#!/bin/bash
# Refaz work/port-v12-mobile a partir de work/port-v11-mobile (clone APFS) e aplica apply_v12.py.
# O v11 tem de existir e ser a arvore da v11 (tools/rebuild_v11_tree.sh). O app original nunca e tocado.
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
src="$base/work/port-v11-mobile"
dst="$base/work/port-v12-mobile"
[ -d "$src" ] || { echo "falta $src (rode tools/rebuild_v11_tree.sh)"; exit 1; }
grep -q 'cut_cm_budget_t0' "$src/scripts/creature_manager.gd" || { echo "$src nao e a arvore v11"; exit 1; }
if grep -q 'cut_cm_once' "$src/scripts/creature_manager.gd"; then echo "$src ja tem v12; rode tools/rebuild_v11_tree.sh antes"; exit 1; fi
case "$dst" in */work/port-v12-mobile) rm -rf "$dst" ;; *) echo "destino inesperado: $dst"; exit 1 ;; esac
cp -cR "$src" "$dst"
python3 -I "$base/tools/apply_v12.py" "$dst"
