# Release .nro and debug-nro4: measuring the release template against the debug one, with a clock readout (2026-12-11)

Personal use. Sections 1 to 7 were verified on the Mac and on the `pba-work` build volume, before the console test. The measurement on the Switch is in section 8.

## 1. Files

| Folder | Template | Size | sha256 |
| --- | --- | --- | --- |
| `dist/release-nro/` | `template_release` | 91 708 696 B | `8d0b2cf12c4985981b8f4ded1bce7bddeb249c4387fa6cbf396940ed71e275a6` |
| `dist/debug-nro4/` | `template_debug` | 87 715 096 B | `0745e50e573c5d4c1445683378878b89ac0c579550401520280e6cad63f76f75` |
| `dist/debug-nro3/` (reference, untouched) | `template_debug` | 87 715 096 B | `c9bfbea9aee68f9784e72b725c98ec44273ce135654d2ea0168523ab46cde926` |

The `.pck` is the same for both: `dist/v20-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`.

## 2. How they were built

1. Base: the same debug-nro3 tree on the `pba-work` volume. bavvtm `30230a1`, Godot `4.7.2-stable` (`ed1daf0`, no local engine changes) and mesa-switch `0ff52079`. The platform overlay includes the existing fixes: `NetSocketSwitch` (network), `[SWNET]` at boot, `perf_log_switch` (`--perf-log`) and reading `args.txt`. The release and debug-nro4 share that overlay.
2. New change, in both templates: `platform-overlay/clock_log_switch.{h,cpp}`, one line in `SCsub` and four in `os_switch.cpp` (include, `init` at the start of `OS_Switch::run`, `poll` every frame and `shutdown`). The full diff is in `work/release-nro/clock-log.diff`. The previous overlay is in `work/release-nro/overlay-before/` and in `/work/platform-overlay.pre-clock` on the volume.
3. Compilation: `work/release-nro/build-both.sh`, which on the volume is `/work/build-clk.sh`. The script uses the same SCons arguments as `build_godot` in `build.sh` (`platform=switch arch=arm64 vulkan=yes opengl3=yes audren=yes use_lto=no`). The debug uses `debug_symbols=yes` and the release `debug_symbols=no`. Then come `aarch64-none-elf-strip --strip-all` and `elf2nro` with `--icon`, `--nacp` and `--romfsdir` from `/work/nro-assets`. These are the same inputs as debug-nro3. The log is in `work/release-nro/build-both.log`.
4. The build was incremental. The release objects from 12/1 and the debug ones from 12/8 were already on the volume. The debug recompiled 2 files (31 s of SCons). The release recompiled 4 files (10 s): `os_switch`, `net_socket_switch`, `perf_log_switch` and `clock_log_switch`. No engine file changed.
5. Rebuild from the tracked tree: `patches/bavvtm-30230a1-platform-overlay.patch` and `tools/template/build_templates.sh` (see `docs/CPU-CLOCK.md`, section 8). The patch is the current overlay, so it rebuilds `release-nro2` and `debug-nro5`, which add the clock request to this release; the end-to-end rebuild is still pending.

## 3. What differs between release and debug

Both `.nro` files come from the same tree, the same overlay and the same NACP, icon and romfs. The differences come from `target` and were read from the compile commands (`verbose=yes`):

- **Optimization.** In debug the compile line is `-O2 -g3 ... -O2 -gdwarf-4 -g2 -DDEBUG_ENABLED`. In release it is `-Os ... -O3`. bavvtm's `detect.py` puts `-Os` at the start, and Godot's `SConstruct` later appends `$OPTIMIZELEVEL`, which in release is `-O3` (`optimize=auto` → `speed`). GCC uses the last `-O`, so the release ends up at `-O3`. That is why the release is larger (~4 MB).
- **`DEBUG_ENABLED`.** Only the debug has this flag. The release has no remote debug (`--remote-debug` and `--remote-fs` are inside `#if defined(DEBUG_ENABLED) || defined(TOOLS_ENABLED)` in `main.cpp`). It also has no profiler and no engine debug checks (extra `ERR_FAIL`, memory counting).
- **`[BOOT]` logs.** The `TRACE` macro only exists with `DEBUG_ENABLED` or `ENABLE_NXLINK`, so the release does not print `[BOOT] ... Before Main::setup` or `First frame rendered!`. The `[SWNET]`, `[SWCLK]` and `CPU-Boost` lines use `printf`/`fprintf` directly and appear in both.
- **`--perf-log` CSV columns in release.** `mem_static_b` and `mem_static_max_b` come out 0 (`Memory::get_mem_usage` returns 0 without `DEBUG_ENABLED`, `core/os/memory.cpp`). `orphan_nodes` also comes out 0 (`Performance::_get_orphan_node_count`, `main/performance.cpp`). The other columns use the same code in both templates.

## 4. Arguments and stdout in release

