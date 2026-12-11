# Diagnosis: loading stuck at 0% on the Switch (phase 4, 2026-12-01)

Scope: phases 1 and 2 of the method (evidence and patterns). **No fix was made or proposed as applied.** `dist/` and the SD were not changed; no build was generated. Nothing was run on a real Switch by me: everything below comes from reading the recovered project (`work/port`), the `.pck` index and the template/Godot source in the `pba-work` volume.

Legend: **[FACT]** = seen in the code or in the files (with an excerpt). **[HYPOTHESIS]** = inference, not yet confirmed.

Owner's report: it took a long time to open; it stayed on the logo screen for a while; other screens opened; the "loading" stayed at 0% for a long time; it is not known whether it finishes.

---

## 1. Where the loading is and how the % is computed

**[FACT] Initial scene and autoloads.** `project.godot`:

```
run/main_scene="res://scenes/front/boot.tscn"
boot_splash/image="res://splash.png"
[autoload] Settings, Game, Transitions, Battle, Encounters, Creatures, Dialogue, Progression, Moves, Vfx,
           Audio, Story, Clock, Debug, Touch, Analytics, WaterReflections, Net, BattleTower, DiscordPresence
```

`boot.tscn` is only a `Control` with `scripts/front/front_end.gd`. The autoloads add up to ~25 thousand lines of GDScript (`game.gd` 3251, `moves.gd` 5302, `vfx.gd` 4344, `story.gd` 4038, `battle.gd` 3794). There is no `load_threaded_request` or `Thread.new` in the autoloads; the only heavy `_ready` work seen is `Audio` (a small `JSON.parse_string`) and `Analytics` (`_load_data`, `HTTPRequest` with `timeout = 20.0`).

**[FACT] Who draws the "Loading… N%".** `scripts/ui/kit/pk_loading.gd` (widget in the bottom right corner):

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

With `progress >= 0` it shows "Loading… N%". With `progress < 0` it shows only "Loading…". So the "0%" the owner saw means that `stage(0.0)` was called and no larger value arrived afterwards.

**[FACT] Who calls `stage`.** `front_end.gd` `_ready()`:

```gdscript
if Prewarm.wanted():
	_loading = PkLoadingScript.new() ... _loading.begin()
	_prewarm = Prewarm.new() ... add_child(_prewarm)
	_prewarm.progressed.connect(_loading.stage)
	_prewarm.finished.connect( func(): _loading.end(); _prewarm.queue_free())
	_prewarm.start()
...
_splash = Splash.new(); add_child(_splash)
await _splash.play()          # "Daigan Games / presents", ~2.2 s of tween
...
if is_instance_valid(_prewarm):
	await _prewarm.finished     # the title screen only starts after the prewarm
state = S.TITLE
_title.play_intro()
```

`Prewarm.wanted()` is `DisplayServer.get_name() != "headless" and not Engine.is_editor_hint()`, that is, always true on the Switch. The prewarm runs in parallel with the splash, but the title only advances when it finishes.

**[FACT] How the % is computed** (`scripts/front/prewarm.gd`, `start()`):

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

- It emits **0.0** at the start and **only emits 0.1 after `prepare_shared()` and the whole `_warm_shader_zoo()` finish**. Inside those two stages there is no `progressed.emit`. So 0% stays fixed during the whole first stage, by construction.
- The next stage (`_preload_scenes`) goes from 10% to 100%, over 6 scenes, using `ResourceLoader.load_threaded_request` + `load_threaded_get_status` in a loop with `await get_tree().process_frame`. The % inside each scene comes from the loader's `progress[0]`.
- `Prewarm.start()` has no timeout or error handling: if an `await` never returns, the % never leaves 0 and the title never appears.

**[FACT] What the 0% → 10% stage does** (`_warm_shader_zoo`):

