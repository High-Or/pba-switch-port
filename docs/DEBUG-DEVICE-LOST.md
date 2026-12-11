# Diagnosis: Vulkan device lost at ~304 s on v2 (phase 7, 2026-12-01)

Evidence (read only): `work/evidence-2026-12-01-v2/{logs.txt,crash.log}`. No new build, nothing written to the SD, nothing tested by me on the console.

**[FACT]** was verified in a file, source or disassembly. **[HYPOTHESIS]** is an inference with a minimal experiment.

## 1. Summary

| # | Finding | Status |
|---|--------|--------|
| 1 | The crash is a deliberate Godot abort after `vkQueueSubmit` returns `VK_ERROR_DEVICE_LOST`. It is not a pointer bug or an invalid instruction. | FACT |
| 2 | The Switch does not report the `mobile` feature; the game starts in **High** quality (SSAO, SSIL, SSR, volumetric fog, glow, MSAA 2x, resolution up to 1080p) in Forward+ on NVK/GM20B. | FACT (code); effect on the hang: HYPOTHESIS |
| 3 | The device lost comes from a GPU hang. What caused it is not proven. | HYPOTHESIS (ranked in section 4) |
| 4 | `missing path mask` (220 s) is a recovery regression: the original `.pck` had the 36 raw mask PNGs; the v1/v2 one only has `.import`/`.ctex`. It does not cause the device lost. | FACT |
| 5 | Prewarm of 144,7 s = 33 s of shader zoo + 70 s loading 6 scenes; the 36 s before that are autoload script compilation. | FACT (times); cause of each stretch: HYPOTHESIS |
| 6 | 8 525 lossless textures add up to ~2,7 GB in RGBA8 if all were loaded; only a subset is loaded at a time, and what the scene uses was not measured. | FACT (sizes); real use: HYPOTHESIS |

## 2. Symbolized crash

### 2.1 Binary [FACT]
`/work/bav/build/godot/bin/godot.switch.template_release.arm64`: build-id `1a52fb27f27764791a26c99d2955753def08ccfb`, equal to the Module Id in `crash.log`. It is the same ELF as phase 5, stripped; `addr2line` does not resolve. Symbolized by disassembly and from the source in `/work/bav/build/godot`.

### 2.2 PC `+0xead15c` [FACT]
- Opcode `d4207d00` = `brk #0x3e8`, Godot's `GENERATE_TRAP()`.
- Right before: `mov w2,#3268` (line), two error-print calls and the `brk`. This is `CRASH_NOW_MSG` in `drivers/vulkan/rendering_device_driver_vulkan.cpp:3268`, inside `RenderingDeviceDriverVulkan::command_queue_execute_and_present`:

```cpp
err = vkQueueSubmit(device_queue.queue, 1, &submit_info, vk_fence);
if (err == VK_ERROR_DEVICE_LOST) {
    print_lost_device_info();
    CRASH_NOW_MSG("Vulkan device was lost. ...");   // line 3268
}
```

- This matches the last line of the log (`command_queue_execute_and_present`, 304.236 s). Answer to question 1: **it is an abort after device lost**, not another error.

### 2.3 Stack [FACT, partial]
- `+0x22df140` (frame 0): right after a `blr` through a vtable (+448), that is, a virtual call into the Vulkan driver (`command_queue_execute_and_present`), made by the `RenderingDevice` end-of-frame code. Frames `+0x22dfde0`, `+0x22e0670` and `+0x2357400` chain neighboring functions of the same module (loops over the frames array, a 440 B struct); `+0x24614e0` calls two virtual methods in sequence (vtable +112 and +128) and is consistent with the render server's draw loop.
- The exact names of these frames were not extracted (no symbols). The conclusion of item 2.2 does not depend on them.

### 2.4 The earlier error [FACT]
`Couldn't wait for Vulkan fence (VkResult error -4)` at 304.069 s comes from `fence_wait` (`vkWaitForFences` with an infinite timeout, line 3055). `-4` is `VK_ERROR_DEVICE_LOST`. `VK_EXT_device_fault not available` (304.2 s): NVK does not offer the extension, so there is no GPU fault/address information. The GPU hung (or was reset by the kernel/driver) and the engine waited for it indefinitely until the driver declared the loss.

## 3. What the scene was doing between 220 and 304 s

### 3.1 Timeline [FACT]
| t (s) | event |
|-------|--------|
| 3,6 | `[DBG] boot … os=Switch s3tc=true etc2=true astc=true bptc=true threads=true processors=3` |
| 39,6 to 41,0 | all autoloads loaded (36 s since boot) |
| 41,9 | prewarm start |
| 74,8 | shader zoo ready (32,9 s) |
| 144,7 | prewarm end (another 69,9 s) |
| 158,6 | `[save]` |
| 181,0 | `[transitions]` |
| 220,7 | `missing path mask res://data/masks/pallet_town_path_0.png` |
| 304,1 | fence -4, device lost, crash |

