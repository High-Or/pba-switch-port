# OPT-V17: entrada em interiores sem carga dupla de modelos, modelos do cômodo por thread, descarga medida em duas partes

Base: v16. Gerado por `tools/apply_v17.py` (`tools/rebuild_v17_tree.sh`, `tools/build_v17_pck.sh`). Árvore: `work/port-v17-mobile`.
Saída: `dist/v17-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 690 220 bytes, sha256 `b8952f2c2487718cb825da69e16da30bb2f8d0309da47a878fea489231e21a64`. O `.nro` é o da v9 e não muda.
Status: **pendente de medição no console.** Nenhum ganho em ms foi medido no Switch.

**No console, esta versão trava ao entrar no Centro de Viridian** (`SCRIPT ERROR` em `_v17_preload_props`, porque o padrão lido do `Script` só existe no binário com editor). Correção e testes em `docs/OPT-V17B.md` (v17b).

Rodada usada (v16 no Switch): `work/profiler-20261210-145805` e o log `work/nxlink-debug-145751.log`. Na rodada, a entrada no Centro Pokémon de Viridian gerou um quadro de 22,4 s (quadro 3552).

## Como desligar

Os cortes novos seguem o `Settings.cut` da v15 e da v16. Os cortes que vêm ligados por padrão só ligam no Switch. Para desligar um deles, passe `--no-cut=<chave>` na linha de comando ou crie o arquivo `data/no_<chave>`. O corte opt-in `cut_early_load` vem desligado. Para ligá-lo, passe `--cut=cut_early_load` ou crie o arquivo `data/cut_early_load`. O `cut_unload_reap` da v16 continua opt-in.

## Diagnóstico

### 1. O quadro de 22,4 s na entrada do Centro: `ensure_room` (6,3 s de script) e a parte nativa

- [FATO] Quadro 3552: `script_ms` 8 703. Desse total, `interior_rooms.ensure_room` gasta 6 342 ms. Os 10 `prop_model._ready` somam 5 849 ms. `_footprint_offset` tem 668 ms de self e 5 149 ms de total. Em `Props.place` (686 ms), `Props._scene` tem 638 ms de self, que são uma segunda carga do mesmo `.glb`.
- [FATO] Pelo código da v16, `prop_model._footprint_offset` faz `load(path)` do `.glb` numa variável local. Em seguida instancia uma sonda, põe a sonda na árvore, mede a caixa e libera a sonda. Quando a função retorna, a variável local solta a última referência ao recurso. Por isso `Props._scene` carrega o mesmo arquivo de novo. Cada modelo é lido do disco duas vezes, na thread principal.
- [FATO] Contadores de compilação de pipeline no quadro: mesh 23 → 43 (+20), surface 309 → 317 (+8), draw 175 → 181 (+6), specialization 252 → 261/271. O canvas não muda. O registro visual do quadro seguinte mostra "Render Opaque + Transparent" com 15 766 ms de CPU. Esse registro chega com um quadro de atraso, então pertence a este quadro.
- [FONTE] Documentação do Godot (stable), "Reducing stutter from shader (pipeline) compilations" (context7 `/websites/godotengine_en_stable`, consultada em 2026-12-10). A compilação de origem *mesh* acontece quando a malha é carregada e pode ser atenuada com carga numa thread em segundo plano. *Surface* compila no primeiro desenho de nós recém-instanciados. *Draw* compila sob demanda.
- [FATO] No Mac, com renderizador real (janela, Vulkan), a entrada no Centro na v16 compila 12 pipelines de mesh. Com `cut_room_props` ou `cut_room_preload` são 6. A carga dupla compila as pipelines de mesh duas vezes, porque o recurso liberado leva as malhas junto.
- Conclusão: o script de `ensure_room` é dominado pela carga síncrona e duplicada dos `.glb` e pela sonda. A parte nativa do quadro é compilação de pipeline. A parte de mesh vem da carga dos `.glb` na thread principal. A parte de surface, draw e specialization vem do primeiro desenho. A v17 tira a carga dupla e a carga da thread principal, e não muda o primeiro desenho.

### 2. `unload_free` de 8,5 s

- [FATO] No Switch (log 145751): a overworld vai de 11 502 para 89 nós em 8 502 ms, com objetos 25 553 → 5 095 e memória estática 452 → 274 MB. A memória de vídeo não muda (314 MB). O interior (760 → 88 nós) leva 2 855 ms e o FrontEnd (819 → 87 nós) leva 991 ms. O custo não é proporcional ao número de nós. No quadro, `process_ms` é 8 518 e o script é 43 ms, portanto o custo é destruição nativa.
- [FATO] No Mac, a mesma liberação leva 30–51 ms.
- Opções avaliadas:
  - Manter a overworld viva: o pico de memória ficaria perto do pico de jogo (cerca de 467 MB contra 452 MB), mas o risco de comportamento é alto (dois jogadores, grupo `player`, `zone_streamer`, `Game.get_player`). Rejeitada.
  - Fatiar (`cut_unload_reap`, v16): no Mac não reduz o tempo total. No Switch, a cerca de 0,75 ms por nó, alongaria a espera com a tela preta. Continua opt-in.
  - Carga antecipada da cena seguinte durante a liberação (`cut_early_load`, novo): no Mac a liberação ficou mais lenta (30 → 43 ms; pior quadro da entrada 33 → 47 ms, 3 rodadas de cada) e o total caiu só cerca de 20 ms. Fica opt-in.
  - Liberação em duas partes medidas (`cut_unload_split`, novo, ligado): `remove_child` e `free()` no lugar de `queue_free` mais a espera de um quadro, com a linha `[DBG7] unload_split remove_ms free_ms`. No Mac é neutra (29–33 ms contra 30 ms). No console, a linha mostra se as 8,5 s estão na saída da árvore (notificações, física, servidores) ou na destruição.
- Escolha: nenhuma mudança que encurte as 8,5 s sem causa provada. O corte ligado só reparte a medida em duas partes. A causa no Switch continua [HIPÓTESE] (destruição nativa de recursos de render e física).

### 3. `_paths` no Mac

- [FATO] Rodada v16 no Switch: `world_builder._paths` teve 5 chamadas e 401 ms no total. `PathMask.dirt_paths` teve 8 chamadas e 368 ms. Juntos são 3,7 % dos 10 796 ms de `build`. O aumento da troca de zona entre v15 e v16 vem de outras zonas e do dobro de builds (30 contra 15 chamadas): `_props` 2 719 ms, `_paving` 2 037 ms, `_plateaus` 1 639 ms, `_garden_beds` 1 044 ms, `cliff_wall` 1 033 ms e `_add_zone` com 8 571 ms de self (instanciação nativa).
- [FATO] No Mac, `dirt_paths` dos 58 mapas soma 14,5 ms (média de 0,25 ms). Com o cache, a segunda consulta de cada mapa soma 0,6 ms.
- Corte pequeno: `cut_dirt_cache` guarda o resultado por arquivo de zona e reaproveita quando a mesma zona é reconstruída com as mesmas entradas. A comparação é profunda, sobre paths, paving, bridges e street_paving. O ganho só aparece em reconstruções.

## O que muda

| Item | Chave | Arquivo (linhas na v17) | Efeito | Risco | Como desligar |
|---|---|---|---|---|---|
| Deslocamento do modelo sem sonda e sem carga dupla | `cut_room_props` | `interiors/prop_model.gd` 259–262 (desvio), 282–348 (`_v17_chains`, `v17_chain`, `_v17_offset`) | O `.glb` vem de `Props._scene` (cache forte, uma carga só). A caixa é calculada pelas transformações locais das malhas, guardadas uma vez por caminho, na mesma ordem de multiplicação de `Node3D`. Uma cena com nó não-Node3D no caminho ou `top_level` volta para a sonda original. | Baixo. No Mac, 208 cenas de interior e 46 574 transformações e caixas de colisão comparadas: 0 diferenças bit a bit. | `--no-cut=cut_room_props` ou `data/no_cut_room_props` |
| Modelos do cômodo por thread na preparação | `cut_room_preload` | `interiors/interior_rooms.gd` 18–19, 102–103, 111–143 (`_v17_preload_props`) | Na preparação da cena do cômodo (tela de carregamento), lê no `SceneState` os `prop_model` (`base` e `model`, com o padrão do script quando ausentes) e carrega cada `.glb` por `AsyncAssets` (thread). Entrega o recurso ao cache de `Props` e prepara as transformações do corte anterior. Grava `[DBG7] room_preload`. | Baixo. Sem thread, `AsyncAssets` carrega direto, como antes. Os modelos ficam no cache de `Props` até o `trim_unused`, como os carregados por `place`. | `--no-cut=cut_room_preload` ou `data/no_cut_room_preload` |
| Liberação da cena antiga em duas partes | `cut_unload_split` | `transitions.gd` 250–258 | Com a tela preta e sem reap: `remove_child` e depois `free()`. Grava `[DBG7] unload_split remove_ms free_ms`. O laço de espera e o log `[DBG6] unload_free` seguem iguais. | Baixo. A liberação acontece no mesmo quadro, e não no fim dele. No Mac, as posições do jogador no Centro e de volta ao mapa são iguais. | `--no-cut=cut_unload_split` ou `data/no_cut_unload_split` |
| Carga da próxima cena antes da liberação (opt-in) | `cut_early_load` | `transitions.gd` 20–21, 122–123, 277–279 | Pede `load_threaded_request` da cena de destino antes de `_unload_current`. `_change_scene` não pede de novo. | Médio. No Mac piora a liberação e o pior quadro da entrada. | Vem desligado. Ligar: `--cut=cut_early_load` ou `data/cut_early_load` |
| Cache dos caminhos de terra | `cut_dirt_cache` | `world/world_builder.gd` 1098–1113 (`_v17_dirt_paths`), 1118 | `dirt_paths` por arquivo de zona, reaproveitado quando as entradas são iguais (cópia profunda na entrada e na saída). | Baixo. No Mac, 58 mapas com 0 diferenças. | `--no-cut=cut_dirt_cache` ou `data/no_cut_dirt_cache` |
| Logs de transição | (sempre) | `transitions.gd` 24–34, 81–83, 141–142, 195–196; `interiors/interior_rooms.gd` 266–270 | `[DBG7] go_to <cena> total_ms cena_ms` com os contadores de compilação de pipeline (canvas, mesh, surface, draw, specialization) até a cena entrar na árvore e até o fim. `[DBG7] ensure_room <cômodo> ms`. | Nenhum. | — |
| Versão e log | (interno) | `dbg_v6.gd` 6 (`VERSION` = v17); `settings.gd` 206–208 | `[DBG6] cuts` lista as chaves novas e `cut_early_load=false`. | Nenhum. | — |

## Não feito

- Compilar antes as pipelines de surface, draw e specialization do cômodo. Elas compilam no primeiro desenho, e pré-desenhar o cômodo atrás da tela de carregamento mudaria a ordem em que ele aparece. Falta medir no console quanto dos 15,8 s de render é delas.
- Encurtar as 8,5 s de `unload_free`: falta a causa. Os opt-ins `cut_unload_reap` e `cut_early_load` ficam disponíveis para teste.
- Fatiar `_add_zone` e `world_builder.build`: mesmo motivo da v16 (instanciação nativa).

## Validação no Mac (direção apenas)

Evidência em `work/meas-v17` (harness `work/meas-v17/mac_v17.gd`, instalado só na cópia de medição `work/meas-v17/proj17` com `tools/mac_harness_install.py`; o `.pck` não o contém).

| Verificação | Resultado |
|---|---|
| `check_scripts` na v17 | [FATO] 488 scripts, 4 falhas, as mesmas da v13 à v16 |
| Import e export | [FATO] import 0 `ERROR`; export rc=0, 0 `ERROR` |
| `cut_room_props` bit a bit | [FATO] 208 cenas, 46 574 itens (transformação global de todo Node3D abaixo de cada `prop_model` e tamanho das caixas de colisão), 0 diferenças |
| `.glb` carregados na thread principal no `add_child` do Centro | [FATO] v16: 5 (mais as 5 cargas locais de `_footprint_offset`); só `cut_room_props`: 5; com `cut_room_preload`: 0 (preparo de 86–88 ms fora do quadro) |
| Entrada no Centro, headless (3 rodadas de cada) | [FATO] sem cortes 731–747 ms, pior quadro 33–34 ms, `unload_free` 30 ms; `cut_unload_split` 723–726 ms, 33–36 ms, 29–33 ms; `cut_early_load` 712–717 ms, 45–47 ms, 42–44 ms. Headless não compila pipeline, e `ensure_room` fica em 9–15 ms |
| Entrada no Centro, janela, cache de pipeline frio (2 rodadas de cada) | [FATO] total 1 165–1 219 → 1 100–1 110 ms; pior quadro 196–244 → 98–133 ms; `ensure_room` 180–206 → 79–92 ms; mesh +12 → +6; surface +8, draw +7, specialization +26 iguais |
| Entrada no Centro, janela, cache quente (2 rodadas de cada) | [FATO] total 1 104–1 107 → 1 093–1 102 ms; pior quadro 78–96 → 60 ms; `ensure_room` 31–59 → 20 ms |
| Volta ao mapa (spawn `vc_center_door`) | [FATO] frio 2 063–2 210 → 1 936–2 016 ms; quente 1 751–1 824 → 1 689–1 704 ms; pior quadro 151–185 → 137–186 ms (sem diferença clara). Posição do jogador igual (5,8; 0,12; −130,75) |
| `cut_dirt_cache` | [FATO] 58 mapas, 0 diferenças; 14,5 ms sem cache, 0,6 ms com cache |
| `.pck` headless, 1 800 quadros, cortes ligados | [FATO] 0 `SCRIPT ERROR`, 0 `missing path mask`; linha de cortes com os 4 cortes padrão em true e `cut_early_load=false`, `cut_unload_reap=false` |

Os números do Mac não preveem o ganho no Switch.

## Não verificado

- Nada foi medido no console: nem o quadro da entrada no Centro, nem o `ensure_room`, nem os contadores de pipeline.
- Se `AsyncAssets` usa thread no Switch durante a preparação. Sem thread, a carga dos `.glb` volta para a thread principal, mas ainda uma vez só.
- Quanto dos 15,8 s de render no Switch é compilação de surface, draw e specialization. As linhas `[DBG7] go_to` separam os contadores por etapa.
- Onde estão as 8,5 s de `unload_free` (saída da árvore ou destruição). A linha `[DBG7] unload_split` responde isso no console.
- A [HIPÓTESE] de que a travada de 13,7 s depois da derrota (rodada 105158) segue o mesmo caminho da descarga continua aberta.
