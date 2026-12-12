# CPU and GPU clock request from the .nro (`--cpu=<MHz>`, `--gpu=<MHz>`)

Personal use. The game can raise its own CPU clock (and, optionally, the GPU clock) through the libnx `clkrst` service, without sys-clk. It reverts the change on exit. Built and checked on the Mac and on the `pba-work` build volume on 2026-12-11, then run on the console with the release template (results in section 7).

Observation from our test: sys-clk 2.0.2 did not run on firmware 23.5.0 on this console. This is what we saw here, not a statement about sys-clk in general. The clock request in this document does not need sys-clk.

## 1. Files

| Folder | Template | Size | sha256 |
| --- | --- | --- | --- |
| `dist/release-nro2/` | `template_release` | 91 716 888 B | `46d6254a7bd37e4f4b221aeaf1438f5c3aea176b904452eb2fd4684e47b35633` |
| `dist/debug-nro5/` | `template_debug` | 87 723 288 B | `3eb6226a43bb73053f16a9078173739749bd426724d0e11a87dfe6f41e38c07f` |

`dist/release-nro/` and `dist/debug-nro4/` are untouched. The `.pck` is still `dist/v20-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`.

## 2. How to request a clock

Without a request, the game only reads and logs the clocks, exactly like `release-nro` and `debug-nro4`.

A request can come from three places. The first one found wins:

1. **Command-line argument through nxlink.** Example:
   `env NRO=dist/release-nro2/PokemonBattleAdvanced.nro EXTRA_ARGS="--perf-log --cpu=1785" tools-nxlink/run-debug.sh plain`
2. **`args.txt` next to the `.nro`** (`sdmc:/switch/PokemonBattleAdvanced/args.txt`). The platform already merges this file into the arguments on every launch (`nx::build_setup_args` in `switch_wrap.cpp`), so a line `--cpu=1785` there works without nxlink. This applies when the game is opened from hbmenu or a forwarder, as long as `argv[0]` points to the `.nro` folder.
3. **One small file per clock in the game's data folder:** `sdmc:/switch/PokemonBattleAdvanced/data/cpu_mhz` and `.../data/gpu_mhz`. Each file holds only the number, for example `1785`. The game reads these files only when the matching argument is absent. This is the simplest way when the game is opened from a forwarder (confirmed on the console, section 7).

`--gpu` is off by default. Leave it unset unless you want the GPU raised too. Note that `gpu_mhz=460` is below the 768 MHz docked default, so in docked mode it **lowers** GPU performance. Leave `data/gpu_mhz` out (or set a docked value) if you play docked.

## 3. Allowed values

The game accepts only the values below, as integers in MHz. Any other value (out of the list, not a number, negative) is refused with one log line and the clock is not touched.

| Clock | Accepted MHz | Rate actually set (Hz) |
| --- | --- | --- |
| CPU | 1020, 1224, 1428, 1581, 1785 | 1 020 000 000 … 1 785 000 000 |
| GPU, handheld | 76, 153, 230, 307, 384, 460 | 76 800 000 … 460 800 000 |
| GPU, docked | the handheld list plus 537, 614, 691, 768 | up to 768 000 000 |

For the GPU, the integer stands for the decimal rate (`460` sets 460.8 MHz). A GPU request above the limit of the current mode is kept but not applied while in that mode. One log line reports it. The request is applied once the console is docked.

Sources:

- The sys-clk README clock table (CPU 1785 "max clock, boost mode", 1020 "official docked & handheld"; GPU 768 "official docked", 460 "max handheld") and its capping table (GPU 460 MHz handheld, 768 MHz on USB charging): https://github.com/retronx-team/sys-clk/blob/master/README.md
- The exact Hz values the system uses (1 020 000 000, 1 224 000 000, 1 785 000 000; 76 800 000, 230 400 000, 307 200 000, 384 000 000, 460 800 000, 691 200 000, 768 000 000), in sys-clk `common/src/apm_profile_table.c`, which lists the HOS performance configurations: https://github.com/retronx-team/sys-clk/blob/master/common/src/apm_profile_table.c
- 1428 and 1581 MHz appear in the sys-clk clock table but not in an HOS performance configuration. The CPU list was chosen by the owner. The memory clock (EMC) is never changed.