1. `Vfx.prepare_shared()` computes 3 images per pixel in GDScript through `AsyncAssets.cpu` (`WorkerThreadPool.add_task`, waiting on `process_frame`) and creates an `ImageTexture`.
2. It creates a 64×64 `SubViewport` with `render_target_update_mode = UPDATE_ALWAYS`, `msaa_3d = get_viewport().msaa_3d` (the project uses `anti_aliasing/quality/msaa_3d=2`, 4x), a `DirectionalLight3D` with `shadow_enabled = true` (directional shadow 2048) and a `WorldEnvironment` with `overworld_env.tres`.
3. It loads 44 3D shaders + 4 canvas shaders with `AsyncAssets.resource` (one at a time, `await`), plus 5 inline shaders, and instantiates **one quad per shader**, with `await get_tree().process_frame` **after each one**, that is, ~49 frames rendered in sequence, each forcing the first pipeline compilation for that material.
4. Then: `arena_script.prepare()`, `picnic.prepare_assets()` (loads sprites and two audio files), creates the picnic, ball, backdrop, `Sprite3D`, `Label3D`, and waits for `process_frame` + `RenderingServer.frame_post_draw`.

**[FACT] `AsyncAssets`** (`scripts/async_assets.gd`) only uses threads if `OS.has_feature("threads")`; otherwise it falls back to a synchronous `load(path)`. Wait loop:

```gdscript
while ResourceLoader.load_threaded_get_status(path) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
	await tree.process_frame
```

No time limit.

**What would keep the % at 0 for a long time** (from the code): (a) the whole shaders/sprites stage is still running, slowly; (b) some `await` does not return (loader stuck in `IN_PROGRESS`, a pool task that never ends, a `frame_post_draw` that does not fire). Only the log distinguishes (a) from (b).

**[FACT] What the next stage loads is small.** Dependency closure of the 6 prewarm scenes (script `deps.py`, text of the `.tscn`/`.tres`/`.gd`): 257 resources, 168 scripts (1.7 MB of source), 4 `.jpg` (3.9 MB), 38 `.png`, 10 `.tscn`, ~3.8 MB of direct imports. It is not the likely bottleneck; the world (map JSONs) is only read later, when entering the overworld.

---

## 2. Threads in the Switch template

Source read: `/work/bav/platform-overlay/*` and `/work/bav/build/godot` (Godot 4.7.2) in the `pba-work` volume.

- **[FACT] Threads enabled.** `detect.py`: `"supported": ["threading", ...]`, `CPPDEFINES PTHREAD_ENABLED`. `SConstruct:187` `opts.Add(BoolVariable("threads", ..., True))` and `:1209` `CPPDEFINES THREADS_ENABLED`. `os.cpp:618`: `has_feature("threads")` returns `true` if `THREADS_ENABLED`. There is no `Thread`/`Mutex` stub. **The hypothesis "the port has no threads" has no support in the code**; `AsyncAssets` does not fall back to synchronous mode.
- **[FACT] Cores.** `os_switch.h:39`: `get_processor_count() const override { return 3; }` (fixed value).
- **[FACT] Worker pool.** `worker_thread_pool.cpp`: `max_low_priority_threads = CLAMP(count * ratio, 1, count - 1)`; `main.cpp:2144` reads `threading/worker_pool/max_threads` and `low_priority_thread_ratio` (the project does not define them). The size comes from `OS::get_default_thread_pool_size()`; I did not read that function, so the exact pool value is **not verified** (expected 3 if it uses `get_processor_count()`).
- **[FACT] No core affinity/priority** in the overlay code for Godot's workers (`grep` for `affin|CoreMask|svcSetThreadCoreMask|sched_` in `shim/`, `libc_stubs.cpp`, `os_switch.cpp`, `godot_switch.cpp`, `switch_wrap.*`: nothing). Only audio uses `svcSetThreadPriority(…, 0x2B)`. The default core/priority behavior of libnx pthreads **was not verified**.
- **[FACT] CPU boost released before the game runs.** `godot_switch.cpp`:

```cpp
const Result boost = appletSetCpuBoostMode(ApmCpuBoostMode_FastLoad);   // 1785 MHz
...
int start_ret = Main::start();
appletSetCpuBoostMode(ApmCpuBoostMode_Normal);
...
os.run();
```

