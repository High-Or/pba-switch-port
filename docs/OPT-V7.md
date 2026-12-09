# v7: CPU do overworld, prewarm único, áudio no boot

Gerado por `tools/apply_v7.py` sobre `work/port-v6-mobile` (v6 + v6.1). Mesmo .nro da v6 (sha256 `9c19c38f…01d2`); só o .pck muda.
Entrega: `dist/v7-mobile/PokemonBattleAdvanced/` (.pck sha256 `a68febf886ecbd438c7455afa2703da2aa9aeb11c2678a9e005745b0df981a08`, 594 478 036 bytes). Diff: `work/v7.diff`.

## Dados do console que motivaram a v7 (v6.1)
- [FATO] Overworld a 8,9–11 fps, process 55–180 ms, physics 20–40 ms, ~12k nós, 283–453 draws. Menu a 60 fps. O gargalo é CPU/GDScript, não GPU.
- [FATO] Prewarm de ~6 s repetido 6 vezes na sessão (picos de até 28 s).
- [FATO] Mac, headless: 12 125 nós, 286 processando, 88 em física, 125 CharacterBody3D, 28 Area3D, 1 257 pares de colisão.

## Chaves (arquivo vazio em `data/`; padrão ligado no Switch)
Desliga um corte: `data/no_<corte>`. Todos os cortes novos respeitam `cut_all_off` e `switch_cuts`.

| Corte | O que faz |
|---|---|
| `cut_npc_far` | NPC sem script/conversa/destino: parado além de 40 m do jogador; de 18 a 40 m anda a cada 3 quadros com o delta acumulado (`npc.gd`, afeta os 10 `trainer.gd`) |
| `cut_grass_far` | Grama alta a mais de 30 m (+ meio tamanho) do jogador e sem pisadas ativas: processa a cada 6 quadros (`tall_grass.gd`, 14 nós) |
| `cut_streamer` | `zone_streamer._process` pede/descarrega zonas a cada 6 quadros |
| `cut_postfx` | `post_fx.gd` só reenvia os parâmetros do shader quando mudam |
| `cut_ledge` | `ledge.gd` não roda a física com o jogador a mais de 10 m (+ meio comprimento) |
| `cut_spawn_far` | `spawn_zone.gd` com o jogador a mais de 60 m: física a cada 4 passos com o delta acumulado (56 nós) |
| `cut_audio_preload` | No fim do prewarm, carrega `sfx/battle`, `sfx/ui`, `sfx/capture`, `sfx/moves` e `sfx/pokemon` (~2,3 MB) via `Audio.stream`, no boot |
| `prewarm_every_time` | Restaura o prewarm a cada recarga do título. Sem ela o prewarm roda uma vez por sessão (flag estática `Prewarm._done`) |

Auxiliar: `Settings.player_dist2(node)` (distância² no plano XZ, posição do jogador em cache por quadro).

## Telemetria nova (summary_v6.txt, `VERSION = v7`)
- `mark=<evento> age_ms=<n>` em cada linha de pico: último evento marcado (`move:`, `move_frames:`, `warm_move:`, `move_tex:`, `load:<arquivo>`) e há quanto tempo. Use nos picos de 1,5–13 s da batalha.
- `[DBG6] slow_load ms=… path=…` para qualquer load síncrono acima de 100 ms.
- Seção "censo de nós": 12 s depois de entrar em overworld/interior, nós totais, processando, em física e top 8 scripts por nós ativos.
- Seção "top 5 de custo por script": só com `data/prof_scripts`. Mede o quadro com e sem o processamento de cada script (20 quadros por fase, um script por vez, até 24 scripts, a partir de 15 s na cena) e lista o ganho em ms/quadro. Não mede player, game, câmera, HUD, toque, pause, streamer, audio, battle e time_of_day. Ruído esperado ±3 ms a 10 fps; leia só o que aparece com folga. Os scripts desligados voltam ao estado anterior ao fim de cada medição.

## O que foi medido no Mac
Harness `tools/mac_cpu.gd`, headless, `--base-only`, 3 execuções por lado (A: os 7 cortes desligados por `no_*`; B: todos ligados; `switch_cuts` nos dois):

| | Execuções (ms/quadro) | Mediana |
|---|---|---|
| A (sem cortes v7) | 2,63 / 2,62 / 2,38 (+ 2,50 da primeira rodada) | 2,56 |
| B (com cortes v7) | 2,47 / 3,19 / 2,29 (+ 2,29 da primeira rodada) | 2,38 |

