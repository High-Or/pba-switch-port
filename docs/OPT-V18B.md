# OPT-V18B: quadro de 14,8 s na primeira saída de um interior

Base: v18. Gerado por `tools/apply_v18b.py` (`tools/rebuild_v18b_tree.sh`, `tools/build_v18b_pck.sh`). Árvore: `work/port-v18b-mobile`.
Saída: `dist/v18b-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 700 556 bytes, sha256 `f30d175243970705d9a1a18d657f8997b8cddf4b1fce1af17cc59d138e9c30f1`. O `.nro` é o da v9 e não muda.
Status: **pendente de teste no console.** A causa foi isolada com o código do Godot e medições no Mac; o tempo de 13,5 s não se reproduz no Mac.

Rodada usada (v18 no Switch): log `work/nxlink-debug-222431.log` (linhas 127–169) e profiler `work/profiler-20261210-222445`, com `cut_keep_overworld=true` e duas idas e voltas ao Centro de Viridian.

## 1. O que a rodada mostra

| Trecho | 1ª volta | 2ª volta |
| --- | --- | --- |
| Entrada (`go_to viridian_city_interiors total_ms`) | 2 635 | 1 862 |
| Pipelines na entrada, até a cena / total | `spec+9` / `spec+19` | `spec+1` / `spec+2` |
| `unload_split free_ms` | 13 540,7 | 67,2 |
| `unload_free nos` / `objetos` | 735→86 / 26 605→25 318 | 735→86 / 26 638→25 352 |
| Saída (`go_to overworld total_ms`) | 17 012 | 1 977 |

- [FATO] Profiler, quadro 3271: `frame_ms` 14 757, `script_ms` 1 211. `_unload_current` tem total 14 749 ms e próprio 1 208 ms; nenhuma outra função de script passa de 1 ms no quadro. O tempo está no código nativo chamado pelo `free()`.
- [FATO] Monitores antes e depois do quadro (1ª saída): estática 468,1→460,1 MB, recursos 1 192→1 186, memória de vídeo sem mudança (273,7 MB). Na 2ª saída, a mesma ordem: 468,3→462,2 MB, recursos 1 192→1 186.
- [FATO] Na 1ª visita, 10 compilações de especialização de pipeline começaram depois que a cena apareceu (`spec+9` até a cena, `spec+19` no total). Na 2ª visita foi 1. O jogador ficou cerca de 3,3 s no Centro antes de sair.

## 2. Causa

### O que o free() libera (instrumentado no Mac)

`dbg8_free` (seção 4) roda no binário de release 4.7.1, Metal, com os cortes do Switch. Arquivos `work/meas-v18b/vc2-off.log` e `vc2-on.log`.

- [FATO] Nas duas saídas do Centro morrem os mesmos 189 recursos: 54 `StandardMaterial3D`, 8 `ShaderMaterial` (6 com `interior_surface.gdshader`, 2 com shader de código), 1 `Environment` (`center_mart_env.tres`), 2 `CompressedTexture2D`, 2 `ArrayMesh`, malhas primitivas (`BoxMesh` 37, `SphereMesh` 18, `TorusMesh` 12 e outras), 21 `BoxShape3D`, 21 `StyleBoxFlat`, 4 `LabelSettings` e 1 `ViewportTexture`. A hipótese de recursos que saem só na primeira vez não se confirma: a lista é igual nas duas saídas.
- [FATO] O `free()` por partes leva 2,1–3,6 ms no Mac. Nenhuma parte passa de 1,2 ms (a maior é o HUD, com 258 nós).
- [FATO] Sem correção, a 2ª visita ao Centro recompila pipelines (`surface+2 draw+1 spec+2`). Com os materiais do interior guardados, a 2ª visita compila 0. Logo, a cada saída morre pelo menos um shader do interior, que é recriado e recompilado na volta. Os materiais `StandardMaterial3D` compartilham um shader por combinação de opções, e esse shader é liberado quando o último material da combinação morre. As combinações usadas só no interior morrem com ele.
- [FATO] Na casa de Pallet, o mesmo acontece com um `ParticleProcessMaterial` e o `StandardMaterial3D` do draw pass de um `GPUParticles3D`: sem guardá-los, cada visita recompila `surface+2 draw+1 spec+1`.

### Por que a liberação de um shader pode travar

- [FONTE] `servers/rendering/renderer_rd/pipeline_hash_map_rd.h` do Godot (4.5-stable): `clear_pipelines()` chama `_wait_for_all_pipelines()`, que espera (`WorkerThreadPool::wait_for_task_completion`) todas as tarefas de compilação de pipeline do shader. O comentário da função diz: "Can stall if background compilation is in progress".
- [FONTE] `scene_shader_forward_mobile.cpp` (4.5-stable): `ShaderData::~ShaderData()` chama `pipeline_hash_map.clear_pipelines()`. `MaterialStorage::shader_free` destrói o `ShaderData` (`material_storage.cpp`).
- [FONTE] As compilações em segundo plano são pedidas com `p_high_priority` falso (`compile_pipeline` a partir de `get_pipeline` sem espera) e entram na fila do `WorkerThreadPool`.

### Conclusão

- [HIPÓTESE] Os 13,5 s são a espera da thread principal pelas compilações de especialização ainda na fila, para os shaders do interior que morrem no `free()`. A favor: a lista de recursos liberados é igual nas duas saídas e só a 1ª visita tinha compilações recentes (10 depois da cena aparecer); o Switch tem 3 núcleos e o NVK compila devagar (a v17 já mediu centenas de ms por pipeline no boot); a memória de vídeo não muda no quadro, o que afasta a liberação de buffers grandes. Na 2ª visita só havia 1 compilação, terminada antes da saída.
- Não confirmado: o código-fonte lido é o 4.5-stable, e o binário do console é 4.7.2. O Mac compila em milissegundos e não reproduz a espera. Falta amostra nativa do console dentro do `free()`.

## 3. Correção (`cut_keep_room_mats`)

Antes de liberar uma cena de `res://scenes/interiors/`, `Transitions._v18b_collect_mats` junta os materiais usados pela cena:

- `material_override` e `material_overlay` de cada `GeometryInstance3D`;
- materiais de superfície (os da malha e os de substituição) de cada `MeshInstance3D`;
- `process_material` e materiais das malhas de draw pass de `GPUParticles3D`, e a malha de `CPUParticles3D`;
- `material` de cada `CanvasItem`;
- a cadeia `next_pass` de cada um.

Depois do `free()`, `_v18b_keep_mats` guarda esse conjunto por caminho de cena e solta o conjunto anterior da mesma cena só nesse momento, quando o novo já segura os mesmos shaders. No máximo 4 interiores ficam guardados; o usado há mais tempo é solto primeiro. Os shaders não morrem com o interior, então o `free()` não espera compilação, e a volta ao mesmo interior não recompila.

Opções descartadas:

- Manter o interior inteiro em cache, como o overworld: segura cerca de 650 nós e o HUD do interior, com risco de estado (diálogo, NPC, flags) bem maior.
- Fatiar a liberação atrás da tela: a espera está numa única chamada nativa por shader e não se divide.
- Esperar as compilações antes de sair: o tempo continua na tela preta.

O corte vem ligado por padrão no Switch. Para desligar: `--no-cut=cut_keep_room_mats` em `args.txt` ou o arquivo `data/no_cut_keep_room_mats`. A linha `[DBG6]` de configurações mostra `cut_keep_room_mats=true|false`.

### Memória extra

Binário do editor 4.7.2 com o `.pck` de medição, modo `cycle` (3 voltas Centro + casa de Pallet, depois Centro → casa → saída por Pallet). Logs `work/meas-v18b/mem-off-ed.log` e `mem-on-ed.log`, amostras no mapa.

| Ponto | Estática sem / com (MB) | Vídeo sem / com (MB) | Recursos sem / com |
| --- | --- | --- | --- |
| Volta 0 | 454,3 / 456,7 | 403,1 / 403,9 | 1 410 / 1 415 |
| Volta 1 | 454,8 / 457,1 | 412,1 / 404,4 | 1 410 / 1 415 |
| Volta 2 | 455,0 / 457,0 | 412,8 / 405,0 | 1 410 / 1 416 |
| Interior para interior | 455,6 / 456,5 | 413,1 / 408,9 | 1 415 / 1 419 |

