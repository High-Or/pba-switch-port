# DEBUG-PERF: v5-diag (physics, arguments, zones, RAM)

Generated on 2026-12-01 on `work/port-v4` by `tools/apply_v5.py` (diff in `work/v5-diag.diff`: only `scripts/dbg_tick.gd` and `scripts/world/zone_streamer.gd`). The `.nro` is the same as v4 (sha256 `9c19c38f…01d2`). Nothing was written to the SD. No commit.

Marks: [FACT] measured with a log or a number; [HYPOTHESIS] inference that the console test decides.

## Goal

Prove with a console log the cause of the 7–13 fps in the Overworld. Candidates: (a) physics at 60 Hz with up to 8 steps per frame (spiral), because `--physics-30` / `--mobile-physics-cap` from `args.txt` may never reach `settings.gd`; (b) 4 zones loaded at the same time (12 thousand nodes); (c) something else (GPU, RAM). v5 only adds logging and two file toggles.

[FACT, code] `settings.gd` reads both flags with `OS.get_cmdline_user_args()` (lines 71 and 127 of port-v4), so only what comes after `--` counts. If the launcher passes `args.txt` as a plain argument, `get_cmdline_args()` shows the flag and `get_cmdline_user_args()` does not. The boot log shows this.

## Files

- `dist/v5-diag/PokemonBattleAdvanced/PokemonBattleAdvanced.pck` (594 443 848 B, sha256 `7fc53f07d83b16a3734883bdca78529c9d78f42fd06fa781c4ad4440dac2609f`)
- `dist/v5-diag/PokemonBattleAdvanced/PokemonBattleAdvanced.nro` (91 692 312 B, sha256 `9c19c38fc68e25c5f3cbf7a226d81ce029ff615c21a7ba8e0a2293de5bb201d2`, identical to v4)

## Toggles (empty file in `data/`, read at boot, no rebuild)

| File (`sdmc:/switch/PokemonBattleAdvanced/data/`) | Effect |
|---|---|
| `force_physics_30` | `physics_ticks_per_second=30`, `max_physics_steps_per_frame=2`, applied in the DbgTick autoload (runs after `Settings._ready`, so it wins). Independent of `args.txt`. Does not turn on the physics interpolation that `settings.gd` turns on in `mobile_physics()`; movement may look more "steppy". |
| `zones_radius_0` | `ZoneStreamer.neighbor_range = -1`: no neighbor is requested or preloaded; only the current zone. When crossing the edge, the new zone loads on demand (pop-in/empty for a moment). For measurement only; not tested walking between zones. |
| `no_prewarm` (already existed) | Skips the prewarm. |

Delete the file to turn it off. The two toggles are independent.

## What the log records (every 5 s, in `data/dbg_v3.log`; the old `[DBG]` stays the same)

Boot (once, next to `[DBG] effective`):
- `[DBG5] cmdline_args=` and `cmdline_user_args=`
- `[DBG5] settings physics30_flag_in_user_args= … settings.mobile_physics()=` and `flag_in_cmdline_args physics30= mobile_physics_cap=`
- `[DBG5] toggles force_physics_30= (aplicado=) zones_radius_0= no_prewarm=`
- `[DBG5] engine physics_ticks_per_second= max_physics_steps_per_frame= max_fps= …`

Every 5 s, two `[DBG5] t_ms=` lines:
1. `fps_avg`, `frame_ms_avg/max`, `process_ms_avg/max` (TIME_PROCESS), `physics_ms_avg/max` (TIME_PHYSICS_PROCESS), `steps_per_frame_avg/max`, `steps_per_s` (physics steps counted in the autoload) and the engine values.
2. `nodes`, `objects` (OBJECT_COUNT), `resources`, `orphans`, memory (`os_static_b`, `perf_mem_static_b`, `mem_physical/free/available_b` from `OS.get_memory_info()`) and `zones_active`, `zones_loaded=N [list]`, `zones_neighbor_range`.

