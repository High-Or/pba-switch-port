# OPT-V20: FPS do mapa e quadros longos da abertura (jogo 0.9.0)

Base: árvore v19 (`tools/rebuild_v19_tree.sh`) mais `tools/apply_v20.py`. Scripts: `tools/rebuild_v20_tree.sh`, `tools/build_v20_pck.sh`. Árvore: `work/port-v20-mobile`.
Saída: `dist/v20-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 766 190 648 bytes, sha256 `113947c9c44580b8282feeda09ea2d534e4c6777d7cc3083f28fff6bb19790b9`.
Status: **pendente de teste no console.** Validado só no Mac, com o binário de release 4.7.1 do jogo 0.9.0.
No console (depois): os dois quadros de cerca de 10 s do prewarm não se repetem na segunda partida. Medidas do `.nro` de release com este `.pck` em `docs/RELEASE-NRO.md`, seção 8.

## 1. Diagnóstico da rodada v19 no console

Fonte: o log da primeira partida da v19 (11/12) e a rodada do profiler (`servers.csv`, `script_funcs.csv`, `visual.csv`) com o `.nro` de depuração (`dist/debug-nro3`). No `visual.csv`, o render do quadro N aparece na linha N+1.

### 1.1 Os dois quadros de cerca de 10 s

- [FATO] Os dois quadros (quadro 49 com 9 890 ms e quadro 72 com 9 856 ms) caem dentro do zoo de shaders do prewarm: `prewarm start` em t=82 913 ms e `prewarm shader zoo done` em t=121 721 ms, ou seja, o zoo levou 38,8 s.
- [FATO] O script gastou de 25 a 37 ms nesses quadros. O resto está no render do quadro seguinte: cerca de 3 940 ms em "Prepare Render Frame" e cerca de 5 900 ms em "Render Opaque", no CPU. Isso é compilação de shader e de pipeline no render.
- [FATO] Pela ordem da lista `SHADERS` do prewarm, os dois quadros correspondem a `rock_top` (shader novo na 0.9.0) e a `prop_stylize` (4 linhas mudaram desde a 0.6.2). Os shaders que não mudaram levaram no máximo 0,4 s cada.
- [FATO] Em 24 partidas anteriores no console, o zoo levou de 9,6 a 12,8 s. Esta foi a primeira partida com o conteúdo 0.9.0.
- [HIPÓTESE, forte] É uma falta no cache de shaders (`data/shader_cache` e `data/vulkan` no SD) depois da troca de conteúdo. O custo cai só na primeira partida, e a segunda deve voltar aos 10 a 13 s de antes. A v20 não muda nenhum shader, então o cache gravado pela v19 continua válido. Não foi verificado no console: a v20 grava `[DBG9] zoo_lento` e `[DBG9] cache` para isso.
- [FATO] A v18 não teve quadros de mais de 3 s no zoo. Os quadros de 2,5 a 3 s (t=99 402 e t=117 901) aparecem nas duas versões.

### 1.2 O quadro "de batalha" de 3,5 s

- [FATO] O quadro de t=190 677 ms (3 298 ms) não é da batalha. Ele é `zone_streamer._add_zone` mais `world_builder.build` durante a carga do overworld (`change_scene` em t=183 559, `cena_ms` 29 989). O de t=205 179 também é `_add_zone` (2 016 ms), e o de t=185 478 é o `_ready` de `weather` e `ground_holes`.
- [FATO] Na entrada real da batalha (`[battle] start vs Spearow`, `warm ... total=2679 ms lazy=true`): um quadro de 710 ms (`start_battle` 574 ms, `battle_arena.plan` 357 ms), um de 638 ms (20 ms de script) e um de 1 284 ms (115 ms de script, cerca de 7 ms de CPU de render e 77 ms de GPU). A causa desse último está fora do script e do render medidos. A linha `[DBG9] longo` grava os pipelines compilados naquele quadro para fechar isso.

### 1.3 Criaturas: por que parecem custar o dobro da v18

- [FATO] O custo por chamada não mudou. No mapa, a v18 mediu 5,2 ms por tick de `creature_manager` e 2,16 ms por chamada de `_physics_body`; a v19 mediu 6,4 ms por tick e 2,15 ms por chamada, com 14 a 15 simulações por tick nas duas.
- [FATO] A média geral de 3,2 ms contra 1,4 ms vem da composição da rodada: a v18 passou cerca de 40 s no mapa e a v19 cerca de 100 s.
- [FATO] Os quadros do mapa já eram lentos na v18: entre 120 e 150 s, 9,8 quadros por segundo e mediana de 117 ms.

### 1.4 Para onde vai o quadro do mapa (v19, janela de 150 a 240 s, 949 quadros)

- [FATO] Mediana do quadro: 63,8 ms. Mediana de `process`: 44 ms, que inclui o desenho. Física: 12 ms. Script: 35 ms por quadro, em média. GPU (Render Opaque mais Transparent): mediana de 18 ms e média de 27 ms.
- [FATO] Script por quadro: `creature_manager` 10,4 ms, `player._advance` 2,7 ms, `spawn_zone` 2,4 ms, `wild_nameplate` 1,7 ms. Picos: `weather._update_coverage` 36 ms a cada cerca de 2,2 s (igual à v18b); `dbg_tick._log` 14 ms por chamada (82 chamadas, quase todas `[DBG6] input type=`, cada uma com `flush` no SD); o `_ready` de `wild_mark` cerca de 30 ms por balão (25 chamadas, `load` síncrono do PNG).
- [FATO] `gdscript/always_track_call_stacks=true` (novo na 0.9.0) não liga nada. O motor lê `debug/settings/gdscript/always_track_call_stacks` (fonte do 4.7.2, `modules/gdscript/gdscript.cpp`). O `project.godot` do jogo grava `gdscript/always_track_call_stacks` na seção `[debug]`, ou seja, `debug/gdscript/...`. Conferido com `ProjectSettings` no projeto: a chave real vale `false`. O `.nro` de depuração rastreia a pilha sempre; o de release não. Não precisa de corte.

## 2. Mudanças (`tools/apply_v20.py`)

Cada corte é ligado por padrão no Switch (ou com o arquivo `data/switch_cuts`) e desliga com `--no-cut=<chave>` ou com o arquivo `data/no_<chave>`.

| Chave | Arquivo | O que faz | Motivo |
| --- | --- | --- | --- |
| `cut_cm_once0` | `creature_manager.gd` | No segundo tick de física do mesmo quadro de render, também pula as criaturas de tier 0 (perto do jogador ou presas a um modo como FOLLOW). O delta fica no `_accum` e entra no tick seguinte, como já faz `cut_cm_once` com os tiers 1 a 3. Só vale com `cut_cm_once` ligado | Com física de 30 Hz e 10 a 15 quadros por segundo, quase todo quadro tem dois ticks. Entre os dois nada é desenhado, então o segundo passo do tier 0 não aparece na tela |
| `cut_log_lazy` | `dbg_tick.gd` | Linhas `[DBG6] input type=` vão para o log do SD sem `flush`; a próxima linha comum faz o `flush` de todas. Conta as linhas e o tempo de `flush` | Cada `flush` no SD custou cerca de 14 ms no meio do mapa |
| `cut_wild_mark_tex` | `wild_mark.gd` | Guarda a textura de cada efeito do balão num cache estático; o `load` do PNG acontece uma vez por efeito | Cerca de 30 ms por balão no console |
| `dbg9` | `dbg9.gd` (autoload novo), `prewarm.gd` | Linhas `[DBG9]`, descritas abaixo. Desligado, o nó fica sem `_process` | Diagnóstico da próxima rodada |

Linhas `[DBG9]` (no `dbg_v3.log` do SD, pelo `DbgTick._log`):
- `boot`: versão, estado dos cortes novos, valor real de `always_track_call_stacks` e física em Hz.
- `cache inicio` e `cache fim_prewarm`: pastas e arquivos de `shader_cache`, arquivos e tamanhos de `vulkan`.
- `zoo_lento i=<n> shader=<arquivo> ms=<n>`: quadro do zoo de mais de 500 ms.
- `longo ms=<n>`: quadro de mais de 400 ms com `process` e física em ms, pipelines compilados naquele quadro (canvas, mesh, surface, draw, specialization), cena, categoria e transição.
- `resumo` a cada 30 s: quadros por segundo, pior quadro, quadros longos, criaturas por tier, linhas sem `flush` e tempo de `flush` do log.

Custo ligado: 5 monitores por quadro e uma linha só em quadro longo ou a cada 30 s. `dbg_v6.gd`: `VERSION` v20.

## 3. Validação no Mac (release)

Binário de release 4.7.1 do jogo 0.9.0 ao lado do `.pck` de medição (`work/meas-v20/rel19h` e `rel20`), Metal. A pasta de usuário tem o arquivo `switch_cuts` (padrões de corte do Switch), mais os cortes que as rodadas da v19 ligavam. Harness `work/meas-v20/mac_v20.gd`, só na cópia de medição (`work/meas-v20/mkproj.sh`). v19 e v20 rodaram na mesma sessão, uma rodada por modo (`runall20.sh`, `runfps.sh`). O `.pck` de entrega não tem o harness.

- [FATO] `check_scripts` no projeto: 515 scripts, as mesmas 4 falhas da v19 (laboratórios). 0 `SCRIPT ERROR` em todas as rodadas das duas versões.
- [FATO] `[DBG9] boot` no Mac: `track_call_stacks=false`, os quatro cortes ligados.

Zoo de shaders (`--mode=zoo`) com a pasta de usuário da medição v18b, que tem o cache de shaders gravado pela 0.6.2:

| Partida | Arquivos em `shader_cache` antes / depois | Zoo |
| --- | --- | --- |
| 1ª (cache da 0.6.2) | 331 / 373 | 2 306 ms |
| 2ª | 373 / 373 | 1 459 ms |

- [FATO] A 1ª partida grava 42 entradas novas (37 `SceneForwardMobileShaderRD`, 4 `CanvasShaderRD`, 1 `ParticlesShaderRD`), e a 2ª não grava nenhuma. O Mac M4 compila rápido, então nenhum quadro do zoo passou de 500 ms; o tamanho do pico só aparece no console.

Mapa parado (`--mode=fps --physics-30 --fps-cap=15`: física de 30 Hz e teto de 15 quadros por segundo, como no Switch), 1 200 quadros por trecho:

| Trecho | Versão | Laço do `creature_manager` (µs/tick) | Física (ms/quadro) | `process` (ms/quadro) | Quadro p95 (ms) |
| --- | --- | --- | --- | --- | --- |
| Viridian | v19 | 1 421 | 6,68 | 16,88 | 75,4 |
| Viridian | v20 | 977 | 5,51 | 16,13 | 71,3 |
| Rota 1 | v19 | 1 170 | 12,88 | 23,88 | 73,3 |
| Rota 1 | v20 | 924 | 4,79 | 16,04 | 71,2 |

- [FATO] A criatura de tier 0 em modo FOLLOW, em Viridian, foi simulada 1 100 vezes na v19 e 595 na v20 (432 ms contra 178 ms no total). O teto de 15 quadros por segundo mantém a mediana em 66,7 ms nas duas versões, então o ganho aparece no tempo de CPU, não no quadro. As criaturas nascem ao acaso (79 contra 46 em Viridian), e o trecho da Rota 1 da v19 teve um quadro de 1 141 ms; leia como direção.
- Andando (`--walk`, 900 quadros, 239 m de caminhada nas duas): as criaturas de tier 0 continuam se movendo e acompanhando o jogador (distância média ao jogador de 9,15 m na v19 e 9,08 m na v20; passo máximo por quadro de 0,10 e 0,05 m). Só 2 ou 3 criaturas ficaram no tier 0, então a amostra é pequena.
- [FATO] `cut_log_lazy` (`--dbg-tick --input-log`, 150 eventos de direcional): ligado, as 150 linhas chegam ao arquivo com 60 `flush` (1,9 ms); desligado, as mesmas 150 linhas com 210 `flush` (11,3 ms). No SSD do Mac cada `flush` custa cerca de 0,05 ms; no SD do console, a v19 mediu cerca de 14 ms.

| Trecho (ms, `go_to`) | v19 volta 0 / 1 / 2 | v20 volta 0 / 1 / 2 |
| --- | --- | --- |
| Entrada no Centro de Viridian | 2 271 / 688 / 708 | 1 304 / 681 / 678 |
| Saída do Centro | 733 / 1 137 / 1 133 | 726 / 1 181 / 1 114 |
| Entrada na casa de Pallet | 1 683 / 734 / 699 | 817 / 702 / 747 |
| Saída da casa | 3 234 / 1 617 / 1 752 | 2 538 / 1 689 / 1 731 |

| Trecho (ms) | v19 | v20 |
| --- | --- | --- |
| Derrota (whiteout) até o Centro | 2 688 | 2 719 |
| Saída depois da derrota | 723 | 718 |
| Continuar (`SaveGame.restore`) | 707 | 769 |
| Saída depois de continuar | 1 504 | 1 791 |
| Caverna de Cerulean, entrada / saída | 2 557 / 2 827 | 2 430 / 2 777 |
| Seafoam 1F, entrada / saída | 1 877 / 1 168 | 1 890 / 1 302 |
| Blocos de Celadon, entrada / saída | 1 099 / 2 502 | 1 104 / 2 487 |
| Batalha selvagem, introdução (pior quadro na batalha) | 4 298 (952) | 3 681 (106) |
| Rota: continuar o save 0.6.2a | 2 228 | 2 777 |
| Rota: introdução da batalha (pior quadro) | 4 008 (518) | 3 795 (245) |

- A v20 rodou antes da v19, com a mesma pasta de usuário, então não foi a v20 que achou o cache pronto. A volta 0 mais lenta da v19 (2 271 contra 1 304 ms no Centro) é ruído de uma rodada só, e a v20 não muda nada nas entradas. As voltas 1 e 2 e os outros trechos ficam dentro de cerca de 10 %, exceto a saída depois de continuar (+19 %) e o continuar da rota (+25 %), que também são de uma rodada só. Os piores quadros menores da v20 na batalha não vêm de mudança na batalha e não devem ser lidos como ganho.
- Nenhum quadro de mais de 400 ms (`[DBG9] longo`) nas rodadas da v20 no Mac.

## 4. Não feito ou não verificado

- Nada foi rodado no console. Pendente: duas partidas seguidas (a segunda sem `[DBG9] zoo_lento`), rota de medição, Centro de Viridian, batalha, salvar e continuar, uma área nova.
- O ganho no console não foi medido. No Mac, `cut_cm_once0` tira cerca de 30 % do laço do `creature_manager`; na v19 do console esse laço custava cerca de 10 ms por quadro, então a estimativa é de 2 a 4 ms por quadro, com 64 ms de mediana. O resto do quadro é render (`process` com o desenho em 44 ms de mediana, GPU de 18 a 27 ms) e `weather._update_coverage` (36 ms a cada cerca de 2,2 s), que a v20 não muda.
- `cut_wild_mark_tex` não foi medido no Mac: nenhuma rodada contou os balões. O código roda nas rodadas do mapa sem erro.
- A causa do quadro de 1 284 ms na entrada da batalha no console continua aberta; a linha `[DBG9] longo` deve mostrar se houve compilação de pipeline nele.
- O custo do `[DBG9] cache` no SD não foi medido (37 a 59 ms no SSD do Mac, duas vezes por partida).
- Uma linha de entrada sem `flush` se perde se o jogo fechar antes da próxima linha comum.
