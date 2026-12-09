#!/bin/zsh
# Mede no Mac o custo de cada profiler do Godot (4.7.2), com o addon profiler_export no editor.
# Projeto de teste: work/profiler-test-proj (1500 Sprite2D com script). Editor isolado (HOME proprio, porta 6107).
#  Modo H (headless, sem vsync, sem render): ms por quadro = custo de debugger, monitores, servers/scripts.
#  Modo J (janela): CPU do processo por quadro (ps, janela de 16 quadros-amostra) = inclui render e o profiler visual.
# Uso: tools/profiler_cost_matrix.sh   (saida: work/profiler-cost-matrix.txt)
W=~/switch-ports/pokemon-battle-advanced/work
T=$W/profiler-test-proj
H=$W/profiler-test-home
OUT=$W/profiler-cost-matrix.txt
: > $OUT
cpu_s() { ps -o cputime= -p $1 | awk -F'[:]' '{ if (NF==3) print $1*3600+$2*60+$3; else print $1*60+$2 }'; }
run_case() {  # modo(H|J) nome enable native remote(1/0)
  local mode=$1 name=$2 enable=$3 native=$4 remote=$5
  for p in $(lsof -nP -iTCP:6107 -sTCP:LISTEN -t); do kill $p; done; sleep 2
  rm -rf $W/profiler-cost-out
  if [[ $remote == 1 ]]; then
    (cd $T && env HOME=$H PROFILER_EXPORT_DIR=$W/profiler-cost-out PROFILER_EXPORT_ENABLE=$enable PROFILER_EXPORT_NATIVE=$native nohup godot --headless --editor --path . > $W/profiler-cost-editor.log 2>&1 &)
    sleep 8
  fi
  local args=(--path .)
  [[ $mode == H ]] && args+=(--headless)
  [[ $remote == 1 ]] && args+=(--remote-debug tcp://127.0.0.1:6107)
  : > $W/profiler-cost-game.log
  (cd $T && env HOME=$H RUN_MS=40000 nohup godot $args > $W/profiler-cost-game.log 2>&1 &)
  local pid=""; local tries=0
  while [[ -z $pid && $tries -lt 20 ]]; do sleep 1; tries=$((tries+1)); pid=$(pgrep -f "godot.*profiler-cost|Godot.*--path \. " | head -1); done
  pid=$(lsof -t $W/profiler-cost-game.log | head -1)
  while [[ $(grep -c FPS_SAMPLE $W/profiler-cost-game.log) -lt 6 ]]; do sleep 0.5; done
  local c1=$(cpu_s $pid); local f1=$(grep FPS_SAMPLE $W/profiler-cost-game.log | tail -1 | sed 's/.*frames=//')
  while [[ $(grep -c FPS_SAMPLE $W/profiler-cost-game.log) -lt 26 ]]; do sleep 0.5; done
  local c2=$(cpu_s $pid); local f2=$(grep FPS_SAMPLE $W/profiler-cost-game.log | tail -1 | sed 's/.*frames=//')
  kill $pid 2>/dev/null
  local msf=$(grep FPS_SAMPLE $W/profiler-cost-game.log | sed -n '7,26p' | sed 's/.* ms=\([0-9.]*\) .*/\1/' | awk '{s+=$1;n++} END{printf "%.3f", s/n}')
  echo "$mode $name | ms_parede_por_quadro=$msf | cpu_ms_por_quadro=$(awk -v a=$c1 -v b=$c2 -v x=$f1 -v y=$f2 'BEGIN{printf "%.3f", (b-a)*1000/(y-x)}') | quadros=$((f2-f1))" | tee -a $OUT
}
run_case H "A sem debugger"                  none 0 0
run_case H "B debugger so monitores"         none 0 1
run_case H "C + servers/scripts (256 func)"  servers 0 1
run_case H "F + servers com nativas"         servers 1 1
run_case H "A2 sem debugger (repeticao)"     none 0 0
run_case J "A sem debugger"                  none 0 0
run_case J "B debugger so monitores"         none 0 1
run_case J "D + visual"                      visual 0 1
run_case J "C + servers/scripts"             servers 0 1
run_case J "E servers + visual"              servers,visual 0 1
run_case J "A2 sem debugger (repeticao)"     none 0 0
for p in $(lsof -nP -iTCP:6107 -sTCP:LISTEN -t); do kill $p; done
