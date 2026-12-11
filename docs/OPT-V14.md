# OPT-V14: loading sem redesenho, música do boot como na v12, companheiros de NPC com LOD

Base: v13. Gerado por `tools/apply_v14.py` (`tools/rebuild_v14_tree.sh`, `tools/build_v14_pck.sh`). Árvore: `work/port-v14-mobile`.
Saída: `dist/v14-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck` (594 641 440 bytes, sha256 `ed4fd1f0878e60f3b2ee3ccccc5eaf13ac9b4adbac2f7f609747b732cd31f8c8`). O `.nro` é o da v9 a v13, sem alteração.
Status: **pendente de medição no console.** Nenhum ganho em ms foi medido no Switch.

Os cortes de `Settings.cut` valem só no Switch. Cada um se desliga com um arquivo vazio `data/no_<chave>` no SD; `data/cut_all_off` desliga todos. `cut_music_async` passou a ser opt-in: liga com `data/cut_music_async`.

Rodadas usadas: v12 `work/profiler-20261208-230258`, v13 `work/profiler-20261210-010247` e `work/nxlink-debug-010236.log` (v13), `work/nxlink-debug-230241.log` (v12). Comparação completa: `python3 -I tools/compare_rounds.py work/profiler-20261208-230258 work/profiler-20261210-010247 --labels v12,v13`.

## Diagnóstico

### 1. Loading (`PkLoading._draw_ball`: 628 chamadas e 1,0 s na v12; 2 951 chamadas e 11,7 s na v13)

- [FATO] `cut_loading_cache` (v12) pôs a bola num `Control` filho e gira o nó com `_ball_node.rotation = _spin` todo quadro (`pk_loading.gd` 116–118 na v13). Ideia: girar a transformada e reaproveitar os comandos de desenho.
- [FONTE] Godot 4.7.2-stable, `scene/gui/control.cpp` L1634–1644: `Control::set_rotation` chama `queue_redraw()` sempre que o ângulo muda. `scene/2d/node_2d.cpp` L168–175 e L139–146: `Node2D::set_rotation` só atualiza a transformada (`canvas_item_set_transform`), sem redesenho. <https://github.com/godotengine/godot/blob/4.7.2-stable/scene/gui/control.cpp>, <https://github.com/godotengine/godot/blob/4.7.2-stable/scene/2d/node_2d.cpp>
- [FATO] Harness `tools/mac_loading_draws.gd` (Mac, headless, 300 quadros com o loading visível): v13 = 292 sinais `draw` da bola; v14 = 1; v14 com `no_cut_loading_n2d` = 291. O cache nunca valeu, nem na v12: a bola é redesenhada a cada quadro.
- [FATO] A hipótese de `cut_ui_style_cache` está descartada: `UiDraw._ball` (`ui_draw.gd` 248) não chama `rounded`; só `draw_circle`, `draw_colored_polygon`, `draw_line` e `draw_arc`.
- [FATO] Por que piorou da v12 para a v13: a tela de loading ficou visível muito mais tempo. No log da v13, `music_preload` levou 18 124 ms (pallet_town), 20 393 ms (route_1) e 10 194 ms (battle_wild); na v12, 527, 516 e 602 ms. `prewarm end` foi de t=60 992 ms (v12) para t=105 455 ms (v13), ~44 s a mais com a bola redesenhando todo quadro.
- [FATO] A espera vem de `cut_music_async` (v13, `prewarm.gd` 154–160): o laço espera `load_threaded_get_status` sair de "em andamento". No mesmo intervalo rodam os `preload_bg` de cenas (`pallet_town_interiors`, `overworld`, `route_1` etc., `dur_ms` de 33 a 50 s no log) e a música só termina depois deles.
- [HIPÓTESE] O custo por chamada (1,6 ms na v12; 4,0 ms na v13) subiu porque as threads de carga das cenas disputam CPU com a thread principal nessa fase. Não medido.

### 2. `dbg_v6.tload` com `cut_dbg_tload_lite=true` (246 chamadas, 2,4 s self)

- [FATO] O corte da v13 funciona: com `_on` e `_b_active` falsos, `tload` (`dbg_v6.gd` 274–278) só executa `ResourceLoader.load(path)`.
- [FATO] `meta.json` da rodada tem `native_calls: false`: o tempo nativo de `ResourceLoader.load` entra como *self* de `tload`. O 2,4 s é a leitura e a decodificação dos arquivos, não o código de diagnóstico.
- [FATO] Quem chama: `Audio.stream` (`audio.gd` 231), `PokemonSprites` (`pokemon_sprites.gd` 179, 203, 228, 331, 404, 409, 426), `Vfx` (`vfx.gd` 1087, 1677, 1783, 2118, 3407, 3539), `battle.gd` 1796 e 3695, `async_assets.gd` 12.
- [FATO] Distribuição na v13 (`tools/compare_rounds.py`, janelas desde o início da gravação): 0–30 s, 124 chamadas, 1 311 ms (`Prewarm._preload_audio`, efeitos sonoros do boot); 30–90 s, 73 chamadas, 1 047 ms (duas leituras de ~500 ms: música após a espera); depois de 90 s, 49 chamadas, 63 ms.
- Consequência: não há o que "desligar" em `tload`. O que dá para cortar é a espera da música (item 2 do "O que muda"); a leitura em si continua.

