# Port plan: Pokémon Battle Advanced for Nintendo Switch (.nro)

Phase 1: prepare and document. Nothing was compiled. Personal use; do not distribute the .pck or the game's binaries.
Date: 2026-11-30. Sources read on 2026-11-30 (README, scripts and docs from the repositories, via curl/the GitHub API).

## 1. Summary of the decision

- Base: `bavvtm/godot-platform-switch` (MIT, Godot 4.7.2-stable, Vulkan Mobile via mesa-switch/NVK, tested on Switch Lite and OLED).
- The game uses the **Mobile** renderer (Vulkan). The `bavvtm` template also includes Compatibility (GLES3; README: works out of the box), so the renderer is not limited to Vulkan. Only `bavvtm` and `calosguilherme` deliver Vulkan Mobile; `calosguilherme` also falls back to OpenGL (Compatibility) if Vulkan fails.
- The pck's engine is 4.7.1; the base requires 4.7.2. The Godot installed on the machine is already 4.7.2 (`godot --version` = `4.7.2.stable.official.ed1daf0bf`). Loading a 4.7.1 pck in a 4.7.2 engine is plausible (same format 4), but **it was not tested**.
- The pck's scripts (.gdc) run as bytecode. If the original pck is reused, the 4.7.1 bytecode must be accepted by 4.7.2. Not verified. Alternative: re-export the recovered project with the 4.7.2 editor (see section 6).

## 2. Comparison of the three repositories

| Item | bavvtm/godot-platform-switch | calosguilherme/godot-switch-nro | StevensND/mmxregenesis_nx |
| --- | --- | --- | --- |
| What it is | `switch` platform for Godot 4.7.2 + exporter (editor GDExtension) | `switch` platform for Godot 4.7.2 + `gsn.py` CLI that generates the SD folder | `libnx` wrapper that loads the **Android** binary of Mega Man X Regenesis |
| License | MIT | NOASSERTION (no clear license) | NOASSERTION |
| Renderer | Vulkan (Mobile and Forward+) via NVK; OpenGL ES 3 (Compatibility) | Vulkan Mobile (default) + OpenGL ES 3.2 Mesa 20.1 (automatic fallback) | Vulkan/NVK; GLES3 depending on the Android engine |
| Build host | **Linux** (`setup.sh` uses `apt`, `build.sh` uses `nproc`); exporter only Linux/Windows. README: "macos is not supported" | Docker (image `devkitpro/devkita64` pinned by digest); bash scripts in Docker; Windows via WSL | Make + devkitA64; CI on GitHub Actions with the `devkitpro/devkita64` image |
| Output | `.nro` + `.pck` side by side, or **fused** (pck inside the .nro romfs) | `meu-jogo.nro` + `meu-jogo.vulkan` + `meu-jogo.pck` (option `embutir_pck`) | `.nro` + the APK's `.so` libs next to it |
| GDExtension | No: `dlopen` is stubbed; GDScript only | No: `compat/dlfcn.h` returns null; GDScript only | Not applicable (uses the ready-made Android engine) |
| Hardware test | Yes (Lite, OLED) | Yes, one game (doc `docs/testes.md`) | Yes (README) |
| Fits this game | **Yes** | Alternative/plan B | No (different model, requires the APK) |

Note: `calosguilherme` lists "no network", "no software keyboard", "no CSG/Theora/Jolt" and "at most two controllers". **This game uses Jolt Physics** (`project.godot`: `3d/physics_engine="Jolt Physics"`); this must be checked in the chosen base (see section 8).

## 3. Prerequisites (bavvtm base)

All of them run on **Linux**. On this machine (macOS, Apple Silicon) that means a container or VM.

List from bavvtm's `setup.sh` (read as data, not executed):

- apt packages: `build-essential cmake ninja-build pkg-config flex bison curl zip git ca-certificates python3 python3-pip python3-pil python3-setuptools python3-wheel clang clang-format libclang-dev llvm-dev spirv-tools spirv-headers mingw-w64` and `libclc-<LLVM>-dev`, `libclc-<LLVM>`, `libllvmspirvlib-<LLVM>-dev`.
- pip: `meson mako scons pillow`.
- Rust **nightly** with the `aarch64-unknown-linux-gnu` target, the `rust-src` component, `bindgen-cli` and `cbindgen` (to compile NVK).
- devkitPro (`/opt/devkitpro`): `dkp-pacman -Syu switch-dev switch-pkg-config switch-zlib switch-libzstd switch-libexpat`.
- Pinned `config`: Godot `4.7.2-stable`, godot-cpp `10.0.0-stable`, mesa-switch commit `0ff52079ca9e9e837ed27eb95a8d239f439a1864` (`MESA_BUILD_TYPE=release`).
- Exporter: `godot-cpp` + SCons; produces `libswitch_exporter.linux.template_release.x86_64.so` (and a `.dll` with mingw).