There is no line between 220.7 and 304.0 s. It is not known what the GPU was running at the moment of the hang; the log records no memory, FPS or active scene.

### 3.2 Active render configuration [FACT, read in `project.godot`, `settings.gd` and in the template]
- Renderer: **Forward+** (log, 1.056 s). The game does not use the Mobile renderer; `Settings` still provides for `gl_compatibility`.
- `OS.has_feature("mobile")` is **false** on the Switch: `platform/switch/os_switch.cpp` does not override `_check_internal_feature_support`, and the core only turns `mobile` on for the Android/iOS platforms. Consequence in `scripts/settings.gd`:
  - `default_quality()` returns 1 (High) (`settings.gd:199`).
  - `render_scale()` returns `min(1, 1080 / lado_menor)`: **1.0 in handheld (720p) and docked (1080p)**, with no resolution reduction and no FSR (`settings.gd:92-109`).
  - High quality turns on: SSAO, SSIL, SSR (96 steps), glow, volumetric fog (`settings.gd:314-325`), shadows for all lights (`:350`), MSAA 2x (`:381`) and a full positional shadow atlas.
  - `project.godot`: directional shadow 2048, `msaa_3d=4x` in the project (`Settings` switches it to 2x after the first frame), DOF bokeh configured.
  - Physics at 60 Hz (the 30 Hz "mobile" table does not apply either).
- `WaterReflections` is an autoload; there are 19 places in `scripts/` that create a `SubViewport` or use `render_target_update_mode` (each one renders the scene again).
- There is no save, so quality and resolution come from the defaults (High, Auto).

### 3.3 Missing mask [FACT]
`PathMask.decode()` (`scripts/world/terrain/path_mask.gd:179`) reads the raw PNG with `FileAccess.get_file_as_bytes("res://data/masks/…png")`. The original `.pck` (`work/src`) had the 36 raw `data/masks/*.png` (0 `.import`). During recovery GDRE created `.import` files for them, and the export only carries the `.ctex` (v2: 36 `.import`, 0 raw PNG). The error is visual (the dirt paths are not drawn) and does not go through the GPU. It is the only raw-file difference between the original and v2 apart from the addons removed on purpose (sweep: 130 missing, 36 masks, the rest addons).

## 4. Device lost hypotheses, ranked

None is proven. The common fact: the GPU hung after ~84 s in the world scene, with a High quality load at full resolution.

