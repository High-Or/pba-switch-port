# Diagnóstico: Vulkan device lost aos ~304 s na v2 (fase 7, 2026-12-01)

Evidência (somente leitura): `work/evidence-2026-12-01-v2/{logs.txt,crash.log}`. Nenhum build novo, nada escrito no SD, nada testado por mim no console.

**[FATO]** foi verificado em arquivo, fonte ou desmontagem. **[HIPÓTESE]** é inferência com experimento mínimo.

## 1. Resumo

| # | Achado | Estado |
|---|--------|--------|
| 1 | O crash é um abort deliberado do Godot depois de `vkQueueSubmit` devolver `VK_ERROR_DEVICE_LOST`. Não é bug de ponteiro nem instrução inválida. | FATO |
| 2 | O Switch não reporta a feature `mobile`; o jogo sobe em qualidade **Alta** (SSAO, SSIL, SSR, névoa volumétrica, glow, MSAA 2x, resolução até 1080p) em Forward+ no NVK/GM20B. | FATO (código); efeito no hang: HIPÓTESE |
| 3 | O device lost vem de um hang de GPU. O que o provocou não está provado. | HIPÓTESE (ranqueada na seção 4) |
| 4 | `missing path mask` (220 s) é regressão da recuperação: o `.pck` original tinha os 36 PNGs de máscara crus; o da v1/v2 só tem `.import`/`.ctex`. Não causa o device lost. | FATO |
| 5 | Prewarm de 144,7 s = 33 s de shader zoo + 70 s carregando 6 cenas; 36 s antes disso são compilação de scripts dos autoloads. | FATO (tempos); causa de cada trecho: HIPÓTESE |
| 6 | 8 525 texturas lossless somam ~2,7 GB em RGBA8 se todas fossem carregadas; só um subconjunto é carregado de cada vez, o que a cena usa não foi medido. | FATO (tamanhos); uso real: HIPÓTESE |

## 2. Crash simbolizado

### 2.1 Binário [FATO]
`/work/bav/build/godot/bin/godot.switch.template_release.arm64`: build-id `1a52fb27f27764791a26c99d2955753def08ccfb`, igual ao Module Id do `crash.log`. É o mesmo ELF da fase 5, stripped; `addr2line` não resolve. Simbolização por desmontagem e pelo fonte em `/work/bav/build/godot`.

### 2.2 PC `+0xead15c` [FATO]
- Opcode `d4207d00` = `brk #0x3e8`, o `GENERATE_TRAP()` do Godot.
- Logo antes: `mov w2,#3268` (linha), duas chamadas de impressão de erro e o `brk`. Isso é `CRASH_NOW_MSG` em `drivers/vulkan/rendering_device_driver_vulkan.cpp:3268`, dentro de `RenderingDeviceDriverVulkan::command_queue_execute_and_present`:

```cpp
err = vkQueueSubmit(device_queue.queue, 1, &submit_info, vk_fence);
if (err == VK_ERROR_DEVICE_LOST) {
    print_lost_device_info();
    CRASH_NOW_MSG("Vulkan device was lost. ...");   // linha 3268
}
```

- Isso bate com a última linha do log (`command_queue_execute_and_present`, 304,236 s). Resposta à pergunta 1: **é abort pós device-lost**, não outro erro.

### 2.3 Pilha [FATO parcial]
- `+0x22df140` (frame 0): logo após `blr` por vtable (+448), ou seja, chamada virtual ao driver Vulkan (`command_queue_execute_and_present`), feita pelo código de fim de frame do `RenderingDevice`. Os frames `+0x22dfde0`, `+0x22e0670` e `+0x2357400` encadeiam funções vizinhas do mesmo módulo (laços sobre o array de frames, struct de 440 B); `+0x24614e0` chama dois métodos virtuais em sequência (vtable +112 e +128) e é compatível com o laço de desenho do servidor de render.
- Os nomes exatos desses frames não foram extraídos (sem símbolos). A conclusão do item 2.2 não depende deles.

### 2.4 O erro anterior [FATO]
`Couldn't wait for Vulkan fence (VkResult error -4)` em 304,069 s vem de `fence_wait` (`vkWaitForFences` com timeout infinito, linha 3055). `-4` é `VK_ERROR_DEVICE_LOST`. `VK_EXT_device_fault not available` (304,2 s): o NVK não oferece a extensão, então não há informação de falta/endereço da GPU. A GPU travou (ou foi resetada pelo kernel/driver) e a engine esperava indefinidamente por ela até o driver declarar a perda.

## 3. O que a cena fazia entre 220 e 304 s

### 3.1 Linha do tempo [FATO]
| t (s) | evento |
|-------|--------|
| 3,6 | `[DBG] boot … os=Switch s3tc=true etc2=true astc=true bptc=true threads=true processors=3` |
| 39,6 a 41,0 | todos os autoloads carregados (36 s desde o boot) |
| 41,9 | prewarm start |
| 74,8 | shader zoo pronto (32,9 s) |
| 144,7 | prewarm end (mais 69,9 s) |
| 158,6 | `[save]` |
| 181,0 | `[transitions]` |
| 220,7 | `missing path mask res://data/masks/pallet_town_path_0.png` |
| 304,1 | fence -4, device lost, crash |

Não há nenhuma linha entre 220,7 e 304,0 s. Não se sabe o que a GPU executava no instante do travamento; o log não registra memória, FPS nem cena ativa.

