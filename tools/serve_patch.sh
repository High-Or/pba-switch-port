#!/bin/bash
# Serve SO a pasta dedicada do patch (por padrao work/patch-serve) por HTTP, para o autoload DevPatch do jogo.
# Uso: tools/serve_patch.sh [pasta] [porta]      (porta padrao 8000; Ctrl-C encerra)
# Coloque o patch.pck dentro da pasta (tools/make_patch.py ... -o <pasta>/patch.pck). Nada fora dela e servido.
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
dir="${1:-$base/work/patch-serve}"
port="${2:-8000}"
mkdir -p "$dir"
ip="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || echo '<ip-do-mac>')"
echo "pasta servida: $dir"
echo "linha para data/dev_patch no Switch: http://$ip:$port/patch.pck"
ls -la "$dir"
exec python3 -I -m http.server "$port" --bind 0.0.0.0 --directory "$dir"
