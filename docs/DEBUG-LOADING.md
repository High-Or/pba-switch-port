# Diagnóstico: loading em 0% no Switch (fase 4, 2026-12-01)

Escopo: fases 1 e 2 do método (evidência e padrões). **Nenhuma correção foi feita ou proposta como aplicada.** `dist/` e o SD não foram alterados; nenhum build foi gerado. Nada foi executado em Switch real por mim: tudo abaixo vem de leitura do projeto recuperado (`work/port`), do índice do `.pck` e do fonte do template/Godot no volume `pba-work`.

Legenda: **[FATO]** = visto no código ou nos arquivos (com trecho). **[HIPÓTESE]** = inferência, ainda não confirmada.

Relato do dono: demorou para abrir; ficou um tempo na tela do logo; foi abrindo outras telas; o "loading" ficou em 0% por muito tempo; não se sabe se termina.

---

## 1. Onde está o loading e como o % é calculado

**[FATO] Cena inicial e autoloads.** `project.godot`:

```
run/main_scene="res://scenes/front/boot.tscn"
boot_splash/image="res://splash.png"
[autoload] Settings, Game, Transitions, Battle, Encounters, Creatures, Dialogue, Progression, Moves, Vfx,
           Audio, Story, Clock, Debug, Touch, Analytics, WaterReflections, Net, BattleTower, DiscordPresence
```

`boot.tscn` é só um `Control` com `scripts/front/front_end.gd`. Os autoloads somam ~25 mil linhas de GDScript (`game.gd` 3251, `moves.gd` 5302, `vfx.gd` 4344, `story.gd` 4038, `battle.gd` 3794). Não há `load_threaded_request` nem `Thread.new` nos autoloads; o único trabalho pesado de `_ready` visto é `Audio` (um `JSON.parse_string` pequeno) e `Analytics` (`_load_data`, `HTTPRequest` com `timeout = 20.0`).

**[FATO] Quem desenha o "Loading… N%".** `scripts/ui/kit/pk_loading.gd` (widget no canto inferior direito):

```gdscript
const SHOW_AFTER: = 0.25
func begin() -> void : ... progress = -1.0; visible = false
func stage(f: float) -> void :
	progress = clampf(f, 0.0, 1.0) if f < 1.0 else -1.0
...
var label: = "Loading…"
if determined:
	label = "Loading… %d%%" % int(round(progress * 100.0))
```

Com `progress >= 0` ele mostra "Loading… N%". Com `progress < 0` mostra só "Loading…". Portanto o "0%" que o dono viu significa que `stage(0.0)` foi chamado e nenhum valor maior chegou depois.

**[FATO] Quem chama `stage`.** `front_end.gd` `_ready()`:

```gdscript
if Prewarm.wanted():
	_loading = PkLoadingScript.new() ... _loading.begin()
	_prewarm = Prewarm.new() ... add_child(_prewarm)
	_prewarm.progressed.connect(_loading.stage)
	_prewarm.finished.connect( func(): _loading.end(); _prewarm.queue_free())
	_prewarm.start()
...
_splash = Splash.new(); add_child(_splash)
await _splash.play()          # "Daigan Games / presents", ~2,2 s de tween
...
if is_instance_valid(_prewarm):
	await _prewarm.finished     # a tela de título só começa depois do prewarm
state = S.TITLE
_title.play_intro()
```

`Prewarm.wanted()` é `DisplayServer.get_name() != "headless" and not Engine.is_editor_hint()`, ou seja, sempre verdadeiro no Switch. O prewarm roda em paralelo ao splash, mas o título só avança quando ele termina.

**[FATO] Como o % é calculado** (`scripts/front/prewarm.gd`, `start()`):

```gdscript
func start() -> void :
	progressed.emit(0.0)
	var vfx: = get_node_or_null("/root/Vfx")
	if vfx != null:
		await vfx.prepare_shared()
	await _warm_shader_zoo()
	progressed.emit(SHADER_FRACTION)       # 0.1
	await _preload_scenes()
	progressed.emit(1.0)
	finished.emit()
```

