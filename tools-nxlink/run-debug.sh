#!/bin/zsh
# Envia o .nro DEBUG por nxlink, com --args configuráveis, e grava o stdout ao vivo.
# Não altera run.sh. Como no run.sh, o NetLoader grava o .nro recebido em sdmc:/switch/<DEST> (nxlink.c/netloader.c);
# em modo debug isso substitui o .nro daquela pasta no Switch. A pasta de destino precisa existir (o NetLoader não cria pastas).
# Antes: no Switch, R no jogo de takeover, depois Y (NetLoader). No Mac, abra o editor 4.7.2 e deixe
# "Debug > Keep Debug Server Open" ligado (ver docs/DEBUG-REMOTO.md).
#
# Uso: run-debug.sh [modo] [IP_DO_SWITCH]
#   modo  debug     (padrão) --remote-debug tcp://<MAC_IP>:6007 --profiling; o .pck vem da SD (pasta PokemonBattleAdvanced)
#         remotefs  --path sdmc:/switch/<pasta> --remote-fs <MAC_IP>:6010 + --remote-debug. O jogo sincroniza o projeto do
#                   Mac para um cache na SD (primeira vez: tudo; depois só o que mudou). Usa uma pasta de destino
#                   SEM .pck ao lado do .nro (crie-a na SD uma vez); um .pck vizinho pode ter prioridade [hipótese].
#         plain     sem argumentos de debug (só para comparar com o template debug)
#   IP_DO_SWITCH  padrão 10.0.0.119
# Variáveis de ambiente (todas opcionais):
#   MAC_IP        IP do Mac na rede do Switch (padrão: en0, senão en1)
#   DEBUG_PORT    porta do debugger do editor (padrão 6007)
#   FS_PORT       porta do file server do editor (padrão 6010)
#   FS_PASSWORD   senha do remote fs (só vale se definida também no editor)
#   NRO           caminho do .nro debug (padrão: dist/debug-nro/PokemonBattleAdvanced.nro)
#   DEST          caminho virtual do .nro no Switch (-p). Padrão por modo (ver abaixo)
#   EXTRA_ARGS    texto acrescentado ao final de --args (ex.: "--verbose --fixed-fps 60"). Aspas simples ou duplas agrupam.
#   ARGS          se definido, substitui TODOS os argumentos montados pelo modo
#   DRY_RUN=1     só imprime a linha do nxlink e sai
MODE=${1:-debug}
IP=${2:-10.0.0.119}
BASE=~/switch-ports/pokemon-battle-advanced
NRO=${NRO:-$BASE/dist/debug-nro/PokemonBattleAdvanced.nro}
MAC_IP=${MAC_IP:-$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null)}
DEBUG_PORT=${DEBUG_PORT:-6007}
FS_PORT=${FS_PORT:-6010}
LOG=$BASE/work/nxlink-debug-$(date +%H%M%S).log

if [[ ! -f "$NRO" ]]; then echo "erro: .nro não encontrado: $NRO" >&2; exit 1; fi
if [[ "$MODE" != plain && -z "$MAC_IP" ]]; then echo "erro: defina MAC_IP (IP do Mac na rede do Switch)" >&2; exit 1; fi

case "$MODE" in
  debug)
    DEST=${DEST:-PokemonBattleAdvanced/PokemonBattleAdvanced.nro}
    A="--remote-debug tcp://$MAC_IP:$DEBUG_PORT --profiling" ;;
  remotefs)
    DEST=${DEST:-PokemonBattleAdvanced-remotefs/PokemonBattleAdvanced.nro}
    # O cliente sincroniza o projeto para um cache em --path (padrão ".", o diretório de trabalho); a pasta tem de existir.
    A="--path sdmc:/switch/${DEST:h} --remote-fs $MAC_IP:$FS_PORT"
    [[ -n "$FS_PASSWORD" ]] && A="$A --remote-fs-password $FS_PASSWORD"
    A="$A --remote-debug tcp://$MAC_IP:$DEBUG_PORT --profiling" ;;
  plain)
    DEST=${DEST:-PokemonBattleAdvanced/PokemonBattleAdvanced.nro}
    A="" ;;
  *) echo "modo inválido: $MODE (debug|remotefs|plain)" >&2; exit 1 ;;
esac
[[ -n "${ARGS+x}" ]] && A="$ARGS"
[[ -n "$EXTRA_ARGS" ]] && A="$A $EXTRA_ARGS"

CMD=(./nxlink -a "$IP" -r 30 -s -p "$DEST")
[[ -n "$A" ]] && CMD+=(--args "$A")
CMD+=("$NRO")

echo "modo=$MODE switch=$IP mac=$MAC_IP destino=$DEST"
echo "args: ${A:-(nenhum)}"
echo "log: $LOG"
if [[ -n "$DRY_RUN" ]]; then echo "dry-run: ${CMD[*]}"; exit 0; fi

cd ~/switch-ports/tools-nxlink
python3 -I - "$LOG" "${CMD[@]}" <<'PY'
import os, pty, sys
log = open(sys.argv[1], 'wb', buffering=0)
def read(fd):
    data = os.read(fd, 4096)
    log.write(data)
    return data
pty.spawn(sys.argv[2:], read)
PY
