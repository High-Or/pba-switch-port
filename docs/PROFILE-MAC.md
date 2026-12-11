# Mac profile of the Overworld scene (Pallet Town)

Goal: find what in the `overworld.tscn` scene is expensive or suspected of hanging the Switch GPU (NVK/GM20B), where v3-diag fell with `VK_ERROR_DEVICE_LOST` about 36 s after building the scene (last tick: fps=1, nodes=2423, tex 140 MB, vram 217 MB, draws=39).

## 0. Warning: what these numbers prove and do not prove

The numbers below come from an Apple M4 (tile-based, Metal/MoltenVK). They **do not prove** anything about the NVK hang on the GM20B. They serve two purposes: to see where the scene spends GPU in relative terms, and to list shader/render constructs that an immature driver may handle badly. An item that is cheap on the Mac may be what hangs the Switch, and an item that is expensive on the Mac may be harmless there.

## 1. Method

- Project: `work/port-prof` (clone of `work/port-v3` + `MacProf` autoload, script in `tools/mac_prof.gd`). `port-v3` was not changed. No new `.pck`, no template build, no SD, no commit.
- Isolated user data: `HOME` pointed at a scratch folder, `settings.cfg` with `quality=0` and `resolution=1` (the owner's saves were not touched).
- Scene: `Transitions.go_to("res://scenes/world/overworld.tscn", "start")`, 240 frames of wait, 1280×720 window, MSAA 0, scale3d 1.0.
- Measurement: `RenderingServer.viewport_get_measured_render_time_cpu/gpu` summed over the root viewport and the minimap SubViewport, average of 90 frames after 25 of warm-up.
- Bisection: for each group, baseline before, group off, baseline after (ABA). Gain = average of the two baselines minus the group. 3 rounds per group. This cancels the GPU clock drift (the baseline alone varied from 6.3 to 4.4 ms in the unpaired round, which is why that round was discarded).
- Configurations run:
  - Mobile + Metal: `gpu=0.00` everywhere (Metal does not deliver timestamps through this path). Only the draw/prim counts were usable.
  - Forward+ + Vulkan (MoltenVK), the same renderer as the Switch: valid GPU time. **All times below come from here.**
- Logs (scratch folder): `prof-mobile.log`, `prof-fplus-vk.log` (unpaired, discarded), `prof-fplus-aba.log` (used).

## 2. [FACT] Scene inventory (quality 0)

| Item | Value |
|---|---|
| Nodes | 12 161 (12 171 with autoloads); MeshInstance3D 3 023, MultiMeshInstance3D 1 771, StaticBody3D 1 680, CollisionShape3D 2 679, Sprite3D 133, Label3D 120, CanvasLayer 113 |
| Mesh triangles (estimated) | ~160 000 |
| MultiMesh | 1 771 nodes, 52 096 instances |
| Lights | 1 DirectionalLight3D (Sun, shadow off at quality 0), 23 OmniLight3D without shadow (range 4,8) |
| ReflectionProbe / VoxelGI / LightmapGI | 0 |
| GPUParticles3D | 6 (Drops 300, Splashes 60, Fireflies 140 and three of 10; only the three of 10 were emitting) |
| SubViewports | 1: minimap 256×256, `update_mode=4` (always), own world. **There is no water mirror SubViewport.** The "reflection" is a mesh with `water_reflection.gdshader` (6 surfaces) reading `hint_depth_texture` |
| Environment | procedural sky (bg=2, ambient from the sky), fog on, SSAO/SSIL/SSR/glow/volumetric fog off, tonemap 2 |
| Dynamic SSR | `water_reflections.gd:73` only turns SSR on if `Settings.is_high()` and Forward+. With quality 0 applied (proven on the console), it stays off |
| Draws/frame on the Mac (Forward+) | ~315 to 340, ~38 000 to 44 000 primitives, ~730 objects. On the Switch screen the last tick recorded draws=39 |

Shaders by number of surfaces: `hgss_foliage` 1 941, `prop_stylize` 575, `rock_foam` 180, `tree_card_transparent` 114, `pallet_lamp` 23, `cliff_earth` 10, `ground` 9, `paving` 9, `water_reflection` 6, `path_organic` 3, `water` 3, `garden_water` 2, `cloud_shadow` 1. No shader uses compute; the custom ones are spatial/canvas.

Shader constructs worth noting (code reading, not measurement):
- `water.gdshader`: `for` loops of 128 and 32 iterations per fragment over uniform arrays, plus `discard`.
- `water_reflection.gdshader`: `hint_depth_texture`, `depth_test_disabled`, several `discard`, a `bridge_count` loop (dynamic).
- `path_organic.gdshader`: three loops of 8, `discard`.
- `ground.gdshader`: a 3×3 neighborhood loop per fragment (1600×1600 plane).
- `post_fx`: a full-screen canvas shader reading the screen texture.

## 3. [FACT] GPU bisection on the Mac (Forward+, M4, quality 0, 1280×720)

Total GPU at baseline: ~4.3 to 4.9 ms per frame. "Gain" = ms of GPU saved when the group is turned off (positive = the group costs that much). Range = minimum and maximum of the 3 rounds.

| Group turned off | GPU gain (ms) | Range | Fewer draws |
|---|---|---|---|
| All 3D geometry | +1,70 | +1,67 to +1,72 | ~248 |
| scale3d 0,5 (a quarter of the pixels) | +1,31 | +1,21 to +1,42 | 0 |
| MultiMesh (all) | +0,48 | +0,44 to +0,52 | ~116 |
| path_organic | +0,38 | +0,08 to +0,84 | ~0 |
| ground (1600² plane) | +0,34 | +0,28 to +0,43 | 0 |
| Canvas layers (HUD + PostFX) | +0,31 | +0,28 to +0,36 | ~52 |
| sky without radiance (sky becomes a color) | +0,25 | +0,20 to +0,31 | 0 |
| cloud_shadow | +0,20 | +0,19 to +0,23 | 0 |
| Particles | +0,05 | -0,07 to +0,22 | 0 |
| water.gdshader (3 surfaces) | -0,02 | -0,08 to +0,04 | 0 |
| water_reflection (6 surfaces) | -0,04 | -0,05 to -0,03 | 0 |
| Shadows (Sun) | +0,06 | -0,01 to +0,13 | 0 |
| Environment effects | +0,04 | -0,08 to +0,11 | 0 |

Reading:
- [FACT] The scene is cheap on the Apple M4: ~4.7 ms of GPU at 720p. No single group dominates; 3D geometry as a whole is ~36 %.
- [FACT] Cutting pixels by 4× saves only ~1.3 ms. Much of the cost is per vertex/draw, not per pixel.
- [FACT] Water (`water`, `water_reflection`) measures ~0 ms **with this camera**. The starting point ("start") may have no water in frame, so this does not measure the cost of water when visible. Limitation: I did not bisect with the camera facing the water.
- [FACT] Shadows and Environment effects measure ~0 because quality 0 already turned them off before the measurement. There is no gain to take from them in the configuration tested on the console.
- The canvas cost (+0.31 ms) includes full-screen PostFX; the sky cost (+0.25 ms) is small on the Mac.

## 4. Suspects for the NVK hang (ordered by chance of hanging an immature driver)

This table mixes measured cost (Mac) and hypothesis (Switch). The "chance" column is a **HYPOTHESIS** based on code reading and on the log pattern (few draws, extremely slow frames, then device lost); nothing here was tested on the console.

| # | Suspect | Cost on the Mac | Chance of hanging NVK [HYPOTHESIS] | Why |
|---|---|---|---|---|
| 1 | `water.gdshader`: loops of 128 and 32 iterations per fragment over uniform arrays + `discard` | ~0 ms (out of frame) | High | A long, dynamic per-pixel loop on a GM20B with a new driver can exceed the job time and cause a timeout/device lost. Water drawing happens late in the world build, close to the moment of the crash |
| 2 | `water_reflection.gdshader`: depth texture + `depth_test_disabled` + dynamic `bridge_count` loop + discards, 6 surfaces | ~0 ms | High | Reads the depth of the same pass it draws in; the combination of a depth read with the test off is a rarely exercised path |
| 3 | Procedural sky: sky radiance/ambient (compute on Forward+; on the Mac the cost is +0.25 ms) | +0,25 ms | Medium to high | On the Switch the renderer is Forward+. Sky radiance runs as a compute pass the first time and on every change. Compute on NVK/GM20B is the least mature path; it coincides with a frozen frame right after the world is built |
| 4 | `post_fx` (full-screen canvas reading the screen texture) | +0,31 ms (with HUD) | Medium | Screen copy and read in the same frame; already exercised by many games, but together with items 1 to 3 it adds pressure |
| 5 | 52 096 MultiMesh instances in 1 771 nodes + `hgss_foliage` on 1 941 surfaces (`cull_disabled`, overdraw) | +0,48 ms | Medium | Many buffers and many descriptors; on the Switch the draw count was low (39), so the problem does not seem to be the number of draws |
| 6 | 1600×1600 ground plane with a 3×3 loop per fragment (`ground.gdshader`) | +0,34 ms | Low to medium | Fills the whole screen; small fixed loop |
| 7 | `path_organic.gdshader` (3 loops of 8, discard) | +0,38 ms (varies 0,08 to 0,84) | Low to medium | Short fixed loops |
| 8 | Minimap: 256×256 SubViewport with its own world, `update_mode=4` | not isolated | Low to medium | A second world render in the same frame; small cost, but it doubles the render pressure |
| 9 | Sun shadows | ~0 (already off) | Low | Off at quality 0 |
| 10 | Memory (140 MB tex, 217 MB vram) | n/a | Low | Small; does not support memory exhaustion |

Already ruled out by earlier evidence (do not repeat): quality not applied (the cfg was read and applied on the console), SSR/SSAO/glow (off at quality 0), memory exhaustion.

## 5. Recommended minimal experiment for the console

A single bisection test with one degree of freedom at a time, using the existing v3-diag (which already logs a tick every 5 s with flush). Two options, from cheapest to most expensive:

1. **Without building a new `.pck`, using only what v3-diag already has:**
   - Run test B already documented in `docs/DEBUG-DEVICE-LOST.md` (file `no_prewarm` in the `data/` folder). This separates "the prewarm holds shaders and scenes in memory" from "the scene itself hangs".
   - If nothing changes, pass `--rendering-method mobile` through `args.txt` (the Switch uses Forward+; on mobile, sky radiance is raster, not compute). If the hang goes away on mobile, suspect 3 (sky/radiance compute) becomes almost certain. This is the highest-value change and does not need a new `.pck`, only an `args.txt` file on the SD placed by the owner. [HYPOTHESIS to confirm] I did not verify that the Switch template accepts `--rendering-method mobile` through `args.txt`, nor that sky radiance is raster on mobile; if the template refuses, the `logs.txt` log will show the error.
2. **If a v4-diag `.pck` is needed (requires the owner's authorization, not built now):** add a file flag (`data/no_water`, `data/no_sky_radiance`, `data/no_postfx`) read by an autoload, which hides the `water.gdshader`/`water_reflection.gdshader` surfaces, replaces the sky with a solid color, or turns off the `PostFX` layer. Run one test per flag, in order 1 → 2 → 3 → 4 of the table above, each with the `dbg_v3.log` log on. The first one that removes the device lost identifies the culprit; if none does, the hang is elsewhere (for example, in the minimap or in the MultiMesh volume).

Reading criterion in any test: a device lost before ~60 s after `scene enter name=Overworld` is still the same bug; a tick with fps above 1 after 60 s means the item turned off was the trigger.

## 6. What was left out

- GPU measurement with the camera facing the water, the minimap alone and each individual `hgss_foliage` cascade/shader.
- Any NVK number. Mac times do not transfer.
- Mobile + Metal does not deliver GPU time; use Forward+ through Vulkan to compare.