- Emite **0.0** no início e **só emite 0.1 depois de `prepare_shared()` e de todo o `_warm_shader_zoo()` terminarem**. Dentro dessas duas etapas não há nenhum `progressed.emit`. Logo, 0% fica fixo durante toda a primeira etapa, por construção.
- A etapa seguinte (`_preload_scenes`) vai de 10% a 100%, por 6 cenas, usando `ResourceLoader.load_threaded_request` + `load_threaded_get_status` em laço com `await get_tree().process_frame`. O % dentro de cada cena vem do `progress[0]` do loader.
- `Prewarm.start()` não tem timeout nem tratamento de erro: se um `await` nunca volta, o % nunca sai de 0 e o título nunca aparece.

**[FATO] O que a etapa 0% → 10% faz** (`_warm_shader_zoo`):

1. `Vfx.prepare_shared()` calcula 3 imagens por pixel em GDScript via `AsyncAssets.cpu` (`WorkerThreadPool.add_task`, com espera por `process_frame`) e cria `ImageTexture`.
2. Cria um `SubViewport` 64×64 com `render_target_update_mode = UPDATE_ALWAYS`, `msaa_3d = get_viewport().msaa_3d` (o projeto usa `anti_aliasing/quality/msaa_3d=2`, 4x), `DirectionalLight3D` com `shadow_enabled = true` (sombra direcional 2048) e `WorldEnvironment` com `overworld_env.tres`.
3. Carrega 44 shaders 3D + 4 de canvas com `AsyncAssets.resource` (um por vez, `await`), mais 5 shaders inline, e instancia **um quad por shader**, com `await get_tree().process_frame` **após cada um**, ou seja, ~49 frames renderizados em sequência, cada um forçando a primeira compilação de pipeline daquele material.
4. Depois: `arena_script.prepare()`, `picnic.prepare_assets()` (carrega sprites e dois áudios), cria picnic, bola, backdrop, `Sprite3D`, `Label3D`, e espera `process_frame` + `RenderingServer.frame_post_draw`.

**[FATO] `AsyncAssets`** (`scripts/async_assets.gd`) só usa threads se `OS.has_feature("threads")`; senão cai para `load(path)` síncrono. Laço de espera:

```gdscript
while ResourceLoader.load_threaded_get_status(path) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
	await tree.process_frame
```

Sem limite de tempo.

**O que faria o % ficar em 0 por muito tempo** (do código): (a) a etapa inteira de shaders/sprites ainda está executando, lenta; (b) algum `await` não retorna (loader em `IN_PROGRESS` para sempre, task do pool que não termina, `frame_post_draw` que não dispara). Só o log distingue (a) de (b).

**[FATO] O que a etapa seguinte carrega é pequeno.** Fecho de dependências das 6 cenas do prewarm (script `deps.py`, texto dos `.tscn`/`.tres`/`.gd`): 257 recursos, 168 scripts (1,7 MB de fonte), 4 `.jpg` (3,9 MB), 38 `.png`, 10 `.tscn`, ~3,8 MB de importados diretos. Não é o gargalo provável; o mundo (JSONs de mapa) só é lido depois, ao entrar no overworld.

---

## 2. Threads no template Switch

Fonte lido: `/work/bav/platform-overlay/*` e `/work/bav/build/godot` (Godot 4.7.2) no volume `pba-work`.

- **[FATO] Threads habilitadas.** `detect.py`: `"supported": ["threading", ...]`, `CPPDEFINES PTHREAD_ENABLED`. `SConstruct:187` `opts.Add(BoolVariable("threads", ..., True))` e `:1209` `CPPDEFINES THREADS_ENABLED`. `os.cpp:618`: `has_feature("threads")` retorna `true` se `THREADS_ENABLED`. Não há stub de `Thread`/`Mutex`. **Hipótese "o port não tem threads" não tem sustentação no código**; `AsyncAssets` não cai no modo síncrono.
- **[FATO] Núcleos.** `os_switch.h:39`: `get_processor_count() const override { return 3; }` (valor fixo).
- **[FATO] Pool de workers.** `worker_thread_pool.cpp`: `max_low_priority_threads = CLAMP(count * ratio, 1, count - 1)`; `main.cpp:2144` lê `threading/worker_pool/max_threads` e `low_priority_thread_ratio` (o projeto não os define). O tamanho vem de `OS::get_default_thread_pool_size()`; não li essa função, então o valor exato do pool **não está verificado** (esperado 3 se usa `get_processor_count()`).
- **[FATO] Sem afinidade/prioridade de núcleo** no código do overlay para os workers do Godot (`grep` por `affin|CoreMask|svcSetThreadCoreMask|sched_` em `shim/`, `libc_stubs.cpp`, `os_switch.cpp`, `godot_switch.cpp`, `switch_wrap.*`: nada). Só o áudio usa `svcSetThreadPriority(…, 0x2B)`. O comportamento padrão de núcleo/prioridade dos pthreads do libnx **não foi verificado**.
- **[FATO] CPU boost solto antes do jogo rodar.** `godot_switch.cpp`:

```cpp
const Result boost = appletSetCpuBoostMode(ApmCpuBoostMode_FastLoad);   // 1785 MHz
...
int start_ret = Main::start();
appletSetCpuBoostMode(ApmCpuBoostMode_Normal);
...
os.run();
```

`Main::start()` instancia a cena principal e retorna antes do laço principal. O `Prewarm` (que roda em `os.run()`) portanto roda **sem** o modo `FastLoad`. Se o modo de boost nem é aceito para homebrew, o `printf` registra "invalid"; esse resultado fica no `logs.txt` (ver seção 5).
- **[FATO] Build `release` com `-Os`, sem LTO.** `detect.py`: `if target == "template_release": CCFLAGS -Os`; `use_lto` default `False`. Isso favorece tamanho, não velocidade, e vale para glslang, VM do GDScript e decodificadores.
- **[FATO] Render.** Vulkan Mobile via mesa-switch/NVK (build `mesa-26.2.4`, ver `docs/BUILD.md`). `TRACE("[BOOT] …")` do `godot_switch.cpp` **só existe em `DEBUG_ENABLED` ou `ENABLE_NXLINK`** (`switch_wrap.h:19`); no template release que usamos vira `((void)0)`. Só o `printf` do CPU-Boost e o que o jogo imprimir vai ao log.
- **[HIPÓTESE]** Deadlock ou starvation do pool (por exemplo, o pool de 3 threads com `max_low_priority = 1` preso em tarefas de decodificação enquanto `AsyncAssets.resource` aguarda o loader). Contra: nenhum trecho lido mostra espera circular; a favor de investigar: o relato de "não sabemos se termina".

---

## 3. Carga: o que pesa na inicialização

**[FATO] Conteúdo do `.pck`** (script `pckls.py` sobre o `.pck` de `dist/`, só leitura do índice): 23 256 arquivos, formato 4, engine 4.7.2.

| Tipo | Arquivos | Bytes |
| --- | --- | --- |
| `.ctex` (ETC2/ASTC) | 8 520 | 188 487 602 |
| `.json` | 753 | 89 453 835 |
| `.oggvorbisstr` | 250 | 32 738 404 |
| `.scn` | 1 670 | 29 362 079 |
| `.gdc` (scripts compilados) | 508 | 4 166 294 |
| `.gdshader` | 48 | 112 458 |

Nenhum `.s3tc.ctex` no `.pck` (compatível com o preset). Os JSONs de mapa somam ~82 MB (`data/maps`: `route_10.json` 9,7 MB, `route_23.json` 8,3 MB, `viridian_city.json` 7,4 MB). Maiores `.ctex`: ~5,7 MB cada (`colosseum_src…basecolor`, `hall_props_src…`, `indigo-arena-props…`).

**O que entra no caminho do boot** (derivado do código acima):

1. **Boot splash estático** (`splash.png`) enquanto `Main::setup`/`Main::start` rodam: inclui inicialização do Vulkan/NVK, criação dos shaders internos do renderer Mobile e `_ready` dos 20 autoloads (parse de ~25 mil linhas de bytecode, JSONs pequenos). **[HIPÓTESE]** é o "ficou na tela do logo por um tempo".
2. **Prewarm** (seção 1): compilação de shaders/pipelines.
3. Tela de título, só depois.

