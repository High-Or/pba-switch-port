# OPT-V6: otimização v6 e telemetria v6.1 (batalha, custos fixos, boot, ruído de log)

O v6.1 (abaixo, "Telemetria v6.1") regenerou os dois `.pck`; os hashes desta tabela são os do v6.1. Os hashes do v6 sem telemetria (mobile `3f88e68b…`, compat `3fb47044…`) não valem mais.

Gerado em 2026-12-01 sobre `work/port-v5-diag` por `tools/apply_v6.py` (`python3 -I tools/apply_v6.py <pasta> [--compat]`). Diff: `work/v6.diff`. O `.nro` é o mesmo do v4/v5 (sha256 `9c19c38f…01d2`). Não escrevi no SD. Sem commit.

Marcas: [FATO] medido; [FONTE] citado; [HIPÓTESE] só o console decide.

## Entregas

| Pasta | `.pck` (B) | sha256 |
|---|---|---|
| `dist/v6-mobile/PokemonBattleAdvanced/` | 594 468 916 | `447582e5a29e8ce1ac95937e27805fb7453494432057bab117e20c517e5a4a1a` |
| `dist/v6-compat/PokemonBattleAdvanced/` | 594 468 996 | `d57a4eba61bd1b6e1ba61ef549d40b65bca4df3bb9f169ba96886cecdd3ea631` |

`v6-compat` difere só em `renderer/rendering_method="gl_compatibility"`. Mantenha `data/vulkan` entre versões (cache de pipelines do Vulkan; no compat o cache é outro e o boot pode ser frio de novo).

## Frente 1: batalha

[FATO, Mac, harness com batalha selvagem forçada] os travamentos da batalha coincidem com "Shader cache miss" na primeira vez que cada efeito aparece. O zoo de golpes no boot (`Vfx.warm_all_moves`, atrás da barra de carregamento, 10% a 60%) reduziu os misses após o início da batalha de 13 para 4 e o frame máximo de ~244–283 ms para ~90–103 ms. Restam cargas síncronas de áudio e texturas PMD; não as converti para `load_threaded_request` nem medi o número exato. [HIPÓTESE] o console segue o mesmo padrão; o 18 s do `process_ms_max` pode ter outra parte (RAM/GPU) que isso não cobre.
Toggle: `data/no_move_zoo` pula o zoo. Linha de log: `[DBG6] move zoo moves=N took_ms=` e `[DBG6] prewarm move zoo done`. O boot fica mais longo (tempo do zoo no console desconhecido).

## Frente 2: Compatibility

[FONTE] README do bavvtm/godot-platform-switch: Compatibility funciona de saída. [FATO] símbolos GLES3 no `.nro`. [FATO] o jogo roda no Mac com `--rendering-method gl_compatibility`, com avisos de SSIL e fog volumétrico (não suportados). Sem suporte no compat: SSAO, SSIL, SSR, fog volumétrico, auto exposure; glow e `adjustment` já são condicionados por `rd` em `settings.gd`. Beat Banger usa Compatibility a 1280x720 [FONTE]. Ganho de fps no console: [HIPÓTESE]. `.pck` compat exportado e varrido; `.nro` não precisa mudar.

## Frente 3: cortes de custo fixo

Detecção: `OS.get_name()=="Switch"` ou o arquivo `data/switch_cuts` (força no PC). [HIPÓTESE] o nome do SO no template ser "Switch"; o log `[DBG6] cuts switch_like= os=` mostra o valor real. Padrão ligado no Switch; para desligar um corte crie `data/no_<corte>`; `data/cut_all_off` desliga todos.

| Corte | Efeito |
|---|---|
| `cut_env` | SSAO/SSIL/SSR/glow/fog volumétrico/DOF/auto exposure desligados |
| `cut_omni_shadow` | sombras de OmniLight3D/SpotLight3D desligadas |
| `cut_minimap` | minimapa de 20 Hz para 5 Hz |
| `cut_water` | reflexos de água processados a cada 3 quadros |
| `cut_fps` | `Engine.max_fps=60` + vsync |
| `cut_scale` | escala 3D 0,75 (máx. 720 de altura) independente da qualidade |
| `cut_msaa` | MSAA e TAA desligados |
| `cut_zoo_shadow` | zoo do boot sem variantes de sombra |
| `cut_vis_range` | **desligado por padrão**; crie `data/cut_vis_range` para ligar: props sem alcance próprio somem além de 70 m |

## Frente 5: ruído de log

