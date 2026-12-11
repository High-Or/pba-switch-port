#!/bin/bash
# Reconstroi work/port-v18b-mobile (v18 + apply_v18b), importa e exporta work/out-v18b/mobile/PokemonBattleAdvanced.pck
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
"$base/tools/rebuild_v18b_tree.sh" 2>&1 | tail -8
mkdir -p "$base/work/out-v18b/mobile"
echo "import: $(date +%H:%M:%S)"
godot --headless --path "$base/work/port-v18b-mobile" --import > "$base/work/out-v18b/import.log" 2>&1 || true
echo "export: $(date +%H:%M:%S)"
godot --headless --path "$base/work/port-v18b-mobile" --export-pack "Switch pack" "$base/work/out-v18b/mobile/PokemonBattleAdvanced.pck" > "$base/work/out-v18b/export.log" 2>&1
echo "export rc=$? erros=$(grep -c 'ERROR' "$base/work/out-v18b/export.log" || true) fim: $(date +%H:%M:%S)"
ls -l "$base/work/out-v18b/mobile/"
