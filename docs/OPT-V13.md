# OPT-V13: custo por criatura, UI cacheada, boot sem bloqueio

Base: v12. Gerado por `tools/apply_v13.py` (`tools/rebuild_v13_tree.sh`, `tools/build_v13_pck.sh`). Árvore: `work/port-v13-mobile`.
Saída: `dist/v13-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck` (594 640 720 bytes, sha256 `01233a5772a5050667fe2be3196d834aa67c6e3b1d41cbadbdb8f8fb9a0064dc`). O `.nro` é o da v9 a v12, sem alteração.
Status: **pendente de medição no console.** Nenhum ganho em ms foi medido no Switch.

Os cortes de `Settings.cut` valem só no Switch. Cada um se desliga com um arquivo vazio `data/no_<chave>` no SD; `data/cut_all_off` desliga todos. Exceção: `cut_dbg_tload_lite` não depende de `switch_like` (ver abaixo).

## Diagnóstico (perfil da v12 no console, `script_funcs.csv`, 325 s)

- **Custo por criatura.**
  - [FATO] `creature_manager._p8_physics_6` custa 4,17 ms por chamada. Dá ~2,15 simulações por tick a ~1,34 ms (~2,9 ms) e ~1,3 ms de custo do próprio laço sobre ~36 visitas de criatura por tick (self 2,3 s; `_tier_for` 1,9 s; `advances_per_frame` 1,1 s no total do perfil).
  - [FATO] Dentro de uma simulação: `_pmd_tick`/`_animate` 6,3 s, `_physics_body` próprio 4,4 s, `Combatant.surface` 2,6 s, `drive_velocity` 2,6 s, `_wander_logic` 2,6 s no total do perfil.
  - [FATO] `Combatant._platform_at` e `_platform_covers` chamam `body.get_tree().get_nodes_in_group("water_platform")` a cada consulta; cada chamada aloca um `Array`.
  - [FATO] O profiler infla o custo de funções pequenas; os valores acima servem para ordenar, não para prever o ganho.
  - [HIPÓTESE] Tirar do laço a chamada de método das criaturas em espera, animar menos as que estão fora do frustum e ler o grupo uma vez por quadro de física reduz o custo por criatura. Não medido no console.
- **Quadros lentos a partir de ~240 s.**
  - [FATO] A partir de ~262 s há *streaming* de zona: `_spawn_companion` 1 382 ms, `props._window_mask` 759 ms, `build`/`props.place`, e `weather._update_coverage` ~44 ms por `refresh`.
  - [FATO] A partir de ~265 s começa uma batalha. O HUD redesenha todos os filhos a cada quadro (`battle_hud.gd` 670: `for c in get_children(): c.queue_redraw()`), `MoveButton._draw` custa ~5 ms e `UiDraw.rounded` cria um `StyleBoxFlat` por chamada. Na mesma janela o `creature_manager` sobe a ~8 ms por tick, os nós vão de 7,4 mil a 10 mil, as chamadas de desenho de 250 a 600 e o FPS cai a 7–12.
  - [FATO] Os picos de zona são trabalho real de construção (props, janelas, clima). Não há corte seguro por padrão; ver "Não feito".
- **PartyOrbs.** [FATO] `PartyOrbs._draw` custa ~4,2 ms/quadro: `_box` e `_bar` criam um `StyleBoxFlat` por chamada via `UiKit.pill`. `_p8_process_222` chama `queue_redraw()` todo quadro, e o desenho depende de `hp_shown`, `flash`, pulso, hover e `_name_t`; por isso o redesenho não é filtrado.
- **`dbg_v6.tload` sem a chave `data/dbg`.**
  - [FATO] `tload` é o carregador de recursos usado por `Audio`, `PokemonSprites` e `Vfx`. Não é telemetria: os 0,5–1 s por chamada são leitura e decodificação reais (faixas de música de ~500–600 ms; áudio e texturas do boot).
  - [FATO] Os contadores (`_loads_total`, `_loads_us`) e as estatísticas de `_b_active` rodavam sem o teste de `_on`. É custo pequeno, mas desnecessário com o diagnóstico desligado.
  - [FATO] O pré-carregamento de música (`prewarm._preload_audio`) pedia a faixa com `load_threaded_request` e depois chamava `audio.stream`, que cai em `ResourceLoader.load` e *bloqueia o quadro* até a leitura em thread terminar.