## 4. API

The headers come from libnx 4.12.0, the version in the build container (`/opt/devkitpro/libnx/include/switch/services/clkrst.h` and `pcv.h`):

- Firmware 8.0.0 or newer: `clkrstInitialize()`, then `clkrstOpenSession(&s, PcvModuleId_CpuBus | PcvModuleId_GPU | PcvModuleId_EMC, 3)` ("unk is set to 3 in official sysmodules"). The calls are `clkrstGetClockRate(&s, &hz)`, `clkrstSetClockRate(&s, hz)`, then `clkrstCloseSession` and `clkrstExit`. sys-clk sets its clocks the same way (`Board::SetHz` in `sysmodule/src/board.cpp`).
- Older firmware: `pcvGetClockRate` and `pcvSetClockRate(PcvModule_CpuBus | PcvModule_GPU, hz)`. The header marks them "Only available on [1.0.0-7.0.1]". The code picks the API with `hosversionAtLeast(8,0,0)`.
- Mode: `appletGetOperationMode()` (`Console` = docked).

The CPU and GPU sessions are the ones the existing `[SWCLK]` reader already opens. No new service is used.

## 5. Behavior

- **Boot.** After `Main::start`, at the start of `OS_Switch::run`, the game reads the current rate, records it as the system's original for the current mode, and sets the requested rate. Then it prints the usual `boot` line, which shows the rate actually in effect.
- **Every 10 s** (the existing `periodico` tick), the game reads the rate again before printing. If the rate no longer matches the request (within 2 MHz), the system has changed it (dock, sleep, mode change). The game records the system's value for that mode if it has none yet, sets the request again and prints a `reaplicar` line. Nothing is printed when the rate still matches.
- **Exit.** `ClockLogSwitch::shutdown()` restores the original rate recorded for the current mode. For the CPU it falls back to the other mode's value, because the stock CPU clock is the same in both. It then prints the `fim` line and closes the sessions and the service. This runs on the normal path, when the main loop ends: Godot `quit()` makes `Main::iteration()` return true, and closing the app makes `appletMainLoop()` return false. When a request is active, an `atexit` handler calls the same function for a direct `exit()`. On the normal path that handler does nothing, because `shutdown` already ran.
- **Failure.** If the first set returns an error, the request is dropped. No retries, nothing to restore. If the service cannot be opened at all, the game logs that the request was not applied.

## 6. Log lines

```
[SWCLK] set cpu=1785 rc=0x0 origem=arg antes=1020.0MHz modo=portatil
[SWCLK] boot t=0.0s cpu=1785.0MHz gpu=307.2MHz emc=1331.2MHz modo=portatil perf_mode=0 api=clkrst rc=0x0/0x0/0x0
[SWCLK] periodico t=10.0s cpu=1785.0MHz ...
[SWCLK] reaplicar cpu=1785 rc=0x0 lido=1020.0MHz modo=dock
[SWCLK] restaurar cpu=1020.0MHz rc=0x0 modo=portatil
[SWCLK] fim t=…s cpu=1020.0MHz ...
[SWCLK] set cpu=1700 recusado (arg): fora da lista 1020,1224,1428,1581,1785 MHz; clock nao alterado
[SWCLK] set gpu=768 nao aplicado: acima de 460 MHz no modo portatil
```

The format comes from the strings in the binary; the `set`, `boot`, `periodico` and `reaplicar` lines were seen on the console (section 7). The strings stay in Portuguese, like the other platform log lines. `origem` is `arg` (nxlink or `args.txt`) or `arquivo` (`data/*_mhz`).

## 7. Verification

### 7.1 Without a console

