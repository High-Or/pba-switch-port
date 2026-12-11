#!/bin/bash
# Refaz work/port-v14-mobile a partir de work/port-v13-mobile (clone APFS) e aplica apply_v14.py.
# O v13 tem de existir e ser a arvore da v13 (tools/rebuild_v13_tree.sh). O app original nunca e tocado.
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
src="$base/work/port-v13-mobile"
dst="$base/work/port-v14-mobile"
[ -d "$src" ] || { echo "falta $src (rode tools/rebuild_v13_tree.sh)"; exit 1; }
grep -q 'cut_cm_fastgate' "$src/scripts/creature_manager.gd" || { echo "$src nao e a arvore v13"; exit 1; }
if grep -q 'cut_npc_buddy_lod' "$src/scripts/creature_manager.gd"; then echo "$src ja tem v14; rode tools/rebuild_v13_tree.sh antes"; exit 1; fi
case "$dst" in */work/port-v14-mobile) rm -rf "$dst" ;; *) echo "destino inesperado: $dst"; exit 1 ;; esac
cp -cR "$src" "$dst"
python3 -I "$base/tools/apply_v14.py" "$dst"
