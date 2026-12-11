#!/bin/bash
# Reconstroi work/port-v15b-mobile (v15 + apply_v15b), importa e exporta work/out-v15b/mobile/PokemonBattleAdvanced.pck
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
"$base/tools/rebuild_v15b_tree.sh" 2>&1 | tail -8
mkdir -p "$base/work/out-v15b/mobile"
echo "import: $(date +%H:%M:%S)"
godot --headless --path "$base/work/port-v15b-mobile" --import > "$base/work/out-v15b/import.log" 2>&1 || true
echo "export: $(date +%H:%M:%S)"
godot --headless --path "$base/work/port-v15b-mobile" --export-pack "Switch pack" "$base/work/out-v15b/mobile/PokemonBattleAdvanced.pck" > "$base/work/out-v15b/export.log" 2>&1
echo "export rc=$? erros=$(grep -c 'ERROR' "$base/work/out-v15b/export.log" || true) fim: $(date +%H:%M:%S)"
ls -l "$base/work/out-v15b/mobile/"