### 3.2 Configuração de render ativa [FATO, lida em `project.godot`, `settings.gd` e no template]
- Renderer: **Forward+** (log, 1,056 s). O jogo não usa o Mobile renderer; `Settings` ainda prevê `gl_compatibility`.
- `OS.has_feature("mobile")` é **falso** no Switch: `platform/switch/os_switch.cpp` não sobrescreve `_check_internal_feature_support` e o core só liga `mobile` nas plataformas Android/iOS. Consequência em `scripts/settings.gd`:
  - `default_quality()` devolve 1 (Alta) (`settings.gd:199`).
  - `render_scale()` devolve `min(1, 1080 / lado_menor)`: **1,0 em portátil (720p) e no dock (1080p)**, sem redução de resolução e sem FSR (`settings.gd:92-109`).
  - Qualidade Alta liga: SSAO, SSIL, SSR (96 passos), glow, névoa volumétrica (`settings.gd:314-325`), sombras de todas as luzes (`:350`), MSAA 2x (`:381`) e atlas de sombras posicionais cheio.
  - `project.godot`: sombra direcional 2048, `msaa_3d=4x` no projeto (o `Settings` troca para 2x depois do primeiro frame), bokeh de DOF configurado.
  - Física a 60 Hz (a tabela de "mobile" de 30 Hz também não se aplica).
- `WaterReflections` é autoload; há 19 pontos que criam `SubViewport` ou usam `render_target_update_mode` em `scripts/` (cada um renderiza a cena de novo).
- Não há save, então a qualidade e a resolução vêm do padrão (Alta, Auto).

### 3.3 Máscara ausente [FATO]
`PathMask.decode()` (`scripts/world/terrain/path_mask.gd:179`) lê o PNG cru com `FileAccess.get_file_as_bytes("res://data/masks/…png")`. O `.pck` original (`work/src`) tinha os 36 `data/masks/*.png` crus (0 `.import`). Na recuperação o GDRE criou `.import` para eles, e o export só leva o `.ctex` (v2: 36 `.import`, 0 PNG cru). O erro é visual (os caminhos de terra não são desenhados) e não passa pela GPU. É a única diferença de arquivos cru entre o original e a v2 além dos addons removidos de propósito (varredura: 130 ausentes, 36 de máscara, o resto addons).

## 4. Hipóteses do device lost, ranqueadas

Nenhuma está provada. O fato comum: a GPU travou depois de ~84 s na cena do mundo, com carga de qualidade Alta em resolução cheia.

**H-A (mais provável): carga excessiva por frame em qualidade Alta, resolução cheia e Forward+ no GM20B/NVK.** O trabalho de SSAO/SSIL/SSR/névoa volumétrica/glow/MSAA/sombras, mais os SubViewports de reflexo, estoura o tempo máximo de um trabalho de GPU, e o driver reseta o canal (equivalente de TDR). Indício: nada reduz a carga no Switch (seção 3.2). Contra: o hang aconteceu só depois de 84 s, não ao entrar na cena.
- Experimento mínimo, sem build: criar `settings.cfg` em `sdmc:/switch/PokemonBattleAdvanced/data/` (que é o `user://` do app) com:
  ```
  [options]
  quality=0
  resolution=1
  ```
  (`quality=0` desliga SSAO/SSIL/SSR/glow/névoa e MSAA. **Correção da rodada 2:** com `resolution=1` a escala é `min(1, 720/lado_menor)`, que dá **1,0 em portátil** (render a 720p cheio, sem FSR) e 0,667 no dock; os 0,75 + FSR só valem com `resolution=0`.) Se o jogo passar de 304 s na mesma cena, H-A é confirmada. Se cair no mesmo ponto, H-A cai de ranking. **Resultado: caiu aos 264 s; ver a seção 8.**
- Quem faz a gravação no SD é o dono; eu não escrevi nada.

**H-B: acúmulo de memória de GPU/RAM até o driver perder o dispositivo.** Texturas "plain" (lossless, `compress/mode=0`) ocupam RGBA8 na VRAM: 8 525 arquivos de 189 MB em disco somam ~2,7 GB (estimativa por largura×altura×4, com mipmaps onde há; 43 delas têm ≥1024² e 11 têm 2048²). As 244 VRAM (s3tc e etc2) somam ~0,23 GB cada família, e **só uma** variante por textura é carregada (a engine escolhe a primeira entre `s3tc`, `etc2` que o dispositivo suporta: aqui `s3tc`). O pacote de 594 MB não entra na RAM; o tamanho do arquivo não importa, importa o que a cena carrega. A memória é compartilhada (Tegra X1, 4 GB totais, parte reservada ao sistema e ao hbmenu). Esperaria `VK_ERROR_OUT_OF_DEVICE_MEMORY` antes do device lost, e ele não aparece no log; por isso fica abaixo de H-A.
- Experimento mínimo: o pck pode ganhar um autoload `[DBG]` que imprima a cada 5 s `RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED)`, `RENDERING_INFO_TEXTURE_MEM_USED`, `OS.get_static_memory_usage()` e `Engine.get_frames_per_second()`. Só muda o `.pck`, não o template. Com isso se vê se a memória sobe até o travamento. Depende de nova geração do `.pck`, que não fiz.

