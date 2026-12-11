# OPT-V15: cortes por argumento, loading e PartyOrbs sem redesenho por quadro, custo na cidade, rim da troca de zona

Base: v14. Gerado por `tools/apply_v15.py` (`tools/rebuild_v15_tree.sh`, `tools/build_v15_pck.sh`). Árvore: `work/port-v15-mobile`.
Saída: `dist/v15-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck` (tamanho e sha256 em `docs/CHANGES.md`, seção v15). O `.nro` é o da v9 a v14, sem alteração.
Status: **pendente de medição no console.** Nenhum ganho em ms foi medido no Switch.

Rodadas usadas: v13 `work/profiler-20261210-010247`, v14 `work/profiler-20261210-090736` e `work/nxlink-debug-090720.log` (rota fixa: Rota 1 → Viridian, duas batalhas). Comparação: `python3 -I tools/compare_rounds.py work/profiler-20261210-010247 work/profiler-20261210-090736 --labels v13,v14 --align "player.gd _process"`.

## Cortes por argumento de linha de comando

`Settings.cut` lê, uma vez, `OS.get_cmdline_args()` e `OS.get_cmdline_user_args()` (`settings.gd` 86–123 na v15).

| Argumento | Efeito |
|---|---|
| `--cut=<chave>` | liga o corte |
| `--cut=<chave1>,<chave2>` | vários de uma vez |
| `--no-cut=<chave>` | desliga o corte |
| `--no-cut=all` | desliga todos (igual a `data/cut_all_off`); um `--cut=<chave>` explícito ainda vence |

Ordem de prioridade: `cut_override` (teste A/B no código) > argumento por chave > `--no-cut=all` > arquivos em `data/` (`cut_all_off`, `no_<chave>`, `<chave>`) > padrão (ligado só no Switch). Repetido, vale o último argumento.

Uso pelo nxlink (sem tirar a SD):

```
env EXTRA_ARGS='-- --cut=cut_res540 --no-cut=cut_grass_grid2' tools-nxlink/run-debug.sh
```

- [FONTE] Godot, `OS.get_cmdline_user_args`: argumentos depois de `--` são ignorados pelo motor e reservados ao usuário; `get_cmdline_args` devolve os que vêm antes, menos os que o motor consome. <https://docs.godotengine.org/en/stable/classes/class_os.html#class-os-method-get-cmdline-user-args>
- [FATO] Mac, Godot 4.7.2: `--cut=cut_res540 --no-cut=all` antes de `--` e `-- --no-cut=cut_fps --cut=cut_res540` depois funcionam (log abaixo).
- [HIPÓTESE] No Switch os argumentos do nxlink chegam a `get_cmdline_args` (o `--remote-debug` já chega pelo mesmo caminho). Use a forma com `--` para não depender disso.

Log novo, logo depois de `[DBG6] cuts`:

```
[DBG6] cut_src args=[--no-cut=cut_fps --cut=cut_res540] (demais: padrao) cut_fps=false:arg cut_res540=true:arg
```

Cada corte consultado que não veio do padrão aparece com a origem: `arg`, `arg:all` ou `arquivo`.

## Diagnóstico

### 1. Loading (`PkLoading._draw` 1 240 chamadas, 4,9 s, 3,9 ms por chamada na v14)

- [FATO] Por janela de 10 s da v14, `PkLoading._draw` acompanha `PkLoading.stage` e `transitions._change_scene` quase 1 para 1: 60 s 268/277/277, 70 s 502/502/502, 80 s 335/335/335 (`script_funcs.csv`).
- [FATO] `transitions.gd` 214–223: o laço de `_change_scene` espera `load_threaded_get_status` e chama `_loading.stage(prog[0] * 0.5)` a cada quadro. `pk_loading.gd` 91–93 (v14): `stage()` sempre chama `queue_redraw()`, mesmo com o mesmo valor. No log, a espera foi de t=65 s a t=102 s (`preload_bg overworld.tscn dur_ms=39440`).
- [FATO] O custo vem de `UiDraw.bar` e `UiDraw.rounded` dentro de `_draw`: `rounded` teve 5 526 chamadas e 5,4 s entre 60 e 100 s da rodada, 0,53 ms por chamada (o tempo nativo de `draw_style_box` entra como self: `native_calls: false`).
- O giro da bola não redesenha mais o painel desde a v14 (`_draw_ball_n2d` 2 chamadas na rodada).

### 2. PartyOrbs (`_draw` 4,8 ms por chamada, 695 chamadas)

- [FATO] `party_orbs.gd` 222 (v14): `_p8_process_222` termina com `queue_redraw()` incondicional. Com o painel visível, o painel inteiro (6 slots, `_draw_slot` 0,7 ms cada) é redesenhado a cada quadro.
- [FATO] `_draw` lê: tamanho e alfa do painel (escala, toque), versão da paleta, `_hover`, por slot estado (`orb_state`), `hp_shown`, `hp`, `flash`, PP (`_pp_pool`, `PpWarning.state`), nível, nome, espécie, shiny, `default_wild`/`default_assist`, `is_controlled`, rótulo de tecla. Animações dependem de `_t`: pulso de "fighting" e "evolving", pulso de PP em `REST`, e o deslize do nome (`_name_t`).
- [FATO] `game.gd` 1297: o PP regenera continuamente fora de batalha, então o valor exato muda a cada quadro.

