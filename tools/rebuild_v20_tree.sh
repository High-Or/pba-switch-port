#!/bin/bash
# Refaz work/port-v20-mobile a partir de work/recovered-090 (arvore recuperada do .pck 0.9.0, clone APFS)
# e reaplica a cadeia v1..v18b, depois apply_v19.py e apply_v20.py.
# Para cada passo usa tools/apply_<passo>_v19.py se existir (versao adaptada a 0.9.0); senao o script original.
# Uso: tools/rebuild_v19_tree.sh [--until=<passo>]   (ex.: --until=v8 para parar depois da v8)
# O app e o .pck originais nunca sao tocados. Nao importa nem exporta (ver build_v20_pck.sh).
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
src="$base/work/recovered-090"
dst="$base/work/port-v20-mobile"
until=""
for a in "$@"; do case "$a" in --until=*) until="${a#--until=}" ;; *) echo "argumento desconhecido: $a"; exit 1 ;; esac; done
[ -d "$src" ] || { echo "falta $src (recupere work/src-090/PokemonBattleAdvanced.pck, ver docs/OPT-V19.md)"; exit 1; }
case "$dst" in */work/port-v20-mobile) rm -rf "$dst" ;; *) echo "destino inesperado: $dst"; exit 1 ;; esac
cp -cR "$src" "$dst"
python3 -I "$base/tools/apply_v19_base.py" "$dst" | tail -2
steps="changes v2 v3 v4 v5 v6 v61 v7 v7b v8 v9 v10 v11 v12 v13 v14 v15 v15b v16 v17 v17b v18 v18b v19 v20"
for s in $steps; do
  if [ "$s" = "v19" ]; then f="$base/tools/apply_v19.py"
  elif [ "$s" = "v20" ]; then f="$base/tools/apply_v20.py"
  elif [ -f "$base/tools/apply_${s}_v19.py" ]; then f="$base/tools/apply_${s}_v19.py"
  else f="$base/tools/apply_${s}.py"; fi
  out="$(python3 -I "$f" "$dst" 2>&1)" || { echo "$out" | tail -6; echo "FALHOU no passo $s ($(basename "$f"))"; exit 1; }
  echo "passo $s ok ($(basename "$f"))"
  if [ "$s" = "v8" ]; then
    # como rebuild_v8_tree.sh: gera o cache de buracos do chao
    cp "$base/tools/make_ground_holes.gd" "$dst/tmp_make_gh.gd"
    godot --headless --path "$dst" -s res://tmp_make_gh.gd 2>&1 | grep -E "^\[GH\]|SCRIPT ERROR" | tail -3 || true
    rm -f "$dst/tmp_make_gh.gd" "$dst/tmp_make_gh.gd.uid"
    [ -f "$dst/data/ground_holes_cache.json" ] || { echo "FALHOU: sem data/ground_holes_cache.json"; exit 1; }
  fi
  [ "$s" = "$until" ] && { echo "parado depois de $s"; exit 0; }
done
echo "arvore v20 pronta: $dst"
