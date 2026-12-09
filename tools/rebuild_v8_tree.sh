#!/bin/bash
# Refaz work/port-v8-mobile a partir de work/port-v7b-mobile (clone APFS), aplica apply_v8.py e gera
# o cache de buracos do chao. Rodar a partir da raiz do projeto de portagem. Nao toca no SD.
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
src="$base/work/port-v7b-mobile"
dst="$base/work/port-v8-mobile"
[ -d "$src" ] || { echo "falta $src"; exit 1; }
case "$dst" in */work/port-v8-mobile) rm -rf "$dst" ;; *) echo "destino inesperado: $dst"; exit 1 ;; esac
cp -cR "$src" "$dst"
python3 -I "$base/tools/apply_v8.py" "$dst"
cp "$base/tools/make_ground_holes.gd" "$dst/tmp_make_gh.gd"
godot --headless --path "$dst" -s res://tmp_make_gh.gd 2>&1 | grep -E "^\[GH\]|ERROR" || true
rm -f "$dst/tmp_make_gh.gd" "$dst/tmp_make_gh.gd.uid"
ls -la "$dst/data/ground_holes_cache.json"
