#!/bin/bash
# Refaz work/port-v15b-mobile a partir de work/port-v15-mobile (clone APFS) e aplica apply_v15b.py.
# O v15 tem de existir e ser a arvore da v15 sem v15b (tools/rebuild_v15_tree.sh). O app original nunca e tocado.
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
src="$base/work/port-v15-mobile"
dst="$base/work/port-v15b-mobile"
[ -d "$src" ] || { echo "falta $src (rode tools/rebuild_v15_tree.sh)"; exit 1; }
grep -q 'cut_party_orbs_dirty' "$src/scripts/ui/party_orbs.gd" || { echo "$src nao e a arvore v15"; exit 1; }
grep -q 'const VERSION: = "v15"$' "$src/scripts/dbg_v6.gd" || { echo "$src ja tem v15b ou outra versao; rode tools/rebuild_v15_tree.sh antes"; exit 1; }
case "$dst" in */work/port-v15b-mobile) rm -rf "$dst" ;; *) echo "destino inesperado: $dst"; exit 1 ;; esac
cp -cR "$src" "$dst"
python3 -I "$base/tools/apply_v15b.py" "$dst"