- Both templates built incrementally on `pba-work`: debug and release each recompiled `os_switch.cpp` and `clock_log_switch.cpp` only (SCons 13 s for the release), with no compiler warning from the new file.
- Both `.nro` files have the `NRO0` header, and their icon (`a1c0a008fec9…`), NACP (`85f2d3124de5…`, 0.6.2a) and romfs (`b6a7d9a60e31…`) match `release-nro`.
- All the new format strings are present in both binaries. `[BOOT]` appears in the debug one only, as before.

### 7.2 On the console (release template, handheld, game 0.9.0 with the v20 `.pck`)

- [FACT] `set cpu=1785 rc=0x0`, and the `boot` and `periodico` lines show `cpu=1785.0MHz`. A homebrew launched by hbloader can set the clock through `clkrst`.
- [FACT] `set gpu=460 rc=0x0`, and the lines show `gpu=460.8MHz`.
- [FACT] Once, about 115 s in, the HOS dropped the CPU to 1020 MHz. The `reaplicar` line restored 1785 MHz within the 10 s tick.
- [FACT] Opened through the forwarder, the game reads `data/cpu_mhz` and `data/gpu_mhz`. The owner checked it in Status Monitor: 1785/460.
- Not captured: the `restaurar` line on exit, because nxlink's stdout closes before it is printed.

Measurements (release, handheld):

| | 1020/307 | CPU 1785 | CPU 1785 + GPU 460 |
|---|---|---|---|
| boot to map | 33.2 s | 20.9 s | 19.5 s |
| map, first 40 s | 59.5 ms | 46.9 ms | 40.0 ms |
| map, 40 to 80 s | 47.8 ms | 46.2 ms | 36.0 ms |

Passes 3 and 4 were short (110 to 130 s). The CPU clock shortens the boot; the map frame time barely moves with the CPU after the first 40 s and drops with the GPU clock, so the map is GPU-bound.

### 7.3 Still open

1. Whether `restaurar` brings the CPU back to 1020 MHz on exit through Godot `quit()` and through HOME → close (the line was not captured). After a crash nothing is restored. It is untested whether the system resets the clock by itself at the next launch or mode change.
2. When else the system resets the clock (dock, sleep, focus loss), beyond the one drop seen at ~115 s.
3. Docked numbers. With `gpu_mhz=460`, docked play runs the GPU below its 768 MHz default (section 2).
4. Temperature and battery drain at 1785 MHz in handheld mode.

## 8. Source of the change and rebuild

- Tracked source: `patches/bavvtm-30230a1-platform-overlay.patch`. It holds every port change to bavvtm's `platform-overlay/`: `clock_log_switch.{h,cpp}` with this clock request, `perf_log_switch.{h,cpp}` (`--perf-log`), `NetSocketSwitch` and `switch_net_policy.h`, and the matching edits to `SCsub` and `os_switch.cpp`. Applied to a clean bavvtm `30230a1` checkout, it reproduces the overlay that built `release-nro2` and `debug-nro5` file for file (the only extra file on the build volume is the generated `romfs/applet_splash.rgba.z`).
- Build step: `tools/template/build_templates.sh`. It runs in the `pba-switch-build` image (`build-env/Dockerfile`) with the `pba-work` volume on `/work` and the repository on `/port`, checks that the bavvtm clone is at `30230a1`, applies the patch once, and runs the same SCons arguments, strip and `elf2nro` inputs as before:

  ```
  docker run --rm -v pba-work:/work -v "$PWD":/port:ro pba-switch-build \
    bash /port/tools/template/build_templates.sh release debug
  ```

  `release` gives the `release-nro2` template and `debug` the `debug-nro5` one, as `pba-template-<target>.nro` in the volume's `bav/build/`. The icon, NACP and romfs come from the volume's `nro-assets/` and are not in the repository.
- Pending: the script has not yet run end to end. The full rebuild and the sha256 comparison with `release-nro2` and `debug-nro5` (section 1) are still to do.