### 3. Criaturas (`Creature._physics_body` ~1,65 ms por chamada nas duas versões)

- [FATO] Janela 140–200 s da v13 (cidade): `_physics_body` 5 464 chamadas, self 2 216 ms, total 8 861 ms. Filhos com mais tempo: `_pmd_tick` 1 733 ms, `drive_velocity` 760, `_water_visual` 711, `Combatant.tick` 582, `water_clamp` 518, `_wander_logic` 324, `update_water_state` 320. O self inclui `move_and_slide` (nativo, `native_calls: false`).
- [FATO] `_wander_logic` só tem 915 das 5 464 chamadas: a maioria das simulações na cidade não é de selvagens.
- [FATO] `creature.gd` 1837: `sim_tier_locked()` devolve verdadeiro para todo modo que não seja `IDLE` ou `WANDER`. Em `creature_manager._tier_for` (v13 279) isso força o tier 0: simulação em todo tick de física, a qualquer distância e fora da tela.
- [FATO] Os companheiros de NPC (`world/npc_companion.gd`, criados por `town_visitor._spawn_companion` e `route_trainer`) ficam em `Mode.FOLLOW`. `viridian_city.tscn` tem 3 visitantes com `follower_species` (Pidgey, Caterpie, Rattata).
- [HIPÓTESE] Esses companheiros explicam parte da diferença de 8,5 contra 4,8 chamadas de `_physics_body` por quadro (cidade na v13, rota na v12). A profiler não separa por instância.
- [FATO] Harness `tools/mac_buddy.gd` (Mac, headless, 600 ticks de física, dois companheiros de teste): v13: 600 simulações a 5 m e 600 a 30 m; v14: 600 a 5 m e 50 a 30 m (tier 3); v14 com `no_cut_npc_buddy_lod`: 600 e 600.
- Não feito: baixar o custo por chamada de `_physics_body` (cortar `_water_visual`, `water_clamp` ou `move_and_slide` para criaturas longe). Cada um muda colisão, água ou aparência e não há medição que mostre qual é seguro.

### 4. Troca de zona (`_add_zone` 3,9 s, `world_builder.build` 3,1 s no mesmo quadro)

- [FATO] `world_builder.build` (v13 260) já é fatiado: cada etapa chama `_tick()` (480–493), que faz `await get_tree().process_frame` ao estourar `_slice()`. `_ready` (94) só chama `build()`; o 3,1 s de `_ready` é o trecho síncrono antes do primeiro `await` que de fato cede o quadro.
- [FATO] O self de `_add_zone` (zone_streamer 467) inclui `scene.instantiate()` e o `add_child` que dispara esse `_ready`; por isso 3,9 s aparecem no mesmo quadro.
- [FATO] O log da v13 não tem as marcas `P1Prof` por etapa; não dá para saber qual etapa antes do primeiro `await` custa os 3 s.
- [FATO] `ground_holes._ready` 663 ms e `set_holes` 500 ms, `weather._ready` 571 ms, `town_visitor._spawn_companion` 1 410 ms (`spawn_queue._drain`) e `foliage_cards.build` 1,3 s são quadros únicos de construção.
- Decisão: nada aplicado. Sem a etapa culpada, fatiar muda a ordem em que a cidade aparece sem prova de ganho. Próximo passo: rodada com `P1Prof` ligado na rota fixa (`docs/ROTA-MEDICAO.md`).

## O que muda