`Main::start()` instantiates the main scene and returns before the main loop. The `Prewarm` (which runs in `os.run()`) therefore runs **without** `FastLoad` mode. If the boost mode is not even accepted for homebrew, the `printf` logs "invalid"; that result goes into `logs.txt` (see section 5).
- **[FACT] `release` build with `-Os`, no LTO.** `detect.py`: `if target == "template_release": CCFLAGS -Os`; `use_lto` default `False`. This favors size, not speed, and applies to glslang, the GDScript VM and the decoders.
- **[FACT] Rendering.** Vulkan Mobile via mesa-switch/NVK (build `mesa-26.2.4`, see `docs/BUILD.md`). The `TRACE("[BOOT] …")` in `godot_switch.cpp` **only exists with `DEBUG_ENABLED` or `ENABLE_NXLINK`** (`switch_wrap.h:19`); in the release template we use it becomes `((void)0)`. Only the CPU-Boost `printf` and whatever the game prints go to the log.
- **[HYPOTHESIS]** Pool deadlock or starvation (for example, the 3-thread pool with `max_low_priority = 1` stuck on decoding tasks while `AsyncAssets.resource` waits on the loader). Against: no excerpt read shows a circular wait; in favor of investigating: the report "we do not know whether it finishes".

---

## 3. Load: what weighs on startup

**[FACT] Content of the `.pck`** (script `pckls.py` over the `dist/` `.pck`, reading only the index): 23 256 files, format 4, engine 4.7.2.

| Type | Files | Bytes |
| --- | --- | --- |
| `.ctex` (ETC2/ASTC) | 8 520 | 188 487 602 |
| `.json` | 753 | 89 453 835 |
| `.oggvorbisstr` | 250 | 32 738 404 |
| `.scn` | 1 670 | 29 362 079 |
| `.gdc` (compiled scripts) | 508 | 4 166 294 |
| `.gdshader` | 48 | 112 458 |

No `.s3tc.ctex` in the `.pck` (consistent with the preset). The map JSONs add up to ~82 MB (`data/maps`: `route_10.json` 9.7 MB, `route_23.json` 8.3 MB, `viridian_city.json` 7.4 MB). Largest `.ctex`: ~5.7 MB each (`colosseum_src…basecolor`, `hall_props_src…`, `indigo-arena-props…`).

**What is on the boot path** (derived from the code above):

1. **Static boot splash** (`splash.png`) while `Main::setup`/`Main::start` run: includes Vulkan/NVK initialization, creation of the Mobile renderer's internal shaders and the `_ready` of the 20 autoloads (parsing ~25 thousand lines of bytecode, small JSONs). **[HYPOTHESIS]** this is the "it stayed on the logo screen for a while".
2. **Prewarm** (section 1): shader/pipeline compilation.
3. Title screen, only afterwards.

**Cost estimates (all [HYPOTHESIS], not measured on the console):**

- **Shader/pipeline compilation.** Godot converts each `.gdshader` to GLSL and compiles it to SPIR-V with glslang on the CPU (A57 at ≤1.02 GHz without boost, `-Os` build), and NVK compiles each pipeline the first time the material is drawn. The zoo draws ~49 materials with 4x MSAA and shadows. Even with a cache, the **first run** has no cache. It is the strongest candidate for both symptoms (long logo and long 0%).
- **Shader and pipeline cache** **[FACT]**: `rendering/shader_compiler/shader_cache/enabled` defaults to `true` (`rendering_server.cpp:3690`; the project does not override it). `renderer_compositor_rd.cpp:330-348` writes to `<shader_cache_path ou user://>/shader_cache`. Pipeline cache in `user://vulkan/pipelines.<id>.cache` (`rendering_device.cpp:8583`; `rendering/rendering_device/pipeline_cache/enable` read at the same point). On the Switch `user://` = `OS_Switch::get_data_path()` = `sdmc:/switch/PokemonBattleAdvanced/data`, so both live on the SD. **If these files exist and grow after the first run, the cache works.** That is a read check on the SD for the owner.
- **Large JSON parsing.** `JSON.parse_string(FileAccess.get_file_as_string(...))` with 82 MB of maps. **[FACT]** `world/ground_holes.gd` `_scan_maps()` reads and parses **all** `data/maps/*.json` synchronously in the node's `_ready`, when the overworld is loaded (not at boot). **[HYPOTHESIS]** this should cost several seconds to tens of seconds on the Switch; it is a second problem, which shows up after the menu ("Novo jogo"/"Continuar"), and does not explain the boot's 0%.
- **Decoding ~8.5 thousand ctex.** Only happens on demand (`load` of each texture); at boot only a few dozen are loaded (the 3.8 MB closure above). It is not the boot bottleneck.
- **Reading the `.pck` (352 MB) from the SD.** **[FACT]** index with 23 256 entries read on open (`dir` at 350 108 032). **[HYPOTHESIS]** opening the index costs a few seconds at most; sequential SD reading should not dominate at boot. It depends on the card and the file system (FAT32/exFAT), **not measured**.
- **Network.** `Analytics.app_opened()` fires an `HTTPRequest` (20 s timeout) with no network; asynchronous, it should not block the loop. Low probability.

