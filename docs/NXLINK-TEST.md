# Testing PBA on the Switch through nxlink (2026-12-02)

Verification and a test script only. No new build, nothing written to the SD, nothing installed, no commit. To compile `nxlink.c` I used only a scratch folder (outside the project and the PATH).

Tags: [FACT] seen in the code or in the file, with the reference; [SOURCE] a claim from external documentation; [HYPOTHESIS] not verified.

## Short answer

**Yes, the current `.nro` already sends stdout/stderr over Wi-Fi without recompiling.** There is no need to copy the `.nro` to the SD or restart the Switch to see the log: sending the `.nro` through the hbmenu netloader is enough.

**The `.pck` does not go over nxlink.** It must be on the SD. Swapping the `.pck` still requires copying to the SD (or FTP, see the section "Swapping the .pck").

## Q1. Does the template call `socketInitializeDefault()` and `nxlinkStdio()`?

**Yes.** [FACT] `platform-overlay/godot_switch.cpp`, function `main()`, lines 17–25 (repository `bavvtm/godot-platform-switch`, default branch, read on GitHub):

```cpp
int main(int argc, char *argv[]) {
	csrngInitialize();
	socketInitializeDefault();
	if (nxlinkStdio() < 0) {
		nx::init_file_logging_from_argv(arg0);   // fallback: <folder of the .nro>/logs.txt
	} else {
		setvbuf(stdout, nullptr, _IONBF, 0);
		setvbuf(stderr, nullptr, _IONBF, 0);
	}
```

- Without nxlink, it falls back to `logs.txt` in the `.nro` folder (`switch_wrap.cpp:120`, `init_file_logging_from_argv`). That is the `logs.txt` the project already reads.
- `socketExit()` is on lines 88 and 144.
- The commit we use is `30230a14` (BUILD.md). I read the current HEAD on GitHub, not that exact commit. [HYPOTHESIS] that `godot_switch.cpp` did not change between the two; Q3 checks the binary.
- There is no insertion point to propose: it already exists.

[FACT] In `release`, the `TRACE(...)` calls (`[BOOT] ... ms`, `After Main::setup`) are removed: `switch_wrap.h:19-23` only enables them with `DEBUG_ENABLED` or `ENABLE_NXLINK`. Neither is defined in our release builds (`detect.py` only defines `DEBUG_ENABLED` for `template_debug`; `grep ENABLE_NXLINK` only shows up in the `#if`s). So nxlink brings what the game prints (`print`, `push_error`, `[DBG] ...`) and Godot's messages, but not the template's `[BOOT]` lines.

## Q2. DemoxDev/godot-switch-template versus bavvtm

Sources: `README.md`, `docs/porting-notes.md`, `platform/switch/nx_wrap.cpp`, `display_server_switch.cpp` (HEAD).

| Point | DemoxDev | bavvtm (our `.nro`) |
| --- | --- | --- |
| `socketInitializeDefault()` + `nxlinkStdio()` | Yes, `nx_wrap.cpp:116-125` | Yes, `godot_switch.cpp:19-20` |
| Log fallback on the SD | `<pasta>/log.txt`, each line with `[ssss.mmm]` since boot (`nx_wrap.cpp:31-34`) | `<pasta>/logs.txt`, no timestamp |
| Slow frame | `PROFILE: slow frame N ms` for frames > 100 ms (`display_server_switch.cpp:119`) | Does not have it |
| `mkdir` of the app folder | Yes | Yes (`ensure_dir`) |
| `gl_selftest` file | Yes | No |
| Renderer | **GLES3 only (Compatibility); "The engine binary has no Vulkan"** | Vulkan NVK (Mobile and Forward+) |
| Package | `game.pck` fused into the romfs | `.pck` next to the `.nro`, or fused |
| Emulator | Mentions Eden for fast iteration | Does not mention one |

[FACT] What can be reused are two ideas, not code (Demox does not run our renderer):
1. **Timestamp per line** in the log. We already have `DbgTick` in GDScript; `Time.get_ticks_msec()` in the `print` gives the same without recompiling.
2. **`PROFILE: slow frame`**: can be reproduced in GDScript with `_process(delta)` and `if delta > 0.1: print(...)`. The diagnostic builds (v3-diag onward) already measure this (DEBUG-PERF.md); I did not confirm whether they already print the 100 ms threshold.

For nxlink itself, bavvtm does the same as Demox. [SOURCE] bavvtm's own README credits Demox for the POSIX shim references.

