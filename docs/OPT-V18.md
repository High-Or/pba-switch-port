# OPT-V18: overworld mantido vivo e oculto dentro de interiores (`cut_keep_overworld`)

Base: v17b. Gerado por `tools/apply_v18.py` (`tools/rebuild_v18_tree.sh`, `tools/build_v18_pck.sh`). Árvore: `work/port-v18-mobile`.
Saída: `dist/v18-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 694 668 bytes, sha256 `6206c14f5212087ac99699f3bf106dbcbc338bca518ca1be01a924eaf0da96c9`. O `.nro` é o da v9 e não muda.
Status: **pendente de teste no console.** Tudo abaixo foi medido no Mac (M4, Metal, Forward Mobile).

Objetivo: na v17b, entrar num interior libera o overworld inteiro (7,3 s de `free()` no Switch, `docs/OPT-V17B.md`) e sair reconstrói tudo. Na v18 o overworld sai da árvore, fica pausado e volta inteiro ao sair pela mesma porta.

## 1. Memória antes de mudar

[FATO] v17b, binário do editor 4.7.2 com o `.pck` de medição, cortes do Switch ligados (`cut_room_props`, `cut_room_preload`, `cut_unload_split`, `cut_dirt_cache`). Logs `work/meas-v18/mem-v17b-ed.log` e `mem-v18-ed.log`.

| Pacote | Ponto | Estática (MB) | Vídeo (MB) | Nós na árvore |
| --- | --- | --- | --- | --- |
| v17b | Mapa (porta do Centro de Viridian) | 460,4 | 315,7 | 11 550 |
| v17b | Centro de Viridian | 288,8 | 312,5 | 742 |
| v18 | Centro de Viridian (overworld guardado) | 470,6 | 362,3 | 741 |

- [FATO] O overworld custa cerca de 172 MB de estática no Mac. No Switch (profiler 163033), mapa 465–475 MB e interior 291–317 MB: 160–180 MB, a mesma ordem.
- [FATO] Com o overworld guardado, o Centro fica cerca de 10 MB de estática e 45 MB de vídeo acima do mapa.
- Estimativa para o Switch: cerca de 490 MB de estática no interior (pico observado hoje: 494 MB) e cerca de 375 MB de vídeo.
- [FATO] O binário de release informa estática 0 e um RSS sem valor útil no macOS; o monitor de textura estoura nos dois binários. Por isso a memória vem do binário do editor e os tempos vêm do binário de release.
- [HIPÓTESE] O tamanho do pool de memória da aplicação no Switch não foi confirmado. A conta acima cabe com folga se o pool for da ordem de gigabytes, como no modo título. A batalha já roda sobre o overworld vivo, com pico parecido.

## 2. Desenho

O overworld é mantido só quando todas estas condições valem (`Transitions._v18_should_keep`):

- a cena atual é `Game.WORLD_SCENE`;
- o destino fica em `res://scenes/interiors/`;
- `Game.cutscene` é falso (derrota para treinador e `_warp_to_point` seguem o caminho normal);
- `Settings.cut("cut_keep_overworld")` está ligado.

O corte vem ligado por padrão no Switch. Para desligar: `--no-cut=cut_keep_overworld` em `args.txt` ou o arquivo `data/no_cut_keep_overworld`. A linha `[DBG6]` de configurações mostra `cut_keep_overworld=true|false`.

Guardar (`_v18_keep`, no lugar de `_unload_current`):

1. Libera os companheiros que saíram, os amigos (`Game.shed_creature`) e o evento de rota. O jogo recria todos ao chegar, como antes.
2. Guarda as criaturas registradas, os ouvintes de troca de controle, uma cópia de `Game.state.flags` e as conexões de sinais dos autoloads (por exemplo `Clock`) para nós do overworld, que são desconectadas.
3. `process_mode = DISABLED`, `visible = false` e `root.remove_child`. Fora da árvore, o overworld sai da física, do áudio, dos grupos e da câmera.

Reinserir (`_v18_restore`, ao voltar para `WORLD_SCENE` com o overworld guardado):

1. Libera o interior, faz `root.add_child`, define `current_scene` e restaura processo e visibilidade.
2. Registra de novo as criaturas, reconecta os sinais, registra os ouvintes de controle e chama cada um com o dispositivo atual (atualiza o HUD), e torna a câmera do overworld a atual.
3. O fluxo normal segue: `streamer.prepare(spawn)`, posição do jogador, companheiro, amigos e eventos. A zona já carregada não é reconstruída; uma saída para outra cidade carrega as zonas dela como antes.

Liberar (`_v18_drop`, com `free()` e linha `[DBG8] keep_overworld liberar motivo=`):

- `go_to` para qualquer cena que não seja interior nem a overworld (título, coliseu etc.);
- `go_to_at` para a overworld;
- volta à overworld com `Game.state.flags` diferente da cópia, porque vários scripts do mundo leem as flags só no `_ready` (NPC, `flag_wall`, `item_pickup`, `static_mon`). Nesse caso o mapa é recarregado como na v17b.

De interior para interior, o overworld continua guardado.

[FONTE] `scene/main/scene_tree.cpp` do Godot (4.4-stable): `node_removed` zera `current_scene` quando a cena atual sai da árvore, `change_scene_to_packed` com `current_scene` nulo só agenda a nova cena, e `set_current_scene` exige que o nó seja filho da raiz. O desenho remove o overworld antes de `_change_scene` e o reinsere na raiz antes de definir `current_scene`.

Ajustes em scripts do mundo, para que a saída da árvore não seja tratada como destruição:

