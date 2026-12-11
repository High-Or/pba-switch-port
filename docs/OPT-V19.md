# OPT-V19: port and optimizations carried from game 0.6.2 to 0.9.0

Base: game 0.9.0 (Mac `.pck`, 643 413 260 bytes, sha256 `4f3e5bdee7be7cf5be67af79db3314a1ae765c828182aadb84a551b3a46ad807`) with the v1..v18b chain reapplied and `tools/apply_v19.py`.
Scripts: `tools/rebuild_v19_tree.sh`, `tools/build_v19_pck.sh`, `tools/apply_v19_base.py`, `tools/adapt_v19.py`, `tools/apply_<step>_v19.py`, `tools/apply_v19.py`. Tree: `work/port-v19-mobile`.
Output: `dist/v19-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 766 185 536 bytes, sha256 `ff69409ccc05cc8ceb818f47385bf947f4f7132d82162350ec60ff1d9e28a350`.
Status: **pending test on the console.** Validated only on the Mac, with the 4.7.1 release binary of game 0.9.0.

## 1. Recovery and format

- [FACT] The 0.9.0 `.pck` is GDPC format 4, engine 4.7.1, 24 733 entries. The bytecode is from revision 4.5.0-stable (`ebc36a7`), the same as 0.6.2.
- [FACT] Recovery used GDRE Tools v2.7.4, the same version as `docs/PLAN.md` (sha256 checked): 583 scripts decompiled with no failure. 11 929 imported files were converted; 3 conversions failed (`prize-wheel.glb`, as in 0.6.2) and 690 were lossy.
- [FACT] The `.pck` exported by the 4.7.2 editor has the header `GDPC (4, 4, 7, 2)`, the same as v18b. The `.nro` in `dist/debug-nro3` declares `v4.7.2.stable.custom_build`, so it reads that format and that bytecode.
- [FACT] `tools/check_pck_imports.py`: 10 795 `.import`, 10 794 resolved. The only unresolved one is `data/patrons.csv`, as in v18b. The 244 VRAM textures ship in `s3tc` and `etc2`, as in v18b.
- [FACT] Size: v18b adds 124 MB to the original 0.6.2 `.pck` and v19 adds 123 MB to 0.9.0 (the ETC2 variants and the chain's files).

## 2. What changed from 0.6.2 to 0.9.0

Comparison of the recovered trees (`work/recovered-scripts` and `work/recovered-090-scripts`, `work/port-v18b-mobile` and `work/recovered-090`).

- Scripts: 30 new, 0 removed, 94 changed. The largest changes are in `game.gd`, `battle.gd`, `story.gd`, `progression.gd`, `battle_hud.gd`, `combatant.gd` and `world_builder.gd`.
- New scripts: `abilities`, `pickup`, `slots`, `story/mewtwo_*`, `name_rater`, `finale_arena`, `ui/ball_qte`, `boss_bar`, `move_wheel`, `nickname_flow`, `quick_slot_popup`, `front/save_transfer_flow`, `world/articuno_mist`, `moltres_flames`, `water_current`, `spin_floor`, `lift_*`, `gym_gate`, `zoo_pen`, and duckpanel's `error_logger`/`errors`.
- Other files: 1 184 new (202 `.tscn`, 182 `.png`, 100 `.glb`, 26 `.json`, 5 shaders), 8 removed and 520 changed. The removed ones include Seafoam East/Lake/West, `SSAnneDeck`, `encounters/seafoam.json` and `export_presets.cfg`.
- New areas: Celadon and Saffron blocks, Cerulean Cave, Seafoam 1F–B4F and Nest, Route 18 interiors, Rocket Hideout B3F/B4F and elevator, Vermilion and Cinnabar houses, Moltres's volcano, lookouts on routes 11, 12, 15, 16 and 18.
- `project.godot`: version 0.9.0, the same addons (beckett, duckpanel, discord-rpc-gd, webrtc_native), Jolt. No new native addon, so no new stub. `[debug] gdscript/always_track_call_stacks=true` was added; see section 6.
- Network: the `HTTPRequest` users (`analytics`, `league_net`, `battle_tower`, `daily_tower`, `daily_upload`, `gift_server`, `net`) already existed in 0.6.2. The rule in `docs/CHANGES.md` (HTTPS stays) applies the same way. `analytics.gd` checks `duckpanel == null` before each use, so it works without the addon, which `apply_changes.py` removes.
- Save: `save_compat.gd` keeps `MIN_VERSION = 0.4.0`. 0.9.0 only adds `export_text`, `validate_import` and `import_text`. The route save (`work/save-rota/save.json`, `game_version` 0.6.2a) passes `validate_import` and continues in the game (section 5).
- Path masks: the 0.9.0 `.pck` already ships `data/masks` as raw PNG with no `.import` (35 PNG: cinnabar and fuchsia leave, route_19 comes in).

## 3. v1..v18b chain reapplied

Each step uses `tools/apply_<step>_v19.py` if it exists, otherwise the original script unchanged. `tools/adapt_v19.py` runs the original script with exact substitutions (each one must appear once) and renumbers the `_p8_<process|physics>_<sid>` from the tree's `data/prof_v8_names.json` list (282 scripts in 0.6.2, 297 in 0.9.0).

| Step | Result | What changed |
| --- | --- | --- |
| base (`apply_v19_base.py`) | new | Deletes the GDRE artifacts (`.autoconverted`, `.assets`, `gdre_export.log`) and writes v1's "Switch pack" `export_presets.cfg`. 0.9.0 does not ship that file |
| changes (v1), v2, v3, v4, v5, v6 | clean | v2 again finds exactly 244 VRAM textures |
| v61 | adapted | `battle.gd` has one more `load("res://scripts/trainers.gd").get_def(tid)`: 18 wrapped loads instead of 17 |
| v7, v7b, v8 | clean | The ground-hole cache is generated after v8 (588 entries; 592 in 0.6.2) |
| v9 | adapted | Only the `_p8_*` numbers: `wild_nameplate` 235→243, `wind_streaks` 280→295, `creature_manager` 6→7 |
| v10, v11 | clean | |
| v12 | adapted | Only the `_p8_*` number of `spawn_zone`: 24→25 |
| v13, v14, v15 | clean | |
| v15b | adapted | No `.import` in `data/masks`: creates a `keep` `.import` for each of the 35 PNG instead of swapping 36 `texture` importers |
| v16 | adapted | `_fl_target` (copy of `CameraRig._fade_target`) follows the two 0.9.0 changes: tall buildings more transparent (`tall_building_fade`) and everything transparent in the camera gap with the battle clearing reserved (`_holding_clearing()`, read once per call) |
| v17, v17b, v18, v18b | clean | `transitions.go_to` keeps the new `Story.arrival_check("door_exit")` |
| v19 (`apply_v19.py`) | new | IMPORT / EXPORT guard on the Switch and `VERSION` v19 (section 4) |

Summary: 18 clean, 5 adapted (v61, v9, v12, v15b, v16), 0 dropped. All cuts still work with `--no-cut=<key>` and `data/no_<key>`, with the v18b defaults (`cut_unload_reap` stays off). The Switch controls, the glyphs and the stubs (Discord, WebRTC, Cable Club) come from the chain unchanged.

## 4. 0.9.0-specific adjustments (`apply_v19.py`)

- IMPORT / EXPORT (`scripts/front/save_transfer_flow.gd`, a new item in the title menu) opens a native `FileDialog` in `ACCESS_FILESYSTEM` on the Downloads folder. The Switch has no native dialog and no Downloads folder, and the internal `FileDialog` asks for the file name through the keyboard. On the Switch, the flow shows "Import and export are not available on this console." and returns to the menu. Nothing changes on other platforms.
- `dbg_v6.gd`: `VERSION` v19.

## 5. Validation on the Mac (release)

4.7.1 release binary of game 0.9.0 next to the measurement `.pck` (`work/meas-v19/rel19`), Metal, with the Switch cuts on as in the v18b rounds (`--cut=cut_room_props,cut_room_preload,cut_unload_split,cut_dirt_cache,cut_keep_overworld,cut_keep_room_mats`). Harness `work/meas-v19/mac_v19.gd` (copy of v18b's with the `area`, `battle` and `rota` modes), only in the measurement copy. Rounds in `work/meas-v19/runall19.sh`, one round per mode.

- [FACT] `check_scripts` on the project: 515 scripts, 4 failures (`ball_lab`, `move_feel_lab`, `move_lab`, `demo_end_card`), the same 4 as v18b (labs that `preload` tests not shipped with the game).
- [FACT] 0 `SCRIPT ERROR` in all rounds: cycle, whiteout, save, area, battle, rota.

| Stretch (ms, `go_to`) | v18b lap 0 / 1 / 2 | v19 lap 0 / 1 / 2 |
| --- | --- | --- |
| Entering the Viridian Pokémon Center | 795 / 663 / 665 | 789 / 631 / 646 |
| Leaving the Center | 726 / 1 114 / 1 096 | 684 / 1 138 / 1 152 |
| Entering the Pallet house | 723 / 652 / 653 | 726 / 653 / 651 |
| Leaving the house | 1 378 / 1 289 / 1 279 | 1 532 / 1 117 / 1 115 |

| Stretch (ms) | v18b | v19 |
| --- | --- | --- |
| Loss (whiteout) to the Center | 2 656 | 2 633 |
| Exit after the loss | 719 | 683 |
| Continue (`SaveGame.restore`) | 712 | 723 |
| Exit after continuing | 1 342 | 1 451 |

- New areas (`--mode=area`): Cerulean Cave, entry 2 888 and exit 4 167 (worst frame 794 ms on entry). Seafoam 1F, entry 1 608 and exit 1 180. Celadon blocks, entry 781 and exit 2 191. All reach the right scene, with no error. No v18b baseline (the areas do not exist in 0.6.2).
- Wild battle (`--mode=battle`, Rattata near the Center): 5 135 ms from the request to the end of the intro, 600 combat frames and then a run away (`end_battle("fled")`). Average 9.3 ms per frame, worst frame 907 ms. No v18b baseline.
- Route (`--mode=rota`): the 0.6.2a route save passes `validate_import`, is imported into slot 3 and continues on Route 1 in 2 452 ms. Then the player stays still for 1 800 frames and enters a wild battle (Spearow, intro in 4 186 ms, worst frame 575 ms), running away at the end.
- [FACT] RSS at the start of the cycle: 508 MB on v19 against 993 MB on v18b (616 against 1 192 MB on lap 2). [HYPOTHESIS] The 0.9.0 release binary is a different 4.7.1 build (`cmp` differs, the size is the same) and may measure or allocate differently. Not investigated; the console number is the one that counts.

Differences up to about 10 % are within what a single round shows (see "Limits" in `docs/ROTA-MEDICAO.md`). There is no large regression in the measured stretches.

To run the release binary outside the `.app`, `com.apple.quarantine` had to be removed from the copy in `work/meas-v19/rel19` (without that the system kills the process at launch). The dmg was not changed.

## 6. Not done or not verified

- Nothing was run on the console. Pending: boot, measurement route, Viridian Pokémon Center, battle, save, one new area and memory inside the interior with `cut_keep_overworld`.
- The `.pck` is 766 MB, against 594 MB for v18b. Memory on the console with the new content was not measured.
- `gdscript/always_track_call_stacks=true` (new in 0.9.0) may cost CPU in release. It was neither measured nor changed; it is a candidate for an A/B measurement on the console.
- The battle on the Mac runs away after 600 frames, not "first move to the end" as in `docs/ROTA-MEDICAO.md`. The harness sends no controller input.
- The ground-hole cache generator prints 3 `SCRIPT ERROR` (null autoloads in `-s` mode). The cache comes out signed with 588 entries, and the rounds show no `SCRIPT ERROR`.
- IMPORT / EXPORT was blocked on the Switch, not tested there.
