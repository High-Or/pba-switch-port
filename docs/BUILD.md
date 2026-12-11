# Build log (phase 2, 2026-11-30 / 2026-12-01)

## colima VM
Before: 4 CPUs, 6 GiB, 40 GiB. After (`colima stop; colima start --cpu 8 --memory 12 --disk 60`): 8 CPUs, 11,65 GiB (`docker info`), `/var/lib/docker` 59 G. The `openproject` container (restart `unless-stopped`) came back on its own. Host internal disk: 39 GiB free at the start, 20 GiB at the end.

## What was downloaded
| Item | Size |
| --- | --- |
| Image `devkitpro/devkita64:latest` (arm64) | 2,72 GB |
| Image `pba-switch-build` (Ubuntu 24.04 + apt + Rust nightly + bindgen/cbindgen + copy of /opt/devkitpro) | 6,74 GB |
| Volume `pba-work`: bavvtm clone `30230a14` + mesa-switch `0ff52079` + Godot `4.7.2-stable` + builds | 2,96 GB (bav 2,8 GB) |
| GDRE tools v2.7.4 macOS | 71 MB |
| Final `docker system df`: images 12,76 GB | |

## Steps and outputs
1. `build-env/Dockerfile` (replicates bavvtm's `setup.sh` on Ubuntu 24.04 arm64; devkitPro copied from the official image, without sudo or dkp-pacman).
2. `./build.sh mesa` with `ALLOW_DIRTY=1`: the dirty-checkout check in `build-unified-linux.sh` refuses the build because `clone_mesa` copies the overlay files into the clone. Result: `EXIT=0`, SDK `mesa-26.2.4-switch-unified-horizon-sdk.zip`, sha256 `33601d5a248f0bf2855a152132660d6f01abc742f33e1a664047aedf3c846782`.
3. `./build.sh godot release`: `EXIT=0`, `build/release` (91 698 584 B, stripped) and `Godot_4.7.2-stable_switch.release.nro`. Only the **release** template was compiled (not `debug`).
4. Modules: `module_jolt_physics_enabled: False` in `platform-overlay/detect.py:70` ("disabled for now"); no file from `modules/jolt_physics` was compiled. `webrtc` was compiled (the classes exist without an implementation).
5. Project: `tools/apply_changes.py work/port` (removes the beckett, duckpanel, discord-rpc-gd and webrtc_native addons and their `project.godot` entries; Discord stub; `NetLink.available()` guard in `net_link.gd`/`net.gd`/`cable_club_panel.gd`; Switch glyphs and A/B swap in `controls.gd`; removes external links from `main_menu.gd`/`save_slots_menu.gd`; `3d/physics_engine="GodotPhysics3D"`). Every substitution requires exactly 1 occurrence.
6. `godot --headless --path work/port --import` (4.7.2): 6 s, only duplicate-UID warnings (they already existed).
7. `godot --headless --path work/port --export-pack "Switch pack" out/PokemonBattleAdvanced.pck`: exit 0, 24 s, 0 errors; 352 MB, magic `GDPC`, format 4, engine 4.7.2, 23 256 files. Scripts compiled to `.gdc` (no parse error); no `res://addons/` entry. Preset in `work/port/export_presets.cfg` (Linux platform only for packing; ETC2/ASTC, no S3TC/BPTC).
8. `.nro`: in the container, `nacptool --create "Pokemon Battle Advanced" ... 0.6.2a` and `elf2nro build/release ... --icon --nacp --romfsdir` (romfs with `applet_splash.rgba.z`). Header `HOMEBREW`/`NRO0`; 91 692 312 B. Separate `.nro` + `.pck` mode (not fused).

## Deviations from the plan
- The bavvtm exporter (Linux x86_64 GDExtension) **was not compiled or used**; the `.pck` came from the macOS Godot 4.7.2 and the `.nro` was assembled with devkitPro's `elf2nro`/`nacptool` (path B of PLAN.md). It is what the exporter does, step by step, but it is not the base's official flow.
- One GDRE recovery ended incomplete without an error on the first attempt (cause not diagnosed, possibly memory pressure during the `docker build`); I repeated it and it came out complete (553/553 scripts).

## Not tested
Nothing ran on a real Switch or an emulator. Not verified: boot, Vulkan/NVK rendering, ETC2/ASTC textures, `OS.get_name() == "Switch"`, A/B mapping, loading the `.pck` by base name, RAM size, performance without Jolt.

# Phase 3: NSP forwarder (2026-12-01) — blocked

Result: **no `.nsp` was generated**. No venv was created and nothing was installed.

## What the NTON README (rlaphoenix/NTON, GPL-3.0, last push 2026-10-24) requires
- The console's own `prod.keys` (extracted with Lockpick_RCM). Looked up in the tool's default user keys folder, in the current directory or in the NTON install directory. This machine has no such file registered in the project, and searching for keys is outside the scope of the task.
- Binaries packaged only for Windows: `hacbrewpack.exe`, `hptnacp.exe`, `nstool.exe`. This machine is macOS arm64; NTON does not run here without Wine or Windows.
- Firmware 12.0.0 or newer on the console.
- The NRO path is written into the forwarder at generation time (`--sdmc "/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.nro"`). Moving the `.nro` afterwards breaks the forwarder.
- Title, publisher, version and icon come from the NRO or from `--name`, `--publisher`, `--version`, `--icon`. The Title ID is drawn at random and checked against `game_title_ids.json`; `--id` sets a fixed value.
- The generated NSP has an invalid signature. Installing and opening it on the console requires sigpatches/sys-patch on Atmosphere. The NTON README warns of a ban risk for any NRO→NSP forwarder.

## Alternatives (only described, not executed)
1. `TooTallNate/switch-nsp-forwarder`: generates the forwarder on the Switch itself, from the `.nro` on the SD, with no keys on the PC.
2. `nsp-forwarder.n8.io`: web version; it would require a browser and sending data to an external service.
3. NTON on Windows or under Wine, with `prod.keys` provided by the owner.
4. Not generating an NSP: open the `.nro` from hbmenu in title mode (hold R), as already described in `dist/README.md`.

## Not tested
Nothing in this phase was executed: no generation, no PFS0 validation, no installation on the console.

# Phase 3b: forwarder generated on the Switch itself (2026-12-01)

Owner's decision: with no `prod.keys` on the Mac, the NSP is generated on the console with `TooTallNate/switch-nsp-forwarder` (replaces phase 3's NTON).