- **GPU / Setup Sky.**
  - [FATO] Setup Sky soma 1 051 ms de GPU contra 35 355 ms de Render Opaque + Transparent (~3%). Não é a alavanca principal.
  - [FONTE] `servers/rendering/renderer_rd/environment/sky.cpp` (Godot 4.7.2-stable, ~L1266–1275 e ~L1360–1367): o radiance é incremental; marcado como sujo por mudança de uniform do material, de luz direcional ou de material; o primeiro quadro refaz tudo e depois processa uma camada por quadro. Daí as rajadas de ~8 quadros.
  - [FATO] O contínuo de 110–165 s citado na v11 não aparece na v12 (efeito de `cut_sky_slow`).
  - [HIPÓTESE] O que ainda gera rajadas é a mudança de hora do dia e do clima, que regrava o material. Sem medição nova, nenhum corte padrão adicional tem evidência.
- **Prewarm (`_warm_shader_zoo`, `warm_all_moves`).** [FATO] É compilação real de shader/efeitos. [HIPÓTESE] Diluí-lo troca o custo do boot por engasgo no primeiro uso de cada golpe. Sem evidência a favor, nada foi aplicado.

## O que muda

| Item | Chave | Arquivo (linhas na v13) | Efeito | Risco |
|---|---|---|---|---|
| Gate rápido | `cut_cm_fastgate` | `creature_manager.gd` 126, 140, 160–168 | Criatura com tier em cache 1–3, intervalo ainda não vencido e fora da reavaliação do tier só soma o delta no `_accum`, antes de `can_process`, `has_method` e `advances_per_frame`. Mesmo resultado do gate antigo, com menos chamadas por visita. Exige `cut_tier_cache` ligado. | Baixo. Um lutador com tier em cache defasado pode só acumular delta por até 3 quadros. |
| LOD de animação | `cut_cm_anim_lod` | `creature_manager.gd` 127, 141, 235; `creature.gd` 314–316, 3712–3718 | Só tier ≥ 3 (fora do frustum) e não travado (`sim_tier_locked()` falso): `_animate` roda a cada 3 chamadas com o delta acumulado. Perto do jogador, capturas e batalhas não mudam. | Baixo. Ao reentrar no frustum o tier é reavaliado em até 4 quadros. `refresh_label` pode pular um múltiplo de 15 fora de tela. |
| Cache do grupo de água | `cut_water_cache` | `combat/combatant.gd` 2855–2867, 2871, 4274 | `get_nodes_in_group("water_platform")` é lido uma vez por quadro de física e reaproveitado por `_platform_at` e `_platform_covers`. | Baixo. Plataforma criada no mesmo quadro de física só aparece no seguinte. |
| Estilos de `UiDraw.rounded` | `cut_ui_style_cache` | `ui/ui_draw.gd` 63–87 | `StyleBoxFlat` reaproveitado por (cor, raio, borda, cor da borda); limite de 128 entradas. Só essa função: `UiKit.pill` não é cacheado porque quem chama altera o estilo depois (por exemplo `_box`). | Baixo. Visual igual. |
| PartyOrbs | `cut_party_orbs_cache` | `ui/party_orbs.gd` 264–282, 287, 289, 387, 392, 396 | `_sbox` guarda `StyleBoxFlat` privados por (fundo, borda, raio, largura); limite de 96. O desenho e a frequência de redesenho não mudam, só some a alocação por chamada. | Baixo. Visual igual. |
| `tload` leve | `cut_dbg_tload_lite` | `dbg_v6.gd` 270–276 | Com `_on` e `_b_active` falsos, `tload` só chama `ResourceLoader.load`. Não depende de `switch_like`. Desliga com `data/no_cut_dbg_tload_lite`. | Nenhum para o jogo. O tempo de leitura em si não muda. |
| Música sem bloquear | `cut_music_async` | `front/prewarm.gd` 154–160 | Antes de `audio.stream("music/…")`, espera por quadros (máx. 900) enquanto `load_threaded_get_status` indicar "em andamento"; depois `audio.stream` pega o recurso já pronto. | Baixo. A tela de carregamento pode durar o mesmo tempo, mas sem quadro único de 500–600 ms. |
| Versão e log | (interno) | `dbg_v6.gd` 6 (`VERSION` = v13), `settings.gd` 164–165 | O log `[DBG6] cuts` mostra as chaves novas. | Nenhum. |