**Estimativas de custo (todas [HIPÓTESE], sem medida no console):**

- **Compilação de shaders/pipelines.** Godot converte cada `.gdshader` em GLSL e compila para SPIR-V com glslang no CPU (A57 a ≤1,02 GHz sem boost, build `-Os`), e o NVK compila cada pipeline na primeira vez que o material é desenhado. O zoo desenha ~49 materiais com MSAA 4x e sombra. Mesmo com cache, a **primeira execução** não tem cache. É o candidato mais forte para os dois sintomas (logo longo e 0% longo).
- **Cache de shaders e de pipelines** **[FATO]**: `rendering/shader_compiler/shader_cache/enabled` default `true` (`rendering_server.cpp:3690`; o projeto não sobrescreve). `renderer_compositor_rd.cpp:330-348` grava em `<shader_cache_path ou user://>/shader_cache`. Pipeline cache em `user://vulkan/pipelines.<id>.cache` (`rendering_device.cpp:8583`; `rendering/rendering_device/pipeline_cache/enable` lido no mesmo ponto). No Switch `user://` = `OS_Switch::get_data_path()` = `sdmc:/switch/PokemonBattleAdvanced/data`, então ambos ficam no SD. **Se esses arquivos existem e crescem depois da primeira execução, o cache funciona.** Isso é checagem de leitura no SD pelo dono.
- **Parse de JSON grande.** `JSON.parse_string(FileAccess.get_file_as_string(...))` com 82 MB de mapas. **[FATO]** `world/ground_holes.gd` `_scan_maps()` lê e parseia **todos** os `data/maps/*.json` de forma síncrona no `_ready` do nó, quando o overworld é carregado (não no boot). **[HIPÓTESE]** isso deve custar muitos segundos a dezenas de segundos no Switch; é um segundo problema, que aparece depois do menu ("Novo jogo"/"Continuar"), não explica o 0% do boot.
- **Decodificação de ~8,5 mil ctex.** Só acontece sob demanda (`load` de cada textura); no boot são carregadas poucas dezenas (fecho de 3,8 MB acima). Não é o gargalo do boot.
- **Leitura do `.pck` (352 MB) no SD.** **[FATO]** índice com 23 256 entradas lido na abertura (`dir` em 350 108 032). **[HIPÓTESE]** custo de abrir o índice é de alguns segundos no máximo; a leitura sequencial do SD não deveria dominar no boot. Depende do cartão e do sistema de arquivos (FAT32/exFAT), **não medido**.
- **Rede.** `Analytics.app_opened()` dispara `HTTPRequest` (timeout 20 s) sem rede; assíncrono, não deveria bloquear o loop. Baixa probabilidade.

---

## 4. O logo anima ou congela? O que cada caso indica

**[FATO]** `Splash` ("Daigan Games / presents") é um `Tween` (0,5 + 1,0 + 0,4 + 0,3 s) e o widget `PkLoading` gira a bola no `_process` (`_spin += delta * SPIN_RATE`). Ambos dependem do laço principal rodar frames.

| Observação do dono | O que indica | Hipótese favorecida |
| --- | --- | --- |
| Logo estático (boot splash) por muito tempo, antes de qualquer animação, e só depois aparecem "Daigan Games" e o loading | `Main::setup`/`Main::start` demorando (init do renderer, shaders internos, autoloads) | compilação de shaders internos / carga de scripts, sem relação com o `Prewarm` |
| "Daigan Games presents" faz fade, mas a bola do loading gira aos soquinhos (poucos fps) e o % fica em 0 | laço principal vivo, frames muito lentos | zoo de shaders (um frame por shader) lento: compilação de pipeline |
| A bola do loading **para de girar** por vários segundos e volta | thread principal bloqueada em chamada síncrona (submissão/compilação de pipeline, `wait_for_task_completion`) | compilação síncrona no NVK, ou `AsyncAssets.cpu` esperando |
| Bola gira normalmente (≈60 fps), % em 0 por minutos | thread principal livre, `Prewarm` esperando algo que não termina | espera de `load_threaded_get_status` ou task do pool que nunca completa (H3) |
| Congelou por completo, nada responde (sem animação, botões sem reação) | thread principal bloqueada para sempre ou travamento do sistema | deadlock / driver |