---

## 4. Does the logo animate or freeze? What each case indicates

**[FACT]** `Splash` ("Daigan Games / presents") is a `Tween` (0.5 + 1.0 + 0.4 + 0.3 s) and the `PkLoading` widget spins the ball in `_process` (`_spin += delta * SPIN_RATE`). Both depend on the main loop running frames.

| Owner's observation | What it indicates | Favored hypothesis |
| --- | --- | --- |
| Static logo (boot splash) for a long time, before any animation, and only afterwards "Daigan Games" and the loading appear | `Main::setup`/`Main::start` taking long (renderer init, internal shaders, autoloads) | internal shader compilation / script loading, unrelated to `Prewarm` |
| "Daigan Games presents" fades, but the loading ball spins in jerks (few fps) and the % stays at 0 | main loop alive, very slow frames | slow shader zoo (one frame per shader): pipeline compilation |
| The loading ball **stops spinning** for several seconds and comes back | main thread blocked on a synchronous call (pipeline submission/compilation, `wait_for_task_completion`) | synchronous compilation in NVK, or `AsyncAssets.cpu` waiting |
| Ball spins normally (≈60 fps), % at 0 for minutes | main thread free, `Prewarm` waiting on something that does not finish | wait on `load_threaded_get_status` or a pool task that never completes (H3) |
| Fully frozen, nothing responds (no animation, buttons do nothing) | main thread blocked forever or a system hang | deadlock / driver |

**Note from the code:** the title only starts after `Prewarm`; but **other screens may appear before** it, in particular the privacy notice (`Analytics.needs_notice()` → `_dialog.say(...)`), which runs **before** `Prewarm` is created. That is why the order of the reported screens matters.

**Questions for the owner that break the tie** (answerable without a rebuild):

1. What appeared and in what order: a fixed screen with the logo (which image?), "Daigan Games presents", the data/analytics notice, the title, the menu?
2. Does the "Loading…" logo/ball spin smoothly, spin in jumps, or stand still?
3. Is there music or sound during the 0%? Do the buttons respond (for example, opening the menu)?
4. How long did you wait in total? Did it ever finish (reach the title)? What % did it reach?
5. Was it opened from hbmenu with R held (title mode), handheld or docked? Was it the first time it was opened?
6. Did you open it a second time? Was it faster?
7. Does the folder `sdmc:/switch/PokemonBattleAdvanced/` now have `logs.txt`, `data/shader_cache/`, `data/vulkan/pipelines.*.cache`? What are the size and date of each?

---

## 5. Diagnostic build (description only; nothing was generated)

### 5.0 With no new build: what the owner can already send back

**[FACT]** The template already writes a timestamped log. `godot_switch.cpp`: when `nxlinkStdio()` fails (the offline case), it calls `nx::init_file_logging_from_argv`, which opens `<folder of the .nro>/logs.txt` in `"w"` mode (**overwritten on every boot**), redirects `stdout` and `stderr` and writes each line with a `[segundos.milissegundos]` prefix since startup, with `fflush` on every write (`switch_wrap.cpp:42-61,120-143`). So the `logs.txt` from the last run at `sdmc:/switch/PokemonBattleAdvanced/logs.txt` **should already exist**. Ask for that file, together with the listing of `data/shader_cache` and `data/vulkan` (size and date). No rebuild needed.

**[FACT, not tested on the console]** The game already has a profiler turned on by `--p1` (`scripts/perf/p1_prof.gd`): with `--p1` in `args.txt`, `P1Prof.boot()` (called in `transitions.gd:26`) prints `[P1] platform os=… driver=… gpu=… cpus=… threads=… feature_threads=…` and `Prewarm` prints `[P1] boot prewarm shader zoo: N ms` **at the end** of the zoo. The template reads `args.txt` in the `.nro` folder (`switch_wrap.cpp:167-188`, tokens separated by spaces). Test with no build: create `sdmc:/switch/PokemonBattleAdvanced/args.txt` with the line `--p1 --verbose` and open again. `--verbose` prints, for example, `WorkerThreadPool: N threads, M max low-priority` and the pipeline cache size at startup. Limit: if the zoo never finishes, the zoo's `span` is never printed; hence section 5.1.

