# DEBUG-PERF: v5-diag (física, argumentos, zonas, RAM)

Gerado em 2026-12-01 sobre `work/port-v4` por `tools/apply_v5.py` (diff em `work/v5-diag.diff`: só `scripts/dbg_tick.gd` e `scripts/world/zone_streamer.gd`). O `.nro` é o mesmo do v4 (sha256 `9c19c38f…01d2`). Não escrevi no SD. Sem commit.

Marcas: [FATO] medido com log ou número; [HIPÓTESE] inferência que o teste no console decide.

## Objetivo

Provar com log do console a causa dos 7–13 fps no Overworld. Candidatas: (a) física em 60 Hz com até 8 passos por frame (espiral), porque `--physics-30` / `--mobile-physics-cap` do `args.txt` podem nunca chegar a `settings.gd`; (b) 4 zonas carregadas ao mesmo tempo (12 mil nós); (c) outra coisa (GPU, RAM). O v5 só adiciona log e dois toggles por arquivo.

[FATO, código] `settings.gd` lê as duas flags com `OS.get_cmdline_user_args()` (linhas 71 e 127 do port-v4), ou seja, só vale o que vem depois de `--`. Se o launcher passar o `args.txt` como argumento comum, `get_cmdline_args()` mostra a flag e `get_cmdline_user_args()` não. O log do boot mostra isso.

## Arquivos

- `dist/v5-diag/PokemonBattleAdvanced/PokemonBattleAdvanced.pck` (594 443 848 B, sha256 `7fc53f07d83b16a3734883bdca78529c9d78f42fd06fa781c4ad4440dac2609f`)
- `dist/v5-diag/PokemonBattleAdvanced/PokemonBattleAdvanced.nro` (91 692 312 B, sha256 `9c19c38fc68e25c5f3cbf7a226d81ce029ff615c21a7ba8e0a2293de5bb201d2`, idêntico ao v4)

## Toggles (arquivo vazio em `data/`, lido no boot, sem rebuild)

| Arquivo (`sdmc:/switch/PokemonBattleAdvanced/data/`) | Efeito |
|---|---|
| `force_physics_30` | `physics_ticks_per_second=30`, `max_physics_steps_per_frame=2`, aplicado no autoload DbgTick (roda depois de `Settings._ready`, então vence). Independe do `args.txt`. Não liga a interpolação de física que `settings.gd` liga em `mobile_physics()`; movimento pode parecer mais "degrau". |
| `zones_radius_0` | `ZoneStreamer.neighbor_range = -1`: nenhum vizinho é pedido nem pré-carregado; só a zona atual. Ao cruzar a borda, a nova zona carrega sob demanda (pop-in/vazio por instantes). Só para medir; não testei andando entre zonas. |
| `no_prewarm` (já existia) | Pula o prewarm. |

Apague o arquivo para desligar. Os dois toggles são independentes.

## O que o log registra (a cada 5 s, em `data/dbg_v3.log`; o `[DBG]` antigo continua igual)

Boot (uma vez, junto de `[DBG] effective`):
- `[DBG5] cmdline_args=` e `cmdline_user_args=`
- `[DBG5] settings physics30_flag_in_user_args= … settings.mobile_physics()=` e `flag_in_cmdline_args physics30= mobile_physics_cap=`
- `[DBG5] toggles force_physics_30= (aplicado=) zones_radius_0= no_prewarm=`
- `[DBG5] engine physics_ticks_per_second= max_physics_steps_per_frame= max_fps= …`

A cada 5 s, duas linhas `[DBG5] t_ms=`:
1. `fps_avg`, `frame_ms_avg/max`, `process_ms_avg/max` (TIME_PROCESS), `physics_ms_avg/max` (TIME_PHYSICS_PROCESS), `steps_per_frame_avg/max`, `steps_per_s` (passos de física contados no autoload) e os valores do motor.
2. `nodes`, `objects` (OBJECT_COUNT), `resources`, `orphans`, memória (`os_static_b`, `perf_mem_static_b`, `mem_physical/free/available_b` de `OS.get_memory_info()`) e `zones_active`, `zones_loaded=N [lista]`, `zones_neighbor_range`.