## Q3. Does the current `.nro` already have nxlink?

**Yes.** [FACT] `dist/PokemonBattleAdvanced/PokemonBattleAdvanced.nro`, sha256 `9c19c38fc68e25c5f3cbf7a226d81ce029ff615c21a7ba8e0a2293de5bb201d2` (same as v2…v7b; all of them reuse this `.nro`).

- `strings -a … | grep -F _NXLINK_` finds **1** occurrence, in sequence with `soc:`, `_NXLINK_`, `stdnull`, `sdmc` (string offsets 305259–305263). It is the text of `nxlinkSetup`/`nxlinkStdio` and of the libnx devoptabs.
- [FACT] libnx code (`nx/source/runtime/nxlink.c`, 23 lines): `nxlinkSetup()` looks in `__system_argv[argc-1]` for a 16-character string with `_NXLINK_` at position 8 (8 hex digits of the Mac's IP + `_NXLINK_`), and stores the IP in `__nxlink_host`.
- Strings from our code in the binary: `logs.txt` (1), `args.txt` (2), `CPU-Boost (1785` (1), `romfs:/game.pck` (1). `[BOOT]` and `After Main::setup`: 0 (expected in release, see Q1). This matches the `godot_switch.cpp` I read and indicates the `.nro` comes from that code.
- The binary is stripped: `nxlinkStdio` and `socketInitializeDefault` do not appear as symbol names. The service strings (`bsd:u`, `nifm`) also do not appear in `strings`; libnx stores them in 8-byte fields that `strings` does not split. [HYPOTHESIS] that their absence proves nothing. The proof is: the source code calls both functions unconditionally and `_NXLINK_` is in the binary.
- I did not run the `.nro`. Only the test on the Switch confirms stdout arriving.

## Q4. `nxlink` on the Mac

- [FACT] devkitPro is not in `/opt/devkitpro`; `nxlink` is not in the PATH; `brew search nxlink` and `brew search devkitpro` find no nxlink package (only similar, unrelated names).
- [FACT] `nxlink` comes from `switchbrew/switch-tools` (`src/nxlink.c`, 734 lines). Real dependency: **zlib** (`#include <zlib.h>`) and the POSIX socket headers. It uses `getopt_long` and `poll`. On macOS 27 with the Command Line Tools, the SDK's zlib is enough.
- [FACT] **I compiled it by itself, in a scratch folder, without installing anything:**

  ```
  mkdir -p <scratch>/out
  cc -O2 -o <scratch>/out/nxlink <scratch>/nxlink.c -lz
  ```

  Result: 1 warning (`-Wpointer-sign` in `getsockopt`, line 126), no error, a 53 416 B arm64 Mach-O binary; `nxlink --help` prints the help. The scratch copy may disappear; to repeat, download `https://raw.githubusercontent.com/switchbrew/switch-tools/master/src/nxlink.c` and run the `cc` above in a new folder.
- It needs no devkitPro, autotools or Docker. switch-tools' `configure.ac` requires zlib and lz4, but lz4 serves other tools in the package (`nxlink.c` only includes `zlib.h`).
- [HYPOTHESIS] Alternative without compiling: Docker (colima) with the `devkitpro/devkita64` image already has `nxlink` in `/opt/devkitpro/tools/bin`, but the container would have to be on the same network as the Mac for `-s` (the Switch connects back to the Mac's IP on port 28771). That is more fragile than compiling; colima is stopped right now (`docker ps` does not connect).
- [FACT] `nxlink` options: `-a <ip>` (the Switch's address; without it, it broadcasts), `-r <n>` retries, `-p <caminho>`, `--args <texto>`, `-s` (after sending, opens a TCP server on port 28771 and prints stdout).
- Network: the Mac and the Switch on the same network; inbound TCP port 28771 on the Mac. [HYPOTHESIS] the macOS firewall asks on the first run; if it is on, allow `nxlink`.

## Q5. How nxlink handles the `.pck`, `user://` and `args.txt`

**`nxlink` sends a single file, the `.nro`.** [FACT] `nxlink.c:551` uses `argv[optind++]` as the only file. On the Switch side, `netloader.c:418-426` accepts `.nro`; any other extension falls into "fileassoc" and gives `File-extension/filename not recognized` if there is no association. So the `.pck` (352 MB on v1, 594 MB on v2+) **must be on the SD**. The `.nro` compresses to about 33 MB (zlib level 6, measured in memory on the Mac); nxlink sends the compressed stream. [HYPOTHESIS] 20 to 60 s per send on ordinary Wi-Fi.

**Where the `.nro` lands.** [FACT] `netloader.c:408`: `"%s/%s", menuGetRootPath(), filepath`, and `menu.c:436` defines `rootPath` as `<sdmc:>/switch`.
- Without `-p`: nxlink sends only the file name, so it lands in **`sdmc:/switch/PokemonBattleAdvanced.nro`**.
- With `-p pasta/arquivo.nro`: it lands in `sdmc:/switch/pasta/arquivo.nro`.
- [FACT] **The `-p` trap:** in `nxlink.c:582-593` the test `basepath[strlen(basepath)] == '/'` reads the `\0` terminator and is never true. The `-p` value is used **as the full path, including the file name**. `-p PokemonBattleAdvanced/` with a trailing slash does not append the name. Use `-p PokemonBattleAdvanced/PokemonBattleAdvanced.nro`.
- [FACT] The netloader **does not create folders** (`netloader.c`: no `mkdir`; `open(filepath, O_CREAT|O_WRONLY…)` fails with `ENOENT` if the folder does not exist). `sdmc:/switch/PokemonBattleAdvanced/` already exists in the current install.
- [FACT] hbmenu passes the `.nro` path as `argv[0]` (`netloader.c:420`, `launchAddArg(ad, me->path)`) and the Mac's IP as the last argument (`_NXLINK_`), which libnx strips before `main`.

**How the game finds the `.pck`.** [FACT] `OS_Switch::set_executable_path(argv[0])` (`godot_switch.cpp:104`); Godot looks for `<nome-base>.pck` next to the executable, and `get_app_dir_from_argv` (`switch_wrap.cpp:97-118`) strips the file name from `argv[0]`. With `-p PokemonBattleAdvanced/PokemonBattleAdvanced.nro`:

| Item | Path |
| --- | --- |
| `.nro` sent | `sdmc:/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.nro` |
| expected `.pck` (already on the SD) | `sdmc:/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.pck` |
| `user://` | `sdmc:/switch/PokemonBattleAdvanced/data` (`os_switch.cpp:106-125`: `get_user_data_dir` = executable folder + `/data`) |
| `args.txt` | `sdmc:/switch/PokemonBattleAdvanced/args.txt` (`switch_wrap.cpp:167-184`: reads `<pasta>/args.txt` and, if empty, `romfs:/args.txt`) |
| `logs.txt` (only without nxlink) | `sdmc:/switch/PokemonBattleAdvanced/logs.txt` |

This is the **same layout as the current install**: saves, `key_bindings.cfg` and cache stay where they are. `args.txt` stays as it is (tokens separated by spaces or lines; `#` starts a comment).

Without `-p`, the `.nro` lands in `sdmc:/switch/`, the game looks for `sdmc:/switch/PokemonBattleAdvanced.pck` (does not exist), and `user://` becomes `sdmc:/switch/data`, with new, empty saves. **Always use `-p`.**

[FACT] The arguments nxlink passes after the `.nro` name (or in `--args`) become the game's argv, and `build_setup_args` passes them to `Main::setup` before those from `args.txt` (`switch_wrap.cpp:240-243`). You can pass `--main-pack` or a scene without editing `args.txt`. [HYPOTHESIS] not tested on the console.

## Q6. Clock profile through the netloader

- [FACT] In the project's logs, the process is `Program ID 0100152000022000`, `Process Name hbloader` (DEBUG-DEVICE-LOST.md §8.1). That is the title ID of Mario Kart 8 Deluxe; the owner already uses the 918/230/1065 profile (CPU/GPU/MEM in MHz) for it. [SOURCE] the mapping of the ID to MK8D comes from the owner's knowledge and from the Switchbrew list; I did not check it today.
- [SOURCE] sys-clk chooses the profile by the title ID of the foreground application, in `/config/sys-clk/config.ini`, section `[<TitleID>]`, with the keys `docked_cpu/gpu/mem`, `handheld_cpu/gpu/mem` and `handheld_charging_*` variants (sys-clk README, `retronx-team/sys-clk`). Frequencies in MHz, adjusted to the nearest supported value.
- [HYPOTHESIS, well supported] The netloader **does not change the title**: hbmenu runs inside the `hbloader` process of the "borrowed" title (the takeover one) and hbloader chains the next `.nro` in the same process. So a `.nro` sent through nxlink inherits hbmenu's title ID, and that title's sys-clk profile still applies. I did not see this documented in a single line; confirm it on the console (item 5 of the script).
- To keep the fast profile: open hbmenu **in title mode through the same game as always** (hold R when opening that game) and use the netloader from there. If the owner opens hbmenu from the Album (applet), the process is a different one and the game does not open for lack of RAM (dist README and bavvtm README).
- Config (example; the values are the ones the owner already uses, the section must be the ID of the game they use for takeover):

  ```
  [0100152000022000]
  docked_cpu=918
  docked_gpu=230
  docked_mem=1065
  handheld_cpu=918
  handheld_gpu=230
  handheld_mem=1065
  ```

  [SOURCE] The sys-clk README caps the GPU clock in handheld mode at 460 MHz (614 MHz on Mariko), and mem/CPU have no cap; 230 MHz of GPU is within the limit. Do not edit `config.ini` unless the owner asks; it is a console file.
- [FACT] The game requests `appletSetCpuBoostMode(ApmCpuBoostMode_FastLoad)` at startup (`godot_switch.cpp`, "CPU-Boost (1785 MHz)"), and the `.nro` contains that string. This applies during loading, independently of sys-clk.

## Q7. Emulators on the Mac

- [SOURCE] **Eden** (`eden-emu.dev`): "available for Linux, Windows, macOS, Android"; the repository (`git.eden-emu.dev/eden-emu/eden`) has a commit from 2026-11-30 "Add a macOS cross toolchain (#4835)". It compiles for macOS; I did not confirm the performance or the GPU used.
- [SOURCE] **Ryubing/Ryujinx** (`ryujinx.app`): "macOS: Only Apple Silicon Macs are properly supported". The repository README cites Vulkan/Metal via MoltenVK, "macOS Big Sur (Apple Silicon)" as the minimum requirement.
- [SOURCE] Demox says they tested the template "in the Eden emulator" and uses Eden for fast iteration, but only with **GLES3**. In the notes: "Runs the real guest Mesa, so GL behavior matches the console; GPU and CPU speed do not". Eden logs shader translation errors that the console does not have.
- **I found no report of a `.nro` with Vulkan/NVK (our case) running on Eden or Ryubing.** The libnx/mesa-switch NVK talks to Horizon's `nvdrv` (nvmap, nvgpu: GPFIFO, channels, compute). [HYPOTHESIS] the emulators implement the subset of ioctls that commercial games use, and NVK may use others; the result is only known by testing. If Vulkan fails on the emulator, that proves nothing about the console.
- [HYPOTHESIS] Even if it ran, the value would be for logic (menus, scripts, scene flow), not for performance: Demox themselves warn that "its timings are not representative". PROFILE-MAC.md already exists for the relative CPU/GPU cost on the Mac, and native Godot on the Mac covers the logic without an emulator.
- I did not search forums or issues (the environment's web search was unavailable and the GitHub issues API does not cover repositories hosted outside GitHub). Declared gap.

## Script for the owner (exact commands)

Before, once:

1. **Compile nxlink on the Mac** (one file, nothing installed; a new folder of your choice, `<tools-dir>`):
   ```
   mkdir -p <tools-dir> && cd <tools-dir>
   curl -sL -o nxlink.c https://raw.githubusercontent.com/switchbrew/switch-tools/master/src/nxlink.c
   cc -O2 -o nxlink nxlink.c -lz
   ./nxlink --help
   ```
   The `-Wpointer-sign` warning is expected. (I already compiled a copy in a scratch folder, but it may be cleaned up.)
2. **Make sure the `.pck` is on the SD** at `sdmc:/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, from the version you want to test (as today). The `.nro` already there can stay; the netloader replaces it.
3. Find the Switch's IP: System Settings > Internet > Connection Status. Mac and Switch on the same network.

For each test (without restarting the Switch):

4. **On the Switch:** open the takeover game **holding R** until hbmenu appears (title mode; the same path as always, to keep the sys-clk profile). Press **Y** ("NetLoader" label in the corner of the screen). The screen shows "NetLoader active" with the Switch's IP and port 28280.
5. **On the Mac**, in the `nxlink` folder (`<repo>` is the root of this repository):
   ```
   cd <tools-dir>
   ./nxlink -a <IP-do-Switch> -s -p PokemonBattleAdvanced/PokemonBattleAdvanced.nro <repo>/dist/PokemonBattleAdvanced/PokemonBattleAdvanced.nro 2>&1 | tee <repo>/work/nxlink-$(date +%H%M%S).log
   ```
   - `-a` skips the broadcast. `-p …` keeps the current layout (see Q5). `-s` opens the server and shows stdout. `tee` keeps the log.
   - If macOS asks about incoming connections, allow them.
   - The send takes tens of seconds (≈33 MB compressed). The Switch starts the game by itself when it finishes.
6. The boot still takes about 20 s of black screen (shaders). stdout appears on the Mac during the boot.
7. **To stop:** close the game on the Switch (HOME) or `Ctrl+C` on the Mac. For a new round, go back to step 4 (R on the takeover game, Y). There is no need to restart the console or remove the SD.

Checks on the first test (each one is a hypothesis until it happens):
- (a) the lines `CPU-Boost (1785 MHz) at main start: success` and the `[DBG] ...` lines appear on the Mac;
- (b) saves and config are the same as before (`user://` in `…/PokemonBattleAdvanced/data`); if they come up empty, the `-p` was wrong;
- (c) performance matches the rounds in which the `.nro` was opened directly from hbmenu (inherited sys-clk profile);
- (d) if nothing appears on the Mac, the `logs.txt` on the SD will still have the log (the code's fallback).

### Swapping the `.pck`

nxlink does not send a `.pck`. Options, from least to most work:
- Copy it to the SD, as today (card reader or DBI/hbmenu USB-MTP). Without restarting the Switch it is not possible to swap the SD with the game open; close the game first.
- [HYPOTHESIS] An FTP server on the Switch (for example sys-ftpd-light, or ftpd as homebrew) would allow sending the `.pck` over Wi-Fi without removing the SD. Not researched or tested; 594 MB over Wi-Fi takes minutes.
- Avoid swapping the `.pck`: if the change is only a small GDScript one, [HYPOTHESIS] a small additional pack could be loaded through `--main-pack`/`args.txt`, but that changes the build flow and **requires the owner's decision**; I am not proposing it now.

## What would require recompiling the `.nro`

Nothing is required for the script above. Optional improvements, all in the same `template`, with estimated effort [HYPOTHESIS]:

| Change | Where | Effort |
| --- | --- | --- |
| Timestamp per line in stdout/log (like Demox) | `switch_wrap.cpp`, `_log_write_cb` and the `else` branch of `main()` (today only unbuffered `setvbuf`) | Small: a few lines; rebuild of 1 file + link. In the `pba-work` clone/volume and in the `build-env` Docker environment |
| `PROFILE: slow frame` (>100 ms) in C++ | `OS_Switch::run()` (`os_switch.cpp`), in the `Main::iteration()` loop | Small, but the GDScript equivalent already solves it |
| Turn on `ENABLE_NXLINK` to get the `[BOOT] ... ms` lines in release | `detect.py` (`CPPDEFINES`) | Small; recompiles everything that includes `switch_wrap.h`: the final 91 MB link |
| `debug` template | `./build.sh godot debug` | Medium to large: only `release` was compiled (BUILD.md phase 2), not debug; Docker/colima has to come up (8 CPU, 12 GiB) and the Godot build takes much longer than the link |

Any rebuild requires a proven cause first. None of them is needed to see stdout.

## Recommendation

1. **Run the script's test now, without recompiling.** The `.nro` already calls `nxlinkStdio()`; the cost is compiling one C file on the Mac and one ~33 MB send per round.
2. **Always with `-p PokemonBattleAdvanced/PokemonBattleAdvanced.nro`**, otherwise the saves and the `.pck` are not found.
3. Open hbmenu in **title mode (R) through the same takeover game** to keep the sys-clk profile. Confirm on the first test through performance and the log (item (c) above).
4. For changes only in the `.pck`, the gain from nxlink is the live log, not the file swap: the `.pck` still goes through the SD. If that remains the bottleneck, evaluate FTP on the Switch (not tested).
5. **Do not spend time on an emulator for the renderer.** NVK/Vulkan has no report of working on these emulators, and Demox (GLES3) already says their performance does not represent the console.

## What was not verified

- No run on the Switch: stdout arriving, the `-p`, the inherited sys-clk profile and the netloader's Y button (read in the hbmenu code, label `StrId_NetLoader` on the Y key; not seen on screen).
- bavvtm's exact commit `30230a14` (I read HEAD) and the content of the owner's `sdmc:/config/sys-clk/config.ini`.
- Wi-Fi performance during the send; Vulkan/NVK compatibility with Eden and Ryubing; the macOS firewall; FTP on the Switch.
- Emulator forums and issues (web search unavailable).
