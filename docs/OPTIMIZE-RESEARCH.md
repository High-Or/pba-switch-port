# OPTIMIZE-RESEARCH: what can be optimized in Pokémon Battle Advanced (Switch)

Research phase. No build, no writing to the SD, no commit. Nothing here was tested on a real Switch by me: the console numbers come from the v4 evidence the owner collected; the Mac numbers come from my own measurements.

Tags used on each claim:

- **[FACT measured]**: a number I measured on the Mac or read in the console log.
- **[SOURCE external]**: data from a public page, with a link in section 6.
- **[HYPOTHESIS]**: my inference. Needs a test on the console.

Warning: the Mac (Apple M4, Vulkan over MoltenVK) does not prove the Switch's behavior (GM20B, NVK, 4 A57 cores). The Mac numbers serve to split the cost between CPU and GPU and to rank causes, not to predict fps.

## 1. Summary

1. The game in the Overworld is CPU-bound and probably GPU-bound as well. The Mac spends 4.7 ms of GPU, but that does not explain 3-10 fps on the console. [HYPOTHESIS, see section 2]
2. On the CPU, the dominant cost is GDScript in `_physics_process`, not the physics server. Running at 60 Hz with up to 8 steps per frame, each slow frame generates more steps, which makes the next frame worse (spiral). [FACT measured on the Mac; the effect on the console is a HYPOTHESIS]
3. The cheapest lever is to fix physics at 30 Hz with a cap of 2 steps, which the game already implements for "mobile" but does not enable on the Switch because `OS.has_feature("mobile")` is false. It can be turned on through `args.txt` with no new `.pck`. [FACT measured: code read; the gain is a HYPOTHESIS]
4. The 488 s boot is mostly the cold pipeline cache of the new renderer (Mobile). Earlier boots on Forward+ took 125-159 s. A second boot on v4 should be much faster, if the cache persists. [FACT measured in the logs; persistence is a HYPOTHESIS, the 2nd boot log is missing]

## 2. Question A: why 3-10 fps if the Mac's GPU spends 4.7 ms?

### 2.1 Measurements on the Mac (CPU in isolation)

Method: isolated clone of the project (`work/port-cpu`) with a measurement-only autoload (`tools/mac_cpu.gd`), headless/dummy renderer, `OS.low_processor_usage_mode_sleep_usec = 0` (the default of 6900 µs adds 6.9 ms per frame and masked everything), scene loaded by `Transitions`, 20 warm-up frames and 60 measured frames. Godot's `TIME_PROCESS`/`TIME_PHYSICS_PROCESS` monitors were not reliable in headless, so I used wall-clock time, steps per frame and a physics Hz sweep.

| Measure (Mac, headless, Overworld, 11 786 nodes) | Value |
|---|---|
| Fixed cost per frame | ≈ 2,6 ms [FACT measured] |
| Cost per physics step | ≈ 1,0 ms [FACT measured] |
| Source of the physics cost | GDScript scripts in `_physics_process`; turning off the physics server changed little [FACT measured] |
| Interior (PalletTownInteriors, 803 nodes) | ≈ 0,23 ms per frame, flat from 30 to 240 Hz [FACT measured] |