**H-C: um shader ou efeito específico (loop longo em fragment/compute) pendura a GPU no NVK.** Candidatos pelo código: `water_reflection`/`garden_water`/`path_organic` (sombreadores de cenário em `Prewarm.SHADERS`), névoa volumétrica, SSR e `sun_shaft`. O prewarm de 33 s compilou os pipelines sem travar; um travamento só na execução na cena ainda é possível.
- Experimento mínimo (bisseção, sem build): usar `settings.cfg` da H-A e depois reativar um efeito por vez. Alternativa com novo `.pck`: desativar o autoload `WaterReflections` e comparar.

**H-D: bug do driver NVK/hardware em carga prolongada (térmico, clock).** `CPU-Boost` está ativo; o clock de GPU e a temperatura não são logados. Não é testável diretamente. Só se nenhuma das anteriores explicar.

Observação: a engine espera o fence com `UINT64_MAX`; se a GPU simplesmente ficasse lenta, não haveria erro. O `-4` indica que o driver declarou a perda, não que o jogo ficou lento.

## 5. Prewarm de 144,7 s

### 5.1 Fato
- 36 s (3,6 → 39,6 s) antes do prewarm: compilação dos scripts dos autoloads (a árvore de `preload` puxa quase todos os scripts do jogo); processors=3 (3 núcleos A57 do homebrew, a 1785 MHz com boost).
- 32,9 s: `_warm_shader_zoo()` (`prewarm.gd:135`): 44 shaders 3D + 4 de canvas + inline, **um quad e um `await process_frame` por shader**, num SubViewport de 64×64 com sombra e MSAA do viewport.
- 69,9 s: `_preload_scenes()` carrega em sequência 6 cenas (`WARM_SCENES`): `pallet_town_interiors`, `Bedroom`, `PlayerHouse`, `overworld`, `zones/pallet_town`, `zones/route_1`, com `load_threaded_request`.
- `Prewarm.wanted()` só devolve falso em modo `headless` ou no editor (`prewarm.gd:~103`). Não há argumento de linha de comando nem flag para pular.

### 5.2 Hipóteses
- O shader zoo é CPU-bound (SPIR-V e compilação NVK) e deve cair no segundo boot se o cache de pipelines persistir (`rendering/shader_compiler/shader_cache` é true por padrão e `OS_Switch::get_cache_path()` é `<app>/data/cache`). **Teste:** abrir o jogo uma segunda vez e comparar `[DBG] prewarm shader zoo done`. Se não cair, o cache não persiste.
- Os 70 s das cenas são leitura do SD e decodificação/upload de texturas e malhas (primeiras cenas do mundo). **Teste:** o mesmo segundo boot; se a leitura estiver em cache de página do sistema, cai.
- Os 36 s dos autoloads não têm cache; só reduzem se houver menos scripts no caminho dos `preload`.

### 5.3 Pular ou limitar (proposta, não aplicada)
- `Prewarm.wanted()` retorna falso quando `OS.get_name() == "Switch"`: o título aparece ~110 s antes. Em troca, a primeira vez que cada shader/cena aparece causa engasgos e o trabalho de compilação cai no meio do jogo. Como o device lost surgiu no jogo, **pular o prewarm também muda o risco do hang**; só decidir depois de H-A.
- Alternativa menor: manter o zoo e pular só `_preload_scenes()` (70 s), mantendo `pallet_town` e `overworld` com carga normal na transição.
- Não há informação suficiente para dizer se o prewarm ajuda ou piora a estabilidade.

## 6. Mudanças propostas (não aplicadas; nenhum build)

Ordem sugerida, uma variável por rodada:

1. **Sem build (arquivo no SD, feito pelo dono):** `data/settings.cfg` com `quality=0` e `resolution=1` (seção 4, H-A). Resultado esperado: passa de 304 s ou cai no mesmo ponto.
2. **Novo `.pck` (sem mexer no template), pacote único com:**
   - `apply_quality`: tratar `OS.get_name() == "Switch"` como `mobile` para o padrão de qualidade (padrão 0), render scale ≤ 0,75 (540p portátil, 720p no dock) e FSR; sombras e MSAA off por padrão.
   - `export_presets.cfg`/`project.godot`: `anti_aliasing/quality/msaa_3d=0`, `lights_and_shadows/directional_shadow/size=1024`.
   - Máscaras: remover os 36 `.import` de `data/masks/*.png` na cópia, para o PNG ir cru no `.pck` como no original. Corrige o `missing path mask`.
   - Instrumentação `[DBG]` de memória e FPS a cada 5 s (H-B), mais o nome da cena ativa.
   - `Prewarm.wanted()` só na rodada seguinte, depois de H-A.
3. **Template:** se for preciso tornar o Switch "mobile" na engine (`OS.has_feature("mobile")`), isso exige novo build do template; só com autorização do dono.

## 7. O que ficou verificado e o que não

| Verificado | Não verificado |
|-----------|----------------|
| ELF e build-id; PC = `CRASH_NOW_MSG` em `rendering_device_driver_vulkan.cpp:3268` após `vkQueueSubmit` = DEVICE_LOST | Nomes exatos dos frames 1 a 4 da pilha |
| `-4` do fence = DEVICE_LOST; sem `VK_EXT_device_fault` | O que a GPU executava no instante do travamento |
| Switch não reporta `mobile`; qualidade Alta, render scale 1,0, Forward+ | Se a carga de efeitos é a causa (H-A) |
| 36 PNGs de máscara crus no original, ausentes na v1/v2 | Quanto de VRAM/RAM a cena usa de fato (H-B) |
| Tempos de boot, zoo e preload (log) | Se o cache de pipelines persiste entre boots |
| Tamanho das texturas lossless e VRAM (estimado por cabeçalhos) | Qualquer teste em Switch real |

