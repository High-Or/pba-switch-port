#!/bin/bash
# Refaz work/port-v15-mobile a partir de work/port-v14-mobile (clone APFS) e aplica apply_v15.py.
# O v14 tem de existir e ser a arvore da v14 (tools/rebuild_v14_tree.sh). O app original nunca e tocado.
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
src="$base/work/port-v14-mobile"
dst="$base/work/port-v15-mobile"
[ -d "$src" ] || { echo "falta $src (rode tools/rebuild_v14_tree.sh)"; exit 1; }
grep -q 'cut_npc_buddy_lod' "$src/scripts/creature_manager.gd" || { echo "$src nao e a arvore v14"; exit 1; }
if grep -q 'cut_party_orbs_dirty' "$src/scripts/ui/party_orbs.gd"; then echo "$src ja tem v15; rode tools/rebuild_v14_tree.sh antes"; exit 1; fi
case "$dst" in */work/port-v15-mobile) rm -rf "$dst" ;; *) echo "destino inesperado: $dst"; exit 1 ;; esac
cp -cR "$src" "$dst"
python3 -I "$base/tools/apply_v15.py" "$dst"