## Downloaded
`dist/tools/nsp-forwarder.nro`, release 0.0.8, with `curl` (no browser). New, empty folder. The `.nsp` from the same release was **not** downloaded. The file was not executed on the Mac.

| Item | Value |
| --- | --- |
| Size | 11 585 582 B (same as in the releases API) |
| sha256 | `c668d6cf665ec8f38faf6288d7767df2ca3796bb0502ac25a5ae20eeecd4bdb5` (same as the API `digest`) |
| Header | bytes 0x10–0x13 = `NRO0`, `HOMEBREW` at 0x08 |

## What the code shows (tag 0.0.8: `src/`, `package.json`, `CHANGELOG.md`)
- JS app (nx.js, React) under the MIT license; it runs on the console as an NRO and generates the NSP with `hacbrewpack` compiled to WASM (`romfs/hacbrewpack.wasm`).
- It only opens in title mode: if `Switch.appletType()` is not `Application`, it shows "Applet Mode" and asks to relaunch with R.
- Lists the `.nro` files in `sdmc:/switch/` and one subfolder below it (`nroIterator`, `recursive` only one level). The X button opens a file picker starting at `sdmc:/`.
- Name, author and version come from the NRO's NACP (`Switch.Application`); the icon is resized to a 256x256 JPEG under 0x20000 B.
- Title ID: SHA-256 of `path + arguments`, `0x0100000000000000 | (hash64 & 0x00FFFFFFFFFFF000)` (same rule as sphaira). Unlike NTON, it does not check a collision list.
- The NRO path is an editable field written into the forwarder.
- Keys: reads `sdmc:/switch/prod.keys`; if it does not exist, derives `header_key` through the console's `spl:mig` service (`src/prod-keys.ts`) and uses a fixed `key_area_key_application_00`. It only shows the error `"prod.keys" File Not Found` if both paths fail.
- Output: **X** installs the NSP via `installNsp(..., NcmStorageId.SdCard)`; **Y** writes `<name> [<TitleID>].nsp` to the SD root. The "Success" screen exits with **+**.
- There is no uninstall code. There is no code that installs or checks sigpatches. No minimum firmware is declared.

## Assumptions (not confirmed by the code)
- Derivation through `spl:mig` works on the owner's Atmosphere/firmware.
- Installing and opening the unsigned NSP requires sigpatches or sys-patch (stated by the NTON README for NSPs of this kind).
- Firmware 12.0.0+ as a reference (it comes from the NTON README, not from this tool).
- HOME menu paths to delete the title.

## Changes
- `dist/README.md`: section "Gerar e instalar o NSP no Switch (opcional)", with steps, hash table, requirements and uninstall.
- `dist/tools/nsp-forwarder.nro`: ignored by git (`*.nro` in `.gitignore`).

## Not tested
Nothing ran on a real Switch: opening the tool, key derivation, generation, installation, the icon and the game through the forwarder were not tested. Validated only: size, sha256 and header of the downloaded `.nro`, and reading the source code.


# Phase 6: v2 with the texture fix (2026-12-01)