- `ground_holes.set_cover`: ignora a limpeza das coberturas dos gramados enquanto `Transitions.v18_holding` é verdadeiro.
- `static_mon._exit_tree`: não libera o pet preso nesse momento.
- `snowfall._exit_tree`: zera `_amb_ducked` ao restaurar o volume do barramento.
- `props.faders_near`: só devolve nós dentro da árvore.
- `_unload_current` não chama `PokemonSprites.trim` nem `Props.trim_unused` enquanto houver overworld guardado.
- `DbgV6.VERSION` = v18. Linhas `[DBG8] keep_overworld guardar|reinserir|liberar` com tempo e contagens.

## 3. Problemas achados no Mac e corrigidos

- [FATO] `get_node() with absolute paths from outside the active scene tree` em `hud._on_clock_changed`: o autoload `Clock` continuava chamando o HUD fora da árvore. Correção: desconectar e reconectar os sinais dos autoloads para nós do overworld.
- [FATO] `!is_inside_tree()` em `Transform3D`, 44 885 vezes: o `camera_rig._fade_target` do interior lia props do overworld guardado por `Props.faders_near`. Correção: o filtro de nós dentro da árvore.

Depois das duas correções, os logs da v18 não têm tipo de erro que a v17b não tenha.

## 4. Validação no Mac

Harness `work/meas-v18/mac_v18.gd` (modos `mem`, `cycle`, `whiteout`, `save`). Tempos no binário de release 4.7.1, cortes do Switch ligados.

Tempos de `go_to`, voltas aquecidas 1 e 2 (ms):

| Trecho | v18 | v17b |
| --- | --- | --- |
| Entrada no Centro de Viridian | 759 / 743 | 1 187 / 1 284 |
| Saída do Centro | 1 217 / 1 201 | 3 593 / 1 804 |
| Entrada na casa de Pallet | 765 / 799 | 1 147 / 1 140 |
| Saída da casa | 1 773 / 1 787 | 2 165 / 1 846 |

- [FATO] Médias das 3 voltas (centro entra / sai, casa entra / sai): v18 1 420 / 1 050 / 1 063 / 2 609; v17b 1 368 / 2 531 / 1 518 / 3 770. A volta 0 inclui compilação de shaders.
- [FATO] Centro → casa de Pallet → saída por Pallet: a saída leva 734 ms na v18 e 1 968 ms na v17b.
- [FATO] Guardar leva 14–206 ms e reinserir 26–147 ms. As saídas para outra cidade ainda rodam `streamer.prepare`, que no editor chegou a 9,7 s uma vez; a v17b varia do mesmo jeito.

Vazamento ao longo das 3 voltas:

- [FATO] Nós na árvore estáveis perto de 12 000, um jogador, a câmera certa e nenhum amigo ou companheiro duplicado.
- [FATO] Nós órfãos: v17b 88 → 763 (+45 por transição, já existia); v18 88 → 448 (+90 por volta).
- [FATO] Vazamentos de ObjectDB na saída do processo: v18 1 115, v17b 1 744.

Casos do jogo:

- [FATO] Derrota em batalha selvagem: o overworld fica guardado, o jogador chega ao Centro em `(0, 0, 2.7)` com controles ligados em 2,7–2,8 s, e a saída reinsere o overworld.
- [FATO] Derrota com `Game.cutscene` ligado (treinador): caminho normal, sem guardar.
- [FATO] Salvar no Centro e ir ao título: o overworld guardado é liberado em 63,6 ms. Continuar volta ao Centro na mesma posição em 727 ms, e a saída carrega o mapa normalmente. Os vazamentos são os mesmos da v17b.
- [FATO] Corte desligado: `keep=false`, nenhuma linha `[DBG8]` e `cut_keep_overworld=false` na linha `[DBG6]`.
- [FATO] `check_scripts`: 488 scripts, com as mesmas 4 falhas antigas. `check_pck_imports`: igual à v17b (só `data/patrons.csv` sem arquivo). Export com rc 0 e 0 erros.
- [HIPÓTESE] A hora do dia segue pelo autoload `Clock`, que não pausa; o céu do overworld se atualiza ao reinserir. Não foi medida uma volta longa.

## 5. Conferência do pacote

- [FATO] `tools/apply_v18.py` aplicado de novo sobre os scripts e o `project.godot` da árvore v17b dá arquivos idênticos aos de `work/port-v18-mobile` (`diff -rq` vazio). Nenhum script da árvore é mais novo que o `.pck`, e o `project.godot` da árvore não tem autoload de medição.
- [FATO] O sha256 do `.pck` em `dist/v18-mobile/` e em `work/out-v18/mobile/` é `6206c14f5212087ac99699f3bf106dbcbc338bca518ca1be01a924eaf0da96c9`, com 594 694 668 bytes.
- [FATO] Nenhum log de medição da v18 tem `SCRIPT ERROR` (`cycle`, `whiteout`, `whiteout` com cena de corte, `save`, corte desligado).
- [FATO] Salvar e continuar: vazamentos de ObjectDB na saída do processo, v18 722 e v17b 724. Depois de continuar, a saída do Centro leva 1 640 ms e o mapa volta com um jogador e a câmera do overworld.

## Não verificado

- Memória no Switch com o overworld guardado e a folga real do pool.
- Tempos de entrada e saída no console, e o custo do `free()` quando o overworld guardado é liberado (título, flags mudadas, `go_to_at`).
- No console: HUD, câmera, áudio, clima e criaturas depois de reinserir.
- Hora do dia depois de uma permanência longa no interior (nem no Mac).
- No console: derrota levando ao Centro, salvar no interior e continuar, e saída de um interior para outra cidade.
