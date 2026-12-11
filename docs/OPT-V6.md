# OPT-V6: v6 optimization and v6.1 telemetry (battle, fixed costs, boot, log noise)

v6.1 (below, "v6.1 telemetry") regenerated both `.pck` files; the hashes in this table are the v6.1 ones. The hashes of v6 without telemetry (mobile `3f88e68b…`, compat `3fb47044…`) are no longer valid.

Generated on 2026-12-01 over `work/port-v5-diag` by `tools/apply_v6.py` (`python3 -I tools/apply_v6.py <folder> [--compat]`). Diff: `work/v6.diff`. The `.nro` is the same as v4/v5 (sha256 `9c19c38f…01d2`). I did not write to the SD. No commit.

Tags: [FACT] measured; [SOURCE] cited; [HYPOTHESIS] only the console decides.

## Deliverables

| Folder | `.pck` (B) | sha256 |
|---|---|---|
| `dist/v6-mobile/PokemonBattleAdvanced/` | 594 468 916 | `447582e5a29e8ce1ac95937e27805fb7453494432057bab117e20c517e5a4a1a` |
| `dist/v6-compat/PokemonBattleAdvanced/` | 594 468 996 | `d57a4eba61bd1b6e1ba61ef549d40b65bca4df3bb9f169ba96886cecdd3ea631` |

`v6-compat` differs only in `renderer/rendering_method="gl_compatibility"`. Keep `data/vulkan` between versions (Vulkan pipeline cache; on compat the cache is different and the boot may be cold again).

## Front 1: battle

[FACT, Mac, harness with a forced wild battle] the battle stutters coincide with "Shader cache miss" the first time each effect appears. The move zoo at boot (`Vfx.warm_all_moves`, behind the loading bar, 10% to 60%) cut the misses after the battle start from 13 to 4 and the max frame from ~244–283 ms to ~90–103 ms. Synchronous audio and PMD texture loads remain; I did not convert them to `load_threaded_request` nor measure the exact number. [HYPOTHESIS] the console follows the same pattern; the 18 s of `process_ms_max` may have another part (RAM/GPU) that this does not cover.
Toggle: `data/no_move_zoo` skips the zoo. Log line: `[DBG6] move zoo moves=N took_ms=` and `[DBG6] prewarm move zoo done`. The boot gets longer (zoo time on the console unknown).

## Front 2: Compatibility

[SOURCE] bavvtm/godot-platform-switch README: Compatibility works out of the box. [FACT] GLES3 symbols in the `.nro`. [FACT] the game runs on the Mac with `--rendering-method gl_compatibility`, with SSIL and volumetric fog warnings (not supported). Not supported on compat: SSAO, SSIL, SSR, volumetric fog, auto exposure; glow and `adjustment` are already conditioned on `rd` in `settings.gd`. Beat Banger uses Compatibility at 1280x720 [SOURCE]. Fps gain on the console: [HYPOTHESIS]. Compat `.pck` exported and swept; the `.nro` does not need to change.

## Front 3: fixed-cost cuts

Detection: `OS.get_name()=="Switch"` or the file `data/switch_cuts` (forces it on PC). [HYPOTHESIS] the OS name in the template is "Switch"; the log `[DBG6] cuts switch_like= os=` shows the real value. On by default on the Switch; to turn a cut off create `data/no_<cut>`; `data/cut_all_off` turns all of them off.

| Cut | Effect |
|---|---|
| `cut_env` | SSAO/SSIL/SSR/glow/volumetric fog/DOF/auto exposure off |
| `cut_omni_shadow` | OmniLight3D/SpotLight3D shadows off |
| `cut_minimap` | minimap from 20 Hz to 5 Hz |
| `cut_water` | water reflections processed every 3 frames |
| `cut_fps` | `Engine.max_fps=60` + vsync |
| `cut_scale` | 3D scale 0,75 (max. 720 height) regardless of quality |
| `cut_msaa` | MSAA and TAA off |
| `cut_zoo_shadow` | boot zoo without shadow variants |
| `cut_vis_range` | **off by default**; create `data/cut_vis_range` to turn it on: props without their own range disappear beyond 70 m |

## Front 5: log noise