- [FATO] A diferença (~0,2 ms) está dentro do ruído da medição (uma execução de B deu 3,19; o baseline da v6.1 deu 4,0 em outra rodada). **O Mac headless não mostra ganho mensurável dos cortes.** Motivo provável [HIPÓTESE]: o jogador do harness fica parado no centro, com quase todos os NPCs e gramas dentro dos raios, e o Mac gasta ~2,5 ms por quadro contra 55–180 ms no console.
- [FATO] Ranking por script no Mac (v6.1, ABA headless, maior primeiro): `trainer.gd`/npc (+4,1 ms, 10 nós), `progression.gd`, `battle_results_log.gd`, `zone_streamer.gd`, `post_fx.gd`, `ledge.gd`, `game.gd`, `water_reflections.gd`, `clock.gd`, `tall_grass.gd`. Valores abaixo de ~1 ms são ruído; só `trainer.gd` se destaca. `progression.gd`, `battle_results_log.gd`, `clock.gd` e `game.gd` **não foram cortados** nesta versão.
- [FATO] Física: 30 Hz custa o mesmo que 60 Hz no Mac dentro do ruído; 240 Hz dobra (8,1 ms). `PhysicsServer3D` desligado não mudou o quadro (4,7 vs 4,0 ms). O custo de física de 20–40 ms do console não foi reproduzido no Mac nem reduzido por corte específico; os cortes de física são `cut_ledge` e `cut_spawn_far`.
- [FATO] Prewarm único confirmado em janela real no Mac (.pck final): prewarm de 2,5 s a 12 s, e as recargas do título aos 72 s, 134 s e 197 s imprimiram `prewarm ja feito nesta sessao, pulando`. 0 erros de script no log.
- [FATO] Export sem erros. `sweep_resources.gd`: 19 985 recursos, 4 falhas conhecidas (`ball_lab.gd`, `move_feel_lab.gd`, `move_lab.gd`, `ui/demo_end_card.gd`). `check_pck_imports.py`: 10 495 imports, 1 não resolvido (`data/patrons.csv`).

## Ganho esperado no console [HIPÓTESE]
- Prewarm: tira ~6 s × 5 recargas da sessão e os picos de até 28 s no menu. Alta confiança (mecanismo confirmado).
- Overworld: sem número. O console custa ~35× o Mac por quadro; se o tempo estiver proporcional ao número de nós que processam, os cortes por distância reduzem o trabalho de NPCs, grama, spawn e streamer, mas o ganho em fps não está medido. O teste no console com `data/prof_scripts` dá o ranking real.
- Batalha: só ~12 loads de áudio (204 ms) apareciam no wrapper; o preload é um ganho pequeno. Os picos de 1,5–13 s não têm causa conhecida; `mark=` e `slow_load` apontam a causa no próximo teste.

## Não verificado
- Qualquer ganho de fps/ms no console e qualquer ganho mensurável dos cortes no Mac.
- O preload de áudio e as novas seções do resumo (censo, top 5 por script, `mark=`) rodando: o teste em janela do Mac não gerou `summary_v6.txt` (telemetria só com `data/dbg_v6` ou o flag de debug do DbgTick). O código foi exportado e carregado sem erro de script, nada mais.
- `ResourceLoader.list_directory` num .pck do Switch (usado pelo preload de áudio) e o comportamento de NPCs e grama congelados por distância em jogo (visual).
- Nenhuma escrita no SD, nenhum commit.

## Como ler no próximo teste
1. `summary_v6.txt`, "censo de nós": quantos nós processam e quais scripts dominam em overworld/interior.
2. Com `data/prof_scripts` criado, "top 5 de custo por script" por cena: confirma ou derruba os cortes escolhidos.
3. Linhas `spike` com `mark=` e `age_ms` pequeno: o evento que antecede os picos da batalha. `slow_load` no log: carga síncrona acima de 100 ms.
4. Boot: `audio_preload` e `prewarm_total` em "-- boot"; fases de prewarm só no primeiro boot.
5. Para A/B no console: crie `data/no_cut_npc_far` etc. um a um.

# v7b: correção do crash da v7 e `last_state.txt`

Gerado por `tools/apply_v7b.py` sobre a v7. Entrega: `dist/v7b-mobile/PokemonBattleAdvanced/` (mesmo .nro, sha256 `9c19c38f…01d2`; o template não mudou: Module Id do crash = build-id do ELF `1a52fb27f27764791a26c99d2955753def08ccfb`). .pck sha256 `e4ce442ae52eeed084724301600a9b7342ec54b5c64e7697ce02709b9b02ae1c` (594 479 780 bytes). Diff: `work/v7b.diff`. Simbolização: `tools/symbolize_crash.py`.

