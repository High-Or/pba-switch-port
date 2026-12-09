#!/bin/bash
# Refaz work/port-v11-mobile a partir de work/port-v10-mobile (clone APFS) e aplica apply_v11.py.
# O v10 tem de existir e ser a arvore da v10 (tools/rebuild_v10_tree.sh). O app original nunca e tocado.
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
src="$base/work/port-v10-mobile"
dst="$base/work/port-v11-mobile"
[ -d "$src" ] || { echo "falta $src (rode tools/rebuild_v10_tree.sh)"; exit 1; }
grep -q 'cut_cm_budget' "$src/scripts/creature_manager.gd" || { echo "$src nao e a arvore v10"; exit 1; }
if grep -q 'cut_cm_budget_t0' "$src/scripts/creature_manager.gd"; then echo "$src ja tem v11; rode tools/rebuild_v10_tree.sh antes"; exit 1; fi
case "$dst" in */work/port-v11-mobile) rm -rf "$dst" ;; *) echo "destino inesperado: $dst"; exit 1 ;; esac
cp -cR "$src" "$dst"
python3 -I "$base/tools/apply_v11.py" "$dst"
