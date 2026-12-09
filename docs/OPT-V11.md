# OPT-V11: CPU de scripts no overworld (criaturas, spawn, zona), telemetria e erros

Base: v10. Gerado por `tools/apply_v11.py` (`tools/rebuild_v11_tree.sh`, `tools/build_v11_pck.sh`). Árvore: `work/port-v11-mobile`.
Saída: `dist/v11-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`. O `.nro` é o da v9/v10, sem alteração.
Os cortes valem só no Switch (`Settings.cut`). Cada um se desliga com um arquivo vazio `data/no_<chave>` no SD. `data/cut_all_off` desliga todos.

## Diagnóstico (evidência: profiler de 215 s, 5308 quadros, console v10)

- [FATO] Quadro médio 29,6 ms, p95 172 ms, máximo 4107 ms.
- **Criaturas.** `creature_manager.gd:109/124` somou 11,7 s em 3923 chamadas (2,98 ms/chamada, máximo 177 ms). `Creature.sim` 9,35 s em 5877 chamadas; `_physics_body` (`creature.gd:1859`) 2,2 s próprio, 9,19 s total, com o resto espalhado em funções pequenas (nenhuma passa de 340 ms próprio). Os picos de ~200 ms a 1 Hz no overworld são os ticks do creature_manager. O orçamento da v10 (`cut_cm_budget`) só adia tier ≥ 1; criaturas tier 0 em IDLE/WANDER nunca eram adiadas. O overhead do profiler (6,4 s) infla código de muitas chamadas pequenas, então o custo real é menor que o medido. [HIPÓTESE] A chamada única de 177 ms não foi identificada.
- **spawn_zone.** `spawn_zone.gd:94/102` somou 4,5 s em 26514 chamadas (0,17 ms em média), máximo 922 ms. Causa dos picos: o preenchimento inicial (linhas 126–144) faz `while _live() < max_alive: _spawn(false)` e `for i in max_herds(): _spawn_herd(false)` num único tick de física; o laço de respawn (150–160) pode rodar vários `_spawn(true)` no mesmo tick. Num quadro: `_spawn_group` 862 ms; `Encounters.spawn_mon` 97 chamadas, 0,94 s (~9,7 ms cada).
- **Companheiros.** `town_visitor.gd:25 _spawn_companion` 1349 ms próprio em 3 chamadas (~450 ms cada). `Encounters._collect_scene_species` (`encounters.gd:36–66`) coleta só `species`, `trainer_id` e `encounter_table`; não coleta `follower_species` (presente em viridian_city, pewter_city, cerulean_city, indigo_plateau e viridian_forest). `PokemonSprites.prepare_species` (assíncrono, em thread) nunca roda para eles, e `Creature._ready` cai no caminho síncrono `spec()`/`tload` (`tload` 243 chamadas, 3,46 s; `_pack_pmd` 13 chamadas, ~27 ms cada).
- **Streaming de zona.** Os picos de 3–4 s (138–165 s) ocorrem com `scene=menu`, isto é, na carga inicial de route_1/viridian_city: marca `zone_addchild:route_1` 4195 ms (o `_ready` de uma zona de 2592 nós roda inteiro em um quadro), `world_builder` primeiro segmento 3117 ms, `ground_holes._ready` 630 ms, `weather._ready` 583 ms. `world_builder.build` já é fatiado (`frame_budget` 120, `MOBILE_FRAME_MS` 4). Durante o jogo (172–215 s) só houve 4 `_add_zone`, todos antes de 160 s: não há evidência de custo de streaming em jogo. No Mac, a rodada fria deu `_paths` 3021 ms e `_water` 3101 ms num quadro; a morna, 64 ms e 46 ms. Isso é custo de primeiro uso (cache frio), não de algoritmo. [HIPÓTESE] Compilações de pipeline (`surface` 233→300, `mesh` 4→23 em 138–163 s) contribuem para o engasgo.
- **Origem dos ~50 mil erros.** [FATO] 49707 ocorrências de `Tried capturing more timestamps than the configured maximum (256)` (`rendering_device.cpp:8705 capture_timestamp`) em `nxlink-debug-174016.log` (48667 em `-172331`; 0 no log de release `nxlink-221107.log`). É o limite de 256 timestamps de GPU do motor, estourado quando se mede tempo de render (Visual Profiler, ou `viewport_set_measure_render_time` em `dbg_v6.gd:499`, que só roda com `prof_scripts`). Não vem de código do jogo. O `ErrLog._log_error` (`dbg_v6.gd:92`) gastou 3,24 s em 49669 chamadas (~65 µs cada). O erro isolado `Can't change profiler state, no profiler: 'scripts'` é do mesmo caminho de profiling.
- **Telemetria.** [FATO] Na v10 a telemetria fica SEMPRE ligada no Switch: `DbgTick._active()` (`dbg_tick.gd:56`) devolve `OS.get_name() == "Switch"`, e `DbgV6._enter_tree` (`dbg_v6.gd:192`) usa `_on = (DbgTick._active() or user://dbg_v6) and not user://no_dbg_v6`. Custo medido: `cache_sizes_sliced` 5,67 s (478 chamadas), `_process` do dbg_v6 4,3 s, `_last_state_tick` 1,8 s (~107 escritas de arquivo, ~17 ms cada), `dbg_tick._log` 2,57 s (237 chamadas, flush por linha no SD). `tload` (3,46 s) é carga síncrona real, não telemetria.