**H-A (most likely): excessive per-frame load at High quality, full resolution and Forward+ on GM20B/NVK.** The SSAO/SSIL/SSR/volumetric fog/glow/MSAA/shadows work, plus the reflection SubViewports, exceeds the maximum time of a GPU job, and the driver resets the channel (the equivalent of TDR). Evidence: nothing reduces the load on the Switch (section 3.2). Against: the hang only happened after 84 s, not when entering the scene.
- Minimal experiment, no build: create `settings.cfg` in `sdmc:/switch/PokemonBattleAdvanced/data/` (which is the app's `user://`) with:
  ```
  [options]
  quality=0
  resolution=1
  ```
  (`quality=0` turns off SSAO/SSIL/SSR/glow/fog and MSAA. **Round 2 correction:** with `resolution=1` the scale is `min(1, 720/lado_menor)`, which gives **1.0 in handheld** (full 720p render, no FSR) and 0.667 docked; the 0.75 + FSR only applies with `resolution=0`.) If the game gets past 304 s in the same scene, H-A is confirmed. If it falls at the same point, H-A drops in the ranking. **Result: it fell at 264 s; see section 8.**
- The owner writes to the SD; I wrote nothing.

**H-B: GPU memory/RAM build-up until the driver loses the device.** "Plain" textures (lossless, `compress/mode=0`) take RGBA8 in VRAM: 8 525 files of 189 MB on disk add up to ~2.7 GB (estimated as width×height×4, with mipmaps where present; 43 of them are ≥1024² and 11 are 2048²). The 244 VRAM ones (s3tc and etc2) add up to ~0.23 GB per family, and **only one** variant per texture is loaded (the engine picks the first of `s3tc`, `etc2` the device supports: here `s3tc`). The 594 MB pack does not go into RAM; the file size does not matter, what the scene loads does. Memory is shared (Tegra X1, 4 GB total, part reserved for the system and hbmenu). I would expect `VK_ERROR_OUT_OF_DEVICE_MEMORY` before the device lost, and it does not appear in the log; that is why it ranks below H-A.
- Minimal experiment: the pck can gain a `[DBG]` autoload that prints every 5 s `RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED)`, `RENDERING_INFO_TEXTURE_MEM_USED`, `OS.get_static_memory_usage()` and `Engine.get_frames_per_second()`. It only changes the `.pck`, not the template. That shows whether memory climbs until the hang. It depends on generating a new `.pck`, which I did not do.

**H-C: a specific shader or effect (long loop in fragment/compute) hangs the GPU on NVK.** Candidates from the code: `water_reflection`/`garden_water`/`path_organic` (scenery shaders in `Prewarm.SHADERS`), volumetric fog, SSR and `sun_shaft`. The 33 s prewarm compiled the pipelines without hanging; a hang only during execution in the scene is still possible.
- Minimal experiment (bisection, no build): use the H-A `settings.cfg` and then turn one effect back on at a time. Alternative with a new `.pck`: disable the `WaterReflections` autoload and compare.

**H-D: NVK driver/hardware bug under sustained load (thermal, clock).** `CPU-Boost` is active; GPU clock and temperature are not logged. Not directly testable. Only if none of the above explains it.

Note: the engine waits on the fence with `UINT64_MAX`; if the GPU simply became slow, there would be no error. The `-4` means the driver declared the loss, not that the game became slow.

## 5. Prewarm of 144.7 s

### 5.1 Fact
- 36 s (3.6 → 39.6 s) before the prewarm: compilation of the autoload scripts (the `preload` tree pulls in almost all of the game's scripts); processors=3 (3 A57 cores for homebrew, at 1785 MHz with boost).
- 32.9 s: `_warm_shader_zoo()` (`prewarm.gd:135`): 44 3D shaders + 4 canvas shaders + inline, **one quad and one `await process_frame` per shader**, in a 64×64 SubViewport with the viewport's shadow and MSAA.
- 69.9 s: `_preload_scenes()` loads 6 scenes in sequence (`WARM_SCENES`): `pallet_town_interiors`, `Bedroom`, `PlayerHouse`, `overworld`, `zones/pallet_town`, `zones/route_1`, with `load_threaded_request`.
- `Prewarm.wanted()` only returns false in `headless` mode or in the editor (`prewarm.gd:~103`). There is no command-line argument or flag to skip it.

### 5.2 Hypotheses
- The shader zoo is CPU-bound (SPIR-V and NVK compilation) and should drop on the second boot if the pipeline cache persists (`rendering/shader_compiler/shader_cache` is true by default and `OS_Switch::get_cache_path()` is `<app>/data/cache`). **Test:** open the game a second time and compare `[DBG] prewarm shader zoo done`. If it does not drop, the cache does not persist.
- The 70 s of scenes are SD reads plus texture and mesh decoding/upload (the first world scenes). **Test:** the same second boot; if the reads are in the system's page cache, it drops.
- The 36 s of autoloads have no cache; they only shrink with fewer scripts on the `preload` path.

### 5.3 Skip or limit (proposal, not applied)
- `Prewarm.wanted()` returns false when `OS.get_name() == "Switch"`: the title shows up ~110 s earlier. In exchange, the first time each shader/scene appears causes stutters and the compilation work lands in the middle of the game. Since the device lost appeared in-game, **skipping the prewarm also changes the hang risk**; decide only after H-A.
- Smaller alternative: keep the zoo and skip only `_preload_scenes()` (70 s), keeping `pallet_town` and `overworld` with normal loading on transition.
- There is not enough information to say whether the prewarm helps or hurts stability.

## 6. Proposed changes (not applied; no build)

Suggested order, one variable per round:

1. **No build (file on the SD, done by the owner):** `data/settings.cfg` with `quality=0` and `resolution=1` (section 4, H-A). Expected result: gets past 304 s or falls at the same point.
2. **New `.pck` (without touching the template), a single package with:**
   - `apply_quality`: treat `OS.get_name() == "Switch"` as `mobile` for the default quality (default 0), render scale ≤ 0.75 (540p handheld, 720p docked) and FSR; shadows and MSAA off by default.
   - `export_presets.cfg`/`project.godot`: `anti_aliasing/quality/msaa_3d=0`, `lights_and_shadows/directional_shadow/size=1024`.
   - Masks: remove the 36 `.import` files of `data/masks/*.png` in the copy, so the PNG goes raw into the `.pck` as in the original. Fixes the `missing path mask`.
   - `[DBG]` memory and FPS instrumentation every 5 s (H-B), plus the name of the active scene.
   - `Prewarm.wanted()` only in the following round, after H-A.
3. **Template:** if the Switch must become "mobile" in the engine (`OS.has_feature("mobile")`), that needs a new template build; only with the owner's authorization.

## 7. What was verified and what was not

| Verified | Not verified |
|-----------|----------------|
| ELF and build-id; PC = `CRASH_NOW_MSG` at `rendering_device_driver_vulkan.cpp:3268` after `vkQueueSubmit` = DEVICE_LOST | Exact names of stack frames 1 to 4 |
| Fence `-4` = DEVICE_LOST; no `VK_EXT_device_fault` | What the GPU was running at the moment of the hang |
| Switch does not report `mobile`; High quality, render scale 1,0, Forward+ | Whether the effects load is the cause (H-A) |
| 36 raw mask PNGs in the original, missing in v1/v2 | How much VRAM/RAM the scene actually uses (H-B) |
| Boot, zoo and preload times (log) | Whether the pipeline cache persists between boots |
| Size of the lossless textures and VRAM (estimated from headers) | Any test on a real Switch |

---

# 8. Round 2 (v3cfg): H-A failed, same crash signature (2026-12-01)

Evidence: `work/evidence-2026-12-01-v3cfg/{logs.txt,crash.log}`. Test configuration: `data/settings.cfg` with `[options] quality=0 resolution=1`. Nothing was generated, written to the SD or tested by me.

## 8.1 Identical crash [FACT]
- PC `+0xead15c`, opcode `d4207d00` (`brk #0x3e8`), LR equal to the PC, stack with the same returns `+0x22df140`, `+0x22dfde0`, `+0x22e0670`, `+0x2357400`, `+0x24614e0`. The log ends with fence `-4`, `VK_EXT_device_fault not available` and `Vulkan device was lost` at `rendering_device_driver_vulkan.cpp:3268`. Same immediate cause as section 2: Godot abort after `VK_ERROR_DEVICE_LOST`.
- No memory error line in either log (`grep -c "out of|OUT_OF|vkAllocate|memory"` = 0 in v2 and v3cfg).
- `Program ID 0100152000022000`, `Process Name hbloader` (v3cfg). It is not the Album title (`010000000000100D`). As far as I know, this ID belongs to a commercial game used as a *title override*, which indicates a launch in Application mode (not applet). This is not verified here and does not prove that R was held.

## 8.2 v2 versus v3cfg timeline [FACT, from the logs]
| event | v2 (t in s) | v3cfg (t in s) |
|---|---|---|
| boot `[DBG]` | 3,6 | 3,6 |
| autoloads loaded | 39,6 | 26,7 |
| prewarm start | 41,9 | 28,9 |
| shader zoo ready | 74,8 (32,9 s) | 81,0 (52,1 s) |
| prewarm end | 144,7 (102,8 s) | 159,0 (130,1 s) |
| `[save]` | 158,6 | 161,4 |
| `[transitions] freed 0 …` | 181,0 | 194,7 |
| `missing path mask` | 220,7 | 233,1 |
| device lost | 304,1 | 264,1 |
| transition → mask | 39,7 | 38,4 |
| mask → crash | 83,4 | 31,0 |

Readings the log supports:
- Building the Pallet Town world takes ~39 s in both (transitions → mask error), so the mask error marks the end of the build. The crash comes **after** it, with the scene already assembled, 83 s (v2) and 31 s (v3cfg) later. The interval is not constant: it is not a fixed event (a specific shader on the first frame would have the same delay).
- The shader zoo was **slower** on v3cfg (52 s versus 33 s) and so was the whole prewarm (130 s versus 103 s), despite lower quality and faster autoloads (SD page cache). I have no proven explanation; the zoo difference favors "the pipeline cache does not persist or is not used" (HYPOTHESIS, see 8.5).
- The process lives 304 s and 264 s: the crash does not happen at a fixed absolute time since boot.

## 8.3 Was `settings.cfg` applied? [part FACT, part NOT PROVABLE]
FACT (template and game code):
- `OS_Switch::get_user_data_dir()` returns `get_data_path()` = `<executable directory>/data` (`platform/switch/os_switch.cpp:101-120`), with no project subfolder (the project's `use_custom_user_dir` only belongs to `daily_tower_build`). The executable directory comes from `argv[0]`, and `logs.txt` is written to the same directory (`get_app_dir_from_argv`, `switch_wrap.cpp:97-130`). So `user://settings.cfg` = `sdmc:/switch/PokemonBattleAdvanced/data/settings.cfg`, next to `logs.txt` (the dist has `PokemonBattleAdvanced/PokemonBattleAdvanced.nro`).
- `Settings.load_cfg()` uses `read_path()`: `SharedPaths.for_user_path` only returns a path on Android; on the Switch the path is `user://settings.cfg` (`settings.gd:40,204-222`). It reads `[options] quality` and `resolution` with `clampi` (`settings.gd:252-253`). Quality 0 = "Low", resolution 1 = "720p".
- `Settings` calls `apply_quality.call_deferred()` in `_ready`, which applies scale, MSAA and shadow atlas and walks the `WorldEnvironment` nodes.
- Real effect of the pair `quality=0 resolution=1`: SSAO, SSIL, SSR, glow and volumetric fog off, MSAA off, positional shadow atlas 1024; 3D scale = `min(1, 720/lado_menor)` = **1.0 in handheld** (full 720p) and 0.667 docked. Directional shadows, reflection SubViewports and 60 Hz physics do **not** change (`settings.gd:92-98, 296-325, 375-392`).

NOT PROVABLE with the current evidence:
- `ConfigFile.load` fails silently and no log line records quality, resolution, scale or MSAA. The log only has `[save] path=user://save.json` (virtual path, not the real one). If the file had another name (for example `settings.cfg.txt`), was in another folder, or lacked the `[options]` section, the game started in High without warning. The owner knows where they wrote it: check it against the path above.
- Weak evidence: the lower quality did not shorten the prewarm or the zoo (8.2), which fits "not applied", but also "the zoo does not depend on quality".

Conclusion: H-A is neither refuted nor confirmed, because applying the file was not proven. If the file was applied, the crash happens with post-processing effects and MSAA off, and H-A (heavy effects) loses weight.

## 8.4 Memory [FACT where indicated, the rest ESTIMATE]
- The 594 MB `.pck` (two variants, s3tc and etc2) is not resident: Godot reads only the index (≈21 000 entries) and the files on demand. The file size is not the RAM or VRAM consumption.
- Lossless ("plain") textures become uncompressed RGBA8 (4 B/pixel, +33% with mipmaps). Theoretical sum of all plain `.ctex`: ~2.7 GB (section 1, line 6); that is a ceiling, not consumption.
- Static reach of the 6 prewarm scenes (`WARM_SCENES`, dependencies in `.tscn/.tres/.gd` by recursive sweep of `res://`): 350 files, 64 plain textures ≈ 17 MB and 8 s3tc textures ≈ 3 MB of VRAM. That is, **the prewarm retains little memory through static references**. Retention: `_kept[path] = res` keeps the 6 `PackedScene` in a static variable until `Prewarm.release()` (`prewarm.gd:100-108,269-270`); the release was not traced here.
- Caveat: Pallet Town models and props come in dynamically (`Props`, `AsyncAssets`); `assets/models` weighs 426 MB in the project and the loaded slice could not be computed without running. `[transitions] freed 0 cached models/materials` at 181 s and 194.7 s shows the props cache was empty at that point (nothing to free).
- What grows between 160 s and 264 s: **there is no data**. The logs have no memory use, VRAM, FPS or scene name. The candidates (HYPOTHESIS): building Pallet Town (~39 s, dynamic loading of models and plain textures), `WaterReflections` SubViewports, shadow and renderer buffers.
- Hardware ceiling: 4 GB of unified RAM, shared between CPU and GPU (Tegra X1); homebrew in Application mode gets less than that (the bavvtm README says: "Full RAM Mode Required: Launching from the Album menu (Applet Mode) is blocked due to low memory", and the template shows a splash and does not run the game in applet mode; `godot_switch.cpp:29-30`). The exact heap and GPU budget was not measured.

### About the mesa-switch item cited in the request [FACT, source read]
The link `danfromtico/mesa-switch/issues/8` redirects to **pull request #8** ("horizon: report device OOM when GPU buffer backing allocation fails"). The text says that a failure to allocate a GPU buffer's backing, after emptying the BO cache, now returns `NOUVEAU_HORIZON_ERROR_OUT_OF_DEVICE_MEMORY` (before, it was classified as a host memory failure). The description itself says it fixes the classification, "not the amount of available memory", and that an exhaustion test on hardware was not done. **It does not mention `VK_ERROR_DEVICE_LOST`.** Therefore: it does not prove our device lost is OOM. It only shows that NVK on Horizon can report the wrong error type on an allocation failure. If Godot received the code, it would print a memory error first (there is none). Whether an allocation failure shows up as device loss through another driver path is not documented in the source read. H-B gains weight, but by exclusion, not by proof.

## 8.5 Reordered hypotheses
| # | Hypothesis | Weight now | Why |
|---|---|---|---|
| H-B | Exhaustion of unified memory (RAM/GPU) during or after the world build | highest | effects off (if applied) did not prevent the crash; the crash happens after the world is assembled; a variable interval fits build-up; no direct data and no OOM message |
| H-E | `settings.cfg` not applied (name, folder, section) | medium | no quality log; v3cfg was slower in the prewarm |
| H-C | A specific Pallet Town shader/effect (water, reflections, directional shadows, `sun_shaft`) | medium | the assembled scene is the same in both rounds; does not change with `quality=0` (reflections and directional shadow stay) |
| H-A | Post-processing/MSAA load | low (if H-E is ruled out) | only if turning those off is not enough, and the round does not prove they were applied |
| H-D | Driver/thermal/uptime | low | different crash times (264 s and 304 s) do not indicate a fixed limit; no thermal log |

## 8.6 Minimal experiments (none run)
**No build and no new `.pck` (only files on the SD, done by the owner):**
1. *Prove the config was applied (H-E):* check that the file is at `sdmc:/switch/PokemonBattleAdvanced/data/settings.cfg`, with `[options]` as the first line. Visual check: with `quality=0` there is no SSAO, glow, volumetric fog or screen-space reflections, and edges are jagged (no MSAA). If the look does not change, the config was not read.
2. *Change renderer (H-A/H-C/H-B):* create `sdmc:/switch/PokemonBattleAdvanced/args.txt` (tokens separated by spaces or lines; `#` starts a comment, parser in `switch_wrap.cpp:145-165`) with `--rendering-method mobile`. Mobile uses less renderer memory (no SSAO/SSR/volumetric buffers) but it is the same Vulkan API. It is a risky experiment: the compatibility of the game's shaders with Mobile on NVK was not tested. If the crash persists with Mobile, H-A is almost out.
3. *Truly lower resolution (H-B/H-A):* with `resolution=0` and `quality=0` the game uses a 0.75 scale with FSR in handheld (540p), which shrinks the render buffers. If it gets past 264 s, the pressure is from render targets (memory or load), not textures.

**With a new `.pck` (needs the owner's authorization; nothing was generated):**
4. *Minimal instrumentation (H-B, H-E):* a `[DBG]` autoload with this content:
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
   `logs.txt` is unbuffered (`_IONBF`), so the last lines before the crash survive. The first line proves the applied configuration. The 5 s series shows whether `static`/`vram` climb until the moment of the device lost and whether FPS drops before it.
5. *Skip the prewarm with a flag (no extra GPU):* today `Prewarm.wanted()` (`prewarm.gd:112-113`) only looks at `headless`/editor and there is no flag. Proposed minimal change: `return DisplayServer.get_name() != "headless" and not Engine.is_editor_hint() and not ("--no-prewarm" in OS.get_cmdline_user_args())`. `args.txt` passes the argument with `-- --no-prewarm` (`Settings` already uses the same mechanism with `--mobile-physics-cap`). Expected effect: title ~100 to 130 s sooner; the cost comes as shader compilation and loading mid-game. This tests whether the prewarm contributes to the exhaustion (the 6 scenes stay retained in `_kept`) or to the hang.

**Suggested order:** 1 (free, settles H-E), then 3 and 2 (no `.pck`), and in parallel a single test `.pck` with 4 + 5, so the next failure brings a memory curve and proof of the configuration.

## 8.7 Verified and not verified in this round
| Verified | Not verified |
|---|---|
| Same PC and same stack; same immediate cause (abort after device lost) | Whether `settings.cfg` was read (no log) |
| `user://` = `<app directory>/data`, same directory as `logs.txt`; `Settings` reads `[options] quality/resolution` from that file | Real RAM/VRAM use at any moment |
| `resolution=1` gives scale 1,0 in handheld; the round 1 description was wrong | What the GPU was running at 264 s |
| The world takes ~39 s to assemble; the crash comes 83 s (v2) and 31 s (v3cfg) later | Why the shader zoo became slower (52 s) and whether the pipeline cache persists |
| Static retention of the 6 scenes ≈ 20 MB of textures; dynamic models not measured | Whether the mesa-switch item applies (PR #8 does not mention device lost) |
| No OOM message in the logs | Whether the launch was in Full RAM (evidence: a title Program ID, not an applet one) |

---

# 9. Diagnostic build v3-diag (2026-12-01)

Instrumentation only, no change in game behavior other than the prewarm flag. Generated in `dist/v3-diag/PokemonBattleAdvanced/`; nothing was written to the SD and nothing was tested on the console.

| file | size | sha256 |
|---|---|---|
| `PokemonBattleAdvanced.pck` | 594 440 136 B (v2: 594 435 560 B; +4 576 B) | `0b484fa03a85d4de262b2cdec255fe849b58689240c8ed2378d1e2651f62113f` |
| `PokemonBattleAdvanced.nro` | 91 692 312 B, `cmp` identical to v2 | `9c19c38fc68e25c5f3cbf7a226d81ce029ff615c21a7ba8e0a2293de5bb201d2` |

Reproduction: `cp -cR work/port-v2 work/port-v3 && python3 -I tools/apply_v3.py work/port-v3`, then `godot --headless --path work/port-v3 --import` and `--export-pack "Switch pack" <caminho absoluto>/PokemonBattleAdvanced.pck` (a relative path fails: Godot resolves it from the project folder). Full diff: `work/v3-diag.diff`.

## 9.1 What changed
- `scripts/dbg_tick.gd` (new autoload `DbgTick`, the last one in the list), active only with `OS.get_name() == "Switch"` or `--dbg-tick` (desktop test). Each line goes to `logs.txt` (unbuffered stdout) and to `user://dbg_v3.log` (`<app>/data/dbg_v3.log`, rewritten on every boot) with a `flush()` per line:
  - boot: `[DBG] cfg path=… real=… exists=… load_err=… file_quality=… file_resolution=…` (reads `settings.cfg` on its own) and `[DBG] effective quality=… resolution=… scale3d=… mode3d=… msaa3d=… shadow_atlas=… win=… method=… high=…` (read one frame after `apply_quality`).
  - every 5 s: `[DBG] t_ms= static_mb= peak_mb= tex_mb= vram_mb= buf_mb= objs= prims= draws= fps= nodes= scene= path= env=ssao/ssil/ssr/glow/vfog` and the `effective` block again.
  - `[DBG] scene enter|exit name= path=` detected per frame (covers any scene change, including title to world).
- `scripts/front/prewarm.gd`: `Prewarm.wanted()` returns false, with `[DBG] prewarm skipped t_ms=…`, if `user://no_prewarm` exists or if `--no-prewarm` is in the arguments.
- `scripts/transitions.gd`: three `print("[DBG] transition …")`: `go_to` (target and spawn), `unload` (name and path of the scene leaving) and `change_scene_to_packed` (path coming in).
- `project.godot`: one autoload line.

## 9.2 Verification (macOS, Godot 4.7.2 headless, temporary `HOME`)
- Import: exit 0, no script error. Export: exit 0, magic `GDPC`.
- Run with `--dbg-tick`: the `cfg` line without a file gives `exists=false load_err=7`, and `effective` gives `quality=1(High) … msaa3d=1 shadow_atlas=4096`. With a test `settings.cfg` `quality=0 resolution=1` (in the temporary folder, deleted afterwards): `exists=true load_err=0 file_quality=0 file_resolution=1` and `effective quality=0(Low) resolution=1 msaa3d=0 shadow_atlas=1024`. The tick lines come out every 5 s and match the content of `dbg_v3.log`. In headless the render monitors read 0, so the real VRAM values only show on the console.
- Resource sweep of the new `.pck` (`tools/make_sweep_list.py` + `tools/sweep_resources.gd`): 19 985 loads, **4 failures, the same as v2** (`ball_lab.gd`, `move_feel_lab.gd`, `move_lab.gd`, `ui/demo_end_card.gd`); the list has one more entry, `scripts/dbg_tick.gd`. Identical failure sets (empty `diff`).
- **Not verified:** the `no_prewarm` flag and `--no-prewarm`. In headless `wanted()` exits earlier, because of `headless`, so the new branch does not run on macOS. Only the console confirms (the `prewarm skipped` line and the absence of `prewarm start`).
- **Not verified:** that `Performance.RENDER_*_MEM_USED` returns useful values on NVK; in the worst case the lines come out with 0 and `static_mb`/`fps`/`nodes` still hold.

## 9.3 How to test on the console (the owner copies the files)
Copy `PokemonBattleAdvanced.pck` (and the `.nro`, which did not change) to `sdmc:/switch/PokemonBattleAdvanced/`, open it holding R (full RAM mode).

- **A (normal):** without `data/no_prewarm`. To compare with v2 use no `data/settings.cfg` (High, default); to compare with v3cfg keep the previous `settings.cfg`. Let the game run until the crash. Collect `logs.txt` and `data/dbg_v3.log`.
- **B (no prewarm):** create `sdmc:/switch/PokemonBattleAdvanced/data/no_prewarm` (empty file, exact name, no extension) and repeat the same configuration as A. Alternative: `args.txt` in the app folder with `-- --no-prewarm`. The log must have `[DBG] prewarm skipped` and no `prewarm start`; the title shows up without the loading screen.
- Change one variable per round (A with or without `settings.cfg`; B with the same choice as A).
- Reading: (1) the boot `cfg`/`effective` line proves whether `settings.cfg` was read; (2) the 5 s series shows whether `static_mb`, `vram_mb`, `tex_mb` or `buf_mb` climb until the device lost and whether `fps` drops before it; (3) the `scene enter|exit` lines show in which scene and at which point of the transition each round dies.

## 10. v4-mobile: Mobile renderer (generated on 2026-12-01)

### Hypothesis and proof
The Switch log says `Vulkan 1.4.354 - Forward+`, but the game was made for the Mobile renderer.

- [FACT] `project.godot` (recovered original, port-v2 and port-v3) has `config/features=PackedStringArray("4.7", "Mobile")` on line 17 and **does not have** `rendering/renderer/rendering_method` (grep in all copies, and `rendering_method` absent from the bytes of the original `.pck`). The engine default is `forward_plus`.
- [FACT] The engine defines an override `rendering/renderer/rendering_method.mobile` (value `mobile`, `main.cpp:2492`, `default_renderer_mobile = "mobile"`), which only applies when `OS.has_feature("mobile")` is true. The "Mobile" feature in `config/features` is only an editor label; it does not choose the renderer.
- [FACT] In the Switch template, `OS_Switch::get_identifier()` returns `"nintendo_switch"` and `get_name()` returns `"Switch"` (`platform-overlay/os_switch.cpp:34-39`). `OS::has_feature` matches the label against `get_identifier()`, so the Switch does not report `mobile`. It falls back to `forward_plus`, as the log showed. A `rendering_method.switch` override would not match either (the label would be `nintendo_switch`).
- [FACT] The template accepts Mobile: `RD_ENABLED` sets `renderer_hints = "forward_plus,mobile"` and the bavvtm README lists "Vulkan Renderer (Mobile & Forward+)". I did not run the template on a Switch.
- [FACT, Mac] v3 without arguments: `Forward+` and `method=forward_plus`. v4 without arguments: `Forward Mobile` and `method=mobile`.

Conclusion: hypothesis confirmed. The game runs in Forward+ on the Switch (and on any desktop) because `rendering_method` is missing from the project; the original on Android/iOS uses Mobile through the `mobile` feature.

### Changes (2 files, `tools/apply_v4.py` over the port-v3 copy; diff in `work/v4-mobile.diff`)
1. `project.godot`, `[rendering]` section: `renderer/rendering_method="mobile"` (base, applies on any platform).
2. `scripts/settings.gd:199`: `default_quality(is_mobile := OS.has_feature("mobile") or OS.get_name() == "Switch")`. It is only called at `settings.gd:236`, when there is no `settings.cfg`. With the current `data/settings.cfg` (`quality=0`, `resolution=1`) nothing changes. I did not touch `mobile_physics()`, the physics step cap or `render_scale`, which also use `has_feature("mobile")`, because they would change behavior.

DbgTick and the logs stay; `[DBG] effective` prints `method=mobile`. The `.nro` is the same (sha256 `9c19c38f…01d2`).

### Verification (Mac, no Switch)
- Export: `godot --headless --export-pack`, exit 0, 0 errors, magic `GDPC`.
- `.pck` loaded with `--main-pack`: `Forward Mobile`, `method=mobile`.
- Sweep (`list-v3.txt`, 19 985 items): 4 failures, the same 4 as v3 (`ball_lab.gd`, `move_feel_lab.gd`, `move_lab.gd`, `ui/demo_end_card.gd`, unused lab scripts). No new failure.
- New warnings in the Mac log: SSAO, SSIL and volumetric fog "only in Forward+". All three stay off at quality 0, so they have no effect.
- Not verified: boot, shaders and FPS on NVK with Mobile; whether the game's shader step (`water`, `hgss_foliage`) compiles in NVK's Mobile pipeline.

### Files
`dist/v4-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck` (594 440 280 B, sha256 `c8a6aee8001c15f47c40189a89f1b703cb825b4f8501465daf1bf7e16a6975c8`) and the unchanged `.nro`.

### Console test
Copy the folder to `sdmc:/switch/PokemonBattleAdvanced/` (the owner copies it). Keep `data/settings.cfg` with `quality=0` and `resolution=1`, **without** `data/no_prewarm` and without `args.txt`. Enter Pallet Town and wait 2 minutes. Read `logs.txt` and `data/dbg_v3.log`:
1. The line `Vulkan … - Forward Mobile` (not `Forward+`) and `[DBG] effective … method=mobile`.
2. Result A: gets past 305 s with no device lost (stable fps in the ticks) → the hang came from Forward+ (sky/radiance compute or a Forward+-only pass). Result B: device lost in the same scene → the culprit is not the renderer; follow the list in `docs/PROFILE-MAC.md`. If the game does not open or the log shows a pipeline/shader error, copy the whole `logs.txt`.