- Saving: if `rename` fails (FAT32), it removes the destination and retries; if it fails again, it copies. Same in the daily upload.
- "missing path mask" became a warning, not an error.
- Analytics retries: already had a 20 s timeout and backoff; I did not change them.

## What to test on the console

1. Boot with `v6-mobile`, no files in `data/`: read `[DBG6] cuts` (os= and switch_like=) and the zoo time.
2. Overworld 2 min: compare `fps_avg` and `frame_ms_avg` (`[DBG5]`) with v5-diag (~15 fps).
3. Battle against the rival: `process_ms_max` and when `[battle] start` finishes.
4. If the gain is small, repeat with `data/cut_all_off` to isolate, then `data/cut_vis_range`.
5. `v6-compat`: does the game open? fps? If it does not open, go back to mobile.

## Verification done (Mac)

- [FACT] `apply_v6.py` applied all snippets with a single occurrence in both variants; import exit 0; `--export-pack` exit 0 and no ERROR in the log.
- [FACT] `tools/sweep_resources.gd`: 19 985 items, 4 failures (the same as v5), in both variants. Logs `work/sweep/sweep-v6-*.log`.
- [FACT] `check_pck_imports.py`: 1 unresolved (`data/patrons.csv`), same as v5.
- [FACT] run on the Mac with `data/switch_cuts`: the `[DBG6] cuts` line comes out, 0 SCRIPT ERROR; repeated with the final `.pck` from `dist/v6-mobile`, with `cut_zoo_shadow` on the line.

Not verified: nothing ran on the Switch; the zoo loading bar was not seen; saving with rename on real FAT32; fps gain of each cut.

## v6.1 telemetry (`tools/apply_v61.py`, autoload `scripts/dbg_v6.gd`)

Active on the Switch (`DbgTick` already turns on by `OS.get_name()=="Switch"`) or with `--dbg-tick`/`data/dbg_v6`; `data/no_dbg_v6` turns it off. Diff: `work/v61.diff` (v6 → v6.1) and `work/v6.diff` (v5-diag → full v6.1). One round (boot, overworld, interior, battle) is enough: read only **`data/summary_v6.txt`**.

### How to read the summary (`data/summary_v6.txt`, rewritten every 30 s, at the end of each battle, at the end of the A/B and on close)

1. Header: `variante` (mobile or compat, from the project) and `renderer_real` (what the engine uses); if they differ, the `.pck` is not what you think. `os=` should be `Switch` and `switch_like=true`; otherwise the cuts do not turn on by themselves.
2. `cortes:` lists `ON/off` for each cut. `video:` shows `escala3d` (expected 0,75), `render=` WxH, `max_fps`, `vsync`, `msaa`, physics.
3. `-- boot`: time of each phase (`prepare_shared`, `shader_zoo` with the number of shaders, `move_zoo` with the number of moves, `preload_scenes`, `prewarm_total`) and `cache_inicio/cache_fim` (bytes of `user://vulkan`, or `shader_cache`; `ausente` if it does not exist). End much larger than start = the boot filled the cache; equal = cache already warm.
4. `-- cenas`: for menu, overworld, interior and battle: `fps_avg`, `fps_min_1s` (worst 1 s window), `ms_p50/p95/max`, average `process_ms`/`physics_ms`, `draws`, `prims`, `nodes`, time in the scene. Use `ms_p95` and `fps_min_1s` for stutters, `process_ms` x `draws` to know whether the cost is CPU or drawing. Then the first 10 s of each scene entry.
5. `-- batalhas`: per battle, `total_ms`, `pronta=true/false`, the steps with ms since the start (`start`, `arena_ready`, `first_frame`, `wild_appeared`, `leads_chosen`, `assets_warm_begin/done`, `ready_input`), `cargas_sincronas` (number and ms of `load()` during the battle), by type (audio, texture, other) and the 10 largest. `pronta=false` or no `ready_input` = the battle did not finish loading; the largest gap between two steps shows where it stopped. In a battle in progress the "em andamento" section has the last step.
6. `-- picos > 200 ms`: each spike with the scene and the last battle step.
7. `-- A/B` (only with `data/ab_cuts`): fps of each cut on and off, 10 s per phase plus 2 s of settling, alternating order per cut; `ganho` = on − off. Stand still in the overworld. `cut_env` and `cut_msaa` at quality 0 show no gain because they are already off there. Does not include `cut_fps` or `cut_zoo_shadow`. On leaving the overworld the A/B pauses and undoes the override.
8. `-- memoria`: `textura/buffer/video_mem_b`, `recursos`, `orfaos`, `objetos`, `static_b`, `os_memory_info`; value and peak. `invalido(estouro…)` or `0` = monitor not reliable on this driver.
9. `-- erros e avisos`: count by type (script, shader, missing, error, warning) and the first 5 messages of each. The `missing` type also counts messages already in another type.
10. Last line: cost of the summary itself in µs per frame.

