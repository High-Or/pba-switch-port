#!/bin/bash
# Reconstroi work/port-v16-mobile (v15b + apply_v16), importa e exporta work/out-v16/mobile/PokemonBattleAdvanced.pck
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
"$base/tools/rebuild_v16_tree.sh" 2>&1 | tail -8
mkdir -p "$base/work/out-v16/mobile"
echo "import: $(date +%H:%M:%S)"
godot --headless --path "$base/work/port-v16-mobile" --import > "$base/work/out-v16/import.log" 2>&1 || true
echo "export: $(date +%H:%M:%S)"
godot --headless --path "$base/work/port-v16-mobile" --export-pack "Switch pack" "$base/work/out-v16/mobile/PokemonBattleAdvanced.pck" > "$base/work/out-v16/export.log" 2>&1
echo "export rc=$? erros=$(grep -c 'ERROR' "$base/work/out-v16/export.log" || true) fim: $(date +%H:%M:%S)"
ls -l "$base/work/out-v16/mobile/"