---

# 8. Rodada 2 (v3cfg): H-A falhou, mesma assinatura de crash (2026-12-01)

Evidência: `work/evidence-2026-12-01-v3cfg/{logs.txt,crash.log}`. Configuração do teste: `data/settings.cfg` com `[options] quality=0 resolution=1`. Nada foi gerado, escrito no SD ou testado por mim.

## 8.1 Crash idêntico [FATO]
- PC `+0xead15c`, opcode `d4207d00` (`brk #0x3e8`), LR igual ao PC, pilha com os mesmos retornos `+0x22df140`, `+0x22dfde0`, `+0x22e0670`, `+0x2357400`, `+0x24614e0`. O log termina com fence `-4`, `VK_EXT_device_fault not available` e `Vulkan device was lost` em `rendering_device_driver_vulkan.cpp:3268`. Mesma causa imediata da seção 2: abort do Godot depois de `VK_ERROR_DEVICE_LOST`.
- Nenhuma linha de erro de memória nos dois logs (`grep -c "out of|OUT_OF|vkAllocate|memory"` = 0 em v2 e v3cfg).
- `Program ID 0100152000022000`, `Process Name hbloader` (v3cfg). Não é o título do Álbum (`010000000000100D`). Pelo que sei, esse ID é o de um jogo comercial usado como *title override*, o que indica lançamento em modo Application (não applet). Isso não está verificado aqui e não prova que R foi segurado.

## 8.2 Linha do tempo v2 contra v3cfg [FATO, dos logs]
| evento | v2 (t em s) | v3cfg (t em s) |
|---|---|---|
| boot `[DBG]` | 3,6 | 3,6 |
| autoloads carregados | 39,6 | 26,7 |
| prewarm start | 41,9 | 28,9 |
| shader zoo pronto | 74,8 (32,9 s) | 81,0 (52,1 s) |
| prewarm end | 144,7 (102,8 s) | 159,0 (130,1 s) |
| `[save]` | 158,6 | 161,4 |
| `[transitions] freed 0 …` | 181,0 | 194,7 |
| `missing path mask` | 220,7 | 233,1 |
| device lost | 304,1 | 264,1 |
| transição → máscara | 39,7 | 38,4 |
| máscara → crash | 83,4 | 31,0 |

Leituras que o log sustenta:
- A construção do mundo de Pallet Town leva ~39 s nos dois (transições → erro da máscara), então o erro da máscara marca o fim da construção. O crash vem **depois** dela, já com a cena montada, em 83 s (v2) e 31 s (v3cfg). O intervalo não é constante: não é um evento fixo (um shader específico no primeiro frame teria atraso igual).
- O shader zoo ficou **mais lento** na v3cfg (52 s contra 33 s) e o prewarm inteiro também (130 s contra 103 s), apesar de qualidade menor e autoloads mais rápidos (cache de páginas do SD). Não tenho explicação provada; a diferença de zoo é a favor de "o cache de pipelines não persiste ou não é usado" (HIPÓTESE, ver 8.5).
- O processo vive 304 s e 264 s: o crash não ocorre num tempo absoluto fixo desde o boot.

## 8.3 O `settings.cfg` foi aplicado? [parte FATO, parte NÃO PROVÁVEL]
FATO (código do template e do jogo):
- `OS_Switch::get_user_data_dir()` devolve `get_data_path()` = `<diretório do executável>/data` (`platform/switch/os_switch.cpp:101-120`), sem subpasta de projeto (o `use_custom_user_dir` do projeto é só do `daily_tower_build`). O diretório do executável vem de `argv[0]`, e o `logs.txt` é gravado no mesmo diretório (`get_app_dir_from_argv`, `switch_wrap.cpp:97-130`). Logo, `user://settings.cfg` = `sdmc:/switch/PokemonBattleAdvanced/data/settings.cfg`, ao lado do `logs.txt` (o dist tem `PokemonBattleAdvanced/PokemonBattleAdvanced.nro`).
- `Settings.load_cfg()` usa `read_path()`: `SharedPaths.for_user_path` só devolve caminho no Android; no Switch o caminho é `user://settings.cfg` (`settings.gd:40,204-222`). Lê `[options] quality` e `resolution` com `clampi` (`settings.gd:252-253`). Qualidade 0 = "Low", resolução 1 = "720p".
- `Settings` chama `apply_quality.call_deferred()` no `_ready`, que aplica escala, MSAA e atlas de sombras e percorre os `WorldEnvironment`.
- Efeito real do par `quality=0 resolution=1`: SSAO, SSIL, SSR, glow e névoa volumétrica desligados, MSAA desligado, atlas de sombras posicionais 1024; escala 3D = `min(1, 720/lado_menor)` = **1,0 em portátil** (720p cheio) e 0,667 no dock. Sombras direcionais, SubViewports de reflexo e física a 60 Hz **não** mudam (`settings.gd:92-98, 296-325, 375-392`).