### 3. Cidade (mediana 79–100 ms após 90 s na v14)

- [FATO] `tall_grass._candidates` (v14 355–385): a lista e a grade de candidatos já são `static` e reconstruídas uma vez por quadro. Na v14: 7 765 chamadas, self 1 106 ms; `_cell` 213 096 chamadas (≈116 candidatos por reconstrução, jogador + companheiros + grupos `wild` e `npc`).
- [FATO] Microbenchmark no Mac (116 `Node3D` em grupos): ler os grupos 7,8 µs por quadro; montar a grade (posição global, célula, dicionário) 52,5 µs. A grade é ~87 % do custo; guardar só a lista dos grupos não resolve.
- [FATO] `player._update_npc_focus` (v14 590): self 660 ms em 913 chamadas (0,72 ms). Para cada NPC chama `focus_reach()` e calcula `facing_vector()` antes de saber a distância; para cada selvagem chama `visible`, `alive()` e `peace_timer` antes da distância. Alcances: `focus_reach` 2,0 (padrão), 2,2 (`bench_seat.gd` 34) ou 3,4 (`static_mon.gd` 235); selvagem até `ENGAGE_RANGE_WATER` = 4,5.
- [FATO] `wild_nameplate._p8_process_235` chama `Game.state.breeder_level()` por placa e por quadro: `GameState.breeder_level` 19 559 chamadas e 405 ms, `BreederLevel.level_for_exp` 354 ms.
- [FATO] `spawn_zone._physics_process`: ~23 instâncias por tick, 0,092 ms por chamada em média, já com `cut_spawn_far` e `cut_spawn_once`; o total inclui surtos (`_spawn_group` 1 284 ms, `_transition_tick` 987 ms). Sem mudança nesta versão.
- [FATO] `creature_manager._p8_physics_6` 6,7 ms por chamada e `Creature._physics_body` 1,75 ms: sem mudança (ver "Não feito").

### 4. Troca de zona (pior quadro ~4 s)

- [FATO] Pior quadro da v14 (t=109 178 ms, frame 2647), somando o self das funções: 7,5 s. `_add_zone` self 3 774 ms (instanciação nativa da cena da zona) e `world_builder._ready` → `build` 3 048 ms, dos quais `_plateaus` → `round_rim.place` 1 723 ms (`_triangle` 5 044 chamadas, `_normal` 15 132, `height_at` 71 210) e `_ledge_lines` 498 ms.
- [FATO] Segundo pior (t=121 665): `_add_zone` self 1 748 ms, `build` self 1 307 ms, `props._scene` 373 ms, `cliff_wall.build` 331 ms.
- [FATO] `round_rim.build` calcula a normal (4 `height_at`) para cada vértice de cada triângulo. O mesmo vértice aparece em até 6 triângulos, e a normal depende só da posição.
- [FATO] `town_visitor._spawn_companion` 1 525 ms self num quadro (t=123 364) e o quadro de `weather._ready`/`ground_holes._ready` (t=103 882, 2,7 s) ficam atrás da tela de loading. Sem mudança.

## O que muda

