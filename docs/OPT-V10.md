# OPT-V10: overworld (GPU/física), assets_warm e picos

Base: v9. Gerado por `tools/apply_v10.py` (`tools/rebuild_v10_tree.sh`, `tools/build_v10_pck.sh`). Diff: `work/v10.diff`.
Os cortes valem só no Switch (`Settings.cut`). Cada um se desliga com um arquivo vazio `data/no_<chave>` no SD.
`data/cut_all_off` desliga todos. Os cortes marcados "opt-in" ficam desligados até existir o arquivo `data/<chave>`.

## Diagnóstico (evidência)

- [FATO] Console v9 (`work/nxlink-221107.log`): overworld p50 80–97 ms, `physics_ms` 28–38, ~13 mil nós, 288–366 draws, 48–60 mil primitivas. `assets_warm` 6039 e 6459 ms; `ready_input` 9428 e 9600 ms.
- [FATO] Os "sprites=5474" do log `warm` são milissegundos, não contagem. A fase de sprites roda `SpriteOutlines.prepare_sheet` em TODAS as folhas `_pmd()` de cada combatente (golpe com `live_wire`/`dash_wire`), com `get_image()` e uma tarefa de thread por folha, e depois amostra cada textura com 3 variantes de Sprite3D.
- [FATO] No Mac os scripts custam ~3,3–4,4 ms por quadro. Escalados ×10, são ~30% do quadro do console. O corte de 31% da v9 rende ~8% do quadro, o que bate com "fps não mudou".
- [FATO] `TIME_PROCESS` inclui o desenho. Não é métrica de script.
- [FATO] Sombra de sol está desligada na qualidade 0 (padrão do Switch). Não é custo de GPU no console, então não há corte de sombra.
- [FATO] Bisseção de GPU no Mac a 3200x1800: MeshInstance3D comum desligado −48%, MultiMesh −15%, canvas (HUD, PostFX, minimapa) −26%, PostFX sozinho ~−0,6 ms.
- [FATO] O Mac não fica limitado por GPU nem a 3200x1800 (M4). O quadro fica preso no vsync, então `frame_ms` não serve de métrica. Usei `gpu_render_ms`, `cpu_render_ms`, `fisica_ms` e o ProfV8.
- [FATO] As marcas `load:absorb.ogg` e `zone_reap:0` do log são antigas (`age_ms=48203`). O `absorb.ogg` já é pré-carregado em `_preload_audio`. A causa real dos picos do menu (101–122 s) continua desconhecida.

## O que muda

| Item | Chave (`data/no_<chave>`) | Arquivo | Efeito |
|---|---|---|---|
| assets_warm preguiçoso | `cut_warm_lazy` | vfx.gd, sprite_outlines.gd | Amostra só a textura atual do combatente (3 variantes) e prepara o contorno só da folha atual. As demais folhas vão para `_defer_outlines`: esperam o fim da intro e preparam uma por quadro. O contorno passa a ser indexado por `resource_path` (cache entre batalhas). |
| Log do warm | (sem chave) | vfx.gd | A linha `[DBG6] warm` ganha `lazy`, `sheets`, `tex_sampled`, `outl_now`. Nova linha `warm_outlines_deferred`. |
| Orçamento do creature_manager | `cut_cm_budget` | creature_manager.gd | 5 ms por tick de física. Passado o orçamento, criaturas de tier ≥1 adiam o passo (acumulam delta), no máximo 4 vezes seguidas por criatura. |
| Lista de exclusão da água | `cut_water_skip` | world/water_reflections.gd | `_occluded` reaproveita a lista de RIDs no mesmo quadro, em vez de reconstruir `_bodies()` a cada raio. |
| PostFX desligável | `cut_postfx_off` (opt-in) | world/post_fx.gd | Esconde o CanvasLayer. |
| Reap profundo | `cut_reap_deep` (opt-in) | world/zone_streamer.gd | Desce em nós com mais de 24 filhos, para o `free()` caber no orçamento de 2 ms. |
| Marcas de zona | (sem chave) | world/zone_streamer.gd | `zone_border`, `zone_inst`, `zone_addchild`, `zone_unload` também alimentam `DbgV6.mark`. O log `[DBG6] reap` dá chamadas, ms, liberações e maior `free()`. |
| Músicas curtas | `cut_music_preload` | front/prewarm.gd | `load_threaded_request` de title, pallet_town, route_1, battle_wild e victory no começo do `_preload_audio`; depois `audio.stream` de uma por quadro, com log `music_preload`. |
| Sonda do overworld | (sem chave) | dbg_v6.gd | `[DBG6] ow_probe`: 30 s, janelas de 5 s, com fps, draws, prims, objetos, corpos físicos ativos, pares, ilhas, `process_ms`, `physics_ms`, `render_cpu_ms`, `render_gpu_ms`. `viewport_set_measure_render_time` só liga com `prof_scripts`. `VERSION` = v10. |
| Lista de cortes | (interno) | settings.gd | `_log_cuts` mostra as chaves novas. |

