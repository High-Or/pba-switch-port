#!/bin/bash
# Reconstroi work/port-v15-mobile (v13 + apply_v15), importa e exporta work/out-v15/mobile/PokemonBattleAdvanced.pck
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
"$base/tools/rebuild_v15_tree.sh" 2>&1 | tail -8
mkdir -p "$base/work/out-v15/mobile"
echo "import: $(date +%H:%M:%S)"
godot --headless --path "$base/work/port-v15-mobile" --import > "$base/work/out-v15/import.log" 2>&1 || true
echo "export: $(date +%H:%M:%S)"
godot --headless --path "$base/work/port-v15-mobile" --export-pack "Switch pack" "$base/work/out-v15/mobile/PokemonBattleAdvanced.pck" > "$base/work/out-v15/export.log" 2>&1
echo "export rc=$? erros=$(grep -c 'ERROR' "$base/work/out-v15/export.log" || true) fim: $(date +%H:%M:%S)"
ls -l "$base/work/out-v15/mobile/"
