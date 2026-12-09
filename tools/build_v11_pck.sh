#!/bin/bash
# Reconstroi work/port-v11-mobile (v10 + apply_v11), importa e exporta work/out-v11/mobile/PokemonBattleAdvanced.pck
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
"$base/tools/rebuild_v11_tree.sh" 2>&1 | tail -8
mkdir -p "$base/work/out-v11/mobile"
godot --headless --path "$base/work/port-v11-mobile" --import > "$base/work/out-v11/import.log" 2>&1 || true
godot --headless --path "$base/work/port-v11-mobile" --export-pack "Switch pack" "$base/work/out-v11/mobile/PokemonBattleAdvanced.pck" > "$base/work/out-v11/export.log" 2>&1
echo "export rc=$? erros=$(grep -c 'ERROR' "$base/work/out-v11/export.log")"
ls -l "$base/work/out-v11/mobile/"