## Como ler o log no console

- `[DBG6] ow_probe janela=N ...`: seis linhas por entrada no overworld. Para separar GPU de CPU, crie `data/prof_scripts` e compare `render_gpu_ms` com `render_cpu_ms` e `process_ms`. Se `render_gpu_ms` ficar perto do quadro inteiro, o gargalo é GPU; se `physics_ms` e `process_ms` dominam, é CPU/física.
- `[DBG6] warm ... lazy=true sheets=.. tex_sampled=.. outl_now=..`: compare `sprites=` com os 5474 ms da v9.
- `[DBG6] warm_outlines_deferred sheets=.. ms=.. wait_frames=..`.
- `[DBG6] reap calls=.. ms=.. frees=.. max_free_us=..`.
- `[DBG6] music_preload <nome> ms=..`.

## Medição no Mac (v9 = antes, v10 = depois, mesma máquina, rodadas intercaladas)

Overworld, `--sim-switch`, Vulkan/mobile, 600 quadros, ProfV8 ligado (`tools/mac_ow10.gd`, `tools/run_ow10.sh`).

| Métrica | v9 | v10 | Leitura |
|---|---|---|---|
| `gpu_render_ms` | 4,46–4,95 | 4,46–4,98 | sem mudança (nenhum corte de GPU ficou ligado por padrão) |
| `embrulhado_fisica_ms` (3 rodadas) | 0,63 / 0,70 / 1,00 | 1,13 / 0,82 / 1,33 | dentro do ruído; sem ganho |

`cut_cm_budget` com `--time-scale=0.2` (orçamento de 1 ms, para emular CPU lenta), v10, 2 rodadas: maior chamada de `creature_manager:fis` 2484 e 3470 µs com o corte ligado, 9226 e 4099 µs com `--cut-off=cut_cm_budget`. A média por chamada não mudou (0,94–1,23 ms). O corte limita picos, não o custo médio. Duas rodadas não bastam para afirmar o tamanho do efeito.

Meta "frame_ms menor em cenário limitado por GPU" e "physics_ms −30%": NÃO atingida e NÃO demonstrada no Mac. O Mac não mostra gargalo de GPU, e os cortes de física só limitam picos.

Batalha forçada (`--macbattle --freewild`, `user://switch_cuts`), 3 rodadas intercaladas:

| Item | v9 | v10 |
|---|---|---|
| fase `sprites` | 84 / 84 / 84 ms | 27 / 23 / 31 ms |
| texturas amostradas | 73 | 2 (1 combatente) ou 4 (2 combatentes) |
| `total` do warm | 277 / 273 / 274 ms | 218 / 587 (3 golpes) / 219 ms |

O Mac não reproduz os 6 s do console: o golpe forçado não usa `live_wire`, então o caminho de contornos (`_defer_outlines`) não foi exercitado.

## Patch por HTTP x .pck novo

Vão por `dist/v10-mobile/patch/patch.pck` (29,7 KB): `world/water_reflections.gd` (`cut_water_skip`), `world/post_fx.gd` (`cut_postfx_off`), `world/zone_streamer.gd` (marcas, log do reap, `cut_reap_deep`).

Exigem o .pck novo: `vfx.gd`, `creature_manager.gd`, `dbg_v6.gd`, `settings.gd` (autoloads) e `front/prewarm.gd` (cadeia do front_end). `sprite_outlines.gd` até caberia em patch, mas só serve junto com o `vfx.gd` novo. Sem o .pck novo não há assets_warm preguiçoso, orçamento de criaturas, música em segundo plano nem `ow_probe`.

O `.nro` é o da v9 sem alteração (mesmo sha256); só o `.pck` muda.

## O que NÃO foi verificado no console

- Nenhum tempo do console. Todos os números acima são do Mac.
- Que `ready_input` fique abaixo de 6 s. Estimativa [HIPÓTESE]: as folhas deixam de passar por `get_image()` e pelas tarefas de thread antes de `ready_input`, o que deveria tirar a maior parte dos 5,4 s da fase de sprites.
- Que o contorno preguiçoso não cause engasgo no meio da batalha (uma folha por quadro depois da intro).
- Ganho de fps do overworld. Os cortes de física limitam picos; o ganho médio não foi medido. `cut_postfx_off`, `cut_reap_deep` e os cortes visuais não ficam ligados por padrão.
- A meta "nenhum quadro > 500 ms no menu e no overworld": a causa dos picos de 101–122 s não foi identificada. As marcas novas e o log `reap` vão apontá-la na próxima execução. A meta não foi demonstrada.
- Que o preload de músicas em segundo plano não disputa CPU com o menu.
- Reduzir a escala de render (`scale 0.6`) ficou só como experimento a fazer no console; não há corte para isso na v10.