Delivery in `dist/v2/PokemonBattleAdvanced/`. `dist/PokemonBattleAdvanced/` (v1) was not changed (sha256 of the v1 `.pck` checked equal to the README's).

## Steps and outputs
1. `cp -cR work/port work/port-v2` (APFS clone). `python3 -I tools/apply_v2.py work/port-v2`: C1, C2, C3 and `[DBG]` (see `docs/CHANGES.md`, section v2). `work/port` kept the same md5 in `props.gd`.
2. `godot --headless --path work/port-v2 --import` (4.7.2): 14 s, exit 0, 0 errors (duplicate-UID warnings that already existed). 244 `.s3tc.ctex` and 244 `.etc2.ctex` generated.
3. `godot --headless --path work/port-v2 --export-pack "Switch pack" work/out-v2/PokemonBattleAdvanced.pck`: 24 s, exit 0, 0 errors, 23 748 entries, magic `GDPC`.
4. `.nro`: **reused from v1**, not rebuilt. The template (`build/release`) did not change, and the instrumentation and fixes are only GDScript and data inside the `.pck`. sha256 `9c19c38f…01d2`, 91 692 312 B.
5. `cp` of both files to `dist/v2/PokemonBattleAdvanced/`. `.pck`: 594 435 560 B, sha256 `74271495b6d080fad8197498ebc0a029616cc5b62feabfbdd4fe930bf547b21e`.

## Size
v1 352 431 288 B → v2 594 435 560 B (+242 004 272 B). FAT32 file limit: 4 294 967 295 B; headroom of 3 700 531 735 B (the `.pck` uses 13,8 % of the limit).

## Validation without the console (all on macOS, with `HOME` pointing at a scratch folder so the original app's saves are not touched; the `.pck` files are only read)

**(a) Texture `.import` with a variant file in the pack** (`tools/check_pck_imports.py`, full path):

| | textures with `.ctex` declared and present | with none | variants of the 244 |
| --- | --- | --- | --- |
| v1 | 8 520 of 8 764 | 244 | none |
| v2 | **8 764 of 8 764** | 0 | 244 `s3tc` + 244 `etc2` |

The only `.import` without `path` in both is `data/patrons.csv` (CSV importer; not a texture).

**(b) H-C sweep** (`tools/make_sweep_list.py` + `tools/sweep_resources.gd`, via `--main-pack`; loads by source path every `.png`, `.jpg`, `.glb`, `.tres`, `.tscn`, `.res`, `.gd`, plus every declared `.ctex` variant file; counts `null`, scripts that do not compile and scenes that cannot be instantiated):

| | loads | failures | detail |
| --- | --- | --- | --- |
| v1 | 19 494 | **590** | 338 `.glb`, 126 `.jpg`, 118 `.png`, 1 `.tres` (`cave_rock`), 7 `.gd` |
| v2 | 19 984 | **4** | 4 pre-existing `.gd` (labs and `demo_end_card`) |

The 11 textures from the console log, the 3 `.glb` (`pc`, `server1`, `town_sign`) and `cave_rock.tres` fail on v1 and load on v2. The scripts `mewtwo_escape.gd`, `prop_model.gd` and `museum_fossil.gd` and the message "Failed to compile depended scripts" stop failing. macOS reproduces the console's cascade on v1.

**(c) missing resource** (`tools/test_missing_model.gd`, calls `Props.place`):
- v1: `Cannot call method 'instantiate' on a null value` for the nonexistent model and for the real `town_sign`; `place` returns `null`.
- v2: a nonexistent model returns an empty `Node3D`, with `ERROR: props: model failed to load, using empty placeholder: <path>` and `[props] MISSING model <path>`; a second call repeats the log (the `null` was not cached); `town_sign` loads (1 mesh, 3 children in the parent); the process exits normally.
- Test limit: the macOS Godot is an editor build and treats the call on `null` as a script error. The process crash (Data Abort in `PackedScene::instantiate`) belongs to the Switch release template and only the console reproduces it.

## Not tested (only the console confirms)
That the game gets past the title screen and that the 244 textures appear; which variants NVK reports (`[DBG] boot …` shows it); boot and autoload time on the console (`[DBG] autoload loaded …`); that the crash in `PackedScene::instantiate` does not come back through another path with a null `load()` (the `instantiate` call sites listed as unchanged in `docs/CHANGES.md`); RAM with the extra 242 MB in the pack.


# Phase 8: v3-diag (2026-12-01)

Only the `.pck` changes (`DbgTick` instrumentation, `no_prewarm` flag, scene logs); `.nro` reused (sha256 `9c19c38f…01d2`). `.pck` 594 440 136 B, sha256 `0b484fa03a85d4de262b2cdec255fe849b58689240c8ed2378d1e2651f62113f`, in `dist/v3-diag/PokemonBattleAdvanced/`. Generated by `tools/apply_v3.py` on a copy of `work/port-v2`. Details, verification and test script: `docs/DEBUG-DEVICE-LOST.md`, section 9.