The `static_mb` of the old `[DBG]` line still uses the same `OS.get_static_memory_usage()`. [FACT, Mac] In the Mac editor it returns a real value (≈ 360 MB). [HYPOTHESIS] On the Switch release template it may still be 0, because static memory tracking is usually compiled only in debug. I could not fix this without recompiling the template. The `mem_*` columns (`OS.get_memory_info()`) are the alternative; if the Switch port does not implement them, they come out as `-1`. The console log tells which.

## How to test

Base: SD with `data/settings.cfg` (`quality=0`, `resolution=1`). Copy the folder `dist/v5-diag/PokemonBattleAdvanced/` to `sdmc:/switch/PokemonBattleAdvanced/` (the owner copies). Keep `data/vulkan` so as not to pay a cold boot again. Save `data/dbg_v3.log` and `logs.txt` from each boot under different names before the next one.

**Boot A (normal):** no toggles in `data/`; keep the `args.txt` you use today (if any). Enter Pallet Town, walk for 2 minutes.

**Boot B (`force_physics_30`):** create `data/force_physics_30` (empty). Same `args.txt`. Same route.

**Boot C (optional, `zones_radius_0`):** delete B's file if you want to isolate; create `data/zones_radius_0`. Stay in Pallet Town without crossing the edge.

## What to read

In each `dbg_v3.log`, look for `[DBG5]`.

1. Boot A, arguments: if `cmdline_args` has `--physics-30` and `cmdline_user_args` does not, the flag never reached `settings.gd` (`settings.mobile_physics()=false`). This confirms hypothesis (a).
2. Boot A, physics: `physics_ticks_per_second=60`, `max_physics_steps_per_frame=8` with `steps_per_frame_avg` > 1 and low `fps_avg` indicates the spiral. `steps_per_s` near 60 at 10 fps means ~6 steps per frame.
3. Boot B: `physics_ticks_per_second=30`, `max_physics_steps_per_frame=2`. Compare `fps_avg`, `steps_per_frame_avg` and `frame_ms_avg` with A. Large gain → physics is the cause; little gain → the bottleneck is render/GPU or zones.
4. In A, `process_ms_avg` and `physics_ms_avg` show where the time goes. [FACT, headless Mac] the TIME_PROCESS/TIME_PHYSICS_PROCESS monitors were inconsistent with frame time (process_ms > frame_ms), so confirm on the console with `frame_ms_avg`.
5. Zones: `zones_loaded` in A (4 expected in Pallet Town, as on the Mac: `pallet_town, route_1, pallet_woods, route_21`) and `nodes`. In C, `zones_loaded=1`; if fps goes up, the cost comes from the neighboring zones.
6. RAM: `objects`, `resources`, `os_static_b` (0 or real) and `mem_*`. A steady rise between ticks in the same place indicates a leak.

## Verification done (Mac, 2026-12-01)

- [FACT] `apply_v5.py` applied the 6 snippets with a single occurrence each; 4.7.2 import exit 0; `--export-pack` exit 0; 23 750 entries, 594 443 848 B.
- [FACT] `tools/sweep_resources.gd` with `list-v3.txt`: 19 985 items, 4 failures, the same 4 as v3/v4 (`ball_lab.gd`, `move_feel_lab.gd`, `move_lab.gd`, `ui/demo_end_card.gd`). Log in `work/sweep/sweep-v5.log`.
- [FACT] `tools/check_pck_imports.py`: 10 495 imports, 1 unresolved (`data/patrons.csv`, csv_translation, no texture variant). Not compared with v4.
- [FACT] Headless test of the `.pck` with `--main-pack … res://scenes/world/overworld.tscn -- --dbg-tick` and a temporary `HOME`. Without toggles: the boot and tick `[DBG5]` lines come out, `physics=60/8`, 4 zones, ~12 100 nodes. With both toggles: `physics=30/2`, `steps_per_s=30`, `zones_loaded=1`, `neighbor_range=-1.0`, ~4 260 nodes. Logs: `work/out-v5/mac-A.log`, `mac-B.log`.

Not verified: nothing ran on the Switch; whether `static_mb` still comes out 0; what `OS.get_memory_info()` returns on the template; the effect of `zones_radius_0` when crossing the edge; whether the launcher's `args.txt` arrives as a plain argument or as a user arg (that is what boot A answers).
