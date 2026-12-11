# Diagnosis: crash and texture failures on the Switch (phase 5, 2026-12-01)

Source of the evidence (read-only, copied from the owner's SD): `work/evidence-2026-12-01/logs.txt` (127 lines, the last at 768,749 s) and `crash.log` (Atmosphère report). Nothing was tested by me on the console. No new build was generated; `dist/` and the SD were not changed.

Legend: **[FACT]** was verified in a file or tool in this phase. **[HYPOTHESIS]** is an inference with an associated minimal test.

## 1. Summary

| # | Finding | State |
|---|--------|--------|
| 1 | The crash is a call to `PackedScene::instantiate()` with `this == nullptr`. | FACT (function and instruction); script-level cause: high-confidence HYPOTHESIS |
| 2 | 244 textures have a `.import` with only `path.s3tc`. The new `.pck` does not contain the `.s3tc.ctex` of any of them. With no variant, the path resolves empty and gives "No loader found for resource: ". | FACT |
| 3 | These textures bring down the `.glb`/`.tres` files that use them, and the cascade makes the `settings.gd` autoload fail to compile. | FACT (chain in the log) |
| 4 | The crash comes from `Props._scene(path).instantiate()` when `load()` returns `null` because of item 2. | High-confidence HYPOTHESIS (order of events in the log; no timestamp in the crash report) |
| 5 | The 0.98 → 35.85 s gap and the 0% loading have no proven cause. | HYPOTHESIS (see section 5) |

## 2. Symbolized crash

### 2.1 Identifying the binary [FACT]

- ELF: `/work/bav/build/godot/bin/godot.switch.template_release.arm64` (volume `pba-work`; the copy `/work/bav/build/release` is the same file).
- ELF build-id: `1a52fb27f27764791a26c99d2955753def08ccfb` (`readelf -n`). The Module Id in `crash.log` is `1A52FB27F277…`. The two match.
- PIE ELF linked at vaddr 0. The report's `godot.switch.template_release + 0x…` offsets are valid directly as ELF addresses, with no base to subtract.

### 2.2 Why `addr2line` does not resolve [FACT]

The template ELF is *stripped* (no `.symtab`, no `.debug_*`). `aarch64-none-elf-addr2line -f -C -e <elf> <addr>` returned `?? ??:0` for all 23 stack addresses. The `.o` files in `bin/obj/**/*.switch.template_release.arm64.o` have symbols. The symbolization was done like this:

1. I disassembled the ELF around the PC (`objdump -d --start-address=0x1e1e5b0 …`).
2. I searched for the function prologue bytes in all 1971 `.o` files. There was a single hit: `scene/resources/packed_scene.switch.template_release.arm64.o`.
3. I disassembled that `.o` with `objdump -d -C` and found the function whose `ldr x0, [x0, #352]` sits at +0x14 from the start.

### 2.3 Frame 0: function, file and line [FACT]

| Field | Value |
|-------|-------|
| PC | `+0x1e1e634` |
| Function start | `+0x1e1e620`; the PC is at +0x14 |
| Function | `PackedScene::instantiate(PackedScene::GenEditState) const` |
| File | `scene/resources/packed_scene.cpp:2507` (function start) |
| Instruction | `ldr x0, [x0, #352]` with `x0 == 0` |
| Registers | X0 = X1 = 0; fault address 0x160 = 352 |

The prologue is `stp x29,x30,[sp,#-64]!; mov x29,sp; stp x19,x20,[sp,#16]; cbnz w1 …; mov x20,x0; ldr x0,[x0,#352]`. The `cbnz w1` is the test `p_edit_state != GEN_EDIT_STATE_DISABLED` (X1 = 0, so it continues). The `ldr` reads the `state` member (`Ref<SceneState>`, offset 352) from `this`:

```cpp
Node *PackedScene::instantiate(GenEditState p_edit_state) const {
    ...
    Node *s = state->instantiate((SceneState::GenEditState)p_edit_state);
```

Since `this` is null, the member read lands at address 0x160. Atmosphère shows this as a Data Abort at `Address: 0x160`.

I ruled out the other `PackedScene` functions with `ldr x0,[x0,#352]` (`can_instantiate`, `get_state`, `pack`, `reset_state` and others): only `instantiate` has the prologue and the PC offset.

### 2.4 Frame 1 (LR `+0x1e0796c`) [FACT, partial]

The instruction before the LR is `blr x20` at `+0x1e07968`, an indirect call through a function pointer. That is the pattern of a `MethodBind` (`ptrcall`/`validated_call`) calling a native method. The code around the LR is in the method-call code and has no symbol in the stripped ELF. The following frames (`+0x5e67c0`, `+0x4d226c`, `+0x2dbb6b0`, …) were not resolved individually. I do not claim their names.

### 2.5 What can be concluded and what is missing [FACT + HYPOTHESIS]

- FACT: a native method was called through `MethodBind` on a null `PackedScene`. Godot did not go through any null check before `instantiate`.
- HYPOTHESIS (high): the caller is GDScript in `scripts/world/props.gd:385`, `_scene(model_path(...)).instantiate()`. `_scene()` (`props.gd:116-121`) does `_scenes[path] = load(path)` and returns `null` when the `load` fails. Under this hypothesis, in the *release* template a native method call on `null` goes straight to the `MethodBind` and the process crashes; in debug, GDScript usually warns "Cannot call method on a null value". I did not read the VM code in this phase to confirm that difference; test H-A covers it.
- Order evidence: the last part of the log (768,583 to 768,749 s) is the failing `load` of `res://assets/models/pallet_kit/town_sign.glb`. The `town_sign` is placed by `Props.place` (`scripts/world/sign_post.gd:52`) in `pallet_town.tscn`. The crash.log has no timestamp, so the correlation is only by order. This does not prove the target; the test in section 7 (H-A) does.

## 3. Textures with no loader

### 3.1 Mechanism [FACT]

The message is `No loader found for resource:  (expected type: CompressedTexture2D)` with an **empty path** (`core/io/resource_loader.cpp:332`). `ResourceFormatImporter` reads the `.import` and chooses `path` or `path.<variante>` among the variants the device supports (`s3tc`, `etc2`, `astc`). With no applicable key, the resolved path is empty and no loader accepts it. The variants come from `RenderingServer::has_os_feature`, which queries the driver's `texture_is_format_supported_for_usage` (`servers/rendering/renderer_rd/storage_rd/utilities.cpp:274-287`).

### 3.2 The files [FACT]

In the recovered project (`work/port`), I counted the `.import` files outside `.godot/`:

- 10 496 `.import` in total.
- 245 without the `path=` key. One is `data/patrons.csv.import` (CSV importer, no texture). The other **244** have only `path.s3tc="res://.godot/imported/<nome>.s3tc.ctex"`, with `compress/mode=2` (VRAM). No `.import` in the project has `path.etc2` or `path.astc`.
- The 244 source files (`.png`/`.jpg`) exist in `work/port`, and the 244 `.s3tc.ctex` exist in `work/port/.godot/imported`.

Comparison between the `.pck` files (the list of 244 against each one's index):

| Pack | Entries | With `.import` | With `.s3tc.ctex` | With `.remap` |
|--------|----------|---------------|------------------|--------------|
| Original (`work/src/PokemonBattleAdvanced.pck`) | 23 572 | 244 | 244 | 0 |
| New (`dist/…/PokemonBattleAdvanced.pck`) | 23 256 | 244 | **0** | 0 |

The 316-entry difference between the packs includes these 244 `.s3tc.ctex`. Note: an auxiliary count of "non-s3tc" `.ctex` gave 52 in both packs; it comes from base names repeated in different folders and was not used as evidence.

Cause [FACT]: `export_presets.cfg` has `texture_format/s3tc_bptc=false` and `etc2_astc=true`. The exporter only copies the enabled variants. For these 244 the etc2/astc variant was never generated, because the `.import` inherited from the original game only knew `s3tc` (the original was exported for desktop). The result is a `.import` with no usable `.ctex` in the new pck.

### 3.3 Why "~10" and not 244 [FACT + HYPOTHESIS]

- FACT: the log lists 11 distinct failing textures (`pc_idr_pc01/02`, `pc_h_kage`, `server1_machin0_12`, `server1_machin01a`, `rock_face_03_{diff,rough,nor_gl,ao}_1k`, `town_sign_town_sign_0_optimized`). All 11 are among the 244.
- HYPOTHESIS: the other 233 had not been loaded yet by 768 s (on-demand loading). The ~8.7 thousand textures that do load have a plain `path=`.

### 3.4 It is not a GDRE loss [FACT]

The 244 `.import` and the 244 `.s3tc.ctex` are in the recovered project and in the original pck. The new pck lost only the `.ctex` files, because of the exporter's variant selection. The three GDRE failures (3 resources) do not include these files; I did not verify which three they are beyond that.

### 3.5 What the Switch reports [HYPOTHESIS]

`logs.txt` does not print `OS.has_feature("s3tc"/"etc2"/"astc")`. The failure happens **regardless** of the result: in the new pck there is no `.ctex` for either `s3tc` or `etc2/astc`. What remains to know is whether NVK/GM20B accepts BC (`s3tc`) or ETC2/ASTC, to choose the fix (section 6). Maxwell has BC in hardware, which makes `s3tc` likely. That is a guess and does not replace test H-B.

## 4. What the script cascade shows [FACT]

Between 57.7 and 69.4 s the log shows:

1. Texture with no loader → the `.glb`/`.tres` that references it fails ("Can't load dependency", "Failed loading resource").
2. The `preload` of those resources fails in `scripts/story/mewtwo_escape.gd:9-10` (`pc.glb`, `server1.glb`) and `scripts/interiors/prop_model.gd:14` (`cave_rock.tres`, which uses `rock_face_03_*`).
3. "Failed to compile depended scripts" propagates through `story.gd`, `spike_route.gd`, `debug.gd`, `game_state.gd`, `game.gd`, `safari_game.gd`, `safari_fight.gd`, `battle.gd`, `vfx_beam.gd`, `vfx.gd`, `herd.gd`, `wild_nameplate.gd`, `creature.gd`, `combatant.gd` and reaches `settings.gd` (69,394 s).
4. `ERROR: Failed to load script "res://scripts/settings.gd" with error "Compilation failed"` (69,441 s).

`settings.gd` has no `preload` of its own. It fails because it depends on other scripts, and the `Settings` autoload is the first in the list in `project.godot`. So fixing the textures should fix its compilation. This is an inference from the log chain; test H-C confirms it.

## 5. Loading at 0% and the 0.98 → 35.85 s gap

### 5.1 Fact

- Line at 0,976 s: Vulkan initialized (`Forward+`, NVK GM20B). The next line is an empty `[35.851]`. There is no log between them. The first texture error is only at 57,739 s.
- The autoloads run before the main scene. The first compile error appears at 58 s; the `Settings` autoload fails at 69 s. After it come analytics lines (78 s), `[save]` (633 s), `[transitions]` (678 s) and the `town_sign` error (768 s).
- `PkLoading` and `Prewarm` are used by the title scene (`front_end.gd`). Godot's autoloads run before the main scene, so they cannot appear before the autoloads finish. When exactly `PkLoading` appears was not verified in the logs (there is no Prewarm line in `logs.txt`).

### 5.2 Ranked hypotheses

- **H-1 (high): the time from 0.98 s to ~70 s is the autoload phase, which loads `.glb`/`.tres` and compiles the script chain.** In this phase there is no `PkLoading` on screen, so the "0%" is the static logo/boot. The texture failures (item 2) add the cost of looking up and failing in ~21 scripts. Test: see H-C and the per-autoload timer in section 7.
- **H-2 (medium): part of the 35 s is Vulkan pipeline/shader compilation on first use.** The empty `[35.851]` may be the end of that phase. It was already in `docs/DEBUG-LOADING.md` (H1 and H2 of that document). Test: pipeline cache on the second boot (run twice and compare `[sec.ms]` at the same point).
- **H-3 (low): slow reading of the `.pck` (~350 MB of data; the index directory starts at offset 350 108 032) from the SD.** Test: measure the SD's sequential read time on the same partition.

There is no proof that `settings.gd` alone "explains" the 0%. What is proven is that it fails during a long phase of the boot, and that this failure is a consequence of the textures.

## 6. Proposed minimal fix (not executed)

One of the two, in order of cost:

**C1 (smaller, no reimport): enable both variants in the preset.** In `work/port/export_presets.cfg`, change `texture_format/s3tc_bptc=false` to `true` and keep `etc2_astc=true`. The exporter then includes the 244 `.s3tc.ctex` that already exist in `work/port/.godot/imported`. It only works if NVK reports `s3tc` (hypothesis 3.5). Cost: the pck grows by the size of the 244 `.ctex`. Re-export the `.pck`.

**C2 (robust, driver-independent): generate etc2/astc variants for the 244.** Delete the 244 `.import` files (or only the `path.s3tc`/`dest_files` keys) to force reimport with `textures/vram_compression/import_etc2_astc=true` (already on in `project.godot:75`) and run `godot --headless --import` on the project. Then re-export. It depends on NVK reporting `etc2` or `astc` (PLAN.md, risk 1).

**C3 (defense in depth, optional):** in `props.gd`, check for `null` after `_scene(...)` and do not store `null` in the `_scenes` cache, so a missing texture no longer brings down the process. This patches the symptom and does not replace C1 or C2.

## 7. Validation without the console

All the tests below use the macOS Godot (Homebrew `godot`) on a **fresh copy** of the project; none touches `dist/` or the SD.

**H-A (crash from `instantiate` on `null`):** in a minimal project, `var s: PackedScene = load("res://nao_existe.glb"); s.instantiate()`. Expected: the error "Cannot call method on a null value" in the macOS debug build; in the Switch release template, the crash from item 2. To prove the right target on the console without a new build: restart after applying C1 or C2 and see whether the crash disappears and whether `town_sign` loads.

**H-B (which variants NVK reports):** it would require a log on the console (`OS.has_feature` for `s3tc`, `etc2`, `astc`). It does not exist without a new build. Alternative without the console: apply C1 and C2 together (preset with both variants enabled and a `.import` with both keys) and see the result, since the engine chooses the variant the driver accepts.

**H-C (no resource fails to load):** a sweep script to run with `godot --headless --path <cópia> --script <varredura.gd>`. The script lists `ResourceLoader.list_directory` (or walks `DirAccess`) for every `.png`, `.jpg`, `.glb`, `.tres`, `.tscn`, `.res`, calls `ResourceLoader.load(path)` and prints the paths whose result is `null`. Expected result today: at least the 11 from the log (on macOS a `.import` with `path.s3tc` loads normally, so the sweep needs `--import` with `import_etc2_astc` forced or an `OS.has_feature` simulated via `--feature`/override). Acceptance criterion: an empty list after C1 or C2.

**Cheapest and deterministic test (no Godot):** check in the exported pck that each texture `.import` has at least one `.ctex` with the same base name:

```sh
python3 -I pckq.py <novo.pck> <lista_dos_244.txt>
```

(`pckq.py` was a scratch helper kept outside the repository.)

Criterion: `ctex_s3 + ctex_other >= 244` for C1 and `ctex_other >= 244` for C2. Today it gives 0 and 52 (the 52 are name collisions, as explained in 3.2). For the check to be precise, the next version of the script should compare the full path of the `.ctex` declared in each `.import`.

## 8. What was verified and what was not

| Verified | Not verified |
|-----------|----------------|
| ELF and build-id | Stack frames 2 onward (no symbols) |
| Crash function: `PackedScene::instantiate`, `this == nullptr` | That the caller is `props.gd:385` (inferred from the order in the log) |
| 244 `.import` with only `path.s3tc`; 244 `.s3tc.ctex` in the original pck and 0 in the new one | Which VRAM variants NVK reports |
| Failure cascade up to `settings.gd` | What consumes the initial 35 s and whether the 0% is only the autoload phase |
| The 11 textures in the log are among the 244 | The remaining 233 (not yet loaded in the log) |
| | Any test on a real Switch (none was done) |

## 9. Phase 6 update (fix applied in v2)

- **FACT (macOS):** the resource sweep over the v1 `.pck` reproduces the console's cascade: 590 failures in 19 494 loads (244 textures, 338 `.glb`, 1 `.tres`, 7 scripts), including the 11 textures from the log, `town_sign.glb` and `cave_rock.tres`. In the v1 `.pck`, 244 texture `.import` files have no `path.*` at all (the exporter removed the key of the missing variant), which explains the empty path.
- **FACT (macOS):** `Props.place(..., "pallet_kit/town_sign", ...)` on the v1 `.pck` gives `Cannot call method 'instantiate' on a null value`. This confirms the path of hypothesis 4 at the script layer (`props.gd`, `_scene()` returns `null` and `place()` calls `instantiate()`). The macOS Godot treats this as a script error; the process crash (Data Abort) is still only observed in the console's release template.
- **Applied in `dist/v2`:** C1 and C2 together (preset with `s3tc_bptc` and `etc2_astc`, and the 244 textures reimported with `s3tc` and `etc2` variants) and C3 (a missing model becomes an empty object with a log of the path). Result on macOS: 4 failures in the sweep, all in lab scripts that already failed. Details in `docs/BUILD.md` (phase 6) and `docs/CHANGES.md` (v2).
- **Still a hypothesis, only the console confirms:** which variants NVK reports (the v2 log prints `[DBG] boot … s3tc=… etc2=… astc=… bptc=…`), what consumes the boot time (lines `[DBG] autoload loaded …`) and whether the crash disappears.