NÃO PROVÁVEL com a evidência atual:
- `ConfigFile.load` falha em silêncio e nenhuma linha do log registra qualidade, resolução, escala ou MSAA. O log só tem `[save] path=user://save.json` (caminho virtual, não o real). Se o arquivo estava com outro nome (por exemplo `settings.cfg.txt`), em outra pasta, ou sem a seção `[options]`, o jogo subiu em Alta sem aviso. O dono sabe onde o gravou: conferir com o caminho acima.
- Indício fraco: a qualidade menor não encurtou o prewarm nem o zoo (8.2), o que combina com "não aplicado", mas também com "o zoo não depende de qualidade".

Conclusão: H-A não está refutada nem confirmada, porque a aplicação do arquivo não foi comprovada. Se o arquivo foi aplicado, o crash ocorre com efeitos de pós-processo e MSAA desligados, e H-A (efeitos pesados) perde peso.

## 8.4 Memória [FATO onde indicado, o resto ESTIMATIVA]
- O `.pck` de 594 MB (duas variantes, s3tc e etc2) não fica residente: o Godot lê só o índice (≈21 000 entradas) e os arquivos sob demanda. O tamanho do arquivo não é o consumo de RAM nem de VRAM.
- Texturas lossless ("plain") viram RGBA8 sem compressão (4 B/pixel, +33% com mipmaps). Soma teórica de todas as `.ctex` plain: ~2,7 GB (seção 1, linha 6); isso é teto, não consumo.
- Alcance estático das 6 cenas do prewarm (`WARM_SCENES`, dependências em `.tscn/.tres/.gd` por varredura recursiva de `res://`): 350 arquivos, 64 texturas plain ≈ 17 MB e 8 texturas s3tc ≈ 3 MB de VRAM. Ou seja, **o prewarm retém pouca memória por referência estática**. Retenção: `_kept[path] = res` guarda as 6 `PackedScene` em variável estática até `Prewarm.release()` (`prewarm.gd:100-108,269-270`); a liberação não foi traçada aqui.
- Ressalva: modelos e props de Pallet Town entram dinamicamente (`Props`, `AsyncAssets`); `assets/models` pesa 426 MB no projeto e a fatia carregada não pôde ser calculada sem rodar. `[transitions] freed 0 cached models/materials` em 181 s e 194,7 s mostra que o cache de props estava vazio nesse ponto (nada a liberar).
- O que cresce entre 160 s e 264 s: **não há dado**. Os logs não têm uso de memória, VRAM, FPS nem nome da cena. As candidatas (HIPÓTESE): construção de Pallet Town (~39 s, carga dinâmica de modelos e texturas plain), SubViewports de `WaterReflections`, buffers de sombra e do renderer.
- Teto de hardware: 4 GB de RAM unificada, compartilhada entre CPU e GPU (Tegra X1); o homebrew em modo Application dispõe de menos que isso (o README do bavvtm diz: "Full RAM Mode Required: Launching from the Album menu (Applet Mode) is blocked due to low memory", e o template mostra um splash e não roda o jogo em applet; `godot_switch.cpp:29-30`). O orçamento exato de heap e GPU não foi medido.

### Sobre o item do mesa-switch citado no pedido [FATO, fonte lida]
O link `danfromtico/mesa-switch/issues/8` redireciona para a **pull request #8** ("horizon: report device OOM when GPU buffer backing allocation fails"). O texto diz que uma falha de alocação do backing de um buffer de GPU, depois de esvaziar o cache de BOs, passa a devolver `NOUVEAU_HORIZON_ERROR_OUT_OF_DEVICE_MEMORY` (antes era classificada como falha de memória do host). A própria descrição diz que corrige a classificação, "not the amount of available memory", e que um teste de exaustão em hardware não foi feito. **Ela não menciona `VK_ERROR_DEVICE_LOST`.** Portanto: não prova que o nosso device lost seja OOM. Ela só mostra que o NVK no Horizon pode errar o tipo de erro numa falha de alocação. Se o Godot recebesse o código, ele imprimiria um erro de memória antes (não há nenhum). Se a falha de alocação se manifestar como perda de dispositivo em outro caminho do driver, isso não está documentado na fonte lida. H-B sobe de peso, mas por exclusão, não por prova.

## 8.5 Hipóteses reordenadas
| # | Hipótese | Peso agora | Por quê |
|---|---|---|---|
| H-B | Esgotamento de memória unificada (RAM/GPU) durante ou depois da construção do mundo | maior | efeitos desligados (se aplicados) não evitaram o crash; o crash ocorre depois do mundo montado; intervalo variável combina com acúmulo; sem dado direto e sem mensagem de OOM |
| H-E | `settings.cfg` não aplicado (nome, pasta, seção) | média | sem log de qualidade; a v3cfg foi mais lenta no prewarm |
| H-C | Shader/efeito específico de Pallet Town (água, reflexos, sombras direcionais, `sun_shaft`) | média | a cena montada é a mesma nas duas rodadas; não muda com `quality=0` (reflexos e sombra direcional ficam) |
| H-A | Carga de pós-processo/MSAA | baixa (se H-E for descartada) | só se desligar isso não bastar, e a rodada não prova aplicação |
| H-D | Driver/térmico/tempo de uso | baixa | tempos de queda diferentes (264 s e 304 s) não indicam limite fixo; sem log térmico |