## O que muda

| Item | Chave (`data/no_<chave>`) | Arquivo | Efeito | Risco |
|---|---|---|---|---|
| Telemetria só com chave | `cut_dbg_lite` | `dbg_tick.gd` (`_active`, novo `lite()`), `dbg_v6.gd` (intervalo do last_state ×5 quando desligada) | No Switch, DbgV6/DbgTick só ligam com `data/dbg` (ou `data/dbg_v6`, ou `--dbg-tick`). Sem a chave: sem ErrLog, sem `cache_sizes_sliced`, sem `ow_probe`. Corta ~14 s do total do perfil de 215 s. | Sem log de campo por padrão. Para depurar, crie `data/dbg`. `data/no_cut_dbg_lite` devolve o comportamento da v10. |
| Dedupe do ErrLog | (sem chave; só atua com dbg ligado) | `dbg_v6.gd` | Depois de 200 ocorrências do mesmo `arquivo:linha`, só conta. | Baixo. Linhas repetidas some do log; o contador continua. |
| Limite de timestamps de GPU | (sem chave) | `project.godot` `[debug] settings/profiler/max_timestamp_query_elements=1024` | Elimina a avalanche de erros ao medir render. [FATO] a opção existe no binário 4.7.2 (`strings`). Não verificado que o template do Switch a respeite. | Nenhum efeito sem medição de render. |
| `data/p1` liga o P1Prof | (sem chave) | `perf/p1_prof.gd` | Permite o perfil por etapa no console (hoje só por variável de ambiente). | Zero custo sem o arquivo. |
| Orçamento também no tier 0 | `cut_cm_budget_t0` (depende de `cut_cm_budget`) | `creature_manager.gd` | Criaturas tier 0 sem papel de jogo (`sim_tier_locked()` falso) também adiam passo depois dos 5 ms, no máximo 2 vezes seguidas (tier ≥ 1 continua em 4). | Médio: uma criatura distante pode andar com 1–2 ticks de atraso (delta acumulado). Só entra em quadros acima do orçamento. |
| Preenchimento fatiado | `cut_spawn_slice` | `spawn_zone.gd` (`_fill_slice`, `FILL_SLICE_US` 6000, respawn ≤ 1 por tick) | O preenchimento inicial roda em fatias de ~6 ms por tick e o `_filled` só vira verdadeiro ao fim; o respawn faz no máximo um `_spawn(true)` por tick. Mesma lógica de seleção. | Baixo a médio: a zona leva alguns ticks a mais para encher; o jogador pode ver criaturas surgirem em sequência em vez de todas de uma vez. |
| Preparar followers | `cut_prep_followers` | `encounters.gd` | `follower_species` entra em `_collect_scene_species`, então as espécies são preparadas em thread e `Creature._ready` não cai no `tload` síncrono. | Baixo: só adianta uma carga que já aconteceria. |
| Lista de cortes e versão | (interno) | `settings.gd` (`_log_cuts`), `dbg_v6.gd` (`VERSION` = v11) | O log de cortes mostra as chaves novas. | Nenhum. |

