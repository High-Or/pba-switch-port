#!/bin/bash
# Mede o custo do profiler no desktop: v7b (before), v8 com profiler desligado, v8 com data/prof_scripts. 3 rodadas cada.
# Usa as copias de medicao em work/meas-v8 (refresh_meas_v8.sh). Saida: /tmp/pba/cost_<variante>_<n>.log
base="$(cd "$(dirname "$0")/.." && pwd)"
ud="$HOME/Library/Application Support/Godot/app_userdata/Pokémon Battle Advanced"
rm -f "$ud/prof_scripts"
for mode in "$@"; do
  for i in 1 2 3; do
    case "$mode" in
      before) d=before; : > /dev/null ;;
      off) d=after ;;
      on) d=after; touch "$ud/prof_scripts" ;;
    esac
    timeout 240 godot --path "$base/work/meas-v8/$d" --disable-vsync --max-fps 1000 -- --maccost --frames=1500 ${EXTRA:-} > "/tmp/pba/cost_${mode}_$i.log" 2>&1
    rm -f "$ud/prof_scripts"
    grep -h '\[COST\]' "/tmp/pba/cost_${mode}_$i.log" | sed "s/^/$mode $i /"
  done
done
echo matrix-done