The scripts that dominate the Overworld were found by ABA disabling (turn off a script's nodes, measure, restore, measure again). The list ordered by gain is in the logs `cpu-headless2.log` and `cpu-split.log` in a scratch folder (outside the repository). The relevant point is the conclusion: the cost is in GDScript per frame and per step, not in rendering or collision.

### 2.2 Measurements on the Mac (GPU)

ABA pair profile with `tools/mac_prof.gd` (now accepts `--scene=` and `--spawn=`). The Mac reported `method=forward_plus` in this clone, so the GPU part below is Forward+ on the M4, not Mobile; it is valid as an order of magnitude.

| Scene | Base GPU (Mac) | Largest share |
|---|---|---|
| Overworld | ≈ 4,7 ms [FACT measured] | see `docs/PROFILE-MAC.md` |
| Interior (bedroom) | 3,9 ms [FACT measured] | all 3D 1,7 ms; shadows 1,1 ms; HUD/PostFX 0,6 ms; 3D scale 0,5 saves 1,75 ms |

In the interior, hiding water, floor, MultiMesh and particles does not move the GPU (variation within the ±0.2 ms noise). Shadows from two OmniLight3D cost 1.1 ms even at quality 0 and are worth more than any geometry item in this scene. [FACT measured]

### 2.3 Switch/Mac ratio

Estimated CPU ratio R ≈ 12 (A57 at 1.0-1.78 GHz against M4). [HYPOTHESIS; the 10-15× range is compatible with the IPC and clock difference, but I did not find a citable public source for this number]

Frame time model on the console: `frame ≈ R × (P + passos × S)`, with P ≈ 2.6 ms, S ≈ 1.0 ms.

- 60 Hz, up to 8 steps: the model gives about 9 fps; the console log shows 3-10 fps in the Overworld. [HYPOTHESIS, consistent with what was observed]
- 30 Hz, cap 2: the model gives about 20 fps. [HYPOTHESIS]

The Switch GPU, extrapolated from the Mac's 4.7 ms, would be at 25-50 ms per frame at 720p. [HYPOTHESIS, weak: M4 and GM20B differ in architecture, driver and bandwidth]. Conclusion: CPU and GPU are probably near the limit at the same time, and only an experiment on the console separates the two.

### 2.4 Interior slow on the console, cheap on the Mac

PalletTownInteriors costs 0.23 ms of CPU on the Mac but runs at 12-18 fps on the console, with 806-838 nodes and about 80 draws. [FACT measured on both sides] By the ratio R, the CPU would explain about 3 ms; a large residue remains. Candidates: fragment fill at 720p with lights and shadows, the minimap cost (256x256 SubViewport always updating), full-screen PostFX, or NVK driver work. [HYPOTHESIS; experiment 2 below separates these]

## 3. Question B: boot, shader zoo and cache

### 3.1 What the logs show

| Run | Renderer | Zoo | End of prewarm |
|---|---|---|---|
| v2, v3 (several) | Forward+ | 30-52 s | 125-159 s [FACT measured] |
| v4 | Mobile | 360 s (start 49 s, end 409 s) | 488 s [FACT measured] |

Init before the first script took 46.9 s on the cold boot and 25.9 s on the warm one. [FACT measured] This indicates that a persistent cache exists (`data/vulkan`, 35 MB) and that it works across boots of the same renderer. [HYPOTHESIS: inferred from that difference; I did not see a 2nd boot on v4]

The zoo compiles shadow variants even at quality 0, because the prewarm uses a DirectionalLight3D with shadows on. [FACT measured: `scripts/front/prewarm.gd`]

### 3.2 Options

| Option | Gain | Effort | Risk | Needs a `.pck`? |
|---|---|---|---|---|
| Do a 2nd boot on v4 and measure | Shows whether 488 s is only a cold cache | Very low | None | No |
| Keep `data/vulkan` across `.pck` and `.nro` versions | Avoids the cold boot on every build | Low | The cache can be invalidated by an engine/driver change (it would just be cold again) | No |
| Skip prewarm (`data/no_prewarm`) | Cuts up to 488 s on the first boot | Low | Compilation hitches during the game | No |
| Shrink the zoo (no shadow variants at quality 0) | Cuts a good part of the 360 s | Medium | Less shader coverage, occasional stutter | Yes |
| Pre-generate the cache and distribute it | The cold boot disappears for whoever downloads | Medium | The cache depends on the exact driver; do not distribute game files, only the owner uses their own | No |

Open question for the owner: the log of a second v4 boot (same SD, without deleting `data/vulkan`).

## 4. Question C: what other ports do

I read the public READMEs of `bavvtm/godot-platform-switch`, `calosguilherme/godot-switch-nro`, `mesa-switch` and DemoxDev's repository. I could not open `mmxregenesis_nx` or individual issues in this pass, so they stay out of the conclusions. Automatic web search was unavailable; I only scraped known URLs.

| Topic | What I found | Tag |
|---|---|---|
| Renderer | The template uses Vulkan via mesa-switch (NVK) on GM20B | [SOURCE: bavvtm and mesa-switch READMEs, section 6] |
| Mobile vs Compatibility | I did not find a public measurement comparing the two on the Switch | CORRECTION: Compatibility (GLES3) exists in this template [FACT: GLES3 symbols in the `.nro`; SOURCE: the bavvtm/godot-platform-switch README says it works out of the box]. Running it on the console is a [HYPOTHESIS]; see `docs/OPT-V6.md` (variant `v6-compat`) |
| `OS.has_feature("mobile")` | The template returns `OS.get_name()=="Switch"`, so this flag is false | [FACT measured] |
| Internal resolution | Common practice in low-power ports: 540p handheld, 720p docked | [HYPOTHESIS; no citable source] |
| Overclock | CPU-Boost 1785 MHz is a homebrew standard; confirm whether it is active in your launcher | [HYPOTHESIS; check on the console] |
| Threads | 3 cores available to apps; the 4th belongs to the system | [SOURCE: libnx/homebrew documentation, section 6; confirm the exact value] |
| ASTC vs BPTC | GM20B supports BPTC and S3TC, not ASTC in hardware; ASTC would be decompressed | [HYPOTHESIS; confirm in mesa-switch] |
| LOD, occlusion culling, MultiMesh | Godot 4 has `visibility_range`, occluder-based occlusion culling and 3D scale/FSR on Vulkan | [SOURCE: Godot documentation, section 6] |

Honest summary: in what I read, I did not find a Switch project with a performance table per renderer. Most of the link between these practices and this game is my hypothesis.

## 5. Question D: levers and plan

### 5.1 Levers inside the game

| Lever | Estimated cost | Visual risk | Through settings/args (no `.pck`)? | Through a new `.pck`? |
|---|---|---|---|---|
| Physics 30 Hz, cap 2 steps (`--physics-30 --mobile-physics-cap` in `args.txt`) | Largest expected CPU gain (section 2.3) | Coarser collision/movement; check whether the game interpolates | Yes, if `args.txt` passes user arguments through (not confirmed) | Yes: enable through `OS.get_name()=="Switch"` |
| `resolution=0` with quality 0 (scale 0,75 ≈ 540p) | GPU: the Mac saved 1,75 ms by cutting the 3D scale to 0,5 | Softer image | Yes, `settings.cfg` | n/a |
| Skip prewarm (`data/no_prewarm`) | Boot | Stutter in the game | Yes | n/a |
| OmniLight3D shadows at quality 0 | 1,1 ms in the interior (Mac) | Loses lamp shadows | No | Yes |
| Minimap `update_mode` (today 20 Hz and continuous updates) | May explain part of the interior residue | Less fluid or frozen map | No | Yes |
| Render distance (`visibility_range_end` on props, world and fireflies) | Fewer draws and visible nodes | Pop-in | No | Yes |
| Foliage/prop density | Fewer of the 3 023 MeshInstance3D and 1 771 MultiMesh | Emptier look | No | Yes |
| `water_reflections._process` | Per-frame cost in the Overworld | No reflection | No | Yes |
| Label3D (120) and Sprite3D (133) | Low cost per unit, total not measured | Loses labels | No | Yes |
| Touch controls on the Switch, analytics, save retries | Noise in the log ("rename failed", connection errors) | None | No | Yes |
| Fewer active nodes (11 786 today; 2 423 was the old count) | Reduces CPU and memory | Depends on the cut | No | Yes |

### 5.2 Prioritized table (gain × effort × risk)

| # | Item | Expected gain | Effort | Risk | Tag |
|---|---|---|---|---|---|
| 1 | Physics 30 Hz with a cap of 2 steps | High (CPU, ≈ 9 → 20 fps in the model) | Low (`args.txt`) | Low-medium | Gain [HYPOTHESIS]; code [FACT] |
| 2 | 2nd boot on v4, measure the zoo and `data/vulkan` | Clarifies the 488 s | Very low | None | [HYPOTHESIS] |
| 3 | `resolution=0`, quality 0 (540p) | Medium on the GPU | Very low (`settings.cfg`) | Low | [FACT: 1,75 ms on the Mac at 0,5; Switch is a HYPOTHESIS] |
| 4 | Shadows and minimap on the Switch | Medium in the interior | Medium (`.pck`) | Low | [FACT: 1,1 ms on the Mac; the rest is a HYPOTHESIS] |
| 5 | Shrink the zoo and the shadow variants | High on the 1st boot | Medium (`.pck`) | Low | [FACT: the zoo reads shadows] |
| 6 | Cut the GDScript cost per step (top scripts) | High, continuous | High (`.pck`) | Medium | [FACT: cost measured on the Mac] |
| 7 | Visibility range, foliage, MultiMesh | Medium | Medium-high | Medium | [HYPOTHESIS] |

### 5.3 Three small experiments on the console

All of them use the fields that `DbgTick` already records (fps, draws, prims, nodes, tex, vram) and ask the owner for 2 minutes per round in the Overworld and 2 in the interior, always at the same point in the scene.

**Experiment 1: physics (no new `.pck`, if `args.txt` accepts it).**

- Change: `args.txt` with `--physics-30 --mobile-physics-cap`, nothing else. Confirm first that user arguments (after `--`) are passed through; the log should show "physics 30 Hz" on the `Settings` line.
- Record: average and minimum fps, physics steps per frame, `Engine.physics_ticks_per_second`, `Engine.max_physics_steps_per_frame`.
- Reading: if fps rises from 3-10 to something near 20, the physics spiral was the bottleneck. If it does not change, the CPU is not the main limit.

**Experiment 2: resolution and cache (only `settings.cfg`, no `.pck`).**

- Change: `resolution=0` with `quality=0` (scale 0.75). Do two boots in a row without deleting `data/vulkan`.
- Record: zoo and prewarm time on the 2nd boot, size of `data/vulkan`, fps and `vram` in the Overworld and in the interior.
- Reading: interior fps rising with the scale indicates a fragment bottleneck; a short zoo on the 2nd boot confirms a persistent cache.

**Experiment 3: diagnosis through a `.pck` (needs the owner's authorization, not generated here).**

- Change: a diagnostic `.pck` with keys in `settings.cfg` to turn off, one at a time, `water_reflections`, the minimap update, the OmniLight3D shadows and Label3D.
- Record: per key, fps and `draws` at the same point; keep a control boot with no key at all.
- Reading: ranks levers 4 and 7 by real gain, on real hardware.

## 6. Sources

- bavvtm, godot-platform-switch (Switch template, devkitA64/libnx, Vulkan via mesa-switch): https://github.com/bavvtm/godot-platform-switch
- calosguilherme, godot-switch-nro: https://github.com/calosguilherme/godot-switch-nro
- mesa-switch (NVK on GM20B/Tegra X1): repository cited by the template README above; check the exact link there
- DemoxDev (Godot project for the Switch): the author's public README on GitHub
- Godot documentation (Mobile vs Forward+, `visibility_range`, occlusion culling, 3D scale/FSR): https://docs.godotengine.org/en/stable/

The mesa-switch and DemoxDev links and the threads/ASTC data stay marked as "check" because I did not revalidate them in this pass.

## 7. Files and limits of this phase

- Written: this document; `tools/mac_cpu.gd` (CPU harness, only in a working copy); `tools/mac_prof.gd` (now accepts `--scene=`/`--spawn=`).
- I did not generate a `.pck` or `.nro`, did not write to the SD, and did not commit or push.
- No game file is distributed; the logs stay in the local project.
