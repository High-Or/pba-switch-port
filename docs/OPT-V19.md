# OPT-V19: port e otimizações levados do jogo 0.6.2 para o 0.9.0

Base: jogo 0.9.0 (`.pck` do Mac, 643 413 260 bytes, sha256 `4f3e5bdee7be7cf5be67af79db3314a1ae765c828182aadb84a551b3a46ad807`) com a cadeia v1..v18b reaplicada e `tools/apply_v19.py`.
Scripts: `tools/rebuild_v19_tree.sh`, `tools/build_v19_pck.sh`, `tools/apply_v19_base.py`, `tools/adapt_v19.py`, `tools/apply_<passo>_v19.py`, `tools/apply_v19.py`. Árvore: `work/port-v19-mobile`.
Saída: `dist/v19-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 766 185 536 bytes, sha256 `ff69409ccc05cc8ceb818f47385bf947f4f7132d82162350ec60ff1d9e28a350`.
Status: **pendente de teste no console.** Validado só no Mac, com o binário de release 4.7.1 do jogo 0.9.0.

## 1. Recuperação e formato

- [FATO] O `.pck` 0.9.0 é GDPC formato 4, motor 4.7.1, 24 733 entradas. O bytecode é da revisão 4.5.0-stable (`ebc36a7`), a mesma da 0.6.2.
- [FATO] A recuperação usou o GDRE Tools v2.7.4, a mesma versão de `docs/PLAN.md` (sha256 conferido): 583 scripts descompilados sem falha. 11 929 arquivos importados foram convertidos; 3 conversões falharam (`prize-wheel.glb`, como na 0.6.2) e 690 foram com perda.
- [FATO] O `.pck` exportado pelo editor 4.7.2 tem cabeçalho `GDPC (4, 4, 7, 2)`, igual ao da v18b. O `.nro` de `dist/debug-nro3` declara `v4.7.2.stable.custom_build`, então lê esse formato e esse bytecode.
- [FATO] `tools/check_pck_imports.py`: 10 795 `.import`, 10 794 resolvidos. O único não resolvido é `data/patrons.csv`, como na v18b. As 244 texturas VRAM vão em `s3tc` e `etc2`, como na v18b.
- [FATO] Tamanho: a v18b soma 124 MB ao `.pck` original 0.6.2 e a v19 soma 123 MB ao 0.9.0 (as variantes ETC2 e os arquivos da cadeia).

## 2. O que mudou da 0.6.2 para a 0.9.0

Comparação das árvores recuperadas (`work/recovered-scripts` e `work/recovered-090-scripts`, `work/port-v18b-mobile` e `work/recovered-090`).

- Scripts: 30 novos, 0 removidos, 94 alterados. As maiores mudanças estão em `game.gd`, `battle.gd`, `story.gd`, `progression.gd`, `battle_hud.gd`, `combatant.gd` e `world_builder.gd`.
- Scripts novos: `abilities`, `pickup`, `slots`, `story/mewtwo_*`, `name_rater`, `finale_arena`, `ui/ball_qte`, `boss_bar`, `move_wheel`, `nickname_flow`, `quick_slot_popup`, `front/save_transfer_flow`, `world/articuno_mist`, `moltres_flames`, `water_current`, `spin_floor`, `lift_*`, `gym_gate`, `zoo_pen`, e `error_logger`/`errors` do duckpanel.
- Outros arquivos: 1 184 novos (202 `.tscn`, 182 `.png`, 100 `.glb`, 26 `.json`, 5 shaders), 8 removidos e 520 alterados. Os removidos incluem Seafoam East/Lake/West, `SSAnneDeck`, `encounters/seafoam.json` e `export_presets.cfg`.
- Áreas novas: blocos de Celadon e Saffron, Caverna de Cerulean, Seafoam 1F–B4F e Nest, interiores da Rota 18, Esconderijo Rocket B3F/B4F e elevador, casas de Vermilion e Cinnabar, vulcão de Moltres, mirantes das rotas 11, 12, 15, 16 e 18.
- `project.godot`: versão 0.9.0, os mesmos addons (beckett, duckpanel, discord-rpc-gd, webrtc_native), Jolt. Nenhum addon nativo novo, então nenhum stub novo. Entrou `[debug] gdscript/always_track_call_stacks=true`; ver seção 6.
- Rede: os usuários de `HTTPRequest` (`analytics`, `league_net`, `battle_tower`, `daily_tower`, `daily_upload`, `gift_server`, `net`) já existiam na 0.6.2. A regra de `docs/CHANGES.md` (HTTPS continua) vale igual. `analytics.gd` testa `duckpanel == null` antes de cada uso, então funciona sem o addon, que `apply_changes.py` remove.
- Save: `save_compat.gd` mantém `MIN_VERSION = 0.4.0`. A 0.9.0 só acrescenta `export_text`, `validate_import` e `import_text`. O save da rota (`work/save-rota/save.json`, `game_version` 0.6.2a) passa em `validate_import` e continua no jogo (seção 5).
- Máscaras de caminho: o `.pck` 0.9.0 já traz `data/masks` como PNG cru e sem `.import` (35 PNG: saem cinnabar e fuchsia, entra route_19).

## 3. Cadeia v1..v18b reaplicada

Cada passo usa `tools/apply_<passo>_v19.py` se existir, senão o script original sem mudança. `tools/adapt_v19.py` roda o script original com substituições exatas (cada uma tem de aparecer uma vez) e renumera os `_p8_<process|physics>_<sid>` pela lista `data/prof_v8_names.json` da árvore (282 scripts na 0.6.2, 297 na 0.9.0).

| Passo | Resultado | O que mudou |
| --- | --- | --- |
| base (`apply_v19_base.py`) | novo | Apaga os artefatos do GDRE (`.autoconverted`, `.assets`, `gdre_export.log`) e grava o `export_presets.cfg` "Switch pack" da v1. A 0.9.0 não traz esse arquivo |
| changes (v1), v2, v3, v4, v5, v6 | limpo | v2 volta a achar exatamente 244 texturas VRAM |
| v61 | adaptado | `battle.gd` tem um `load("res://scripts/trainers.gd").get_def(tid)` a mais: 18 cargas envolvidas em vez de 17 |
| v7, v7b, v8 | limpo | O cache de buracos do chão é gerado depois da v8 (588 entradas; 592 na 0.6.2) |
| v9 | adaptado | Só os números `_p8_*`: `wild_nameplate` 235→243, `wind_streaks` 280→295, `creature_manager` 6→7 |
| v10, v11 | limpo | |
| v12 | adaptado | Só o número `_p8_*` de `spawn_zone`: 24→25 |
| v13, v14, v15 | limpo | |
| v15b | adaptado | Sem `.import` em `data/masks`: cria um `.import` `keep` para cada um dos 35 PNG em vez de trocar 36 importers `texture` |
| v16 | adaptado | `_fl_target` (cópia de `CameraRig._fade_target`) segue as duas mudanças da 0.9.0: prédio alto mais transparente (`tall_building_fade`) e tudo transparente no vão da câmera com a clareira de batalha reservada (`_holding_clearing()`, lido uma vez por chamada) |
| v17, v17b, v18, v18b | limpo | `transitions.go_to` mantém o novo `Story.arrival_check("door_exit")` |
| v19 (`apply_v19.py`) | novo | Guarda de IMPORT / EXPORT no Switch e `VERSION` v19 (seção 4) |

Resumo: 18 limpos, 5 adaptados (v61, v9, v12, v15b, v16), 0 descartados. Todos os cortes continuam com `--no-cut=<chave>` e `data/no_<chave>`, com os padrões da v18b (`cut_unload_reap` segue desligado). Os controles do Switch, os glifos e os stubs (Discord, WebRTC, Cable Club) vêm da cadeia sem mudança.

## 4. Ajustes próprios da 0.9.0 (`apply_v19.py`)

- IMPORT / EXPORT (`scripts/front/save_transfer_flow.gd`, item novo no menu do título) abre um `FileDialog` nativo em `ACCESS_FILESYSTEM` na pasta Downloads. O Switch não tem diálogo nativo nem pasta Downloads, e o `FileDialog` interno pede o nome do arquivo pelo teclado. No Switch, o fluxo mostra "Import and export are not available on this console." e volta ao menu. Nas outras plataformas nada muda.
- `dbg_v6.gd`: `VERSION` v19.

## 5. Validação no Mac (release)

Binário de release 4.7.1 do jogo 0.9.0 ao lado do `.pck` de medição (`work/meas-v19/rel19`), Metal, com os cortes do Switch ligados como nas rodadas da v18b (`--cut=cut_room_props,cut_room_preload,cut_unload_split,cut_dirt_cache,cut_keep_overworld,cut_keep_room_mats`). Harness `work/meas-v19/mac_v19.gd` (cópia da v18b com os modos `area`, `battle` e `rota`), só na cópia de medição. Rodadas em `work/meas-v19/runall19.sh`, uma rodada por modo.

- [FATO] `check_scripts` no projeto: 515 scripts, 4 falhas (`ball_lab`, `move_feel_lab`, `move_lab`, `demo_end_card`), as mesmas 4 da v18b (laboratórios que fazem `preload` de testes que não vêm no jogo).
- [FATO] 0 `SCRIPT ERROR` em todas as rodadas: cycle, whiteout, save, area, battle, rota.

| Trecho (ms, `go_to`) | v18b volta 0 / 1 / 2 | v19 volta 0 / 1 / 2 |
| --- | --- | --- |
| Entrada no Centro de Viridian | 795 / 663 / 665 | 789 / 631 / 646 |
| Saída do Centro | 726 / 1 114 / 1 096 | 684 / 1 138 / 1 152 |
| Entrada na casa de Pallet | 723 / 652 / 653 | 726 / 653 / 651 |
| Saída da casa | 1 378 / 1 289 / 1 279 | 1 532 / 1 117 / 1 115 |

| Trecho (ms) | v18b | v19 |
| --- | --- | --- |
| Derrota (whiteout) até o Centro | 2 656 | 2 633 |
| Saída depois da derrota | 719 | 683 |
| Continuar (`SaveGame.restore`) | 712 | 723 |
| Saída depois de continuar | 1 342 | 1 451 |

- Áreas novas (`--mode=area`): Caverna de Cerulean, entrada 2 888 e saída 4 167 (pior quadro 794 ms na entrada). Seafoam 1F, entrada 1 608 e saída 1 180. Blocos de Celadon, entrada 781 e saída 2 191. Todas chegam à cena certa, sem erro. Sem base na v18b (as áreas não existem na 0.6.2).
- Batalha selvagem (`--mode=battle`, Rattata perto do Centro): 5 135 ms do pedido até o fim da introdução, 600 quadros de combate e depois fuga (`end_battle("fled")`). Média de 9,3 ms por quadro, pior quadro 907 ms. Sem base na v18b.
- Rota (`--mode=rota`): o save da rota 0.6.2a passa em `validate_import`, é importado no slot 3 e continua na Rota 1 em 2 452 ms. Depois o jogador fica 1 800 quadros parado e entra numa batalha selvagem (Spearow, introdução em 4 186 ms, pior quadro 575 ms), com fuga no fim.
- [FATO] RSS no início do cycle: 508 MB na v19 contra 993 MB na v18b (616 contra 1 192 MB na volta 2). [HIPÓTESE] O binário de release da 0.9.0 é outro build 4.7.1 (o `cmp` difere, o tamanho é igual) e pode medir ou alocar de outro modo. Não investigado; o número do console é o que vale.

Diferenças de até cerca de 10 % ficam dentro do que uma rodada só mostra (ver "Limites" em `docs/ROTA-MEDICAO.md`). Não há regressão grande nos trechos medidos.

Para rodar o binário de release fora do `.app` foi preciso tirar `com.apple.quarantine` da cópia em `work/meas-v19/rel19` (sem isso o sistema mata o processo na partida). O dmg não foi alterado.

## 6. Não feito ou não verificado

- Nada foi rodado no console. Pendente: boot, rota de medição, Centro de Viridian, batalha, save, uma área nova e a memória dentro do interior com `cut_keep_overworld`.
- O `.pck` tem 766 MB, contra 594 MB da v18b. A memória no console com o conteúdo novo não foi medida.
- `gdscript/always_track_call_stacks=true` (novo na 0.9.0) pode custar CPU em release. Não foi medido nem mudado; é candidato a uma medição A/B no console.
- A batalha no Mac usa fuga depois de 600 quadros, não "primeiro golpe até o fim" como em `docs/ROTA-MEDICAO.md`. O harness não manda entrada de controle.
- O gerador do cache de buracos do chão imprime 3 `SCRIPT ERROR` (autoloads nulos no modo `-s`). O cache sai com assinatura e 588 entradas, e as rodadas não mostram `SCRIPT ERROR`.
- IMPORT / EXPORT foi bloqueado no Switch, não testado lá.
