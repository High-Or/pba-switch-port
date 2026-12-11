# Planned changes to the recovered project (nothing was run)

Scope: apply on a **fresh copy** of `work/recovered` (for example `work/port/`), never on `work/src` or on the installed app.

Line numbers: they refer to `work/recovered-scripts/` (output of GDRE v2.7.4, 553 scripts). The decompiler's formatting differs from the original source code (blank lines, `: =`). Recheck the lines before editing. Paths are relative to `res://`.

Rules for this list: no ticket key in code or metadata descriptions; each item says what the component does and why.

## Verified state that changes the plan

- `scripts/discord_presence.gd:37` already returns without activating when `DisplayServer.get_name() == "headless"`, **or** `not OS.has_feature("pc")`, **or** `not Engine.has_singleton("DiscordRPC")`. Without the native addon, `available` stays `false` and `_process` off. The code does not need a stub to work; the stub removes the dependency on the addon and on the `_rpc.*` calls.
- `scripts/net/net.gd:263` creates `NetLink.new()` only when the user opens the Cable Club and picks TRADE/BATTLE; the use of `WebRTC*` is limited to `scripts/net/net_link.gd`. The game does not touch WebRTC networking before that.
- `Duckpanel` (autoload, `project.godot:44`) and `beckett` are development tools. `addons/beckett/core/http_server.gd` and `runtime_bridge.gd` open an HTTP server; the `beckett` plugin is not listed in `[editor_plugins]` (only `duckpanel`, `project.godot:74`), but the addon and the `[beckett]` section (`project.godot:50-54`) travel in the pck.
- On the Switch, the base platform maps the buttons by **position** (verified in bavvtm's `platform-overlay/joypad_switch.cpp`): `HidNpadButton_B` (bottom) → `JoyButton::A`, `HidNpadButton_A` (right) → `JoyButton::B`, `Y` (left) → `X`, `X` (top) → `Y`; L/R → `LEFT_SHOULDER`/`RIGHT_SHOULDER`; `-` → `BACK`; `+` → `START`; ZL/ZR → axes `TRIGGER_LEFT`/`TRIGGER_RIGHT` with value 0 or 1.

## (a) Discord: stub and addon removal

Affected files and lines:

| File | Lines | Change |
| --- | --- | --- |
| `addons/discord-rpc-gd/` (whole folder: `plugin.gd`, `nodes/discord_autoload.gd`, `nodes/debug.gd`, `discord-rpc-gd.gdextension`) | — | Remove from the port project |
| `project.godot` | 56-57 (`[discord_rpc_gd]` `auto_enabled_plugin=true`) | Remove the section |
| `project.godot` | 48 (`DiscordPresence="*res://scripts/discord_presence.gd"`) | Keep the autoload (other scripts read `DiscordPresence.available`) |
| `scripts/discord_presence.gd` | 1-80+ | Replace with a stub with the same public API used outside the file. Verified with `grep -rn "DiscordPresence\." scripts`: **only `DiscordPresence.available`** (`options_screen.gd:93`) is read from outside. Stub: `extends Node`, `var available := false`, `static func asset_key(species: String) -> String` (pure body, lines 27-35; only used internally, line 92, but kept for compatibility), `_ready` with no calls, no `_rpc`, no `Settings.changed.connect` |
| `scripts/ui/options_screen.gd` | 26, 79-80, 93-94 | Already conditioned on `DiscordPresence.available`; no change with the stub. Optional: remove the `_discord` line |
| `scripts/settings.gd` | 48, 171-172, 231, 249, 265 | Keep the `discord` field (compatibility with the saved `user://`); harmless |
| `scripts/front/game_links.gd` | 7 (`DISCORD`), 15 (`OS.shell_open`) | `OS.shell_open` on the Switch does not open a browser (to be confirmed). See item below |
| `scripts/front/main_menu.gd` | 11 (`COMMUNITY (DISCORD)`) | Hide the external links item when `OS.get_name() == "Switch"` |
| `scripts/front/save_slots_menu.gd` | 19-20 (`DISCORD`, `PATREON`) | Same |
| `scripts/front/front_end.gd` | 216-217 | No change if the items are hidden |

Acceptance test: start with the stub, check in the log that there is no `DiscordRPC` error; open Options and check that the "DISCORD STATUS" line does not appear; `grep -rn "DiscordRPC" scripts` with no occurrences outside the stub.

## (b) WebRTC / `net_link`: disable safely

Affected files and lines:

| File | Lines | Change |
| --- | --- | --- |
| `addons/webrtc_native/` (whole folder, including `webrtc_native.gdextension`) | — | Remove from the port project |
| `scripts/net/net_link.gd` | 1-30 (`class_name NetLink`, `_pc: WebRTCPeerConnection`, `start()`) | Add `static func available() -> bool` that returns `false` if `OS.get_name() == "Switch"` or `not ClassDB.can_instantiate("WebRTCPeerConnection")`. In `start()`, return `ERR_UNAVAILABLE` before creating `WebRTCPeerConnection.new()` if `not available()`. Keeps the `class_name`, so `net.gd:55` still compiles |
| `scripts/net/net.gd` | 86-125 (`host`, `join`) | At the start of `host()` and `join()`: if `not NetLink.available()`, emit `closed("unsupported")` and return, with no HTTP call to the matchmaker. Add `"unsupported"` to `REASONS` (line 29) |
| `scripts/net/net.gd` | 262-269 (`_start_link`) | Already closes with `ice_timeout` if `start()` fails; keep it as a second barrier |
| `scripts/ui/cable_club/cable_club_panel.gd` | 160-170 (TRADE/BATTLE menu) | Mark both entries as `"disabled": true` when `not NetLink.available()` and show the reason (the panel already handles `disabled_chosen`, lines 121 and 692) |
| `scripts/hud.gd` | 725 (`open_cable_club`); `scripts/npc.gd:433-434`; `scripts/ui/pause_menu.gd:351` | Cleanest option: do not show the Cable Club entry in the pause menu or the NPC interaction when unavailable. Decide after seeing the screens |
| `project.godot` | 46 (`Net="*res://scripts/net/net.gd"`) | Keep the autoload |

Not WebRTC and **keeps working**: `LeagueNet` (`scripts/league/league_net.gd`: ranking, hall of fame, cup) uses `HTTPRequest` over HTTPS; the base declares HTTPS/TLS tested (mbedtls + csrng). `Analytics` also uses HTTP; it depends on the player's consent and on the `no_analytics` mode.

Risks: if the `webrtc` module is in the template, `WebRTCPeerConnection.new()` exists but with no implementation; the `available()` barrier avoids depending on that. Check `ClassDB.can_instantiate` on the hardware.

Acceptance test: open the Cable Club on the Switch and see TRADE/BATTLE disabled, with no exception in the log and no network call.

## (c) Switch glyphs in `scripts/controls.gd`

Current state (lines 697-712): `BUTTON_GLYPHS` uses Xbox names (`A B X Y LB RB Start Select`, `D-pad ↑↓←→`), `AXIS_GLYPHS` uses `L-stick R-stick LT RT`. `scripts/ui/controls_screen.gd:275` returns a fixed `"L-stick"`; `scripts/ui/controls_screen.gd:30` labels `"Start menu"`; `scripts/ui/key_bindings_screen.gd:43` and `:198` mention "controller button".

**Layout problem.** `JOY_BUTTON_A` is the **bottom** button in Godot. On the Switch platform the bottom button is the console's **B**. So the glyph for `JOY_BUTTON_A` must show "B", and the one for `JOY_BUTTON_B` must show "A".

Proposed table (Godot index → Switch physical label):

| Godot | Position | Switch label |
| --- | --- | --- |
| `JOY_BUTTON_A` | bottom | **B** |
| `JOY_BUTTON_B` | right | **A** |
| `JOY_BUTTON_X` | left | **Y** |
| `JOY_BUTTON_Y` | top | **X** |
| `JOY_BUTTON_START` | — | **+** |
| `JOY_BUTTON_BACK` | — | **−** |
| `JOY_BUTTON_LEFT_SHOULDER` / `RIGHT_SHOULDER` | — | **L** / **R** |
| `JOY_AXIS_TRIGGER_LEFT` / `RIGHT` | — | **ZL** / **ZR** |
| `JOY_BUTTON_LEFT_STICK` / `RIGHT_STICK` | — | **L3** (left stick click) / **R3** |
| `JOY_AXIS_LEFT_X/Y`, `RIGHT_X/Y` | — | **Left stick** / **Right stick** (or "L-stick"/"R-stick") |
| `JOY_BUTTON_DPAD_*` | — | **↑ ↓ ← →** with the "D-pad" prefix kept |

Changes:

| File | Lines | Change |
| --- | --- | --- |
| `scripts/controls.gd` | 697-708 | Create `const SWITCH_BUTTON_GLYPHS` and `const SWITCH_AXIS_GLYPHS` with the table above, next to the current ones |
| `scripts/controls.gd` | ~710 | Add `static func is_switch() -> bool: return OS.get_name() == "Switch"` (bavvtm's `os_switch.cpp` returns `"Switch"` in `get_name`, line 39; confirm in the compiled template) |
| `scripts/controls.gd` | 727-730 (`event_label`) | Pick the table by `is_switch()`; keeps the current ones on PC |
| `scripts/controls.gd` | 735-743 (`_pad_label`) | The `begins_with("D-pad")` condition must still hold with the new text |
| `scripts/ui/controls_screen.gd` | 275 | Replace `"L-stick"` with `Controls.axis_label(...)` or with the Switch constant |
| `scripts/ui/controls_screen.gd` | 30 | `"Start menu"` → `"+ menu"` on the Switch |
| `scripts/ui/key_bindings_screen.gd` | 198 | The text "Press a controller button" works; no change |

The glyphs are text, not textures (there are no button icons in the pck). Icons would be new assets.

The other uses (`pad_glyph`/`key_label`/`event_label`) in ~25 UI files (`battle_hud.gd` 10 uses, `bag_panel.gd` 10, `pc_panel.gd` 8, `pk_popover.gd` 5, `cable_club_panel.gd` 5, among others) go through `controls.gd`; they do not need individual edits.

**Engine option (E1).** Instead of swapping values in the scripts, map by **label** in `joypad_switch.cpp` (Switch A → `JoyButton::A`, B → `B`, X → `X`, Y → `Y`). Then "A confirms" works without touching `ACTIONS`, and the A/B/X/Y glyphs are correct without a table. Against: it loses the spatial match of the move diamond (`diamond_1..4`) and of touch, and requires maintaining a platform patch. **I recommend E2** (scripts, below) because it keeps the base platform intact.

## (d) Default input preset (A confirms, B goes back, + menu, ZL/ZR/buttons for moves)

Principle: use the existing actions (`ACTIONS`, `controls.gd:29-106`); change only the **default buttons** when `is_switch()`. With positional mapping, "A confirms" means binding the confirm actions to `JOY_BUTTON_B` and the back actions to `JOY_BUTTON_A`.

Proposed implementation:

| File | Lines | Change |
| --- | --- | --- |
| `scripts/controls.gd` | after 106 | `const SWITCH_BTN_SWAP := {JOY_BUTTON_A: JOY_BUTTON_B, JOY_BUTTON_B: JOY_BUTTON_A}` and `const SWITCH_SWAP_ACTIONS := ["pk_ok", "pk_back", "evo_cancel", "interact", "inspect", "confirm"]` |
| `scripts/controls.gd` | 146-148 (`_add_action`, `btn` branch) | If `is_switch()` and `action in SWITCH_SWAP_ACTIONS`, use `SWITCH_BTN_SWAP.get(d.btn, d.btn)` |
| `scripts/controls.gd` | 461 (`_context_defaults`, `data.append({"button": pad.btn})`) | Same swap, so that "reset to defaults" and the bindings screen show the same default |

Expected result (Switch labels):

| Context | Action | Default button |
| --- | --- | --- |
| Menus | confirm (`pk_ok`) | **A** (`JOY_BUTTON_B`) |
| Menus | back (`pk_back`, `evo_cancel`) | **B** (`JOY_BUTTON_A`) |
| Menus | menu/start (`pk_pause`, `pk_start`) | **+** (`START`) — already so |
| Menus | previous/next tab (`pk_prev`/`pk_next`) | **L** / **R** — already so |
| Menus | alternative (`pk_alt`) | **X** (`JOY_BUTTON_Y`) — already so |
| World | interact (`interact`) | **A** |
| World | inspect (`inspect`) | **B** |
| World | run (`run`) | **Y** (`JOY_BUTTON_X`) — already so |
| World | ride (`ride`) / pilot (`pilot`) | **X** / **R** — already so |
| World | registered (`registered`) | **−** (`BACK`) — already so |
| Battle | moves `move_1..4` | positional diamond: bottom **B**, right **A**, left **Y**, top **X** (no swap, to match touch's `diamond_1..4`) |
| Battle | run/sprint | **L** (`LEFT_SHOULDER`) — already so |
| Battle | jump (`jump`) | **R** — already so |
| Battle | party ring (`party_ring`) | **ZL** (axis, value 1.0, dead zone 0.5) — already so |
| Battle | items page (`items_page`) | **ZR** (axis, value 1.0, dead zone 0.5) — already so |
| Battle | pause (`pause`) | **+** — already so |
| Battle | switch target (`target_next`), control other (`control_other`) | **L3** / **D-pad ↓** — already so |
| Battle | `loadout_prev`/`loadout_next` | **D-pad ←/→** — already so |

Points to decide:

1. **`confirm`** (battle, line 76) uses the same button as `move_1` (line 61) today (`JOY_BUTTON_A`). With the swap on `confirm`, it starts sharing the button with `move_2`. The conflict already exists in the original table (on another button). Check in `controls.gd:831-862` (`handle_input`) how the two are handled in the same frame.
2. **Moves on ZL/ZR**: the request mentions "ZL/ZR/buttons for moves". Today ZL/ZR are party ring and items, not moves. To put moves on ZL/ZR, those two actions must move. By default I **kept** the moves on the 4 buttons and ZL/ZR on their current functions. **Owner's decision.**
3. **Saves**: `user://key_bindings.cfg` stores `button_index`; saved binds are already read as Godot indices, so the swap only applies to defaults. Players without the file (the Switch starts clean) use the new preset.
4. **Device**: `controls.gd:571` starts `_device` as `"touch"` if `OS.has_feature("mobile")` and `"kb"` otherwise. On the Switch the first `InputEventJoypadButton` already switches it to `"pad"` (`note_device`, 675-690). If the `mobile` tag does not exist on the Switch, the UI shows keyboard hints until the first button; mitigate by starting `_device` as `"pad"` when `is_switch()`.
5. **Touch (handheld mode)**: the Switch has a touchscreen; `touch_controls.gd` (autoload `Touch`) is still useful in handheld. The pck keeps `emulate_touch`; check whether the touch→`InputEventScreenTouch` gesture arrives through the base (the base's README lists "Touchscreen" as working).
6. **Feature tags**: `settings.gd:71, 94, 127, 199` (30 Hz physics, resolution, default quality) depend on `OS.has_feature("mobile")`. Set the Switch default explicitly (for example, `--mobile-physics-cap` in `args.txt`, which `settings.gd:71` already reads) and confirm on hardware.

## Suggested order of application

1. Fresh copy of the recovered project; remove `addons/beckett`, `addons/duckpanel` (and the lines `project.godot:44`, 50-54, 74), `addons/discord-rpc-gd`, `addons/webrtc_native`, `[discord_rpc_gd]` (56-57).
2. Discord stub (a).
3. WebRTC guard (b).
4. Glyphs and preset (c, d).
5. Open in the 4.7.2 editor in a sandbox, check parse errors; only then decide between re-exporting and patching the pck (PLAN.md, section 6).

## Not tested

None of these changes was applied or run. The values of `OS.get_name()`/`has_feature` on the Switch, the behavior of `OS.shell_open`, and the button conflicts in `handle_input` remain hypotheses until tested on hardware.


# v2 (phase 6): textures, missing resource and instrumentation

Applied by `tools/apply_v2.py` on a fresh copy (`work/port-v2`, clone of `work/port`). `work/port` (v1) was not changed. Each replacement requires exactly one occurrence. Root cause: `docs/DEBUG-CRASH.md`.

## C1: export preset with both VRAM families

- `export_presets.cfg`: `texture_format/s3tc_bptc` from `false` to `true`; `texture_format/etc2_astc` stays `true`.
- Why: the importer uses the first `path.<feature>` of the `.import` whose feature the device reports (`core/io/resource_importer.cpp:91-93`). It is not known which ones NVK reports, so the package carries both.

## C2: reimport the 244 textures that only had `path.s3tc`

- `project.godot`: `textures/vram_compression/import_s3tc_bptc=true`, next to the `import_etc2_astc=true` that already existed.
- The 244 `.import` files (all with `compress/mode=2`, no `path=`): removed `path.s3tc`, `dest_files` and the `metadata` block (which declared `imported_formats` with both families, although only s3tc existed, and so Godot would not reimport on its own). Deleted the old `.s3tc.ctex` and `.md5` in `.godot/imported`.
- `godot --headless --path work/port-v2 --import`: 14 s, exit 0, 0 errors. Result: 244 `.s3tc.ctex` and 244 `.etc2.ctex` (116 MB per family). No `.astc.ctex` came out because `compress/high_quality=false` picks ETC2.
- The other 8 626 `.import` files (`compress/mode=0`, single `path=`) did not change.

## C3: a missing resource does not bring the process down

- `scripts/world/props.gd` `_scene()`: if `load()` does not return a `PackedScene`, it logs `push_error` and `print("[props] MISSING model <caminho>")`, returns `null` and **does not store `null` in the `_scenes` cache**.
- `scripts/world/props.gd` `place()`: if `_scene()` returns `null`, it uses an empty `Node3D` in place of the model, instead of calling `instantiate()` on `null` (the call that brought down the release template).
- `scripts/world/world_builder.gd` `_canopy_mesh()` and `_scatter_mesh()` (load `.glb` for canopies and for scattering objects in the scenery): if `load()` fails, they log `push_error` with the path and return.
- `scripts/world/zone_streamer.gd` `_add_zone()`: if the scene is `null`, it logs `push_error` and returns.
- Not changed (same `load(...).instantiate()` pattern, but outside the boot and Pallet Town path): `buoy.gd:293`, `plant_puzzle.gd:145`, `strength_puzzle.gd` (already handles `null`), `gym_fixture.gd:56`, `ring_conduit.gd:53`, `healing_machine.gd:22`, `gym_platform.gd:9`, `gym_pillar.gd:16`, `prop_model.gd:263`, `interior_rooms.gd:219`, `mewtwo_escape.gd:508`. `transitions.gd` and `props.adopt` already checked for `null`.

## `[DBG]` instrumentation (remove later; does not change behavior)

Everything prefixed with `[DBG]`. To remove: delete the two new files, the 21 autoload lines and the three lines in `prewarm.gd`.

| Where | What it prints |
| --- | --- |
| `scripts/dbg_boot.gd` (autoload `DbgBoot`, the first) | `[DBG] boot t_ms=… os=… s3tc=… etc2=… astc=… bptc=… threads=… processors=…` in `_init`, before loading any other autoload |
| `scripts/dbg_mark.gd` (autoloads `DbgAfter_<Nome>`, one after each real autoload, 20 in total) | `[DBG] autoload loaded: <Nome> t_ms=…` in `_init`: the previous autoload finished loading and compiling. `[DBG] autoload ready: <Nome> t_ms=…` in `_ready` |
| `scripts/front/prewarm.gd` `start()` | `[DBG] prewarm start`, `[DBG] prewarm shader zoo done`, `[DBG] prewarm end`, each with `t_ms` |

How to read it: Godot loads and instantiates all autoloads in order (each `_init` runs right after loading) and only then calls the `_ready` methods. That is why `loaded` measures loading and `ready` measures each one's `_ready`. `t_ms` counts from the engine start; the template log also prefixes `[seg.ms]` since the process start.

## New tools (in `tools/`)

`apply_v2.py` (applies everything above), `check_pck_imports.py` (for each `.import` in the `.pck`, checks that the indicated file exists, comparing the full path), `make_sweep_list.py` and `sweep_resources.gd` (sweep that loads every resource in the `.pck`), `test_missing_model.gd` (missing model in `Props.place`).

## Failures that remain and are not about textures

Four scripts do not compile, in v1 and v2: `scripts/ball_lab.gd`, `scripts/move_lab.gd`, `scripts/move_feel_lab.gd` (labs; preload of `res://scripts/tests/test_kit.gd`, which does not exist in the recovered project) and `scripts/ui/demo_end_card.gd` (`BadgeSlot` not found in `TrainerCard`). They were not touched. `demo_end_card.gd` may be reachable in the game; it needs another phase.

## v11 (script CPU in the overworld, telemetry and errors)

Base v10. `tools/apply_v11.py`, `tools/rebuild_v11_tree.sh`, `tools/build_v11_pck.sh`; details, lines and risks in `docs/OPT-V11.md`. Only the `.pck` changes (`dist/v11-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`); the `.nro` is v9's.

- `cut_dbg_lite`: on the Switch the telemetry (DbgV6, DbgTick, ErrLog) only turns on with `data/dbg`. On v10 it was always on.
- ErrLog stops writing the same `file:line` after 200 repetitions.
- `project.godot`: `max_timestamp_query_elements=1024`. The source of the ~50 thousand errors is the engine's limit of 256 GPU timestamps.
- `data/p1` turns on P1Prof.
- `cut_cm_budget_t0`: the creature_manager's 5 ms budget also applies to tier 0 creatures with no gameplay role.
- `cut_spawn_slice`: initial `spawn_zone` fill in slices of ~6 ms and one respawn per tick.
- `cut_prep_followers`: `follower_species` joins the asynchronous species preparation.
- No cut for the zone's `add_child` (see OPT-V11).
- None of this was measured on the console. On the Mac, no difference beyond noise.

## v12 (creatures, sky/GPU and loading)

Base v11. `tools/apply_v12.py`, `tools/rebuild_v12_tree.sh`, `tools/build_v12_pck.sh`; details, lines and risks in `docs/OPT-V12.md`. Only the `.pck` changes (`dist/v12-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`); the `.nro` is v9's.

- `cut_cm_once`: tier ≥ 1 creatures do not simulate on the second physics tick of the same render frame.
- `cut_cm_lod`: with FPS < 20, tier ≥ 2 uses double the interval.
- `cut_spawn_once`: one `spawn_zone` step per render frame, accumulated delta.
- `cut_sky_slow`: sky color written at most every 250 ms (repeated writes redo the radiance); the last one always arrives.
- `cut_loading_cache`: the `PkLoading` ball as a rotated child `Control`; the parent does not redraw every frame.
- Opt-in (off): `cut_sky_rad` (radiance 64), `cut_res540` (smaller 3D render).
- `DbgV6.VERSION` = v12; `_log_cuts` lists the new keys.
- None of this was measured on the console. On the Mac only parse, boot, the `PkLoading` test and a noisy direction.

## v13 (per-creature cost, cached UI, non-blocking boot)

Base v12. `tools/apply_v13.py`, `tools/rebuild_v13_tree.sh`, `tools/build_v13_pck.sh`; details, lines and risks in `docs/OPT-V13.md`. Only the `.pck` changes (`dist/v13-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`); the `.nro` is v9's.

- `cut_cm_fastgate`: a creature waiting at the tier gate leaves the loop before `can_process`, `has_method` and `advances_per_frame`.
- `cut_cm_anim_lod`: tier ≥ 3 (outside the frustum) animates every 3 calls, with the accumulated delta.
- `cut_water_cache`: the `water_platform` group is read once per physics frame.
- `cut_ui_style_cache`: `UiDraw.rounded` reuses `StyleBoxFlat`.
- `cut_party_orbs_cache`: `PartyOrbs` reuses private `StyleBoxFlat`; the drawing does not change.
- `cut_dbg_tload_lite`: `dbg_v6.tload` without counters when diagnostics are off.
- `cut_music_async`: the music preload waits for the threaded read without blocking the frame.
- No new default cut for GPU, prewarm and the slow frames at 240–300 s (zone streaming + battle); see "Not done" in `docs/OPT-V13.md`.
- `DbgV6.VERSION` = v13; `_log_cuts` lists the new keys.
- None of this was measured on the console. On the Mac: clean headless parse, `.pck` exported without error and `physics_ms` within noise (no measurable direction).

## v14 (loading without redraw, boot music, NPC companions)

Base v13. `tools/apply_v14.py`, `tools/rebuild_v14_tree.sh`, `tools/build_v14_pck.sh`; diagnosis, lines and risks in `docs/OPT-V14.md`. Only the `.pck` changes (`dist/v14-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, sha256 `ed4fd1f0878e60f3b2ee3ccccc5eaf13ac9b4adbac2f7f609747b732cd31f8c8`); the `.nro` is v9's.

- `cut_loading_n2d`: the `PkLoading` ball becomes a `Node2D`. Rotating a `Control` calls `queue_redraw()`, so the v12 cache redrew the ball every frame; rotating a `Node2D` only changes the transform. Same drawing.
- `cut_music_async` becomes opt-in (`data/cut_music_async`). On v13 the music wait sat behind the threaded scene loads and the boot took ~44 s longer; without the file, v12's synchronous load comes back.
- `cut_npc_buddy_lod`: NPC companions in `FOLLOW` (outside battle, dialogue and cutscene) join the distance tiers; near the player they keep the full rate.
- `dbg_v6.tload` does not change: with `cut_dbg_tload_lite` the remaining time is the file read (`ResourceLoader.load`), counted as self because the profiler records without native calls.
- Zone change: nothing applied; the guilty step inside `world_builder.build` is still missing (see OPT-V14).
- `tools/compare_rounds.py` compares two profiler rounds; `docs/ROTA-MEDICAO.md` defines the fixed route on the console.
- `DbgV6.VERSION` = v14; `_log_cuts` lists the new keys.
- None of this was measured on the console. On the Mac: parse and boot without error, loading ball 292 → 1 redraw in 300 frames, companion at 30 m 600 → 50 simulations in 600 ticks; `physics_ms` within noise.

## v15 (cuts by argument, loading and PartyOrbs on change, cost in town, zone rim)

Base v14. `tools/apply_v15.py`, `tools/rebuild_v15_tree.sh`, `tools/build_v15_pck.sh`; diagnosis, lines and risks in `docs/OPT-V15.md`. Only the `.pck` changes (`dist/v15-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 645 856 bytes, sha256 `3b12d6dab954c43534a6bea1215058239992a63cdeaa3c0f38370e3afd5f8a8a`); the `.nro` is v9's.

- Cuts by argument: `--cut=<chave>[,<chave>]` turns on, `--no-cut=<chave>` turns off, `--no-cut=all` turns all off. The argument wins over the `data/` files. Through nxlink: `env EXTRA_ARGS='-- --cut=cut_res540' tools-nxlink/run-debug.sh`. The `[DBG6] cut_src` log shows the origin of each value (`arg`, `arg:all`, `arquivo`).
- `cut_loading_stage`: `transitions._change_scene` calls `PkLoading.stage()` every frame during the threaded load, and `stage()` always redrew. Now it only redraws when the percentage or the bar width in px changes.
- `cut_party_orbs_dirty`: `PartyOrbs._process` called `queue_redraw()` every frame. Now it compares a signature of what `_draw` reads and redraws every frame only during animations.
- `cut_grass_grid2`: the grass grid of wild creatures and NPCs is rebuilt every 2 frames; the player and companions are still tested every frame.
- `cut_focus_prefilter`: `player._update_npc_focus` discards NPCs at ≥ 3.5 m and wild creatures at ≥ 4.5 m before the method calls; same result.
- `cut_nameplate_lv`: `breeder_level()` read once per frame for all nameplates.
- `cut_rim_normal_cache`: `round_rim.build` reuses each vertex's normal within the build (in v14's worst zone-change frame, the rim cost 1.7 s of the ~7.5 s). Identical mesh.
- Not done: slicing `_add_zone` (3.8 s of native instantiation) and `world_builder.build`; left for when there is per-step measurement on the console.
- `DbgV6.VERSION` = v15; `_log_cuts` lists the new keys.
- None of this was measured on the console. On the Mac (direction only): the exported `.pck` runs headless with arguments without `SCRIPT ERROR`; idle loading 284 → 1 redraw in 300 frames; PartyOrbs 600 → 2 in 600 frames; grass 161–174 → 115–118 µs per frame; focus 105–139 → 48–51 µs per call; `round_rim.build` 76–79 → 29–31 ms.

## v15b (dirt path and water SDF: masks exported raw)

Base v15. `tools/apply_v15b.py`, `tools/rebuild_v15b_tree.sh`, `tools/build_v15b_pck.sh`; cause, evidence and limits in `docs/OPT-V15B.md`. Only the `.pck` changes (`dist/v15b-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 676 924 bytes, sha256 `e8651fdb8af57a39cd9ff1ac5eb00850edb43a066c3de1b42dbfe9880076b8dc`); the `.nro` is v9's.

- Cause: `PathMask.decode` reads `data/masks/*.png` with `FileAccess.get_file_as_bytes`. In the recovered project the 36 masks had `importer="texture"`, so the export only carried the `.ctex` and the raw PNG was missing from the `.pck`. The dirt path was not created (`missing path mask`) and the water SDF of `route_2`/`viridian_city` did not load either. This has happened since the port's first build. The original `.pck` carries the 36 raw PNGs.
- Fix: the 36 `.import` files switch to `importer="keep"` ("Keep File (exported as is)"). The `.pck` carries masks byte-for-byte identical to the original's. No game script changes, and there is no `--no-cut=` key, because the change is to the package content.
- `DbgV6.VERSION` = v15b.
- Mac: the `missing path mask` warnings in the overworld went from 3 to 0 (the original also gives 0); decode of 36/36; frame capture in Pallet Town with the path the same as the original's. Nothing was verified on the console, and the cost of the path overlay that came back was not measured.

## v16 (building fade, move buttons on change, focus, threaded companion, unload log)

Base v15b. `tools/apply_v16.py`, `tools/rebuild_v16_tree.sh`, `tools/build_v16_pck.sh`; diagnosis, lines, risks and how to turn off in `docs/OPT-V16.md`. Only the `.pck` changes (`dist/v16-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 685 244 bytes, sha256 `40e70bd8852e75a1f83c4cb4e86430daa6f9d28d248c11ee0a44195fb2904681`); the `.nro` is v9's.

- `cut_fade_lite`: `camera_rig._fade_buildings` computes axes, viewport, fov and battle state once per call, with no per-node allocation. Same result as `_fade_target` (0 divergences on the Mac).
- `cut_move_btn_dirty`: the battle HUD move buttons only redraw when the signature of what `_draw` reads changes, while an animation runs, or every 30 frames.
- `cut_focus_lite`: `player._update_npc_focus` reads position and direction once per call.
- `cut_companion_preload`: the uncached companion script is loaded on a thread (`AsyncAssets`) before the spawn.
- `cut_unload_reap` (opt-in, off): frees the old scene in 6 ms batches per frame with the screen black. The `[DBG6] unload_free` log (always on) measures the overworld unload to investigate the 13.7 s freeze after a defeat.
- Turn off: `--no-cut=<chave>` or `data/no_<chave>`; turn the opt-in on: `--cut=cut_unload_reap`.
- `DbgV6.VERSION` = v16.
- Mac: `_fade_buildings` about −37 % to −40 %; MoveButton redraws 960 → 64 in 240 frames, with no visual difference above noise; headless `.pck` without `SCRIPT ERROR` and without `missing path mask`; dirt path visible. Nothing was measured on the console.

## v17 (entering interiors without double model loading, room models on a thread, unload measured in two parts)

Base v16. `tools/apply_v17.py`, `tools/rebuild_v17_tree.sh`, `tools/build_v17_pck.sh`; diagnosis, lines, risks and how to turn off in `docs/OPT-V17.md`. Only the `.pck` changes (`dist/v17-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 690 220 bytes, sha256 `b8952f2c2487718cb825da69e16da30bb2f8d0309da47a878fea489231e21a64`); the `.nro` is v9's.

- `cut_room_props`: `prop_model._footprint_offset` no longer loads the `.glb` twice or instantiates a probe; the box comes from the transforms of the meshes stored by path. Bit-for-bit identical result (208 scenes on the Mac).
- `cut_room_preload`: the `.glb` files of the room's `prop_model` nodes are loaded on a thread during preparation (loading screen) and handed to the `Props` cache.
- `cut_unload_split`: the old scene leaves the tree and is freed in two measured steps (`[DBG7] unload_split`), to locate on the console the 8.5 s of the unload.
- `cut_dirt_cache`: `PathMask.dirt_paths` stored per zone and reused when the inputs are equal.
- `cut_early_load` (opt-in, off): requests the next scene's load before freeing the old one. On the Mac it makes the release slower.
- Always-on logs: `[DBG7] go_to` (time and pipeline compilation counters per step), `[DBG7] ensure_room`, `[DBG7] room_preload`.
- Turn off: `--no-cut=<chave>` or `data/no_<chave>`; turn the opt-in on: `--cut=cut_early_load`.
- `DbgV6.VERSION` = v17.
- Mac, entering the Viridian Center with a window and a cold pipeline cache: total 1 165–1 219 → 1 100–1 110 ms, worst frame 196–244 → 98–133 ms, `ensure_room` 180–206 → 79–92 ms, mesh pipelines 12 → 6. Back to the map 2 063–2 210 → 1 936–2 016 ms. Nothing was measured on the console.

## v17b (fix for `cut_room_preload`: freeze when entering the Viridian Center)

Base v17. `tools/apply_v17b.py`, `tools/rebuild_v17b_tree.sh`, `tools/build_v17b_pck.sh`; cause, test and the unload analysis in `docs/OPT-V17B.md`. Only the `.pck` changes (`dist/v17b-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 690 460 bytes, sha256 `ddab27661a5ffda999ff6920d96ad82595549b75583b971a10c678cd30a46856`); the `.nro` is v9's.

- Cause: v17 read the default of `base` and `model` with `Script.get_property_default_value`, which only returns a value in an editor binary. In the release template (Switch), the default arrived as `null` and `String(null)` raised a `SCRIPT ERROR` in `_v17_preload_props`, and the remote debugger paused the game.
- Fix: the defaults come from an instance of the script, created once per call and freed right after, and the conversions use `str()`.
- `DbgV6.VERSION` = v17b.
- Mac, release binary 4.7.1, entering the Viridian Center by the same path as on the console: `room_preload modelos` 2 → 5, without `SCRIPT ERROR`. In the sweep of the 208 interior scenes with `prop_model`, the scenes with a model missing from the preload drop from 93 to 0. Nothing was measured on the console.

## v18 (overworld kept alive and hidden inside interiors)

Base v17b. `tools/apply_v18.py`, `tools/rebuild_v18_tree.sh`, `tools/build_v18_pck.sh`; design, measurements and cases in `docs/OPT-V18.md`. Only the `.pck` changes (`dist/v18-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 694 668 bytes, sha256 `6206c14f5212087ac99699f3bf106dbcbc338bca518ca1be01a924eaf0da96c9`); the `.nro` is v9's.

- `cut_keep_overworld` (on by default on the Switch): when entering an interior, the overworld leaves the tree paused and hidden, without being freed, and comes back whole when leaving to the overworld. Turn off with `--no-cut=cut_keep_overworld` or `data/no_cut_keep_overworld`.
- The stored overworld is freed when going to another scene that is not an interior, in `go_to_at` to the overworld, and when the game flags changed in the interior.
- Adjustments for leaving the tree: autoload signals disconnected and reconnected, grass covers and stuck pet preserved, `Props.faders_near` only with nodes in the tree.
- `DbgV6.VERSION` = v18; `[DBG8] keep_overworld` lines.
- Mac, release binary: exiting the Viridian Center 1 804–3 593 → 1 201–1 217 ms and entering 1 187–1 284 → 743–759 ms on warm laps. Memory in the Center (editor): static 288.8 → 470.6 MB. Nothing was measured on the console.

## v18b (14.8 s frame on the first exit from an interior)

Base v18. `tools/apply_v18b.py`, `tools/rebuild_v18b_tree.sh`, `tools/build_v18b_pck.sh`; cause, measurements and what remains to verify in `docs/OPT-V18B.md`. Only the `.pck` changes (`dist/v18b-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 700 556 bytes, sha256 `f30d175243970705d9a1a18d657f8997b8cddf4b1fce1af17cc59d138e9c30f1`); the `.nro` is v9's.

- Probable cause: when leaving the interior, the shaders used only by it die in `free()`. In Godot, freeing a shader waits for its pipeline compilations still in the queue (`PipelineHashMapRD::clear_pipelines`). On the console, the 1st visit to the Viridian Center had 10 compilations requested after the scene appeared, and the 1st exit took `free_ms=13540.7`; the 2nd, `67.2`. The wait itself was not measured on the console.
- `cut_keep_room_mats` (on by default on the Switch): before freeing an interior, keeps its materials (surfaces, overrides, particles, `CanvasItem.material` and `next_pass`), for at most 4 interiors. The shaders do not die, the exit does not wait for compilation and the return does not recompile. Turn off with `--no-cut=cut_keep_room_mats` or `data/no_cut_keep_room_mats`.
- Logs: `[DBG8] free_pipelines desde_chegada` on every interior unload; `dbg8_free` (opt-in, `--cut=dbg8_free` or `data/dbg8_free`) turns on the instrumented unload, with dead resources by type and slow parts.
- `DbgV6.VERSION` = v18b.
- Mac, release binary with the Switch cuts: the 2nd visit to the Center goes from `surface+2 draw+1 spec+2` to 0 compilations, and the Pallet house from `surface+2 draw+1 spec+1` on every visit to 0 from the 2nd on. Laps, interior to interior, defeat and save/continue without `SCRIPT ERROR`. Extra memory (editor): about 1 to 2.4 MB static, no video increase. Nothing was measured on the console.

## v19 (port and optimizations carried over to game 0.9.0)

Base: the `.pck` of game 0.9.0 recovered with GDRE v2.7.4, plus the v1..v18b chain. `tools/rebuild_v19_tree.sh`, `tools/build_v19_pck.sh`, `tools/apply_v19_base.py`, `tools/adapt_v19.py`, `tools/apply_<passo>_v19.py` and `tools/apply_v19.py`. 0.6.2/0.9.0 comparison, patch table, measurements and what remains to verify in `docs/OPT-V19.md`. Only the `.pck` changes (`dist/v19-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 766 185 536 bytes, sha256 `ff69409ccc05cc8ceb818f47385bf947f4f7132d82162350ec60ff1d9e28a350`). The `.nro` is v9's; the one in `dist/debug-nro3` also reads this format (engine 4.7.2).

- Chain: 18 steps applied unchanged, 5 adapted (v61: 18 loads wrapped instead of 17; v9 and v12: `_p8_*` numbers renumbered; v15b: `keep` `.import` created for the 35 masks that 0.9.0 ships without `.import`; v16: `_fl_target` follows the new `_fade_target`), 0 dropped. Cuts, defaults, controls, glyphs and stubs the same as v18b.
- `save_transfer_flow` (IMPORT / EXPORT, new in 0.9.0): on the Switch it shows a message and returns to the menu, because it depends on a native file dialog and the Downloads folder.
- `DbgV6.VERSION` = v19.
- Mac, 0.9.0 release binary 4.7.1 with the Switch cuts: laps to the Viridian Center and the Pallet house, defeat, save/continue, three new areas, a wild battle and the 0.6.2a route save continued, without `SCRIPT ERROR`. Times within about 10 % of v18b. Nothing was measured on the console.

## v20 (map FPS and long opening frames in game 0.9.0)

Base: the v19 tree plus `tools/apply_v20.py`. `tools/rebuild_v20_tree.sh` and `tools/build_v20_pck.sh`. Diagnosis of the v19 round on the console, measurements and what remains to verify in `docs/OPT-V20.md`. Only the `.pck` changes (`dist/v20-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 766 190 648 bytes, sha256 `113947c9c44580b8282feeda09ea2d534e4c6777d7cc3083f28fff6bb19790b9`). The `.nro` is v9's.

- The two frames of about 10 s in v19's first session are shader compilation in the prewarm zoo (`rock_top`, new, and `prop_stylize`, changed), with the shader cache still from 0.6.2. The second session should return to the earlier time; v20 does not change shaders.
- The per-creature cost is the same as v18. v19's higher average comes from more time on the map in that round.
- 0.9.0's `gdscript/always_track_call_stacks=true` is stored under the wrong key and the engine reads `false`. Nothing to change.
- `cut_cm_once0`: the second physics tick of the same render frame also skips tier 0 creatures.
- `cut_log_lazy`: the input lines go to the SD log without their own `flush`.
- `cut_wild_mark_tex`: the wild creatures' balloon texture is read from the `.pck` once per effect.
- `[DBG9]` (key `dbg9`): frames over 400 ms with compiled pipelines, a summary every 30 s, slow zoo shaders and cache state.
- All turn off with `--no-cut=<chave>` or `data/no_<chave>`. `DbgV6.VERSION` = v20.

## Release `.nro` and the `[SWCLK]` line

Base: the same tree as `debug-nro3` (bavvtm, Godot 4.7.2-stable, same overlay with networking, `--perf-log` and `args.txt`). Details in `docs/RELEASE-NRO.md`.

- `template_release` (`-O3`, no `DEBUG_ENABLED`, no remote debug or profiler) in `dist/release-nro/`, and `debug-nro4` (`debug-nro3` with the new line) for comparison.
- `[SWCLK]`, in both templates: CPU, GPU and memory clocks, docked or handheld mode and `perf_mode`, at boot, every 10 s and on exit.
- On the console, game 0.9.0 with the v20 `.pck`: map about 21 fps (46 ms) on release versus about 13 fps (76 ms) on debug; second-session boot 30.8 s versus 37.8 s; interior on release with entry of 1.6 to 2.7 s and exit of 1.75 to 2.0 s. The 10 s v19 prewarm frames do not repeat in the second session.
- Pending: CPU at 1785 MHz through sys-clk (the clock has not been applied yet), battle entry frames, standalone NSP, Switch button glyphs and license.