## 8.6 Experimentos mínimos (nenhum executado)
**Sem build nem `.pck` novo (só arquivos no SD, feitos pelo dono):**
1. *Provar a aplicação da config (H-E):* conferir que o arquivo está em `sdmc:/switch/PokemonBattleAdvanced/data/settings.cfg`, com a primeira linha `[options]`. Observação visual: com `quality=0` não há SSAO, brilho (glow), névoa volumétrica nem reflexos de tela, e as bordas ficam serrilhadas (sem MSAA). Se o visual não mudar, a config não foi lida.
2. *Mudar de renderer (H-A/H-C/H-B):* criar `sdmc:/switch/PokemonBattleAdvanced/args.txt` (tokens separados por espaço ou linha; `#` abre comentário, parser em `switch_wrap.cpp:145-165`) com `--rendering-method mobile`. O Mobile usa menos memória de renderer (sem buffers de SSAO/SSR/volumétrico) mas é a mesma API Vulkan. É um experimento de risco: a compatibilidade dos shaders do jogo com o Mobile no NVK não foi testada. Se o crash persistir com Mobile, H-A sai quase de vez.
3. *Resolução menor de verdade (H-B/H-A):* com `resolution=0` e `quality=0` o jogo usa escala 0,75 com FSR no portátil (540p), que reduz os buffers de render. Se passar de 264 s, a pressão é de render target (memória ou carga), não de textura.

**Com `.pck` novo (precisa de autorização do dono; nada foi gerado):**
4. *Instrumentação mínima (H-B, H-E):* um autoload `[DBG]` com este conteúdo:
```gdscript
extends Node
func _ready() -> void:
	print("[DBG] cfg quality=%d resolution=%d scale=%.3f msaa=%d method=%s" % [
		Settings.quality, Settings.resolution, get_viewport().scaling_3d_scale,
		get_viewport().msaa_3d, RenderingServer.get_current_rendering_method()])
	var t := Timer.new(); t.wait_time = 5.0; t.autostart = true
	t.timeout.connect(_tick); add_child(t)
func _tick() -> void:
	var rs := RenderingServer
	print("[DBG] t=%d static=%dMB peak=%dMB vram=%dMB tex=%dMB buf=%dMB fps=%d nodes=%d scene=%s" % [
		Time.get_ticks_msec() / 1000, OS.get_static_memory_usage() >> 20, OS.get_static_memory_peak_usage() >> 20,
		rs.get_rendering_info(rs.RENDERING_INFO_VIDEO_MEM_USED) >> 20,
		rs.get_rendering_info(rs.RENDERING_INFO_TEXTURE_MEM_USED) >> 20,
		rs.get_rendering_info(rs.RENDERING_INFO_BUFFER_MEM_USED) >> 20,
		Engine.get_frames_per_second(), int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)),
		str(get_tree().current_scene.scene_file_path) if get_tree().current_scene else "-"])
```
   O `logs.txt` é sem buffer (`_IONBF`), então as últimas linhas antes do crash sobrevivem. A primeira linha prova a configuração aplicada. Com a série de 5 em 5 s dá para ver se `static`/`vram` sobem até o instante do device lost e se o FPS cai antes dele.
5. *Pular o prewarm por flag (sem GPU extra):* hoje `Prewarm.wanted()` (`prewarm.gd:112-113`) só olha `headless`/editor e não há flag. Alteração mínima proposta: `return DisplayServer.get_name() != "headless" and not Engine.is_editor_hint() and not ("--no-prewarm" in OS.get_cmdline_user_args())`. O `args.txt` passa o argumento com `-- --no-prewarm` (o `Settings` já usa o mesmo mecanismo com `--mobile-physics-cap`). Efeito esperado: título ~100 a 130 s mais cedo; o custo vem como compilação de shader e carga no meio do jogo. Isso testa se o prewarm contribui para o esgotamento (as 6 cenas ficam retidas em `_kept`) ou para o travamento.

**Ordem sugerida:** 1 (grátis, resolve H-E), depois 3 e 2 (sem `.pck`), e em paralelo um `.pck` de teste único com 4 + 5, para que a próxima falha traga curva de memória e prova da configuração.