- **stdout through nxlink.** `godot_switch.cpp` calls `socketInitializeDefault()` and `nxlinkStdio()` in `main()` without `#if`, in both templates. Without nxlink, output goes to `logs.txt` next to the `.nro`. None of this depends on the editor.
- **Arguments.** `nx::build_setup_args` merges the nxlink argv (`--args`) and `args.txt` without `#if`. In `Main::setup`, an argument the engine does not recognize falls into `main_args`, and what comes after `--` falls into `user_args`. The code is the same in release. So `--perf-log`, `--cut=...` and `--no-cut=...` reach `OS.get_cmdline_args()` and `OS.get_cmdline_user_args()`. `--perf-log` is read in C++ (`PerfLogSwitch::init`), and that code has no debug guard. The cuts are read by the `.pck`'s GDScript.
- **How to run the release.** Use the script's `plain` mode, which does not send `--remote-debug`. In release that argument is accepted but does nothing:
  `env NRO=dist/release-nro/PokemonBattleAdvanced.nro EXTRA_ARGS="--perf-log" tools-nxlink/run-debug.sh plain`
  debug-nro4 runs the same way as debug-nro3: `NRO=.../dist/debug-nro4/PokemonBattleAdvanced.nro ... run-debug.sh debug`. For a fair comparison, run debug-nro4 in `plain` with `--perf-log` too, because the profiler has its own cost when on. As before, the NetLoader writes the received `.nro` to the target folder on the SD.

## 5. The `[SWCLK]` clock line

Format example (the `snprintf` compiled, but the line had never run):
`[SWCLK] boot t=0.0s cpu=1785.0MHz gpu=768.0MHz emc=1600.0MHz modo=portatil perf_mode=0 api=clkrst rc=0x0/0x0/0x0`

- Moments: `boot` at the start of `OS_Switch::run`, after `Main::start`. At that point the boot `CPU-Boost (FastLoad)` has already gone back to `Normal`, so the value read is the in-game clock. Then `periodico` every 10 s (comparing `armGetSystemTick` each frame) and `fim` on exit.
- API (libnx 4.12.0 headers in the container): on firmware 8.0.0 or newer, `clkrstInitialize`, `clkrstOpenSession(PcvModuleId_CpuBus | _GPU | _EMC, 3)` and `clkrstGetClockRate`. The header says `pcvGetClockRate` is only valid up to 7.0.1. On older firmware the code uses `pcvInitialize` and `pcvGetClockRate(PcvModule_*)`, chosen by `hosversionAtLeast(8,0,0)`. Mode: `appletGetOperationMode()` (`Console` = docked, `Handheld` = handheld). `perf_mode` comes from `appletGetPerformanceMode()` (0 = normal, 1 = boost/docked).
- Cost: one integer comparison per frame and, every 10 s, three IPC calls and one `fprintf` on the main thread.
- Failures: if initialization or opening a session fails, a line `[SWCLK] ... falhou: 0x<rc>` is printed. A failed read comes out as `0.0MHz` with the matching `rc`.

## 6. Verified without the console

- [FACT] `NRO0` and `ASET` headers in both files. The sha256 of the icon (`a1c0a008fec9…`), NACP (`85f2d3124de5…`, title "Pokemon Battle Advanced", version 0.6.2a) and romfs (`b6a7d9a60e31…`) sections are the same in both `.nro` files, in debug-nro3 and in the release from 12/1.
- [FACT] Strings in the binary (count). Release: `[SWCLK]` 3, `[SWNET]` 2, `perf-log` 3, `clkrst` 3, `[BOOT]` 0. debug-nro4: the same, with `[BOOT]` 4. debug-nro3: `[SWCLK]` 0. The `.nro` from 12/1 (`dist/PokemonBattleAdvanced/`) has `[SWNET]` 0 and `perf-log` 0, meaning it lacks the network fixes and `--perf-log`. Do not use that file for measurement.
- [FACT] The ELFs are stripped: no `.symtab` and no `.debug_*` (`readelf -S`), and `nm` answers "no symbols".
- [FACT] The v20 `.pck` header is `GDPC`, format 4, version 4.7.2, flags 2 (`PACK_REL_FILEBASE`). In `core/io/file_access_pack.cpp:295-296` (4.7.2), the engine accepts formats 2, 3 and 4 and refuses only versions newer than 4.7. That code is the same in both templates.

## 7. What only the console confirms

1. That the release starts with the v20 `.pck` and that the cuts (`--cut=`, `--no-cut=`) have the same effect as in debug.
2. That `clkrstInitialize` and `clkrstOpenSession` work for a homebrew loaded by hbloader on the current firmware. The real value of the three frequencies, and whether it matches sys-clk at 1785 MHz (handheld and docked).
3. The real format of the `[SWCLK]` line and its cost, which should be imperceptible.
4. The performance difference between release and debug in `perf-*.csv` (`dt_ms`, `iter_avg_ms`). In release, `mem_static_*` and `orphan_nodes` come out 0.

## 8. Measurement on the console (game 0.9.0, v20 `.pck`)

- [FACT] Map: about 21 fps on release (46 ms median frame) against about 13 fps on debug (76 ms median).
- [FACT] Boot to the map, on the second boot: 30.8 s on release against 37.8 s on debug. The first boot after the content change recompiles shaders in the prewarm (`docs/OPT-V20.md`).
- [FACT] Release: entering an interior 1.6 to 2.7 s and leaving 1.75 to 2.0 s.
- [FACT] CPU at 1785 MHz and GPU at 460 MHz: the game now sets the clocks itself through `clkrst` (`--cpu`/`--gpu`, `args.txt` or `data/cpu_mhz`/`data/gpu_mhz`). On release, handheld, the boot to the map went from 33.2 s to 19.5 s and the map frame from 47.8 ms to 36.0 ms (40 to 80 s). Results, caveats and the `dist/release-nro2/` and `dist/debug-nro5/` templates: `docs/CPU-CLOCK.md`.