(Writing to the SD is the owner's action; I did not touch the SD.)

### 5.1 Diagnostic build (to be generated in a future phase, after the owner says yes)

Instrumentation-only changes, with no behavior change. All of them write through `print`, which already goes to `logs.txt` with a ms timestamp.

| Where | What to measure | How |
| --- | --- | --- |
| `project.godot` (copy in `work/port`) | Godot's log and errors in the same place | optional: `debug/file_logging/enable_file_logging=true` (writes `user://logs/godot.log`); `logs.txt` already covers `print` and errors |
| First autoload (`settings.gd` `_ready`) and last (`discord_presence.gd` `_ready`) | duration of `Main::start` + autoloads | `print("[DBG] autoload N <nome> t=%d ms" % Time.get_ticks_msec())` at the start of each `_ready` of the 20 autoloads |
| `front_end.gd` `_ready` | milestones: notice, `Prewarm.start`, splash starts/ends, `await _prewarm.finished` enters/exits | `print("[DBG] front_end <marco> t=%d")` |
| `prewarm.gd` `start()` | start/end of `prepare_shared`, of the zoo, of `_preload_scenes` | `Time.get_ticks_msec()` before/after each `await` |
| `prewarm.gd` `_warm_shader_zoo()` | time of each shader and each frame | in the `for i in shaders.size()` loop: time of `AsyncAssets.resource(path)` per shader and of the `await process_frame`, with the `.gdshader` name |
| `prewarm.gd` `_preload_scenes()` | each `load_threaded_request` and the evolution of `prog[0]` | log per scene: request OK/error, final status, time |
| `async_assets.gd` `resource()` and `cpu()` | long wait in a loop | count frames in the `while`; past N frames, print `path`, status and `WorkerThreadPool.is_task_completed` |
| **Heartbeat** (a `Timer`/`_process` node in `front_end`) | tells "frozen" from "slow" | every 1 s: `print("[DBG] hb t=%d fps=%d frames=%d mem=%.0fMB")` using `Engine.get_frames_per_second()`, `Engine.get_frames_drawn()`, `OS.get_static_memory_usage()` |
| Pool heartbeat | stuck pool | a `print` of `WorkerThreadPool` is not available through the API; approximate with `is_task_completed` of `AsyncAssets`'s in-flight tasks |
| `PkLoading.stage` | when the % changes | `print("[DBG] stage %.3f t=%d")` |
| Pipeline/shader cache | whether it writes and reads | at boot start: `print` of `FileAccess.file_exists`/size of `user://vulkan/pipelines.*.cache` and of the content of `user://shader_cache` (through `DirAccess`), and again at the end of `Prewarm` |
| Platform | threads and cores | `P1Prof.platform()` (already exists) forced, plus `OS.get_processor_count()` and `OS.has_feature("threads")` |

Usage protocol: (1) first run with `data/` deleted (cold cache) and leave it for up to 10 min; (2) copy `logs.txt`; (3) second run (warm cache) and copy `logs.txt` again. Comparing cold × warm separates shader compilation from other causes.

Instrumentation risks: each `print` does an `fflush` to the SD (milliseconds each); keep the heartbeat at 1 Hz and avoid `print` inside per-frame loops beyond what is needed. `logs.txt` is overwritten on every boot: copy it before opening again.

---

## 6. Ranked hypotheses

Still no confirmed root cause. Each one with evidence and a minimal test.

### H1. Shader/pipeline compilation on the first run (Prewarm zoo and renderer init)
- **In favor [FACT]:** the % only leaves 0 after the whole zoo (`start()`); the zoo renders ~49 materials one per frame, with 4x MSAA and a 2048 directional shadow; the shader and pipeline caches are enabled and go to the SD (`user://shader_cache`, `user://vulkan`), so the first run starts without a cache; CPU at base clock during the Prewarm (boost released earlier) and an `-Os` build.
- **In favor [HYPOTHESIS]:** NVK/glslang are slow on A57; the prolonged logo before the splash also fits here (the renderer's internal shaders).
- **Against:** nothing read proves the time; if there is a warm cache and it is still slow, H1 loses strength.
- **Minimal test:** open twice in a row with `args.txt` = `--p1 --verbose` and compare `logs.txt` (the line `boot prewarm shader zoo: N ms` and timestamps); check whether `data/shader_cache` and `data/vulkan/pipelines.*.cache` appear after the 1st run. If the 2nd run is much faster, H1 is confirmed.

### H2. Low CPU clock during the Prewarm
- **In favor [FACT]:** `appletSetCpuBoostMode(Normal)` is called when `Main::start()` returns, before `os.run()`; the Prewarm runs afterwards.
- **Against:** the exact effect (1785 MHz × 1020 MHz) and whether the mode is accepted for homebrew were not measured; the log should have the line `CPU-Boost (1785 MHz) at main start: success|invalid`.
- **Minimal test:** read that line in `logs.txt`; in a diagnostic build, keep `FastLoad` until `Prewarm.finished` and compare the zoo time (this change is an experiment, not a fix).

### H3. A wait that never ends (loader/thread pool)
- **In favor [FACT]:** loops with no timeout in `AsyncAssets.resource`, `AsyncAssets.cpu` and `_preload_scenes`; a small pool (3 cores, max 1 low priority); the report "we do not know whether it finishes".
- **Against [FACT]:** threads enabled in the template, `has_feature("threads")` is `true`; nothing in the code shows a circular wait.
- **Minimal test:** heartbeat + frame counter inside `AsyncAssets` (section 5.1). Signal: ball spinning at ~60 fps, % at 0, and a `path` repeated in the log for minutes. In the current `logs.txt`: the last `[P1]`/error line before the log stops growing.

### H4. Heavy work before the first game frame (autoloads and scripts)
- **In favor [FACT]:** 20 autoloads, ~25 thousand lines of bytecode, a `preload` cascade; static boot splash while `Main::start` runs.
- **Against:** the report also describes the loading at 0%, which belongs to `Prewarm` (H1/H3); `Main::start` runs with the CPU boost on.
- **Minimal test:** timestamps in the first and last autoload (5.1) or, with no build, the timestamp of the first `[P1]`/game line in `logs.txt`.

### H5. Slow reading of the `.pck` and textures from the SD
- **In favor [HYPOTHESIS]:** a 352 MB `.pck`, 23 256 files, an SD of unknown speed.
- **Against [FACT]:** the boot touches a few MB (3.8 MB of direct imports in the closure of the 6 scenes).
- **Minimal test:** a `dd`-like test on the console is not viable; compare the time of `prepare_shared`/`picnic.prepare_assets` in the log (a few MB) with the zoo time.

### H6. Memory
- **In favor:** only the hypothesis that the game runs in applet mode or with little RAM; 4x MSAA + 2048 shadow in the zoo's `SubViewport`.
- **Against:** the `.nro` aborts in applet mode (`godot_switch.cpp` shows the splash and exits); running out of memory usually crashes the process rather than slowing it down.
- **Minimal test:** the heartbeat's `mem=` line and the report in `sdmc:/atmosphere/crash_reports/`.

### H7. Offline network (Analytics)
- **In favor:** `HTTPRequest` with a 20 s timeout on open.
- **Against:** asynchronous; does not block the main loop; unrelated to the %.
- **Minimal test:** `args.txt` with `--no-analytics` (already supported in `analytics.gd`) and compare.

### Separate problem, outside the boot (record for later)
`world/ground_holes.gd` parses ~82 MB of map JSON synchronously when entering the overworld. It should produce a long pause on "Novo jogo/Continuar". It is not the cause of the 0%; worth measuring with `--p1` (`go_to … change_scene`).

---

## 7. What was verified and what was not

**Verified (reading):** boot structure; the % computation and the point where it leaves 0; threads enabled in the template; 3 fixed cores; CPU boost released before the Prewarm; `-Os` release build; `.pck` content and sizes; cache locations; existence of the timestamped `logs.txt` and of `--p1`.

**Not verified:** any real time on the console; whether the boost is accepted; the effective worker pool size; pthread core/priority; NVK's real cost; whether `args.txt` with `--p1`/`--verbose` is accepted without error by Godot's argument parser in this build; whether the boot finishes; what the owner actually saw on screen.

Support files (scratch, not versioned): `pckls.py`, `deps.py`.