**Observação do código:** o título só começa depois do `Prewarm`; mas **outras telas podem aparecer antes** dele, em particular o aviso de privacidade (`Analytics.needs_notice()` → `_dialog.say(...)`), que roda **antes** de o `Prewarm` ser criado. Por isso a ordem das telas relatadas importa.

**Perguntas ao dono que desempatam** (responder sem rebuild):

1. O que apareceu e em que ordem: tela fixa com o logo (qual imagem?), "Daigan Games presents", aviso de dados/analytics, título, menu?
2. O logo/bola do "Loading…" gira suave, gira em saltos, ou fica parado?
3. Há música ou som durante o 0%? Os botões respondem (por exemplo, abrir o menu)?
4. Quanto tempo você esperou no total? Terminou algum dia (chegou ao título)? Em que % chegou?
5. Foi aberto pelo hbmenu com R pressionado (modo título), portátil ou na dock? Foi a primeira vez que abriu?
6. Abriu uma segunda vez? Foi mais rápido?
7. A pasta `sdmc:/switch/PokemonBattleAdvanced/` agora tem `logs.txt`, `data/shader_cache/`, `data/vulkan/pipelines.*.cache`? Qual o tamanho e a data de cada um?

---

## 5. Build de diagnóstico (somente descrição; nada foi gerado)

### 5.0 Sem build novo: o que o dono já pode devolver

**[FATO]** O template já grava um log com timestamp. `godot_switch.cpp`: quando `nxlinkStdio()` falha (o caso offline), chama `nx::init_file_logging_from_argv`, que abre `<pasta do .nro>/logs.txt` em modo `"w"` (**sobrescrito a cada boot**), redireciona `stdout` e `stderr` e escreve cada linha com prefixo `[segundos.milissegundos]` desde o início, com `fflush` em cada escrita (`switch_wrap.cpp:42-61,120-143`). Assim, o `logs.txt` da última execução em `sdmc:/switch/PokemonBattleAdvanced/logs.txt` **já deve existir**. Peça esse arquivo, junto com a listagem de `data/shader_cache` e `data/vulkan` (tamanho e data). Não precisa de rebuild.

**[FATO, não testado no console]** O jogo já tem um perfilador ligado por `--p1` (`scripts/perf/p1_prof.gd`): com `--p1` em `args.txt`, `P1Prof.boot()` (chamado em `transitions.gd:26`) imprime `[P1] platform os=… driver=… gpu=… cpus=… threads=… feature_threads=…` e `Prewarm` imprime `[P1] boot prewarm shader zoo: N ms` **ao final** do zoo. O template lê `args.txt` na pasta do `.nro` (`switch_wrap.cpp:167-188`, tokens separados por espaço). Teste sem build: criar `sdmc:/switch/PokemonBattleAdvanced/args.txt` com a linha `--p1 --verbose` e abrir de novo. `--verbose` imprime, por exemplo, `WorkerThreadPool: N threads, M max low-priority` e o tamanho do cache de pipelines no início. Limite: se o zoo nunca termina, o `span` do zoo nunca é impresso; por isso a seção 5.1.

(Escrever no SD é ação do dono; eu não toquei no SD.)

### 5.1 Build de diagnóstico (a gerar numa fase futura, após o dono dizer sim)

Mudanças só de instrumentação, sem alterar comportamento. Todas gravam via `print`, que já vai para `logs.txt` com timestamp de ms.

