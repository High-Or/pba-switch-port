# .nro release e debug-nro4: medir o template release contra o debug, com leitura de clock (2026-12-11)

Uso pessoal. As seções 1 a 7 foram verificadas no Mac e no volume de build `pba-work`, antes do teste no console. A medição no Switch está na seção 8.

## 1. Arquivos

| Pasta | Template | Tamanho | sha256 |
| --- | --- | --- | --- |
| `dist/release-nro/` | `template_release` | 91 708 696 B | `8d0b2cf12c4985981b8f4ded1bce7bddeb249c4387fa6cbf396940ed71e275a6` |
| `dist/debug-nro4/` | `template_debug` | 87 715 096 B | `0745e50e573c5d4c1445683378878b89ac0c579550401520280e6cad63f76f75` |
| `dist/debug-nro3/` (referência, intacto) | `template_debug` | 87 715 096 B | `c9bfbea9aee68f9784e72b725c98ec44273ce135654d2ea0168523ab46cde926` |

O `.pck` é o mesmo para os dois: `dist/v20-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`.

## 2. Como foram gerados

1. Base: a mesma árvore do debug-nro3 no volume `pba-work`. bavvtm `30230a1`, Godot `4.7.2-stable` (`ed1daf0`, sem alterações locais no motor) e mesa-switch `0ff52079`. O overlay da plataforma inclui as correções já existentes: `NetSocketSwitch` (rede), `[SWNET]` no boot, `perf_log_switch` (`--perf-log`) e a leitura de `args.txt`. O release e o debug-nro4 compartilham esse overlay.
2. Alteração nova, nos dois templates: `platform-overlay/clock_log_switch.{h,cpp}`, uma linha no `SCsub` e quatro em `os_switch.cpp` (include, `init` no começo de `OS_Switch::run`, `poll` a cada quadro e `shutdown`). O diff completo está em `work/release-nro/clock-log.diff`. O overlay anterior está em `work/release-nro/overlay-before/` e em `/work/platform-overlay.pre-clock` no volume.
3. Compilação: `work/release-nro/build-both.sh`, que no volume corresponde a `/work/build-clk.sh`. O script usa os mesmos argumentos de SCons de `build_godot` em `build.sh` (`platform=switch arch=arm64 vulkan=yes opengl3=yes audren=yes use_lto=no`). O debug usa `debug_symbols=yes` e o release `debug_symbols=no`. Depois vêm `aarch64-none-elf-strip --strip-all` e `elf2nro` com `--icon`, `--nacp` e `--romfsdir` de `/work/nro-assets`. Essas são as mesmas entradas do debug-nro3. O log está em `work/release-nro/build-both.log`.
4. O build foi incremental. Os objetos do release de 1/12 e os do debug de 8/12 já estavam no volume. O debug recompilou 2 arquivos (31 s de SCons). O release recompilou 4 arquivos (10 s): `os_switch`, `net_socket_switch`, `perf_log_switch` e `clock_log_switch`. Nenhum arquivo do motor mudou.

## 3. O que difere entre release e debug

Os dois `.nro` vêm da mesma árvore, do mesmo overlay e dos mesmos NACP, ícone e romfs. As diferenças vêm do `target` e foram lidas nos comandos de compilação (`verbose=yes`):

- **Otimização.** No debug a linha de compilação é `-O2 -g3 ... -O2 -gdwarf-4 -g2 -DDEBUG_ENABLED`. No release é `-Os ... -O3`. O `detect.py` do bavvtm põe `-Os` no início, e o `SConstruct` do Godot acrescenta depois `$OPTIMIZELEVEL`, que no release vale `-O3` (`optimize=auto` → `speed`). O GCC usa o último `-O`, então o release sai em `-O3`. Por isso o release é maior (~4 MB).
- **`DEBUG_ENABLED`.** Só o debug tem essa flag. O release não tem remote debug (`--remote-debug` e `--remote-fs` ficam dentro de `#if defined(DEBUG_ENABLED) || defined(TOOLS_ENABLED)` em `main.cpp`). Também não tem profiler nem checagens de depuração do motor (`ERR_FAIL` extras, contagem de memória).
- **Logs `[BOOT]`.** O macro `TRACE` só existe com `DEBUG_ENABLED` ou `ENABLE_NXLINK`, então o release não imprime `[BOOT] ... Before Main::setup` nem `First frame rendered!`. As linhas `[SWNET]`, `[SWCLK]` e `CPU-Boost` usam `printf`/`fprintf` diretos e aparecem nos dois.
- **Colunas do CSV de `--perf-log` no release.** `mem_static_b` e `mem_static_max_b` saem 0 (`Memory::get_mem_usage` devolve 0 sem `DEBUG_ENABLED`, `core/os/memory.cpp`). `orphan_nodes` também sai 0 (`Performance::_get_orphan_node_count`, `main/performance.cpp`). As demais colunas usam o mesmo código nos dois templates.

## 4. Argumentos e stdout no release

