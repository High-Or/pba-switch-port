#!/bin/bash
# Refaz work/port-v9-mobile a partir de work/port-v8-mobile (clone APFS) e aplica apply_v9.py.
# Rodar a partir da raiz do projeto de portagem. Nao toca no SD. Nao importa nem exporta (ver build_v9_pck.sh).
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
src="$base/work/port-v8-mobile"
dst="$base/work/port-v9-mobile"
[ -d "$src" ] || { echo "falta $src"; exit 1; }
case "$dst" in */work/port-v9-mobile) rm -rf "$dst" ;; *) echo "destino inesperado: $dst"; exit 1 ;; esac
cp -cR "$src" "$dst"
python3 -I "$base/tools/apply_v9.py" "$dst"