## O que NÃO foi feito, e por quê

- **Fatiar `add_child` da zona (streaming).** Não implementado. `zone.gd._ready` depende do filho "World", e adicionar os filhos em etapas quebra essa ordem. Também não há evidência de streaming em jogo no perfil: os 4 `_add_zone` foram todos na carga inicial, e o `world_builder.build` já é fatiado. Entregues no lugar: o diagnóstico acima, `data/p1` para medir por etapa no console e a preparação dos followers. A pré-carga da zona vizinha (`_prepare_neighbours` já espera `built`/`decorated`) segue como opção a medir com o P1Prof.
- Identificar a chamada única de 177 ms do creature_manager.
- Custos de boot (`prewarm._warm_shader_zoo` 5,1 s, `vfx.warm_all_moves` 4,8 s): fora do escopo.

## Validação no Mac (direção, não prova)

- Boot headless do projeto v11 completo (`--quit-after 300`): 0 erros de script. `--check-only` script a script não serve neste projeto: sem os autoloads, o motor responde `Identifier not found`.
- Export do `.pck`: rc 0, 0 erros. `tools/check_pck_imports.py`: 23768 entradas, 1 não resolvido (`data/patrons.csv`), o mesmo da v10.
- Overworld, `--sim-switch`, 600 quadros, ProfV8 desligado, rodadas intercaladas (`tools/run_ow10.sh`):

| Rodada | `quadro_ms` | `quadro_max_ms` | `process_ms` | `fisica_ms` | `gpu_render_ms` |
|---|---|---|---|---|---|
| v10 r1 | 16,58 | 20,4 | 18,16 | 2,37 | 8,55 |
| v11 r1 | 16,87 | 161,6 | 30,60 | 2,83 | 9,03 |
| v10 r2 | 16,67 | 40,8 | 19,82 | 3,32 | 8,68 |
| v11 r2 | 16,64 | 19,6 | 17,85 | 2,39 | 8,91 |

Sem diferença além do ruído (a v11 r1 teve um pico isolado de 161 ms). No Mac, `DbgTick._active()` é falso de qualquer forma, então o corte `cut_dbg_lite` não aparece. Nenhum dos cortes de criatura/spawn é exercitado de forma que o harness meça: o cenário `start` não preenche uma zona nova. O resultado do Mac NÃO demonstra ganho.

## O que NÃO foi verificado no console

- Nenhum tempo do console. Nenhum corte teve ganho medido no Switch.
- Que `max_timestamp_query_elements=1024` seja aceito pelo template do Switch e silencie os erros.
- Que `cut_dbg_lite` devolva os ~14 s de telemetria; o efeito esperado vem da soma dos custos medidos na v10.
- Que `cut_spawn_slice` corte os picos de 862–922 ms e que o enchimento mais lento não seja visível.
- Que `cut_cm_budget_t0` não produza criaturas paradas ou teletransportes visíveis.
- Que `cut_prep_followers` tire os ~450 ms por companheiro.
- Os picos de 3–4 s na carga inicial da zona: sem corte, só diagnóstico.

## Como ler no console

- Para ter a telemetria da v10, crie `data/dbg`. Sem ele, o log mostra só as linhas de cortes (`cut_dbg_lite=true`).
- `data/p1` liga o P1Prof (perfil por etapa do `world_builder`).