`calosguilherme` packs the same environment into a two-line Dockerfile (`FROM devkitpro/devkita64@sha256:1fc388c3…` + `apt install scons`), with devkitA64 r29.2 (GCC 15.2), libnx 4.12.0, switch-mesa 20.1.0. That is the best reference for building the container. The `devkitpro/devkita64` image has a **linux/arm64** manifest (checked with `docker manifest inspect`), so it runs natively on aarch64 colima, without emulation.

### Docker?
Yes, recommended. The machine has Docker 29 via **colima** (aarch64, 4 CPUs, 6 GiB, 40 GiB disk, docker runtime, virtiofs). There is no `/opt/devkitpro` and no devkitPro for macOS installed.

## 4. Expected time and space (estimates from the sources; not measured here)

| Step | Time (sources) | Disk |
| --- | --- | --- |
| devkita64 image + scons | minutes of download | Docker image, a few GB |
| mesa-switch/NVK (release, Rust+LLVM+Meson) | 30 to 60 min (calosguilherme, on their machine); on this machine with 4 CPUs it may be longer | ~7 GB of image/artifacts |
| Godot 4.7.2 for Switch (one backend) | ~9 min from scratch (calosguilherme); bavvtm's `build.sh` does `debug` and `release` (2 builds) | Godot tree + objects |
| Exporter (godot-cpp) | a few minutes | small |
| Reimporting the project in the 4.7.2 editor (if the pck is re-exported) | **unknown**: 11 363 imported resources; ETC2/ASTC textures | `.godot/imported` close to 1 GB |
| Total disk (calosguilherme): ~25 GB free | | |

Current space: the internal data volume has **39 GiB free** (79% used); the external SSD has ~800 GiB free. Colima keeps the VM in the user's home folder (internal disk, 40 GiB allocated). Space used so far by this phase: `work/src` 450 MB, `work/recovered-scripts` 13 MB, `work/recovered` 1,2 GB, a scratch folder ~170 MB.

Conclusion: 25 GB + the 7 GB image fit on the internal disk, but tightly (39 GiB free and the VM capped at 40 GiB). I recommend enlarging the VM (for example 8 CPUs, 12 GiB RAM, 80 GiB, with the disk on the SSD) or using the external SSD for the build. **Owner's decision** (see section 9).

## 5. How the `.pck` is loaded (SD) and how the exporter produces the `.nro`

bavvtm base:

- `OS_Switch::get_app_data_dir()` (`platform-overlay/os_switch.cpp`): uses the executable's folder (`argv[0]`); if empty, `sdmc:/switch`. `user://`, cache and config live inside that folder (`data`, `config`, `cache`), so `user://key_bindings.cfg` goes to `sdmc:/switch/<jogo>/data/...`.
- **Separate** mode: `jogo.nro` + `jogo.pck` in `sdmc:/switch/jogo/`. Godot looks for `<executable name>.pck` next to the binary (the engine's default behavior; the repository has no code of its own for this, **inferred**).
- **Fused** mode (`binary_format/embed_pck`): the exporter assembles `romfs/game.pck` and `applet_splash.rgba.z` inside the `.nro` (`_prepare_romfs`). A single file, but the `.nro` becomes ~470 MB, and does hbmenu load all of it into RAM? **Not verified**; prefer separate mode for 470 MB.
- `args.txt` in the game folder (or in the romfs) passes extra arguments to the engine.
- The exporter (`exporter/src/editor_export_platform_switch.cpp`, editor-only GDExtension): registers the "Nintendo Switch" platform, options `application/icon`, `application/app_title`, `binary_format/embed_pck`; packs the pck with `PCKPacker` through `export_project_files`; generates `control.nacp` with `nacptool`; converts the icon to a 256x256 JPG; calls `elf2nro <template> <saída.nro> --icon --nacp --romfsdir`. Requires `nacptool` and `elf2nro` (x86_64 binaries for Linux/Windows in `addons/switch_exporter/bin/` or devkitPro's through `DEVKITPRO`).
- macOS limitation: the exporter's `.gdextension` only lists `linux.*.x86_64` and `windows.*.x86_64`. In the arm64 container this requires a `linux.release.arm64` entry and using devkitPro's arm64 `elf2nro` (`find_dkp_tool` accepts `DEVKITPRO`).
- Limitations listed in the README: no GDExtension, no C#, first boot with ~20 s of black screen (shader cache on the SD), **do not open from the Album** (applet mode with little RAM; open by holding R over a game). That last point is critical for a 470 MB pck.

Possible execution paths here:

- **A. Exporter in the container**: Godot 4.7.2 linux-arm64 editor + addon compiled for arm64. Faithful to the author's flow.
- **B. pck on macOS + `.nro` in the container**: the macOS Godot 4.7.2 exports the pck (`--export-pack`), and `elf2nro`/`nacptool` run in the container with the template. Fewer pieces; the pck format is the same.
- **C. Patch the original pck**: do not re-export; change only the scripts via `gdre_tools --compile` + `--pck-patch` (see section 6). The fastest; depends on the bytecode being accepted by 4.7.2.

## 6. Recovering and editing the pck's content (gdsdecomp)

Tool: `GDRE_tools-v2.7.4-macos.zip` (stable release from 2026-10-11, 71 MB, sha256 `a148b9509c2826fcc238e81c21005bf3128bdcee1a87c3f79ad943a205aa2170`), from `GDRETools/gdsdecomp`, downloaded and extracted into a scratch folder (nothing installed globally; the app has no verified signature, attribute `com.apple.provenance`). There is also `v2.8.0-beta.2` (pre-release); not used.

Execution (read-only on a **copy** of the pck in `work/src/`; the installed app was not touched):

```
Godot RE Tools --headless --recover=work/src/PokemonBattleAdvanced.pck --output=work/recovered-scripts --scripts-only   # 3 s
Godot RE Tools --headless --recover=work/src/PokemonBattleAdvanced.pck --output=work/recovered                         # 23 s
```

Result (from `work/recovered/gdre_export.log`):

| Item | Result |
| --- | --- |
| GDScript scripts | **553 of 553** decompiled to readable `.gd`; 0 failures (`Decompiled scripts: 553`, `Scripts not decompiled: 0`). `controls.gd` has 862 readable lines. Formatting differs from the original (blank lines and the decompiler's `: =`) |
| Imported resources | 11 363; 11 360 converted; 3 failures |
| Failures | 3 conversions failed (`Failed conversions: 3`); the log details only one: `res://assets/models/kenney/arcade/prize-wheel.glb` (`glTF: Cannot get node for animated track using path: prize-wheel/rotate-z`). The other 2 were not identified |
| Bytecode | GDRE detected `Bytecode Revision: 4.5.0-stable (ebc36a7)`, the newest revision it knows; it applies to the 4.7.1 .gdc files. It is the value for `--bytecode` on the patch path |
| Expected errors | `Failed to find gdextension libraries` for `discord-rpc-gd` and `webrtc_native` (the native libraries are not in the pck) |
| "Lossy" | 559 (the log does not say which; **not investigated**; see the texture risk) |
| Scenes | 302 `.tscn` in `scenes/` (303 in total); recovered as text |
| Shaders | 48 `.gdshader` + 4 `.gdshaderinc` recovered (e.g.: `shaders/water.gdshader`) |
| Textures | 8 579 `.png` recovered + 8 733 original `.ctex` kept. The PNGs come from VRAM-compressed textures (ETC2/ASTC), so they are **lossy copies**, not the originals |
| Audio | 250 `.ogg` + 106 `.wav` |
| Models | 1 369 `.glb` |
| `project.godot` | recovered, `config/features = 4.7, Mobile`, 21 autoloads, plugin `duckpanel` |
| GDExtensions | `.gdextension` of `discord-rpc-gd` and `webrtc_native` recovered (the native libraries are not in the pck) |
| Total | 45 117 files, 1,2 GB (includes 10 465 `.import` and 10 464 `.md5`) |

Log warnings: "Duplicate IDs found in cache" (UIDs repeated between `assets/ui/cooking/...` and `assets/sprites/picnic/...`; GDRE picked one); and "Scene Export in headless mode is limited" (recommends repeating without `--headless` if any scene fails; no scene failed in this log).

Not done: opening the project in the 4.7.2 editor (`--import` loads editor plugins; only in a sandbox, after removing `beckett`/`duckpanel`), re-exporting, comparing byte for byte with the original, validating the 559 "lossy" items.

How to edit (options):
1. **Re-export** the recovered project with the 4.7.2 editor: the cleanest path, but it reimports 11 k resources and uses lossy PNG textures, unless the pck's `.godot/imported` folder is kept.
2. **Patch** the pck: `--compile=<GD> --bytecode=4.5.0` (detected revision) and `--pck-patch=<pck>` keep the original textures and scenes. Only scripts change. Not tested yet: compiling a `.gd` and checking whether the 4.7.2 engine loads the `.gdc`.

## 7. GDExtension and `dlopen` in the bases

- bavvtm: `dlopen` stubbed; the README says "only pure GDScript projects are supported". The exporter is a GDExtension, but editor-only (`editor_only = true`).
- calosguilherme: `platform/switch/compat/dlfcn.h` returns null; `docs/pendencias.md` item 5: "o Switch homebrew não carrega bibliotecas avulsas" (Switch homebrew does not load standalone libraries). The cited way out: compile the extension statically into a custom runtime.
- Consequence: `addons/discord-rpc-gd` and `addons/webrtc_native` do not load. The engine logs an error when reading a `.gdextension` with no entry for the platform, but continues. Even so, we remove both (see CHANGES.md).

## 8. Risks and open points

1. **ETC2/ASTC textures on NVK/Maxwell**: the project imports only ETC2/ASTC (`textures/vram_compression/import_etc2_astc=true`). If the Switch's NVK does not advertise those features, the textures fail. Mitigation: turn on `import_s3tc_bptc` and reimport (grows the pck). Verify on hardware.
2. **Jolt Physics** (`3d/physics_engine="Jolt Physics"`): `calosguilherme` turns Jolt off; bavvtm does not say. Check `modules/jolt_physics` in the bavvtm build. Alternative: Godot Physics.
3. **RAM**: 470 MB pck, 307 MB of ctex textures, HD-2D 3D world. Do not open from the Album.
4. **First boot** with a black screen from shader compilation (48 custom shaders).
5. **WebRTC**: `WebRTCPeerConnection` stays in the core if the `webrtc` module is in the build; without `webrtc_native` the instance stays unconfigured. See CHANGES.md (b).
6. **Feature tags**: `OS.has_feature("mobile")` and `"pc"` on the Switch **not verified** (bavvtm's `os_switch.cpp` does not implement `has_feature`). `controls.gd:571` and `settings.gd` depend on `mobile` (touch vs keyboard, quality, physics at 30 Hz).
7. **No bytecode test** between 4.7.1 and 4.7.2.
8. **Fan game with Nintendo material**: personal use; do not distribute a pck or `.nro` containing the game.
9. Colima: 6 GiB of RAM is little for compiling NVK (LLVM/Rust).

## 9. What exists on the machine and what is missing

Verified:

| Item | State |
| --- | --- |
| `/opt/devkitpro` | **absent** |
| devkitPro for macOS | absent (the `.pkg` installer needs `sudo`; do not use) |
| Docker | present: Homebrew `docker`, Docker 29.x via colima, aarch64, 4 CPUs, 6 GiB, 40 GiB; the only local image is `openproject/openproject` |
| Godot | Homebrew `godot` = 4.7.2.stable.official.ed1daf0bf (+ the Godot app) |
| Python | Homebrew `python3` 3.15.2; `pip3` present |
| scons, cmake, ninja, meson | **absent** on macOS (not needed if everything runs in the container) |
| rustc/cargo | **absent** on macOS (needed only inside the container) |
| zstd, git | present |
| sudo | not used |

Installed in this phase (outside the project, and why): only `GDRE_tools-v2.7.4-macos.zip` in a scratch folder, to recover the pck. Nothing global. The scratch folder is volatile; the binary downloads again from the release.

Missing for the build: the `devkitpro/devkita64` image (arm64) + apt/pip/Rust/`dkp-pacman` packages inside the container, clones of Godot 4.7.2, godot-cpp 10.0.0, mesa-switch (pinned commit). None of these downloads were done: the total (image + Rust nightly + clones + mesa paths) may exceed 2 GB, the limit you set for stopping. **I stopped before the build.**

### Decisions for the owner

1. Authorize the download (probably >2 GB: devkita64 image, Rust nightly, clones) and the build inside Docker/colima?
2. Enlarge the colima VM (CPU/RAM/disk) or move the VM disk to the external SSD? This changes colima's global configuration.
3. Editing path: re-export (section 6.1) or patch the pck (6.2)? I recommend testing the patch first; re-export if the 4.7.1 bytecode does not run on 4.7.2.
4. Accept `bavvtm` (MIT, Vulkan Mobile, no OpenGL fallback) or prefer `calosguilherme` (automatic OpenGL fallback, undefined license, Jolt turned off)?

## 10. Next steps (after approval)

1. Build the container (Dockerfile based on the `calosguilherme` reference + the `setup.sh` packages), compile mesa-switch and the `debug`/`release` templates.
2. Apply the changes from `docs/CHANGES.md` to the recovered project (a fresh copy, away from `work/src`).
3. Open the recovered project in a sandbox with the 4.7.2 editor (without the dev plugins), check for parse errors.
4. Generate `.nro` + `.pck`, test on hardware (holding R), collect the log in `sdmc:/switch/<jogo>/`.
