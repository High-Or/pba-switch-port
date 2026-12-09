# OPT-V9: boot, overworld e batalha

Base: v8. Gerado por `tools/apply_v9.py` (`tools/rebuild_v9_tree.sh`, `tools/build_v9_pck.sh`). Diff: `work/v9.diff`.
Os cortes de overworld e de boot valem só no Switch (`Settings.cut`). Cada um se desliga com um arquivo vazio
`data/no_<chave>` no SD. `data/cut_all_off` desliga todos.

## O que muda

| Item | Chave (`data/no_<chave>`) | Arquivo | Efeito |
|---|---|---|---|
| Preload das 6 cenas em segundo plano | `cut_bg_preload` | front/prewarm.gd | O prewarm não espera mais as cenas: pede `load_threaded_request` e um nó na raiz recolhe o resultado. O título abre depois do zoo de shaders, do zoo de golpes e do áudio. |
| Zoo de golpes por orçamento de tempo | `cut_zoo_budget` | vfx.gd | Além de 6 golpes por quadro, cede o quadro quando passa de 150 ms de trabalho. |
| Lambda liberado na batalha | (sem chave, correção) | battle.gd | `_fade_body` e `_hop_to` usavam lambdas que capturam a criatura. Viraram `_fade_hide.bind(c)` e `_hop_step.bind(c, ...)`. |
| Pular golpes já aquecidos no boot | `cut_battle_warm_skip` | vfx.gd | `warm_combatants` não refaz o aquecimento de golpe cuja assinatura o zoo do boot já cobriu. |
| Nameplate | `cut_nameplate_far` | ui/wild_nameplate.gd | Sem `requested`, sai cedo. Longe (>30 m), atualiza 1 em cada 3 quadros. |
| Vento | `cut_wind_half` | world/wind_streaks.gd | Roda em quadros alternados com o delta acumulado. |
| Cache de tier | `cut_tier_cache` | creature_manager.gd | Criatura em tier >0 reavalia o tier a cada 4 ticks. |
| Alcance das criaturas | `cut_creature_range` | creature_manager.gd | Raios de tier 35% menores, raio de taxa cheia 30% menor, intervalos de tier 1 e 2 maiores. |
| Câmera | `cut_cam_half` | camera_rig.gd | `_fade_occluders` e `_fade_buildings` em quadros alternados. |
| Água | `cut_water6` | world/water_reflections.gd | Reflexo a cada 6 quadros (v8: 3). |
| Spawn e grama | `cut_spawn_near`, `cut_grass_near` | spawn_zone.gd, tall_grass.gd | Raio de "longe" menor (40 m e 14+metade do tamanho). |
| Lâmpadas | `cut_lamp_slow` | world/time_of_day.gd | Orçamento de luz a cada 1 s (v8: 0,3 s). |
| `Settings.cut` | (interno) | settings.gd | Cache por dois dicionários, sem concatenar string a cada chamada. |

Nenhum corte usa `set_process` ou `set_physics_process` em lista de nós.

## Como ler o log

- `[DBG6] preload_bg <cena> status=3 t_ms=.. dur_ms=..`: uma linha por cena. `status=3` é carregada. `dur_ms` conta do pedido. Na primeira batalha de campo, compare com `preload_scenes` da v8 (68 s).
- `[DBG6] phase preload_scenes_bg`: tempo até a última cena terminar.
- `[DBG6] warm icons=.. shared=.. moves=..(skip K, n=N) sprites=.. mats_vp=.. total=.. ms`: fases do `assets_warm`. `skip` conta os golpes que o zoo do boot já cobria.
- Erro `Lambda capture at index 0 was freed` não deve mais aparecer.

## Medição no Mac (antes = v8, depois = v9, mesma máquina, rodadas intercaladas)

Overworld, zona inicial, `--sim-switch`, 600 quadros, harness `--macow`. Métrica: ms por quadro dos scripts embrulhados pelo ProfV8 (process + física).

| Rodada | v8 | v9 |
|---|---|---|
| 1 | 4,26 | 3,55 |
| 2 | 4,61 | 3,24 |
| 3 | 5,55 | 3,10 |
| Média | 4,81 | 3,30 (−31%) |

Os monitores `TIME_PROCESS` e `TIME_PHYSICS_PROCESS` variam mais entre rodadas idênticas (process_ms 9 a 33) do que o efeito medido. Não servem como prova. O corte de 30% está nos scripts embrulhados, não nos monitores.

Boot (`--macbootfull`, janela, Mac):

| Rodada | v8 título jogável | v8 maior quadro | v9 título jogável | v9 maior quadro |
|---|---|---|---|---|
| 1 | 7445 ms | 1017 ms | 6027 ms | 81 ms |
| 2 | 6574 ms | 73 ms | 5495 ms | 71 ms |

Batalha forçada (`--macbattle --freewild`): erro de lambda 1 na v8, 0 na v9. `ready_input` ficou em 3,6 s nas duas. O Mac não reproduz o ganho de `assets_warm` (0,15 s nas duas versões); o corte `cut_battle_warm_skip` só pôde ser medido como "1 golpe pulado de 1".

## Patch por HTTP x .pck novo

Vão por `patch.pck` (`dist/v9-mobile/patch/patch.pck`, 98 KB): camera_rig, spawn_zone, tall_grass, ui/wild_nameplate, world/time_of_day, world/water_reflections, world/wind_streaks (cortes `cut_nameplate_far`, `cut_wind_half`, `cut_cam_half`, `cut_water6`, `cut_spawn_near`, `cut_grass_near`, `cut_lamp_slow`).

Exigem o .pck novo: battle.gd, vfx.gd, creature_manager.gd e settings.gd (autoloads), front/prewarm.gd (cadeia do front_end). O patch isolado não traz a correção do lambda, o preload em segundo plano nem os cortes de criaturas.

## O que NÃO foi verificado no console

- Nenhum tempo do console. Todos os números acima são do Mac.
- Que o preload em segundo plano derruba o boot de 118 s. Estimativa: o título abre ~20 s depois do início do prewarm, ou seja ~51 s do início do processo (28,5 s de engine + 1,7 s de autoloads não são controláveis). A meta "menu jogável em <30 s" não se cumpre medida do início do processo.
- Que o carregamento em segundo plano não disputa CPU com o menu nem aumenta o tempo da primeira troca de cena. Se o Continue chegar antes de uma cena terminar, o `load` normal cobre, mas pode ser lento.
- A causa dos 68 s do `preload_scenes` (no Mac são 1 s). As cenas pesam ≤0,3 MB, então não é leitura de disco. Hipótese: compilação de scripts e carga na thread do loader. Os logs `preload_bg` vão mostrar por cena.
- Picos `zone_reap` e `warm_move` do menu: o `warm_move` agora cede o quadro por tempo. O `zone_reap` não foi alterado: a marca `zone_reap:0` do log é antiga e o pico de 2 a 3,6 s no Continue parece ser a instanciação da zona. Sem corte.
- Ganho de `assets_warm` (9 a 14 s) e de fps do overworld no console.
- Hipótese ainda aberta: o aquecimento da batalha compila pipelines de sombra que o zoo do boot pula (`cut_zoo_shadow`).
