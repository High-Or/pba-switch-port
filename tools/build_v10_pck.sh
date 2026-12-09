#!/bin/bash
# Reconstroi work/port-v10-mobile (v7b + apply_v10), importa e exporta work/out-v10/mobile/PokemonBattleAdvanced.pck
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
"$base/tools/rebuild_v10_tree.sh" 2>&1 | tail -8
mkdir -p "$base/work/out-v10/mobile"
godot --headless --path "$base/work/port-v10-mobile" --import > "$base/work/out-v10/import.log" 2>&1 || true
godot --headless --path "$base/work/port-v10-mobile" --export-pack "Switch pack" "$base/work/out-v10/mobile/PokemonBattleAdvanced.pck" > "$base/work/out-v10/export.log" 2>&1
echo "export rc=$? erros=$(grep -c 'ERROR' "$base/work/out-v10/export.log")"
ls -l "$base/work/out-v10/mobile/"