### `[DBG6]` lines in `dbg_v3.log`

`v61 boot`, `boot phase`, `boot cache_start/cache_end`, `scene leave/enter`, `scene sample10s`, `battle step=… ms=`, `battle end`, `battle slow secs=` (battle not ready after 10 s, repeats every 10 s up to 5 times, with the last step, nodes, draws, loads), `spike` (frame > 200 ms, at most 1 line/s with a count of suppressed ones), `ab cut=<name> on|off fps=`. No per-frame line.

### Log rotation

`dbg_v3.log` keeps the start (512 KB) and then the line `[DBG6] log: teto…`; the rest goes to `dbg_v3_tail.log` (768 KB), which when full becomes `dbg_v3_tail_prev.log`. Maximum total ~2 MB. Each line is flushed. The summary is written entirely in memory before opening the file.

### Also changed

- `Settings.cut()` caches the result (before it read the SD on every call, in the hot path of the minimap and the water).
- Light shadows are handled one frame after the light enters the tree, after the script that configured it.
- `load()` in `battle`, `vfx`, `pokemon_sprites`, `async_assets` and `audio` (17 calls) goes through `DbgV6.tload`, which measures and forwards to `ResourceLoader.load`. `preload()` and `load()` in other scripts are not counted.

### v6.1 verification (Mac)

- [FACT] Export exit 0, no ERROR, in both variants; sweep 19 985 items with the same 4 failures; `check_pck_imports.py` with 1 unresolved (`data/patrons.csv`).
- [FACT] Harness with `--prewarm` and a forced battle (Squirtle Lv5 against a wild one): out came `boot phase` (shader_zoo 52 shaders, move_zoo 216 moves), `battle step=` up to `ready_input` in ~3.6 s, `battle end` with 13 to 17 synchronous loads, audio only (≤ 16 ms in total), `scene sample10s`, `spike` and the full `summary_v6.txt`.
- [FACT] A/B in the overworld (flags `ab_cuts` and `switch_cuts`) completed the 6 cuts. On the Mac the game runs locked at 60 fps by vsync, so the gains came out within ±2 fps (noise); the A/B only measures for real on the console.
- [FACT] Rotation: 30 000 lines of 110 B produced `dbg_v3.log` 524 KB, `tail_prev` 786 KB and `tail` 598 KB (total ~1.9 MB), keeping the start and the last lines.
- [FACT] Overhead: the summary measures its own cost at 19.6 µs per frame (about 0.2% of an 8 ms frame). Average harness frame (`[MB]`) with telemetry 7.66 ms and with `no_dbg_v6` 8.27 ms, one round each: the difference is within Mac noise and does not prove a cost. On the console the CPU cost is higher (ratio ~12, [HYPOTHESIS]), so the per-frame cost would be ~0.25 ms.
- [FACT] The final `.pck` from `dist/v6-mobile` opens on the Mac headless and writes `summary_v6.txt` on close (0 SCRIPT ERROR).

Not verified: nothing ran on the Switch (real `OS.get_name()`, `user://vulkan` on the SD, texture/buffer/video memory monitors, writing the summary on a forced close); the compat `.pck` was not run; the forced battle used the measurement project (same scripts, plus the harness), not the delivery `.pck`; the Mac's 2160 RenderingDevice errors (`All attachments unused`) already existed in v5 with prewarm, I did not investigate the cause; `battle slow` was not triggered on the Mac because the battle was ready in 3.6 s.
