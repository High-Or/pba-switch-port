#!/bin/bash
# Refaz work/port-v13-mobile a partir de work/port-v12-mobile (clone APFS) e aplica apply_v13.py.
# O v12 tem de existir e ser a arvore da v12 (tools/rebuild_v12_tree.sh). O app original nunca e tocado.
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
src="$base/work/port-v12-mobile"
dst="$base/work/port-v13-mobile"
[ -d "$src" ] || { echo "falta $src (rode tools/rebuild_v12_tree.sh)"; exit 1; }
grep -q 'cut_cm_once' "$src/scripts/creature_manager.gd" || { echo "$src nao e a arvore v12"; exit 1; }
if grep -q 'cut_cm_fastgate' "$src/scripts/creature_manager.gd"; then echo "$src ja tem v13; rode tools/rebuild_v12_tree.sh antes"; exit 1; fi
case "$dst" in */work/port-v13-mobile) rm -rf "$dst" ;; *) echo "destino inesperado: $dst"; exit 1 ;; esac
cp -cR "$src" "$dst"
python3 -I "$base/tools/apply_v13.py" "$dst"