| Onde | O que medir | Como |
| --- | --- | --- |
| `project.godot` (cópia em `work/port`) | log do Godot e erros no mesmo lugar | opcional: `debug/file_logging/enable_file_logging=true` (grava `user://logs/godot.log`); o `logs.txt` já cobre `print` e erros |
| Primeiro autoload (`settings.gd` `_ready`) e último (`discord_presence.gd` `_ready`) | duração do `Main::start` + autoloads | `print("[DBG] autoload N <nome> t=%d ms" % Time.get_ticks_msec())` no começo de cada `_ready` dos 20 autoloads |
| `front_end.gd` `_ready` | marcos: notice, `Prewarm.start`, splash começa/termina, `await _prewarm.finished` entra/sai | `print("[DBG] front_end <marco> t=%d")` |
| `prewarm.gd` `start()` | início/fim de `prepare_shared`, do zoo, de `_preload_scenes` | `Time.get_ticks_msec()` antes/depois de cada `await` |
| `prewarm.gd` `_warm_shader_zoo()` | tempo de cada shader e de cada frame | no laço `for i in shaders.size()`: tempo de `AsyncAssets.resource(path)` por shader e do `await process_frame`, com o nome do `.gdshader` |
| `prewarm.gd` `_preload_scenes()` | cada `load_threaded_request` e a evolução de `prog[0]` | log por cena: request OK/erro, status final, tempo |
| `async_assets.gd` `resource()` e `cpu()` | espera longa em laço | contar frames no `while`; se passar de N frames, imprimir `path`, status e `WorkerThreadPool.is_task_completed` |
| **Heartbeat** (um nó `Timer`/`_process` no `front_end`) | distingue "congelado" de "lento" | a cada 1 s: `print("[DBG] hb t=%d fps=%d frames=%d mem=%.0fMB")` usando `Engine.get_frames_per_second()`, `Engine.get_frames_drawn()`, `OS.get_static_memory_usage()` |
| Heartbeat do pool | pool preso | `print` de `WorkerThreadPool` indisponível por API; aproximar com `is_task_completed` dos tasks em curso do `AsyncAssets` |
| `PkLoading.stage` | quando o % muda | `print("[DBG] stage %.3f t=%d")` |
| Pipeline/shader cache | se grava e lê | no início do boot: `print` de `FileAccess.file_exists`/tamanho de `user://vulkan/pipelines.*.cache` e do conteúdo de `user://shader_cache` (via `DirAccess`), e de novo ao fim do `Prewarm` |
| Plataforma | threads e núcleos | `P1Prof.platform()` (já existe) forçado, mais `OS.get_processor_count()` e `OS.has_feature("threads")` |

Protocolo de uso: (1) primeira execução com `data/` apagado (cache frio) e deixar até 10 min; (2) copiar `logs.txt`; (3) segunda execução (cache quente) e copiar `logs.txt` de novo. A comparação frio × quente separa compilação de shaders de outras causas.

Riscos da instrumentação: cada `print` faz `fflush` no SD (milissegundos cada); manter o heartbeat em 1 Hz e evitar `print` dentro de laços por frame além do necessário. O `logs.txt` é sobrescrito a cada boot: copie antes de abrir de novo.

---

## 6. Hipóteses ranqueadas

Ainda sem causa raiz confirmada. Cada uma com evidência e teste mínimo.

### H1. Compilação de shaders/pipelines na primeira execução (zoo do Prewarm e init do renderer)
- **A favor [FATO]:** o % só sai de 0 depois do zoo inteiro (`start()`); o zoo renderiza ~49 materiais um por frame, com MSAA 4x e sombra direcional 2048; caches de shader e pipeline estão ativados e vão para o SD (`user://shader_cache`, `user://vulkan`), logo a primeira execução parte sem cache; CPU no clock base durante o Prewarm (boost solto antes) e build `-Os`.
- **A favor [HIPÓTESE]:** NVK/glslang são lentos em A57; o logo prolongado antes do splash também cabe aqui (shaders internos do renderer).
- **Contra:** nada lido prova o tempo; se houver cache quente e continuar lento, H1 perde força.
- **Teste mínimo:** abrir duas vezes seguidas com `args.txt` = `--p1 --verbose` e comparar `logs.txt` (linha `boot prewarm shader zoo: N ms` e timestamps); conferir se `data/shader_cache` e `data/vulkan/pipelines.*.cache` aparecem depois da 1ª execução. Se a 2ª execução for muito mais rápida, H1 está confirmada.

