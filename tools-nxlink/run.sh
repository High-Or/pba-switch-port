#!/bin/zsh
# Envia o .nro por nxlink e grava o stdout ao vivo (pty via python, funciona sem terminal).
# Antes: no Switch, R no jogo de takeover, depois Y (NetLoader). IP padrão: 10.0.0.119.
IP=${1:-10.0.0.119}
NRO=~/switch-ports/pokemon-battle-advanced/dist/PokemonBattleAdvanced/PokemonBattleAdvanced.nro
LOG=~/switch-ports/pokemon-battle-advanced/work/nxlink-$(date +%H%M%S).log
cd ~/switch-ports/tools-nxlink
echo "log: $LOG"
python3 -I - "$LOG" ./nxlink -a "$IP" -r 30 -s -p PokemonBattleAdvanced/PokemonBattleAdvanced.nro "$NRO" <<'PY'
import os, pty, sys
log = open(sys.argv[1], 'wb', buffering=0)
def read(fd):
    data = os.read(fd, 4096)
    log.write(data)
    return data
pty.spawn(sys.argv[2:], read)
PY