- [FATO] Com o corte: cerca de 1 a 2,4 MB a mais de estática e 4 a 6 recursos a mais. A memória de vídeo não sobe; a diferença de ±8 MB entre as rodadas é ruído.
- [FATO] Guardados: 81 materiais do Centro de Viridian e 31 da casa de Pallet. A coleta leva 1,7–3,0 ms no Mac.

## 4. Log para o console

- `[DBG8] free_pipelines desde_chegada: ... materiais_guardados=N`: sempre na descarga de interior. Mostra as compilações pedidas desde o fim da chegada na cena e quantos materiais foram guardados. Custo: leitura de 5 contadores.
- `dbg8_free` (desligado por padrão; `--cut=dbg8_free` em `args.txt` ou o arquivo `data/dbg8_free`): descarga instrumentada. Guarda referências fracas aos recursos usados pela cena (propriedades gravadas e variáveis de script, até 3 níveis, mais os materiais das superfícies), libera por partes (netos, filhos, raiz) e imprime:
  - `[DBG8] free_detalhe`: tempo da coleta, do `free()` e da raiz, recursos vistos e mortos;
  - `[DBG8] free_mortos_por_tipo` e `[DBG8] free_mortos` (materiais, shaders, ambiente e texturas, até 24 nomes);
  - `[DBG8] free_lentos`: as 10 partes mais lentas, com o número de nós;
  - `[DBG8] free_pipelines desde_chegada: ... | durante_free: ...`.
  - A coleta leva cerca de 90 ms no Mac; no console deve ser bem mais. Use só para diagnóstico.
- `DbgV6.VERSION` = v18b.

## 5. Validação no Mac

Binário de release 4.7.1, Metal, cortes do Switch ligados (`cut_room_props`, `cut_room_preload`, `cut_unload_split`, `cut_dirt_cache`, `cut_keep_overworld`, `cut_keep_room_mats`). Harness `work/meas-v18b/mac_v18b.gd` (modos `vc2`, `cycle`, `whiteout`, `save`).

| Trecho (ms) | Volta 0 | Volta 1 | Volta 2 |
| --- | --- | --- | --- |
| Entrada no Centro | 795 | 663 | 665 |
| Saída do Centro | 726 | 1 114 | 1 096 |
| Entrada na casa de Pallet | 723 | 652 | 653 |
| Saída da casa | 1 378 | 1 289 | 1 279 |

- [FATO] Compilações desde a chegada: Centro 0 em todas as voltas; casa `surface+2 draw+1 spec+1` só na volta 0 e 0 depois. Na v18 sem o corte, a casa compilava isso em toda volta.
- [FATO] Centro → casa de Pallet → saída por Pallet: 662 / 690 / 746 ms, com 0 compilações.
- [FATO] Derrota em batalha selvagem: o jogador chega ao Centro em `(0, 0, 2.7)` com controles ligados em 2 656 ms; a saída leva 719 ms.
- [FATO] Salvar no Centro, ir ao título (overworld guardado liberado em 69,8 ms), continuar: volta ao Centro na mesma posição em 712 ms; a saída leva 1 342 ms.
- [FATO] Nenhum `SCRIPT ERROR` nos logs `cycle`, `whiteout`, `save`, `vc2-on`, `vc2-off` e `cycledbg`.
- [FATO] `check_scripts`: 488 scripts, com as mesmas 4 falhas antigas. `check_pck_imports`: igual à v18 (só `data/patrons.csv` sem arquivo). Export com rc 0 e 0 erros. O `.pck` contém `cut_keep_room_mats` e `dbg8_free` em `scripts/transitions.gdc`.

## Não verificado

- No console: se a 1ª saída do Centro cai de 17 s para perto de 2 s, e se a espera era mesmo de compilação de pipeline (a hipótese da seção 2).
- O Godot 4.7.2 do console: o caminho de espera foi lido no código 4.5-stable.
- A memória extra no Switch (no Mac, cerca de 2 MB de estática).
- Interiores com materiais que não passam pela coleta (por exemplo, criados num script e guardados só numa variável, ou de nós que não são `GeometryInstance3D` nem `CanvasItem`). O sinal no console é `free_pipelines desde_chegada` acima de zero numa 2ª visita.
- A primeira entrada num interior ainda compila os pipelines dele; a correção só evita a espera na saída e a recompilação na volta.