- **stdout pelo nxlink.** `godot_switch.cpp` chama `socketInitializeDefault()` e `nxlinkStdio()` em `main()` sem `#if`, nos dois templates. Sem nxlink, a saída vai para `logs.txt` ao lado do `.nro`. Nenhuma parte disso depende do editor.
- **Argumentos.** `nx::build_setup_args` junta os argv do nxlink (`--args`) e o `args.txt` sem `#if`. No `Main::setup`, um argumento que o motor não reconhece cai em `main_args`, e o que vem depois de `--` cai em `user_args`. O código é o mesmo no release. Portanto `--perf-log`, `--cut=...` e `--no-cut=...` chegam a `OS.get_cmdline_args()` e `OS.get_cmdline_user_args()`. O `--perf-log` é lido em C++ (`PerfLogSwitch::init`), e esse código não tem guarda de debug. Os cortes são lidos pelo GDScript do `.pck`.
- **Como rodar o release.** Use o modo `plain` do script, que não manda `--remote-debug`. No release esse argumento é aceito, mas não faz nada:
  `env NRO=dist/release-nro/PokemonBattleAdvanced.nro EXTRA_ARGS="--perf-log" tools-nxlink/run-debug.sh plain`
  O debug-nro4 roda igual ao debug-nro3: `NRO=.../dist/debug-nro4/PokemonBattleAdvanced.nro ... run-debug.sh debug`. Para uma comparação justa, rode o debug-nro4 também em `plain` com `--perf-log`, porque o profiler ligado tem custo próprio. Como antes, o NetLoader grava o `.nro` recebido na pasta de destino da SD.

## 5. Linha de clocks `[SWCLK]`

Exemplo do formato (o `snprintf` compilou, mas a linha nunca rodou):
`[SWCLK] boot t=0.0s cpu=1785.0MHz gpu=768.0MHz emc=1600.0MHz modo=portatil perf_mode=0 api=clkrst rc=0x0/0x0/0x0`

- Momentos: `boot` no início de `OS_Switch::run`, depois de `Main::start`. Nesse ponto o `CPU-Boost (FastLoad)` do boot já voltou a `Normal`, então o valor lido é o clock de jogo. Depois vem `periodico` a cada 10 s (comparação do `armGetSystemTick` por quadro) e `fim` na saída.
- API (headers da libnx 4.12.0 do container): no firmware 8.0.0 ou mais novo, `clkrstInitialize`, `clkrstOpenSession(PcvModuleId_CpuBus | _GPU | _EMC, 3)` e `clkrstGetClockRate`. O header diz que `pcvGetClockRate` só vale até 7.0.1. Nos firmwares mais antigos o código usa `pcvInitialize` e `pcvGetClockRate(PcvModule_*)`, escolhidos por `hosversionAtLeast(8,0,0)`. Modo: `appletGetOperationMode()` (`Console` = dock, `Handheld` = portátil). `perf_mode` vem de `appletGetPerformanceMode()` (0 = normal, 1 = boost/dock).
- Custo: uma comparação de inteiros por quadro e, a cada 10 s, três chamadas IPC e um `fprintf` na thread principal.
- Falhas: se a inicialização ou a abertura de uma sessão falhar, sai uma linha `[SWCLK] ... falhou: 0x<rc>`. Uma leitura que falha sai como `0.0MHz` com o `rc` correspondente.

## 6. Verificado sem console

- [FATO] Cabeçalho `NRO0` e `ASET` nos dois arquivos. Os sha256 das seções ícone (`a1c0a008fec9…`), NACP (`85f2d3124de5…`, título "Pokemon Battle Advanced", versão 0.6.2a) e romfs (`b6a7d9a60e31…`) são iguais nos dois `.nro`, no debug-nro3 e no release de 1/12.
- [FATO] Strings no binário (contagem). Release: `[SWCLK]` 3, `[SWNET]` 2, `perf-log` 3, `clkrst` 3, `[BOOT]` 0. debug-nro4: as mesmas, com `[BOOT]` 4. debug-nro3: `[SWCLK]` 0. O `.nro` de 1/12 (`dist/PokemonBattleAdvanced/`) tem `[SWNET]` 0 e `perf-log` 0, ou seja, não tem as correções de rede nem o `--perf-log`. Não use esse arquivo para a medição.
- [FATO] Os ELF estão stripados: sem `.symtab` e sem `.debug_*` (`readelf -S`), e `nm` responde "no symbols".
- [FATO] O cabeçalho do `.pck` v20 é `GDPC`, formato 4, versão 4.7.2, flags 2 (`PACK_REL_FILEBASE`). Em `core/io/file_access_pack.cpp:295-296` (4.7.2), o motor aceita os formatos 2, 3 e 4 e recusa só versões mais novas que 4.7. Esse código é o mesmo nos dois templates.

## 7. O que só o console confirma

1. Que o release inicia com o `.pck` v20 e que os cortes (`--cut=`, `--no-cut=`) têm o mesmo efeito que no debug.
2. Que `clkrstInitialize` e `clkrstOpenSession` funcionam para um homebrew carregado pelo hbloader no firmware atual. O valor real das três frequências, e se ele bate com o sys-clk a 1785 MHz (portátil e dock).
3. O formato real da linha `[SWCLK]` e o custo dela, que deve ser imperceptível.
4. A diferença de desempenho entre release e debug no `perf-*.csv` (`dt_ms`, `iter_avg_ms`). No release, `mem_static_*` e `orphan_nodes` saem 0.

## 8. Medição no console (jogo 0.9.0, `.pck` v20)

- [FATO] Mapa: cerca de 21 fps no release (mediana de 46 ms por quadro) contra cerca de 13 fps no debug (mediana de 76 ms).
- [FATO] Boot até o mapa, na segunda partida: 30,8 s no release contra 37,8 s no debug. A primeira partida depois da troca de conteúdo recompila shaders no prewarm (`docs/OPT-V20.md`).
- [FATO] Release: entrada num interior de 1,6 a 2,7 s e saída de 1,75 a 2,0 s.
- Pendente: a rodada com a CPU a 1785 MHz pelo sys-clk. O clock ainda não foi aplicado; a linha `[SWCLK]` mostra o valor real.