### H2. Clock de CPU baixo durante o Prewarm
- **A favor [FATO]:** `appletSetCpuBoostMode(Normal)` é chamado quando `Main::start()` retorna, antes de `os.run()`; o Prewarm roda depois.
- **Contra:** o efeito exato (1785 MHz × 1020 MHz) e se o modo é aceito para homebrew não foram medidos; o log deve ter a linha `CPU-Boost (1785 MHz) at main start: success|invalid`.
- **Teste mínimo:** ler essa linha no `logs.txt`; num build de diagnóstico, manter `FastLoad` até `Prewarm.finished` e comparar o tempo do zoo (essa mudança é experimento, não correção).

### H3. Espera que nunca termina (loader/pool de threads)
- **A favor [FATO]:** laços sem timeout em `AsyncAssets.resource`, `AsyncAssets.cpu` e `_preload_scenes`; pool pequeno (3 núcleos, max 1 baixa prioridade); relato "não sabemos se termina".
- **Contra [FATO]:** threads habilitadas no template, `has_feature("threads")` é `true`; nada no código mostra espera circular.
- **Teste mínimo:** heartbeat + contador de frames dentro de `AsyncAssets` (seção 5.1). Sinal: bola girando a ~60 fps, % em 0, e um `path` repetido no log por minutos. No `logs.txt` atual: última linha `[P1]`/erro antes de o log parar de crescer.

### H4. Trabalho pesado antes do primeiro frame de jogo (autoloads e scripts)
- **A favor [FATO]:** 20 autoloads, ~25 mil linhas de bytecode, cascata de `preload`; boot splash estático enquanto `Main::start` roda.
- **Contra:** o relato descreve também o loading em 0%, que é do `Prewarm` (H1/H3); `Main::start` roda com boost de CPU ligado.
- **Teste mínimo:** marcas de tempo no primeiro e último autoload (5.1) ou, sem build, o timestamp da primeira linha `[P1]`/de jogo no `logs.txt`.

### H5. Leitura do `.pck` e das texturas no SD (lenta)
- **A favor [HIPÓTESE]:** `.pck` de 352 MB, 23 256 arquivos, SD de velocidade desconhecida.
- **Contra [FATO]:** o boot toca poucos MB (3,8 MB de importados diretos no fecho das 6 cenas).
- **Teste mínimo:** `dd`-like no console não é viável; comparar tempo de `prepare_shared`/`picnic.prepare_assets` no log (poucos MB) com o tempo do zoo.

### H6. Memória
- **A favor:** só a hipótese de o jogo rodar em modo applet ou com pouca RAM; MSAA 4x + shadow 2048 no `SubViewport` do zoo.
- **Contra:** o `.nro` aborta em applet (`godot_switch.cpp` mostra o splash e sai); estouro de memória costuma derrubar o processo, não lentificar.
- **Teste mínimo:** linha `mem=` do heartbeat e relatório em `sdmc:/atmosphere/crash_reports/`.

### H7. Rede offline (Analytics)
- **A favor:** `HTTPRequest` com timeout de 20 s ao abrir.
- **Contra:** assíncrono; não bloqueia o laço principal; não tem relação com o %.
- **Teste mínimo:** `args.txt` com `--no-analytics` (já suportado em `analytics.gd`) e comparar.

### Problema separado, fora do boot (registrar para depois)
`world/ground_holes.gd` parseia ~82 MB de JSON de mapas de forma síncrona ao entrar no overworld. Deve produzir uma pausa longa em "Novo jogo/Continuar". Não é a causa do 0%; vale medir com `--p1` (`go_to … change_scene`).

---

## 7. O que ficou verificado e o que não

**Verificado (leitura):** estrutura de boot; cálculo do % e o ponto em que ele sai de 0; threads habilitadas no template; 3 núcleos fixos; CPU boost solto antes do Prewarm; build release `-Os`; conteúdo e tamanhos do `.pck`; locais dos caches; existência do `logs.txt` com timestamp e do `--p1`.

**Não verificado:** qualquer tempo real no console; se o boost é aceito; tamanho efetivo do pool de workers; núcleo/prioridade dos pthreads; custo real do NVK; se `args.txt` com `--p1`/`--verbose` é aceito sem erro pelo parser de argumentos do Godot nesta build; se o boot termina; o que o dono realmente viu na tela.

Arquivos de apoio (scratch, não versionados): `/tmp/pba-scratch/pckls.py`, `/tmp/pba-scratch/deps.py`.
