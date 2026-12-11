# OPT-V16: fade de prédios mais barato, botões de golpe por mudança, foco do jogador, companheiro em thread, descarga da overworld

Base: v15b. Gerado por `tools/apply_v16.py` (`tools/rebuild_v16_tree.sh`, `tools/build_v16_pck.sh`). Árvore: `work/port-v16-mobile`.
Saída: `dist/v16-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 685 244 bytes, sha256 `40e70bd8852e75a1f83c4cb4e86430daa6f9d28d248c11ee0a44195fb2904681`. O `.nro` é o da v9 e não muda.
Status: **pendente de medição no console.** Nenhum ganho em ms foi medido no Switch.

Rodadas usadas (v15 no Switch): `work/profiler-20261210-104706` (rota fixa) e `work/profiler-20261210-105158` (540p + `cut_sky_rad`). Na rodada 105158 a GPU média caiu de 6,3 para 4,7 ms e o quadro não melhorou: a GPU não é o limite, o tempo de script domina.

## Como desligar

Cada corte novo é ligado por padrão só no Switch (`Settings.cut`, como na v15). Para desligar um corte: `--no-cut=<chave>` na linha de comando ou o arquivo `data/no_<chave>`. O corte opt-in `cut_unload_reap` vem desligado; para ligar: `--cut=cut_unload_reap` ou o arquivo `data/cut_unload_reap`.

## Diagnóstico

### 1. `camera_rig._fade_buildings` (5,9 ms por chamada)

- [FATO] Rodada 104706: 501 chamadas, 5,88 ms por chamada.
- [FATO] Pelo código, cada chamada avalia cerca de 88 nós em `_fade_target`. Em cada nó, `_cam_axes` e `_cam_span` alocam arrays e `_in_battle_view` lê de novo o viewport e o fov.
- O corte calcula eixos, tan(pitch), viewport, fov e o estado de batalha uma vez por chamada. O span vai para um `PackedFloat32Array` fixo, sem alocar. A lógica por nó é a mesma.

### 2. `battle_hud` `MoveButton._draw` (3,3 ms por chamada)

- [FATO] `battle_hud._p8_process_207` chama `queue_redraw()` em todos os filhos a cada quadro, então os quatro botões de golpe redesenham sempre, mesmo parados.

### 3. `player._process` (2,6 ms)

- [FATO] Dos 2 583 ms de `_advance`, 1 329 ms são 3 quadros de `Battle.engage` (início de batalha, que não muda).
- [FATO] `_update_npc_focus` custa 0,36 ms por chamada no Switch. O corte só lê `global_position` e `facing_vector()` uma vez. O ganho esperado é pequeno.

### 4. Troca de zona

- [FATO] `town_visitor._spawn_companion`: 1 533 ms de self no Switch. No Mac, o `load` sem cache do script `npc_companion.gd` leva 59 ms; `instantiate` leva 0,08 ms e `add_child` 2 ms.
- [FATO] `_paths`: 0,1–0,4 ms por zona no Mac com as máscaras em cache; decodificar as 36 máscaras leva 18–21 ms no total. Não fatiado.
- `_add_zone` e `world_builder.build`: o custo é instanciação nativa. `ground_holes._ready` e `weather._ready` rodam uma vez, atrás da tela de carregamento. Não fatiados (ver "Não feito").

### 5. Travada de 13,7 s depois de perder a batalha (t≈241 s, rodada 105158)

- [FATO] Quadro 5118: 13 688 ms, dos quais 64 ms de script. Ocorre dentro de whiteout → `go_to_at` (fade 0) → `queue_free` da overworld. A árvore passa de 14 435 para 93 nós.
- [FATO] Depois vêm `PokemonSprites.trim` (784 ms) e `props.trim_unused` (331 ms).
- [FATO] O Mac libera cerca de 12 100 nós em 43–64 ms; a travada não se reproduz.
- [HIPÓTESE] A destruição nativa de recursos de render e GPU é lenta no Switch.
- A v16 grava sempre a linha `[DBG6] unload_free` (ms, quadros, nós e objetos antes e depois) para confirmar no console. A liberação fatiada fica opt-in.

## O que muda

| Item | Chave | Arquivo (linhas na v16) | Efeito | Risco | Como desligar |
|---|---|---|---|---|---|
| Fade de prédios com eixos por chamada | `cut_fade_lite` | `camera_rig.gd` 501–590 (membros `_fl_*`, `_fl_prep`, `_fl_span`, `_fl_view`, `_fl_target`), 592–610 (`_fade_buildings`) | `_fl_prep()` calcula eixos, tan(pitch), tan das árvores, batalha, `cam_along` e meia largura do fov uma vez. `_fl_target` repete a lógica de `_fade_target` sem alocar. | Baixo. No Mac, 0 divergências entre `_fade_target` e `_fl_target` (fora e dentro de batalha). Uma mudança futura em `_fade_target` precisa ser repetida em `_fl_target`. | `--no-cut=cut_fade_lite` ou `data/no_cut_fade_lite` |
| MoveButton redesenha só quando muda | `cut_move_btn_dirty` | `ui/battle_hud.gd` 670–675 (laço), 1617–1658 (`_v16_sig`, `v16_redraw_if_dirty`, `v16_needs_redraw`) | O laço do HUD chama `v16_redraw_if_dirty` adiado (depois de todos os `_process`, antes de desenhar). O botão compara uma assinatura do que `_draw` lê: tamanho, visível, toque, item, golpe, PP, custo, cansaço, seleção, recarga, nome, tipo, texto da recarga e largura exata da barra. Com animação (press, ready, ring, sweep, flash, safari, prepare) redesenha todo quadro. Redesenha de qualquer jeito a cada 30 quadros. Os outros filhos não mudam. | Baixo. Um campo novo que `_draw` venha a ler e não esteja na assinatura atrasa até 30 quadros. | `--no-cut=cut_move_btn_dirty` ou `data/no_cut_move_btn_dirty` |
| Foco de NPC com posição lida uma vez | `cut_focus_lite` | `player.gd` 591–593 (desvio), 688–785 (`_v16_focus_lite`) | Cópia de `_update_npc_focus` com `global_position` e `facing_vector()` em variáveis locais. Mesmo resultado. | Baixo. Uma mudança futura em `_update_npc_focus` precisa ser repetida na cópia. | `--no-cut=cut_focus_lite` ou `data/no_cut_focus_lite` |
| Script do companheiro por thread | `cut_companion_preload` | `world/town_visitor.gd` 24–25, 29–35 | Se `npc_companion.gd` não está em cache, `_spawn_companion` espera `AsyncAssets.resource` (padrão que o projeto já usa) e confere `is_inside_tree` antes de seguir. O script fica preso em `_keep` até o `load`. | Baixo. O companheiro pode aparecer alguns quadros depois na primeira vez. Sem thread, `AsyncAssets` carrega direto, como antes. | `--no-cut=cut_companion_preload` ou `data/no_cut_companion_preload` |
| Log da descarga | (sempre) | `transitions.gd` 222–232 | `[DBG6] unload_free ms quadros nos objetos reap` em volta da espera do `queue_free` da cena antiga. | Nenhum. | — |
| Liberação fatiada da cena antiga (opt-in) | `cut_unload_reap` | `transitions.gd` 192–214 (`_v16_reap`), 224–226 | Só com a tela preta (`_unload_current`). Tira a cena antiga da árvore com `remove_child` e libera folhas em lotes de 6 ms por quadro. Grava `[DBG6] unload_reap`. | Médio. Muda a ordem de liberação. Sem o `remove_child`, o streamer guardava zonas já liberadas (`SCRIPT ERROR` corrigido antes do build). No Mac não reduz o tempo total. | Vem desligado. Ligar: `--cut=cut_unload_reap` ou `data/cut_unload_reap` |
| Versão e log | (interno) | `dbg_v6.gd` 6 (`VERSION` = v16); `settings.gd` 204–206 | `[DBG6] cuts` lista as chaves novas e `cut_unload_reap=false`. | Nenhum. | — |

## Não feito

- Fatiar `_add_zone` e `world_builder.build`: o custo é `instantiate` nativo; fatiar exigiria `await` dentro de funções síncronas e mudaria a ordem em que a zona aparece.
- `_paths`: custa 0,1–0,4 ms por zona no Mac. Não há evidência de que pese no Switch.
- `ground_holes._ready` (0,7 s) e `weather._ready` (0,6 s): rodam uma vez atrás da tela de carregamento.
- Mudar `PokemonSprites.trim` e `props.trim_unused` depois da derrota: falta medir no console quanto da travada é deles.

## Validação no Mac (direção apenas)

Evidência em `work/meas-v16` (harness `tools/mac_v16.gd`, só em cópias de medição) e `work/meas-v16-paths`.

| Verificação | Resultado |
|---|---|
| `check_scripts` na v16 | [FATO] 488 scripts, 4 falhas, as mesmas da v13 a v15 (`ball_lab`, `move_feel_lab`, `move_lab`, `ui/demo_end_card`) |
| Import e export | [FATO] import 0 `ERROR`; export rc=0, 0 `ERROR` |
| `_fade_target` × `_fl_target` | [FATO] 0 divergências em 2 664–2 776 avaliações (666–694 nós, fora e dentro de batalha) |
| `_fade_buildings` por nó | [FATO] 1,04 → 0,65 ms por passada (outra rodada: 0,45), cerca de −37 % |
| `_fade_buildings` em batalha (56 nós em `_fading`) | [FATO] 0,64–0,72 → 0,40 ms, cerca de −40 % |
| Redesenhos de MoveButton (Vulkan, 240 quadros) | [FATO] 960 → 64 (−93 %); v15b 844–960 |
| Conteúdo dos botões | [FATO] pixels diferentes entre quadro normal e redesenho forçado: 114 com o corte, 209 sem; controle (flash=1) cerca de 18 000 |
| `_update_npc_focus` | [FATO] 0,075 → 0,065 ms por chamada |
| Companheiro | [FATO] as duas versões criam 3 companheiros em viridian_city; A/B do tempo da zona inconclusivo (quadros de 25–200 ms de ruído) |
| Descarga (`goto`) | [FATO] `unload_free ms=43 nos=12141->89`; com reap `nos=12034 quadros=10 pior_ms=9.6 total_ms=64`, sem `SCRIPT ERROR` |
| `.pck` headless, 1 800 quadros, cortes ligados | [FATO] 0 `missing path mask`, 0 `SCRIPT ERROR`; linha de cortes com os 4 em true e `cut_unload_reap=false` |
| Caminho de terra visível | [FATO] quadro 359 (write-movie): v16 × v15b 1,9 % dos pixels amostrados diferentes; v16 × v15 (sem caminho) 29,6 %; controle v15b × v15 31,0 % |

Os números do Mac não preveem o ganho no Switch.

## Não verificado

- Nada foi medido no console: nem o custo por chamada de `_fade_buildings`, `MoveButton._draw` e `player._process`, nem a mediana do quadro.
- Se o visual dos botões de golpe fica igual no Switch durante toda a batalha.
- O ganho de `cut_companion_preload` no Switch.
- A causa da travada de 13,7 s continua [HIPÓTESE]. Não está provado que `cut_unload_reap` reduza o tempo total; no Mac ele não reduz.