Como desligar: `data/no_cut_cm_fastgate`, `data/no_cut_cm_anim_lod`, `data/no_cut_water_cache`, `data/no_cut_ui_style_cache`, `data/no_cut_party_orbs_cache`, `data/no_cut_dbg_tload_lite`, `data/no_cut_music_async`.

Cortes opt-in herdados da v12 (aparência), ainda desligados: `data/cut_sky_rad` (radiance 64) e `data/cut_res540` (escala 3D menor). São a única alavanca de GPU com custo de aparência. Para o prewarm, o opt-out que já existe é `data/no_move_zoo` (`prewarm.gd` 181): pula o *zoo* de golpes e troca o custo do boot por engasgo no primeiro golpe. Continua desligado por padrão.

## Validação no Mac (direção apenas)

- [FATO] `godot --headless --quit-after 300` e `--quit-after 900` (com `user://switch_cuts` para ligar os cortes) na árvore v13, Godot 4.7.2: 0 `SCRIPT ERROR` e 0 `Parse Error`; só os erros de vazamento ao sair (modo headless). O log `[DBG6] cuts` mostra as chaves novas como `true`.
- [FATO] Exportação do `.pck` sem `ERROR`. `tools/check_pck_imports.py`: 10 495 imports, 1 sem resolver (`data/patrons.csv`, igual à v12).
- [FATO] Harness `mac_cost` (overworld, `--headless`, 900 quadros, cortes ligados): `physics_ms` oscila de 2,6 a 4,1 ms nas duas versões (v12: 2,61 e 4,03; v13: 4,11 e 2,54; v13 sem os três cortes de criatura: 2,68). É ruído; **não há direção mensurável** e isso NÃO prova ganho. A 30 Hz o Mac não reproduz os 2 ticks por quadro do console.

## Não feito, e por quê

- `props._window_mask` (759 ms), `_spawn_companion` (1 382 ms) e `weather._update_coverage` (~44 ms por `refresh`): trabalho de *streaming* de zona. Fatiá-los muda a ordem em que a cena aparece; sem medição que mostre qual fatia é segura, ficam como estão.
- Limitar o redesenho do HUD de batalha (`battle_hud.gd` 670): `MoveButton` e os demais filhos têm animação própria; reduzir a taxa mudaria o visual. Só o custo de alocação (`UiDraw.rounded`) foi atacado.
- Filtrar `queue_redraw()` do `PartyOrbs` por assinatura: o desenho depende de pulso, `hp_shown`, `flash`, hover e dicas de controle; um filtro errado deixa o HUD parado. Só a alocação de estilos foi cortada.
- Cache global de `UiKit.pill`: chamadores alteram o estilo devolvido.
- Diluir o prewarm e qualquer corte de GPU padrão: ver diagnóstico.
- Manter `creature.tscn` carregado para os companheiros: hipótese sem prova.

## O que NÃO foi verificado no console

- Todos os ganhos de ms (criaturas, PartyOrbs, HUD, boot). Perfil novo no Switch é o teste.
- Se `cut_cm_anim_lod` e `cut_cm_fastgate` reduzem de fato o `creature_manager` (de ~4,2 ms por chamada) e se a animação reentra sem salto perceptível.
- Se `cut_party_orbs_cache` e `cut_ui_style_cache` reduzem `PartyOrbs._draw` e `MoveButton._draw`.
- Se `cut_music_async` tira o quadro único de 500–600 ms do boot.
- Os quadros lentos de 240–300 s (streaming de zona + batalha): não há corte padrão que os ataque.
- `cut_sky_rad` e `cut_res540` (opt-in): aparência e ganho.