## 8.7 Verificado e não verificado nesta rodada
| Verificado | Não verificado |
|---|---|
| Mesmo PC e mesma pilha; mesma causa imediata (abort pós device-lost) | Se `settings.cfg` foi lido (sem log) |
| `user://` = `<diretório do app>/data`, mesmo diretório do `logs.txt`; `Settings` lê `[options] quality/resolution` desse arquivo | Uso real de RAM/VRAM em qualquer instante |
| `resolution=1` dá escala 1,0 em portátil; a descrição da rodada 1 estava errada | O que a GPU executava em 264 s |
| Mundo leva ~39 s para montar; crash vem 83 s (v2) e 31 s (v3cfg) depois | Por que o shader zoo ficou mais lento (52 s) e se o cache de pipelines persiste |
| Retenção estática das 6 cenas ≈ 20 MB de textura; modelos dinâmicos não medidos | Se o item do mesa-switch se aplica (a PR #8 não cita device lost) |
| Nenhuma mensagem de OOM nos logs | Se o lançamento foi em Full RAM (indício: Program ID de título, não de applet) |

---

# 9. Build de diagnóstico v3-diag (2026-12-01)

Só instrumentação, sem mudança de comportamento do jogo além da flag de prewarm. Gerado em `dist/v3-diag/PokemonBattleAdvanced/`; nada foi escrito no SD e nada foi testado no console.

| arquivo | tamanho | sha256 |
|---|---|---|
| `PokemonBattleAdvanced.pck` | 594 440 136 B (v2: 594 435 560 B; +4 576 B) | `0b484fa03a85d4de262b2cdec255fe849b58689240c8ed2378d1e2651f62113f` |
| `PokemonBattleAdvanced.nro` | 91 692 312 B, `cmp` idêntico ao v2 | `9c19c38fc68e25c5f3cbf7a226d81ce029ff615c21a7ba8e0a2293de5bb201d2` |

Reprodução: `cp -cR work/port-v2 work/port-v3 && python3 -I tools/apply_v3.py work/port-v3`, depois `godot --headless --path work/port-v3 --import` e `--export-pack "Switch pack" <caminho absoluto>/PokemonBattleAdvanced.pck` (caminho relativo falha: o Godot resolve a partir da pasta do projeto). Diff completo: `work/v3-diag.diff`.

## 9.1 O que mudou
- `scripts/dbg_tick.gd` (autoload novo `DbgTick`, o último da lista), ativo só com `OS.get_name() == "Switch"` ou `--dbg-tick` (teste no desktop). Cada linha vai ao `logs.txt` (stdout sem buffer) e a `user://dbg_v3.log` (`<app>/data/dbg_v3.log`, regravado a cada boot) com `flush()` por linha:
  - boot: `[DBG] cfg path=… real=… exists=… load_err=… file_quality=… file_resolution=…` (lê o `settings.cfg` por conta própria) e `[DBG] effective quality=… resolution=… scale3d=… mode3d=… msaa3d=… shadow_atlas=… win=… method=… high=…` (lido um frame depois do `apply_quality`).
  - a cada 5 s: `[DBG] t_ms= static_mb= peak_mb= tex_mb= vram_mb= buf_mb= objs= prims= draws= fps= nodes= scene= path= env=ssao/ssil/ssr/glow/vfog` e o bloco `effective` de novo.
  - `[DBG] scene enter|exit name= path=` detectado por quadro (cobre qualquer troca de cena, inclusive título para mundo).
- `scripts/front/prewarm.gd`: `Prewarm.wanted()` devolve falso, com `[DBG] prewarm skipped t_ms=…`, se existir `user://no_prewarm` ou se `--no-prewarm` estiver nos argumentos.
- `scripts/transitions.gd`: três `print("[DBG] transition …")`: `go_to` (alvo e spawn), `unload` (nome e path da cena que sai) e `change_scene_to_packed` (path que entra).
- `project.godot`: uma linha de autoload.

## 9.2 Verificação (macOS, Godot 4.7.2 headless, `HOME` temporário)
- Importação: saída 0, sem erro de script. Exportação: saída 0, magic `GDPC`.
- Execução com `--dbg-tick`: a linha `cfg` sem arquivo dá `exists=false load_err=7`, e `effective` dá `quality=1(High) … msaa3d=1 shadow_atlas=4096`. Com um `settings.cfg` de teste `quality=0 resolution=1` (na pasta temporária, apagado depois): `exists=true load_err=0 file_quality=0 file_resolution=1` e `effective quality=0(Low) resolution=1 msaa3d=0 shadow_atlas=1024`. As linhas de tick saem a cada 5 s e batem com o conteúdo de `dbg_v3.log`. No headless os monitores de render valem 0, então os valores reais de VRAM só aparecem no console.
- Varredura de recursos do novo `.pck` (`tools/make_sweep_list.py` + `tools/sweep_resources.gd`): 19 985 carregamentos, **4 falhas, as mesmas da v2** (`ball_lab.gd`, `move_feel_lab.gd`, `move_lab.gd`, `ui/demo_end_card.gd`); a lista tem uma entrada a mais, `scripts/dbg_tick.gd`. Conjuntos de falhas idênticos (`diff` vazio).
- **Não verificado:** a flag `no_prewarm` e `--no-prewarm`. No headless `wanted()` sai antes, por `headless`, então o ramo novo não executa no macOS. Só o console confirma (a linha `prewarm skipped` e a ausência de `prewarm start`).
- **Não verificado:** que o nome `Performance.RENDER_*_MEM_USED` devolva valores úteis no NVK; no pior caso as linhas saem com 0 e `static_mb`/`fps`/`nodes` continuam valendo.

## 9.3 Como testar no console (o dono copia os arquivos)
Copie `PokemonBattleAdvanced.pck` (e o `.nro`, que não mudou) para `sdmc:/switch/PokemonBattleAdvanced/`, abra segurando R (modo de RAM completa).

- **A (normal):** sem `data/no_prewarm`. Para comparar com a v2 use sem `data/settings.cfg` (Alta, padrão); para comparar com a v3cfg mantenha o `settings.cfg` anterior. Deixe o jogo rodar até o crash. Recolha `logs.txt` e `data/dbg_v3.log`.
- **B (sem prewarm):** crie `sdmc:/switch/PokemonBattleAdvanced/data/no_prewarm` (arquivo vazio, nome exato, sem extensão) e repita a mesma configuração de A. Alternativa: `args.txt` na pasta do app com `-- --no-prewarm`. O log deve ter `[DBG] prewarm skipped` e nenhum `prewarm start`; o título aparece sem a tela de carregamento.
- Mude uma variável por rodada (A com ou sem `settings.cfg`; B com a mesma escolha de A).
- Leitura: (1) a linha `cfg`/`effective` do boot prova se o `settings.cfg` foi lido; (2) a série de 5 s mostra se `static_mb`, `vram_mb`, `tex_mb` ou `buf_mb` sobem até o device lost e se o `fps` cai antes; (3) as linhas `scene enter|exit` mostram em que cena e em que ponto da transição cada rodada morre.

## 10. v4-mobile: renderer Mobile (gerado em 2026-12-01)

### Hipótese e prova
O log do Switch diz `Vulkan 1.4.354 - Forward+`, mas o jogo foi feito para o renderer Mobile.

- [FATO] `project.godot` (original recuperado, port-v2 e port-v3) tem `config/features=PackedStringArray("4.7", "Mobile")` na linha 17 e **não tem** `rendering/renderer/rendering_method` (grep em todas as cópias e `rendering_method` ausente nos bytes do `.pck` original). O padrão do motor é `forward_plus`.
- [FATO] O motor define um override `rendering/renderer/rendering_method.mobile` (valor `mobile`, `main.cpp:2492`, `default_renderer_mobile = "mobile"`), que só vale quando `OS.has_feature("mobile")` é verdadeiro. A feature "Mobile" em `config/features` é só uma etiqueta do editor; não escolhe o renderer.
- [FATO] No template Switch, `OS_Switch::get_identifier()` devolve `"nintendo_switch"` e `get_name()` devolve `"Switch"` (`platform-overlay/os_switch.cpp:34-39`). `OS::has_feature` casa a etiqueta com `get_identifier()`, então o Switch não reporta `mobile`. Cai em `forward_plus`, como o log mostrou. Um override `rendering_method.switch` também não casaria (a etiqueta seria `nintendo_switch`).
- [FATO] O template aceita Mobile: `RD_ENABLED` define `renderer_hints = "forward_plus,mobile"` e o README do bavvtm lista "Vulkan Renderer (Mobile & Forward+)". Não rodei o template num Switch.
- [FATO, Mac] v3 sem argumentos: `Forward+` e `method=forward_plus`. v4 sem argumentos: `Forward Mobile` e `method=mobile`.

Conclusão: hipótese confirmada. O jogo roda em Forward+ no Switch (e em qualquer desktop) por falta de `rendering_method` no projeto; o original em Android/iOS usa Mobile pela feature `mobile`.

### Mudanças (2 arquivos, `tools/apply_v4.py` sobre a cópia do port-v3; diff em `work/v4-mobile.diff`)
1. `project.godot`, seção `[rendering]`: `renderer/rendering_method="mobile"` (base, vale em qualquer plataforma).
2. `scripts/settings.gd:199`: `default_quality(is_mobile := OS.has_feature("mobile") or OS.get_name() == "Switch")`. Só é chamado em `settings.gd:236`, quando não existe `settings.cfg`. Com o `data/settings.cfg` atual (`quality=0`, `resolution=1`) não muda nada. Não mexi em `mobile_physics()`, no teto de passos de física nem em `render_scale`, que também usam `has_feature("mobile")`, porque alterariam o comportamento.

DbgTick e os logs ficam; `[DBG] effective` imprime `method=mobile`. O `.nro` é o mesmo (sha256 `9c19c38f…01d2`).

### Verificação (Mac, sem Switch)
- Export: `godot --headless --export-pack`, saída 0, 0 erros, magic `GDPC`.
- `.pck` carregado com `--main-pack`: `Forward Mobile`, `method=mobile`.
- Varredura (`list-v3.txt`, 19 985 itens): 4 falhas, as mesmas 4 do v3 (`ball_lab.gd`, `move_feel_lab.gd`, `move_lab.gd`, `ui/demo_end_card.gd`, scripts de laboratório não usados). Nenhuma falha nova.
- Avisos novos no log do Mac: SSAO, SSIL e volumetric fog "só em Forward+". Os três ficam desligados em quality 0, então não têm efeito.
- Não verificado: boot, shaders e FPS no NVK com Mobile; o passo de shaders do jogo (`water`, `hgss_foliage`) compilar na pipeline Mobile do NVK.

### Arquivos
`dist/v4-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck` (594 440 280 B, sha256 `c8a6aee8001c15f47c40189a89f1b703cb825b4f8501465daf1bf7e16a6975c8`) e o `.nro` inalterado.

### Teste no console
Copiar a pasta para `sdmc:/switch/PokemonBattleAdvanced/` (o dono copia). Manter `data/settings.cfg` com `quality=0` e `resolution=1`, **sem** `data/no_prewarm` e sem `args.txt`. Entrar na Pallet Town e esperar 2 minutos. Ler `logs.txt` e `data/dbg_v3.log`:
1. A linha `Vulkan … - Forward Mobile` (não `Forward+`) e `[DBG] effective … method=mobile`.
2. Resultado A: passa de 305 s sem device lost (fps estável nos ticks) → o hang era do Forward+ (compute do sky/radiance ou passe só do Forward+). Resultado B: device lost na mesma cena → o culpado não é o renderer; seguir a lista de `docs/PROFILE-MAC.md`. Se o jogo não abrir ou o log mostrar erro de pipeline/shader, copiar `logs.txt` inteiro.