- Salvamento: se o `rename` falha (FAT32), remove o destino e repete; se falhar de novo, copia. Mesmo no upload diário.
- "missing path mask" virou aviso, não erro.
- Retries de analytics: já tinham timeout de 20 s e backoff; não alterei.

## O que testar no console

1. Boot com o `v6-mobile`, sem arquivos em `data/`: leia `[DBG6] cuts` (os= e switch_like=) e o tempo do zoo.
2. Overworld 2 min: compare `fps_avg` e `frame_ms_avg` (`[DBG5]`) com o v5-diag (~15 fps).
3. Batalha contra o rival: `process_ms_max` e quando o `[battle] start` termina.
4. Se o ganho for pequeno, repita com `data/cut_all_off` para isolar, depois `data/cut_vis_range`.
5. `v6-compat`: o jogo abre? fps? Se não abrir, volte ao mobile.

## Verificação feita (Mac)

- [FATO] `apply_v6.py` aplicou todos os trechos com ocorrência única nas duas variantes; import saída 0; `--export-pack` saída 0 e sem ERROR no log.
- [FATO] `tools/sweep_resources.gd`: 19 985 itens, 4 falhas (as mesmas do v5), nas duas variantes. Logs `work/sweep/sweep-v6-*.log`.
- [FATO] `check_pck_imports.py`: 1 não resolvido (`data/patrons.csv`), igual ao v5.
- [FATO] execução no Mac com `data/switch_cuts`: linha `[DBG6] cuts` sai, 0 SCRIPT ERROR; repetido com o `.pck` final de `dist/v6-mobile`, com `cut_zoo_shadow` na linha.

Não verificado: nada rodou no Switch; o loading bar do zoo não foi visto; o salvamento com rename em FAT32 real; ganho de fps de cada corte.

## Telemetria v6.1 (`tools/apply_v61.py`, autoload `scripts/dbg_v6.gd`)

Ativa no Switch (o `DbgTick` já liga por `OS.get_name()=="Switch"`) ou com `--dbg-tick`/`data/dbg_v6`; `data/no_dbg_v6` desliga. Diff: `work/v61.diff` (v6 → v6.1) e `work/v6.diff` (v5-diag → v6.1 completo). Uma rodada (boot, overworld, interior, batalha) basta: leia só **`data/summary_v6.txt`**.

### Como ler o resumo (`data/summary_v6.txt`, reescrito a cada 30 s, no fim de cada batalha, no fim do A/B e no fechamento)

1. Cabeçalho: `variante` (mobile ou compat, do projeto) e `renderer_real` (o que o motor usa); se divergirem, o `.pck` não é o que você pensa. `os=` deve ser `Switch` e `switch_like=true`; senão os cortes não ligam sozinhos.
2. `cortes:` lista `ON/off` de cada corte. `video:` mostra `escala3d` (esperado 0,75), `render=` WxH, `max_fps`, `vsync`, `msaa`, física.
3. `-- boot`: tempo de cada fase (`prepare_shared`, `shader_zoo` com nº de shaders, `move_zoo` com nº de golpes, `preload_scenes`, `prewarm_total`) e `cache_inicio/cache_fim` (bytes de `user://vulkan`, ou `shader_cache`; `ausente` se não existe). Fim muito maior que o início = o boot encheu o cache; igual = cache já quente.
4. `-- cenas`: por menu, overworld, interior e batalha: `fps_avg`, `fps_min_1s` (pior janela de 1 s), `ms_p50/p95/max`, `process_ms`/`physics_ms` médios, `draws`, `prims`, `nodes`, tempo na cena. Use `ms_p95` e `fps_min_1s` para travadas, `process_ms` x `draws` para saber se o custo é CPU ou desenho. Em seguida os primeiros 10 s de cada entrada em cena.
5. `-- batalhas`: por batalha, `total_ms`, `pronta=true/false`, os passos com ms desde o início (`start`, `arena_ready`, `first_frame`, `wild_appeared`, `leads_chosen`, `assets_warm_begin/done`, `ready_input`), `cargas_sincronas` (nº e ms de `load()` durante a batalha), por tipo (audio, textura, outros) e as 10 maiores. `pronta=false` ou sem `ready_input` = a batalha não terminou de carregar; o maior intervalo entre dois passos mostra onde parou. Em batalha em andamento a seção "em andamento" traz o último passo.
6. `-- picos > 200 ms`: cada pico com cena e último passo da batalha.
7. `-- A/B` (só com `data/ab_cuts`): fps de cada corte ligado e desligado, 10 s por fase mais 2 s de acomodação, ordem alternada por corte; `ganho` = on − off. Fique parado no overworld. `cut_env` e `cut_msaa` em qualidade 0 não mostram ganho porque já estão desligados nela. Não inclui `cut_fps` nem `cut_zoo_shadow`. Ao sair do overworld o A/B pausa e desfaz o override.
8. `-- memoria`: `textura/buffer/video_mem_b`, `recursos`, `orfaos`, `objetos`, `static_b`, `os_memory_info`; valor e pico. `invalido(estouro…)` ou `0` = monitor não confiável neste driver.
9. `-- erros e avisos`: contagem por tipo (script, shader, missing, error, warning) e as 5 primeiras mensagens de cada. O tipo `missing` conta também mensagens que já estão em outro tipo.
10. Última linha: custo do próprio resumo em µs por quadro.