| Item | Chave | Arquivo (linhas na v14) | Efeito | Risco | Como desligar |
|---|---|---|---|---|---|
| Bola do loading em `Node2D` | `cut_loading_n2d` | `ui/kit/pk_loading.gd` 30, 38–45, 127–128, 140–141 | Com `cut_loading_cache` ligado, a bola é um `Node2D` filho posicionado no centro (`position = ball`) e girado por `rotation`. Desenho idêntico ao caminho sem cache (`draw_set_transform(ball, _spin)` + `Rect2(-11, -11, 22, 22)`). A bola só é redesenhada quando muda a versão da UI. | Baixo. Mesmo retângulo e mesmo ângulo; não conferido em tela no console. | `data/no_cut_loading_n2d` (volta ao `Control` da v12/v13) |
| Música do boot como na v12 | `cut_music_async` agora opt-in | `front/prewarm.gd` 154; `settings.gd` 166 | Sem o arquivo, `audio.stream("music/…")` volta a carregar de forma síncrona (~0,5 s por faixa na v12) e a tela de loading não espera a fila de threads (~48 s na v13). | Baixo: é o comportamento medido da v12, com quadros únicos de ~500 ms atrás da tela de loading. | Para a espera da v13: `data/cut_music_async` |
| Companheiros de NPC com LOD | `cut_npc_buddy_lod` | `creature_manager.gd` 128, 143, 237, 281, 294–296; `world/npc_companion.gd` 12–15 | Companheiro de NPC em `FOLLOW`, fora de batalha, sem conversa, sem cutscene e com treinador válido deixa de travar o tier 0. Entra nos tiers de distância e frustum como um selvagem: perto do jogador (< 9,8 m com `cut_creature_range`) continua tier 0; longe, roda a cada 2–12 ticks; fora da tela a mais de 45 m congela (tier 4); tier ≥ 3 usa `anim_lod`. Seguidores do jogador, capturas e batalhas não mudam. | Baixo. Um companheiro fora da tela pode chegar atrasado ao NPC e alcançar em seguida (velocidade 1,6). Na volta à tela, o tier é reavaliado em até 4 quadros. | `data/no_cut_npc_buddy_lod` |
| Versão e log | (interno) | `dbg_v6.gd` 6 (`VERSION` = v14); `settings.gd` 164–166 | O log `[DBG6] cuts` mostra `cut_loading_n2d`, `cut_npc_buddy_lod` e `cut_music_async`. | Nenhum. | — |

`cut_dbg_tload_lite` continua como na v13; não há mudança em `tload`.

Cortes opt-in herdados, ainda desligados: `data/cut_sky_rad`, `data/cut_res540`, e agora `data/cut_music_async`.

## Ferramentas

- `tools/compare_rounds.py`: compara duas rodadas por janela de 30 s (quadros por segundo, `frame_ms` médio e p95, `script_ms`, `physics_ms`, nós, draw calls) e pelas funções principais (chamadas, total, ms por chamada, delta), sem o número da linha na chave. `--align "player.gd _process"` põe t=0 no primeiro quadro com o jogador e mostra quanto cada rodada levou até ali. Resultado v12 × v13: `work/out-v14/compare-v12-v13.txt`.
- `tools/mac_loading_draws.gd` e `tools/mac_buddy.gd`: harnesses de medição no Mac. Instale com `tools/mac_harness_install.py` numa cópia de medição, nunca na árvore de entrega. `mac_buddy` lê a meta `_sim_n`; a cópia de medição precisa de uma linha `set_meta("_sim_n", int(get_meta("_sim_n", 0)) + 1)` no início de `Creature.sim`.

## Validação no Mac (direção apenas)

- [FATO] Godot 4.7.2, harness `check_scripts` (cópia de medição, cortes ligados por `user://switch_cuts`): 488 scripts, 4 falhas, as mesmas da v13 (`ball_lab.gd`, `move_feel_lab.gd`, `move_lab.gd`, `ui/demo_end_card.gd`, scripts de laboratório e demo).
- [FATO] `godot --headless --quit-after 900` na árvore v14 e `--main-pack` do `.pck` exportado (300 quadros): 0 `SCRIPT ERROR` e 0 `Parse Error`; o log `[DBG6] cuts` mostra `cut_loading_n2d=true cut_npc_buddy_lod=true cut_music_async=false`.
- [FATO] Exportação sem `ERROR`. `tools/check_pck_imports.py`: 10 495 imports, 1 sem resolver (`data/patrons.csv`, igual à v12 e à v13).
- [FATO] Harnesses: loading 292 → 1 redesenho da bola em 300 quadros; companheiro a 30 m 600 → 50 simulações em 600 ticks (detalhes acima).
- [FATO] `mac_cost` (overworld inicial, 900 quadros, duas rodadas cada): v13 `physics_ms` 3,5 e 6,1; v14 4,1 e 15,7 (uma rodada com pico `max_ms` 92,9). É ruído: a cena do harness não tem companheiros de NPC e o loading não aparece. **Não há direção mensurável** no Mac e isso NÃO prova ganho nem perda.

## O que NÃO foi verificado no console

- Duração da tela de loading e tempo até o jogo na v14 (esperado próximo da v12: `prewarm end` ~61 s).
- Se a bola do loading fica visualmente igual (mesma posição e giro) no Switch.
- Quantas simulações por quadro caem em Viridian com `cut_npc_buddy_lod`, e se os companheiros acompanham os NPCs sem salto visível ao reentrar na tela.
- Qualquer ganho em ms. Os quadros únicos da troca de zona (3–4 s) continuam; ver item 4.