| Item | Chave | Arquivo (linhas na v15) | Efeito | Risco | Como desligar |
|---|---|---|---|---|---|
| Cortes por argumento | — | `settings.gd` 86–123, 208–211 | Ver seção acima. | Baixo: sem argumento, o resultado é o mesmo da v14. | — |
| Loading só redesenha quando o progresso visível muda | `cut_loading_stage` | `ui/kit/pk_loading.gd` 31–32, 41, 91–102, 148 | `stage()` compara (modo, percentual inteiro, largura da barra em px, tamanho) com o que foi desenhado por último e só então chama `queue_redraw()`. `begin()`, a troca de versão da UI e o primeiro quadro visível continuam redesenhando. | Baixo. A barra avança em passos de 1 px em vez de fração de pixel. | `data/no_cut_loading_stage` ou `--no-cut=cut_loading_stage` |
| PartyOrbs por assinatura | `cut_party_orbs_dirty` | `ui/party_orbs.gd` 222–263 | `_process` monta uma assinatura de tudo o que `_draw` lê (barras de HP e PP em px) e só redesenha quando ela muda. Com animação em curso (HP andando, flash, nome aberto, luta, evolução, pulso de PP em `REST`), redesenha todo quadro como antes. | Baixo. As barras avançam em passos de 1 px. Um campo novo que `_draw` venha a ler e não esteja na assinatura ficaria sem atualizar até a próxima mudança. | `data/no_cut_party_orbs_dirty` |
| Grade do capim a cada 2 quadros | `cut_grass_grid2` | `tall_grass.gd` 95–98, 331–343, 370–391 | A lista e a grade de selvagens e NPCs são refeitas em quadros alternados (células de 16 m; o teste final `_near` usa a posição do quadro). Jogador e companheiros ficam fora da grade e são testados sempre com a posição do quadro. | Baixo. Um selvagem ou NPC que entra no alcance de um capim pode empurrá-lo 1 quadro depois; um recém-criado entra na lista no quadro seguinte. Jogador e companheiros não mudam. | `data/no_cut_grass_grid2` |
| Foco de NPC com filtro de distância | `cut_focus_prefilter` | `player.gd` 581, 601–606, 624–627 | Descarta NPC a ≥ 3,5 m e selvagem a ≥ 4,5 m (plano XZ) antes das chamadas de método. Os alcances máximos são 3,4 m e 4,5 m, então o resultado é idêntico. | Baixo. Um `focus_reach()` novo acima de 3,5 m seria cortado. | `data/no_cut_focus_prefilter` |
| Nível de criador por quadro | `cut_nameplate_lv` | `ui/wild_nameplate.gd` 100–113, 142 | `breeder_level()` é lido uma vez por quadro para todas as placas. | Baixo. Sem efeito visível (o nível muda só com experiência). | `data/no_cut_nameplate_lv` |
| Normal do rim por vértice | `cut_rim_normal_cache` | `world/terrain/round_rim.gd` 46–57, 72, 79–86 | `build` guarda a normal por posição do vértice durante a construção e limpa ao final. Mesma função, mesma entrada: resultado bit a bit igual. | Baixo. Malha idêntica no Mac (abaixo). Platôs `fractured` (`rock_rim`) não mudam. | `data/no_cut_rim_normal_cache` |
| Versão e log | (interno) | `dbg_v6.gd` 6 (`VERSION` = v15); `settings.gd` 205–211 | `[DBG6] cuts` lista as chaves novas; `[DBG6] cut_src` mostra os argumentos e a origem de cada valor. | Nenhum. | — |

Cortes opt-in herdados, ainda desligados: `cut_sky_rad`, `cut_res540`, `cut_music_async`. Agora podem ser ligados por argumento (`--cut=cut_res540`).

## Não feito

- Fatiar `round_rim.build`, `_ledge_lines` ou a instanciação em `_add_zone` (3,8 s nativo): exigiria `await` dentro de funções síncronas chamadas por `world_builder`, e mudaria a ordem em que a zona aparece. O cache de normais corta só a parte do rim.
- `town_visitor._spawn_companion` (1,5 s num quadro): sem medição de qual parte do `instantiate` custa.
- `creature_manager` e `Creature._physics_body`: o custo por chamada inclui `move_and_slide` nativo; cortar água, colisão ou animação muda o comportamento perto do jogador.
- `spawn_zone`: já tem corte por distância; o restante são surtos de criação.

## Validação no Mac (direção apenas)

- [FATO] Godot 4.7.2, harness `check_scripts` numa cópia de medição com os cortes novos ligados por argumento: 488 scripts, 4 falhas, as mesmas da v13 e da v14 (`ball_lab.gd`, `move_feel_lab.gd`, `move_lab.gd`, `ui/demo_end_card.gd`).
- [FATO] `godot --headless --quit-after 900` na árvore v15 com e sem argumentos: 0 `SCRIPT ERROR`, 0 `Parse Error`. Os únicos `ERROR` são vazamentos ao sair (`resources still in use at exit`).
- [FATO] Loading (harness com `PkLoading`, 300 quadros, `stage()` todo quadro): progresso parado, 284 redesenhos (v14) → 1 (v15); progresso subindo de 0 a 50 % em 300 quadros, 285 (v15 com `--no-cut=cut_loading_stage`) → 105.
- [FATO] Overworld inicial, 600 quadros parados, duas rodadas por modo (cortes novos ligados × desligados por argumento): PartyOrbs 600 → 2 redesenhos; `_walkers_near` em 14 capins 161 e 174 → 115 e 118 µs por quadro; `_update_npc_focus` 105 e 139 → 48 e 51 µs por chamada (38 NPCs, ~105 selvagens).
- [FATO] `round_rim.build` (platô sintético, média de 5): 76–79 ms → 29–31 ms, `surface_get_arrays` iguais com e sem o corte.
- Os números do Mac não preveem o ganho no Switch.

## O que NÃO foi verificado no console

- Se os argumentos do nxlink chegam a `Settings.cut` no Switch e se o log `[DBG6] cut_src` aparece.
- Quantas vezes `PkLoading._draw` e `PartyOrbs._draw` rodam no Switch, e se o visual (barra, orbes, pulsos) fica igual.
- O empurrão do capim por selvagens e NPCs com `cut_grass_grid2`.
- O tempo do quadro de troca de zona e qualquer ganho em ms.