### Linhas `[DBG6]` no `dbg_v3.log`

`v61 boot`, `boot phase`, `boot cache_start/cache_end`, `scene leave/enter`, `scene sample10s`, `battle step=… ms=`, `battle end`, `battle slow secs=` (batalha sem ficar pronta após 10 s, repete a cada 10 s até 5 vezes, com último passo, nós, draws, cargas), `spike` (quadro > 200 ms, no máximo 1 linha/s com contagem de suprimidos), `ab cut=<nome> on|off fps=`. Nenhuma linha por quadro.

### Rotação do log

`dbg_v3.log` guarda o início (512 KB) e depois a linha `[DBG6] log: teto…`; o resto vai para `dbg_v3_tail.log` (768 KB), que ao encher vira `dbg_v3_tail_prev.log`. Total máximo ~2 MB. Cada linha dá flush. O resumo é escrito inteiro em memória antes de abrir o arquivo.

### Também mudou

- `Settings.cut()` guarda o resultado em cache (antes lia o SD a cada chamada, no caminho quente do minimapa e da água).
- Sombras de luzes são tratadas um quadro depois de a luz entrar na árvore, depois do script que a configurou.
- `load()` em `battle`, `vfx`, `pokemon_sprites`, `async_assets` e `audio` (17 chamadas) passa por `DbgV6.tload`, que mede e repassa para `ResourceLoader.load`. `preload()` e `load()` de outros scripts não são contados.

### Verificação do v6.1 (Mac)

- [FATO] Export saída 0, sem ERROR, nas duas variantes; sweep 19 985 itens com as mesmas 4 falhas; `check_pck_imports.py` com 1 não resolvido (`data/patrons.csv`).
- [FATO] Harness com `--prewarm` e batalha forçada (Squirtle Lv5 contra selvagem): saíram `boot phase` (shader_zoo 52 shaders, move_zoo 216 golpes), `battle step=` até `ready_input` em ~3,6 s, `battle end` com 13 a 17 cargas síncronas só de áudio (≤ 16 ms no total), `scene sample10s`, `spike` e o `summary_v6.txt` completo.
- [FATO] A/B no overworld (flags `ab_cuts` e `switch_cuts`) concluiu os 6 cortes. No Mac o jogo roda travado em 60 fps pelo vsync, então os ganhos saíram dentro de ±2 fps (ruído); o A/B só mede de verdade no console.
- [FATO] Rotação: 30 000 linhas de 110 B geraram `dbg_v3.log` 524 KB, `tail_prev` 786 KB e `tail` 598 KB (total ~1,9 MB), mantendo o início e as últimas linhas.
- [FATO] Overhead: o resumo mede o próprio custo em 19,6 µs por quadro (cerca de 0,2% de um quadro de 8 ms). Frame médio do harness (`[MB]`) com telemetria 7,66 ms e com `no_dbg_v6` 8,27 ms, uma rodada de cada: a diferença está dentro do ruído do Mac, não prova custo. No console o custo da CPU é maior (razão ~12, [HIPÓTESE]), então o custo por quadro seria ~0,25 ms.
- [FATO] O `.pck` final de `dist/v6-mobile` abre no Mac em headless e grava `summary_v6.txt` no fechamento (0 SCRIPT ERROR).

Não verificado: nada rodou no Switch (`OS.get_name()` real, `user://vulkan` no SD, monitores de memória de textura/buffer/vídeo, escrita do resumo no fechamento forçado); o `.pck` compat não foi executado; a batalha forçada usou o projeto de medição (mesmos scripts, mais o harness), não o `.pck` de entrega; os 2160 erros de RenderingDevice do Mac (`All attachments unused`) já existiam no v5 com prewarm, não investiguei a causa; `battle slow` não foi disparado no Mac porque a batalha ficou pronta em 3,6 s.