O `static_mb` da linha `[DBG]` antiga continua usando o mesmo `OS.get_static_memory_usage()`. [FATO, Mac] No editor do Mac ele devolve valor real (≈ 360 MB). [HIPÓTESE] No template release do Switch pode continuar 0, porque o rastreio de memória estática costuma ser compilado só em debug. Não consegui corrigir isso sem recompilar o template. As colunas `mem_*` (`OS.get_memory_info()`) são a alternativa; se o port do Switch não as implementa, saem `-1`. O log do console diz qual.

## Como testar

Base: SD com `data/settings.cfg` (`quality=0`, `resolution=1`). Copiar a pasta `dist/v5-diag/PokemonBattleAdvanced/` para `sdmc:/switch/PokemonBattleAdvanced/` (o dono copia). Mantenha `data/vulkan` para não pagar boot frio de novo. Guarde `data/dbg_v3.log` e `logs.txt` de cada boot com nomes diferentes antes do próximo.

**Boot A (normal):** sem toggles em `data/`; mantenha o `args.txt` que você usa hoje (se usa). Entre na Pallet Town, ande 2 minutos.

**Boot B (`force_physics_30`):** crie `data/force_physics_30` (vazio). Mesmo `args.txt`. Mesma rota.

**Boot C (opcional, `zones_radius_0`):** apague o de B se quiser isolar; crie `data/zones_radius_0`. Fique na Pallet Town, sem cruzar a borda.

## O que ler

Em cada `dbg_v3.log`, procure `[DBG5]`.

1. Boot A, argumentos: se `cmdline_args` tem `--physics-30` e `cmdline_user_args` não, a flag nunca chegou ao `settings.gd` (`settings.mobile_physics()=false`). Isso confirma a hipótese (a).
2. Boot A, física: `physics_ticks_per_second=60`, `max_physics_steps_per_frame=8` com `steps_per_frame_avg` > 1 e `fps_avg` baixo indica a espiral. `steps_per_s` perto de 60 com fps 10 significa ~6 passos por frame.
3. Boot B: `physics_ticks_per_second=30`, `max_physics_steps_per_frame=2`. Compare `fps_avg`, `steps_per_frame_avg` e `frame_ms_avg` com A. Ganho grande → física é a causa; pouco ganho → gargalo é render/GPU ou zonas.
4. Em A, `process_ms_avg` e `physics_ms_avg` mostram onde o tempo vai. [FATO, Mac headless] os monitores TIME_PROCESS/TIME_PHYSICS_PROCESS ficaram inconsistentes com o tempo de frame (process_ms > frame_ms), então confirme no console com `frame_ms_avg`.
5. Zonas: `zones_loaded` em A (esperado 4 na Pallet Town, como no Mac: `pallet_town, route_1, pallet_woods, route_21`) e `nodes`. Em C, `zones_loaded=1`; se fps sobe, o custo vem das zonas vizinhas.
6. RAM: `objects`, `resources`, `os_static_b` (0 ou real) e `mem_*`. Subida contínua entre ticks no mesmo lugar indica vazamento.

## Verificação feita (Mac, 2026-12-01)

- [FATO] `apply_v5.py` aplicou os 6 trechos com ocorrência única; import 4.7.2 saída 0; `--export-pack` saída 0; 23 750 entradas, 594 443 848 B.
- [FATO] `tools/sweep_resources.gd` com `list-v3.txt`: 19 985 itens, 4 falhas, as mesmas 4 do v3/v4 (`ball_lab.gd`, `move_feel_lab.gd`, `move_lab.gd`, `ui/demo_end_card.gd`). Log em `work/sweep/sweep-v5.log`.
- [FATO] `tools/check_pck_imports.py`: 10 495 imports, 1 não resolvido (`data/patrons.csv`, csv_translation, sem variante de textura). Não comparei com o v4.
- [FATO] Teste headless do `.pck` com `--main-pack … res://scenes/world/overworld.tscn -- --dbg-tick` e `HOME` temporário. Sem toggles: linhas `[DBG5]` de boot e de tick saem, `physics=60/8`, 4 zonas, ~12 100 nós. Com os dois toggles: `physics=30/2`, `steps_per_s=30`, `zones_loaded=1`, `neighbor_range=-1.0`, ~4 260 nós. Logs: `work/out-v5/mac-A.log`, `mac-B.log`.

Não verificado: nada rodou no Switch; se `static_mb` ainda sai 0; o que `OS.get_memory_info()` devolve no template; o efeito de `zones_radius_0` ao cruzar a borda; se o `args.txt` do launcher chega como argumento comum ou como user arg (é o que o boot A responde).