## Causa
- [FATO] Pilha simbolizada (ELF stripped do volume `pba-work`; funções achadas pelas FDEs do `.eh_frame` e casadas por tamanho + prólogo com os `.o` do build; as seis abaixo tiveram acerto único):
  `main` (+0x31c) → `SceneTree::_process` → `SceneTree::_process_group` → `Node::_notification` → `GDScriptFunction::call` (VM, +0x7e2c) → função em `0x2dbb670` (+0x38).
  A função do PC tem 280 bytes e o prólogo é genérico (4 candidatas); o disassembly mostra o padrão `Variant` tipo 24 (OBJECT) → `ldr x0,[x6,#16]` (ponteiro do objeto) → `ldr x5,[x0]` (vtable) → `ldr x5,[x5,#112]` → `blr`.
- [FATO] Não é null deref: o endereço de falha do relatório (`Address: ba43d39700000070`) é `X5 + 0x70` com `X5 = 0xba43d39700000000`. O ponteiro de vtable lido do objeto é lixo, ou seja, uma chamada virtual num `Object*` já liberado, feita pelo VM do GDScript dentro de um script rodando em `_process`.
- [FATO] No código só há dois pontos por quadro que convertem (`as MeshInstance3D`) um Object tirado de meta antes de validar: `camera_rig.gd:542` (`_keep_shadow`) e `tree_cards.gd:119` (`set_fade`, o cast vinha antes do `is_instance_valid`). Ambos leem `shadow_twin`. O erro `The object does not have any 'meta' values with the key 'shadow_twin'` vem de `get_meta(chave, null)`: com padrão `null` o motor ainda loga erro quando a chave não existe. Ele marca que o caminho do `_keep_shadow` estava rodando no Pallet Town 2,7 s antes.
- [FATO] Reproduzido no Mac (`tools/test_shadow_twin.gd`, twin liberado com `free()` e `set_fade` depois): v7 imprime `SCRIPT ERROR: Trying to cast a freed object` e deixa o meta pendurado; v7b passa sem erro e remove o meta. O build de editor valida o cast e só avisa; o template release não valida e desreferencia o ponteiro solto (mesmo mecanismo do crash anterior, ver `docs/DEBUG-CRASH.md`).
- [FATO] Nenhuma chave da v6/v7 libera ou oculta nós: `cut_npc_far`, `cut_spawn_far`, `cut_grass_far`, `cut_streamer`, `cut_postfx`, `cut_ledge` só pulam `_process`/`_physics_process`; `cut_omni_shadow` só muda `shadow_enabled` de luzes. Nenhuma foi desligada.
- [HIPÓTESE, confiança média] Quem libera o twin: `zone_streamer._reap` libera nós de zonas descarregadas aos poucos, em vários quadros (`n.free()`), e o log mostra os nós caindo de 12 118 para 11 998 nos 9 s antes do crash. Um twin (filho ou irmão do mesh) liberado enquanto o mesh ainda é buscado por `Props.faders_near` explicaria o meta pendurado. Não consegui provar qual nó era: o relatório não traz o objeto, só o ponteiro.
- [HIPÓTESE] O freeze da v5-diag com o mesmo erro no log teria o mesmo gatilho; não foi simbolizado aqui.

## Correção (chave: nenhuma, sempre ativa)
- `camera_rig._keep_shadow` e `tree_cards.set_fade` leem o meta com `has_meta` + `Variant` + `is_instance_valid` antes do cast, e removem o meta quando o objeto já foi liberado. Isso também acaba com o erro logado por quadro.
- Sem mudança nas chaves da v7.

## Telemetria de crash: `last_state.txt`
- A cada 2 s o DbgV6 regrava `user://last_state.txt` (`data/last_state.txt` no SD) e fecha o arquivo: `versao`, `t_ms`, `cena`, `zona`, `jogador` (x,y,z), `zonas_a_liberar` (tamanho de `_doomed`), `mark` + `age_ms`, `batalha`, `nos`, `chaves` ativas. Funciona mesmo sem a telemetria completa (`data/no_last_state` desliga).
- Novas marcas `zone_active:<id>` e `zone_reap:<n>` em `zone_streamer.gd`. Correlacione o `t_ms` e a zona com o `crash report`: se `zonas_a_liberar > 0` e `mark=zone_reap` perto do fim, a hipótese da liberação em partes se confirma.

## Verificação da v7b
- Export sem erros; `sweep_resources.gd`: 19 985 recursos, as mesmas 4 falhas conhecidas; `check_pck_imports.py`: 1 não resolvido (`data/patrons.csv`).
- Teste no Mac: `test_shadow_twin.gd` (acima) e janela real de 28 s com o .pck final: 0 erros de script e `last_state.txt` gravado (cena de boot).
- Não verificado: o fim do crash no console (precisa de teste no aparelho); `last_state.txt` com jogador e zona no overworld (no Mac só rodou a cena de boot); qual nó específico foi liberado; o PC exato dentro da função de 280 bytes (candidatas ambíguas, a leitura do disassembly e do relatório é o que sustenta o diagnóstico). Nada foi escrito no SD, sem commit.
