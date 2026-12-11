# OPT-V20: map FPS and long frames at startup (game 0.9.0)

Base: v19 tree (`tools/rebuild_v19_tree.sh`) plus `tools/apply_v20.py`. Scripts: `tools/rebuild_v20_tree.sh`, `tools/build_v20_pck.sh`. Tree: `work/port-v20-mobile`.
Output: `dist/v20-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 766 190 648 bytes, sha256 `113947c9c44580b8282feeda09ea2d534e4c6777d7cc3083f28fff6bb19790b9`.
Status: **pending test on the console.** Validated only on the Mac, with the 4.7.1 release binary of game 0.9.0.
On the console (later): the two prewarm frames of about 10 s do not repeat on the second boot. Measurements of the release `.nro` with this `.pck` are in `docs/RELEASE-NRO.md`, section 8.

## 1. Diagnosis of the v19 round on the console

Source: the log of the first v19 boot (12/11) and the profiler round (`servers.csv`, `script_funcs.csv`, `visual.csv`) with the debug `.nro` (`dist/debug-nro3`). In `visual.csv`, the render of frame N appears on line N+1.

### 1.1 The two frames of about 10 s

- [FACT] The two frames (frame 49 with 9 890 ms and frame 72 with 9 856 ms) fall inside the prewarm shader zoo: `prewarm start` at t=82 913 ms and `prewarm shader zoo done` at t=121 721 ms, that is, the zoo took 38.8 s.
- [FACT] The script spent 25 to 37 ms in those frames. The rest is in the render of the next frame: about 3 940 ms in "Prepare Render Frame" and about 5 900 ms in "Render Opaque", on the CPU. That is shader and pipeline compilation in the render.
- [FACT] By the order of the prewarm `SHADERS` list, the two frames correspond to `rock_top` (a new shader in 0.9.0) and `prop_stylize` (4 lines changed since 0.6.2). The shaders that did not change took at most 0.4 s each.
- [FACT] In 24 earlier boots on the console, the zoo took 9.6 to 12.8 s. This was the first boot with the 0.9.0 content.
- [HYPOTHESIS, strong] It is a shader cache miss (`data/shader_cache` and `data/vulkan` on the SD) after the content change. The cost falls only on the first boot, and the second should go back to the previous 10 to 13 s. v20 changes no shader, so the cache written by v19 stays valid. Not verified on the console: v20 writes `[DBG9] zoo_lento` and `[DBG9] cache` for that.
- [FACT] v18 had no zoo frames over 3 s. The 2.5 to 3 s frames (t=99 402 and t=117 901) appear in both versions.

### 1.2 The 3.5 s "battle" frame

- [FACT] The frame at t=190 677 ms (3 298 ms) is not from the battle. It is `zone_streamer._add_zone` plus `world_builder.build` during the overworld load (`change_scene` at t=183 559, `cena_ms` 29 989). The one at t=205 179 is also `_add_zone` (2 016 ms), and the one at t=185 478 is the `_ready` of `weather` and `ground_holes`.
- [FACT] At the real battle entry (`[battle] start vs Spearow`, `warm ... total=2679 ms lazy=true`): one frame of 710 ms (`start_battle` 574 ms, `battle_arena.plan` 357 ms), one of 638 ms (20 ms of script) and one of 1 284 ms (115 ms of script, about 7 ms of render CPU and 77 ms of GPU). The cause of the last one is outside the measured script and render. The `[DBG9] longo` line records the pipelines compiled in that frame to close this.

### 1.3 Creatures: why they seem to cost twice as much as on v18

- [FACT] The per-call cost did not change. On the map, v18 measured 5.2 ms per `creature_manager` tick and 2.16 ms per `_physics_body` call; v19 measured 6.4 ms per tick and 2.15 ms per call, with 14 to 15 simulations per tick in both.
- [FACT] The overall average of 3.2 ms against 1.4 ms comes from the composition of the round: v18 spent about 40 s on the map and v19 about 100 s.
- [FACT] Map frames were already slow on v18: between 120 and 150 s, 9.8 frames per second and a median of 117 ms.

### 1.4 Where the map frame goes (v19, window 150 to 240 s, 949 frames)

- [FACT] Median frame: 63.8 ms. Median `process`: 44 ms, which includes drawing. Physics: 12 ms. Script: 35 ms per frame on average. GPU (Render Opaque plus Transparent): median 18 ms and average 27 ms.
- [FACT] Script per frame: `creature_manager` 10.4 ms, `player._advance` 2.7 ms, `spawn_zone` 2.4 ms, `wild_nameplate` 1.7 ms. Spikes: `weather._update_coverage` 36 ms every about 2.2 s (same as v18b); `dbg_tick._log` 14 ms per call (82 calls, almost all `[DBG6] input type=`, each with a `flush` on the SD); the `_ready` of `wild_mark` about 30 ms per bubble (25 calls, synchronous `load` of the PNG).
- [FACT] `gdscript/always_track_call_stacks=true` (new in 0.9.0) turns nothing on. The engine reads `debug/settings/gdscript/always_track_call_stacks` (4.7.2 source, `modules/gdscript/gdscript.cpp`). The game's `project.godot` writes `gdscript/always_track_call_stacks` in the `[debug]` section, that is, `debug/gdscript/...`. Checked with `ProjectSettings` in the project: the real key is `false`. The debug `.nro` always tracks the stack; the release one does not. No cut needed.

## 2. Changes (`tools/apply_v20.py`)

Each cut is on by default on the Switch (or with the file `data/switch_cuts`) and is turned off with `--no-cut=<key>` or with the file `data/no_<key>`.

| Key | File | What it does | Reason |
| --- | --- | --- | --- |
| `cut_cm_once0` | `creature_manager.gd` | On the second physics tick of the same render frame, also skips tier 0 creatures (near the player or locked to a mode such as FOLLOW). The delta stays in `_accum` and goes into the next tick, as `cut_cm_once` already does with tiers 1 to 3. Only applies with `cut_cm_once` on | With 30 Hz physics and 10 to 15 frames per second, almost every frame has two ticks. Nothing is drawn between them, so the second tier 0 step does not show on screen |
| `cut_log_lazy` | `dbg_tick.gd` | `[DBG6] input type=` lines go to the SD log without `flush`; the next ordinary line flushes all of them. Counts the lines and the `flush` time | Each `flush` on the SD cost about 14 ms in the middle of the map |
| `cut_wild_mark_tex` | `wild_mark.gd` | Keeps the texture of each bubble effect in a static cache; the PNG `load` happens once per effect | About 30 ms per bubble on the console |
| `dbg9` | `dbg9.gd` (new autoload), `prewarm.gd` | `[DBG9]` lines, described below. When off, the node has no `_process` | Diagnosis for the next round |

`[DBG9]` lines (in `dbg_v3.log` on the SD, through `DbgTick._log`):
- `boot`: version, state of the new cuts, real value of `always_track_call_stacks` and physics in Hz.
- `cache inicio` and `cache fim_prewarm`: folders and files of `shader_cache`, files and sizes of `vulkan`.
- `zoo_lento i=<n> shader=<file> ms=<n>`: zoo frame over 500 ms.
- `longo ms=<n>`: frame over 400 ms with `process` and physics in ms, pipelines compiled in that frame (canvas, mesh, surface, draw, specialization), scene, category and transition.
- `resumo` every 30 s: frames per second, worst frame, long frames, creatures per tier, unflushed lines and log `flush` time.

Cost when on: 5 monitors per frame and one line only on a long frame or every 30 s. `dbg_v6.gd`: `VERSION` v20.

## 3. Validation on the Mac (release)

4.7.1 release binary of game 0.9.0 next to the measurement `.pck` (`work/meas-v20/rel19h` and `rel20`), Metal. The user folder has the `switch_cuts` file (Switch cut defaults), plus the cuts the v19 rounds turned on. Harness `work/meas-v20/mac_v20.gd`, only in the measurement copy (`work/meas-v20/mkproj.sh`). v19 and v20 ran in the same session, one round per mode (`runall20.sh`, `runfps.sh`). The delivery `.pck` does not contain the harness.

- [FACT] `check_scripts` on the project: 515 scripts, the same 4 failures as v19 (labs). 0 `SCRIPT ERROR` in all rounds of both versions.
- [FACT] `[DBG9] boot` on the Mac: `track_call_stacks=false`, the four cuts on.

Shader zoo (`--mode=zoo`) with the user folder of the v18b measurement, which has the shader cache written by 0.6.2:

| Boot | Files in `shader_cache` before / after | Zoo |
| --- | --- | --- |
| 1st (0.6.2 cache) | 331 / 373 | 2 306 ms |
| 2nd | 373 / 373 | 1 459 ms |

- [FACT] The 1st boot writes 42 new entries (37 `SceneForwardMobileShaderRD`, 4 `CanvasShaderRD`, 1 `ParticlesShaderRD`), and the 2nd writes none. The Mac M4 compiles fast, so no zoo frame exceeded 500 ms; the size of the spike only shows on the console.

Map standing still (`--mode=fps --physics-30 --fps-cap=15`: 30 Hz physics and a cap of 15 frames per second, as on the Switch), 1 200 frames per stretch:

| Stretch | Version | `creature_manager` loop (µs/tick) | Physics (ms/frame) | `process` (ms/frame) | p95 frame (ms) |
| --- | --- | --- | --- | --- | --- |
| Viridian | v19 | 1 421 | 6,68 | 16,88 | 75,4 |
| Viridian | v20 | 977 | 5,51 | 16,13 | 71,3 |
| Route 1 | v19 | 1 170 | 12,88 | 23,88 | 73,3 |
| Route 1 | v20 | 924 | 4,79 | 16,04 | 71,2 |

- [FACT] The tier 0 creature in FOLLOW mode, in Viridian, was simulated 1 100 times on v19 and 595 on v20 (432 ms against 178 ms in total). The cap of 15 frames per second keeps the median at 66.7 ms in both versions, so the gain shows in CPU time, not in the frame. Creatures spawn at random (79 against 46 in Viridian), and the v19 Route 1 stretch had a 1 141 ms frame; read it as a direction.
- Walking (`--walk`, 900 frames, 239 m walked in both): tier 0 creatures keep moving and following the player (average distance to the player 9.15 m on v19 and 9.08 m on v20; max step per frame 0.10 and 0.05 m). Only 2 or 3 creatures stayed in tier 0, so the sample is small.
- [FACT] `cut_log_lazy` (`--dbg-tick --input-log`, 150 D-pad events): on, the 150 lines reach the file with 60 `flush` calls (1.9 ms); off, the same 150 lines with 210 `flush` calls (11.3 ms). On the Mac SSD each `flush` costs about 0.05 ms; on the console SD, v19 measured about 14 ms.

| Stretch (ms, `go_to`) | v19 lap 0 / 1 / 2 | v20 lap 0 / 1 / 2 |
| --- | --- | --- |
| Entering the Viridian Pokémon Center | 2 271 / 688 / 708 | 1 304 / 681 / 678 |
| Leaving the Center | 733 / 1 137 / 1 133 | 726 / 1 181 / 1 114 |
| Entering the Pallet house | 1 683 / 734 / 699 | 817 / 702 / 747 |
| Leaving the house | 3 234 / 1 617 / 1 752 | 2 538 / 1 689 / 1 731 |

| Stretch (ms) | v19 | v20 |
| --- | --- | --- |
| Loss (whiteout) to the Center | 2 688 | 2 719 |
| Exit after the loss | 723 | 718 |
| Continue (`SaveGame.restore`) | 707 | 769 |
| Exit after continuing | 1 504 | 1 791 |
| Cerulean Cave, entry / exit | 2 557 / 2 827 | 2 430 / 2 777 |
| Seafoam 1F, entry / exit | 1 877 / 1 168 | 1 890 / 1 302 |
| Celadon blocks, entry / exit | 1 099 / 2 502 | 1 104 / 2 487 |
| Wild battle, intro (worst frame in the battle) | 4 298 (952) | 3 681 (106) |
| Route: continuing the 0.6.2a save | 2 228 | 2 777 |
| Route: battle intro (worst frame) | 4 008 (518) | 3 795 (245) |

- v20 ran before v19, with the same user folder, so it was not v20 that found the cache ready. The slower v19 lap 0 (2 271 against 1 304 ms at the Center) is single-round noise, and v20 changes nothing in the entries. Laps 1 and 2 and the other stretches stay within about 10 %, except the exit after continuing (+19 %) and the route continue (+25 %), which are also single-round. The smaller worst frames of v20 in battle do not come from a battle change and should not be read as a gain.
- No frame over 400 ms (`[DBG9] longo`) in the v20 rounds on the Mac.

## 4. Not done or not verified

- Nothing was run on the console. Pending: two boots in a row (the second without `[DBG9] zoo_lento`), measurement route, Viridian Pokémon Center, battle, save and continue, one new area.
- The gain on the console was not measured. On the Mac, `cut_cm_once0` removes about 30 % of the `creature_manager` loop; on v19 on the console that loop cost about 10 ms per frame, so the estimate is 2 to 4 ms per frame, against a 64 ms median. The rest of the frame is render (`process` with drawing at a 44 ms median, GPU 18 to 27 ms) and `weather._update_coverage` (36 ms every about 2.2 s), which v20 does not change.
- `cut_wild_mark_tex` was not measured on the Mac: no round counted the bubbles. The code runs in the map rounds without error.
- The cause of the 1 284 ms frame at battle entry on the console is still open; the `[DBG9] longo` line should show whether there was pipeline compilation in it.
- The cost of `[DBG9] cache` on the SD was not measured (37 to 59 ms on the Mac SSD, twice per boot).
- An unflushed input line is lost if the game closes before the next ordinary line.
