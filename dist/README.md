# Pokémon Battle Advanced on the Switch (homebrew): SD install

Personal use. A fan game with Nintendo material: **do not distribute** these files.
**Not tested on a real Switch.** The files were generated and validated by header only (see `docs/BUILD.md`).

> **There is a v2** (section "v2" below, folder `v2/`), which fixes the crash caused by missing textures. Prefer v2.

## Files

Folder `PokemonBattleAdvanced/` (here in `dist/`):

| File | Size | sha256 |
| --- | --- | --- |
| `PokemonBattleAdvanced.nro` | 91 692 312 B | `9c19c38fc68e25c5f3cbf7a226d81ce029ff615c21a7ba8e0a2293de5bb201d2` |
| `PokemonBattleAdvanced.pck` | 352 431 288 B | `6453cd3ab0d7dd1a8cbe9eb0fda1a9cab7a5520e869a9979f092e86d5e858186` |

Both must come from the same generation: always replace them together.

## Install

1. Console with Atmosphere/hbmenu. SD card with ~1 GB free.
2. Copy the whole folder to the SD, so it ends up as:
   ```
   sdmc:/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.nro
   sdmc:/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.pck
   ```
   The `.pck` must have the **same base name** as the `.nro` and sit in the same folder; that is how the engine finds it.
3. Open the hbmenu in **title mode**: hold **R** while starting a game. From the Album the homebrew gets little RAM and the game does not open.
4. Pick "Pokémon Battle Advanced". The first boot may show a black screen for about 20 s or more while the shaders compile (cache written to the SD). Do not close it.

Game data (saves, `key_bindings.cfg`, shader cache) stays in the game's own folder, `sdmc:/switch/PokemonBattleAdvanced/` (subfolders `data`, `config`, `cache`).

## Default controls (Switch labels)

| Action | Button |
| --- | --- |
| Confirm / interact | A |
| Back / inspect | B |
| Menu | + |
| Registered | − |
| Run (world) / Ride | Y / X |
| Moves (battle) | A B X Y (diamond, positional) |
| Sprint / Jump (battle) | L / R |
| Party ring / Items (battle) | ZL / ZR |

## Differences from the PC version

- Cable Club (online trade/battle): **disabled** (WebRTC does not exist on the Switch).
- Discord and external links (Patreon): removed.
- 3D physics: Godot Physics (the template does not include Jolt).
- Resolution and handheld/docked mode are handled by the platform (720p handheld, 1080p docked).

## Generating and installing the NSP on the Switch (optional)

The NSP is a shortcut (forwarder) that puts the game on the console's Home screen. It **does not contain the game**: it only opens the `.nro`. The `.nro` and the `.pck` are still required on the SD, in `sdmc:/switch/PokemonBattleAdvanced/`, with these names. If you move, rename or delete the `.nro`, the forwarder stops opening (the path is stored in it).

**Nothing in this section was tested on a real Switch.** The steps come from reading the tool's source code (tag 0.0.8), not from running it.

Tool: `tools/nsp-forwarder.nro` (TooTallNate/switch-nsp-forwarder 0.0.8, MIT license).

| File | Size | sha256 |
| --- | --- | --- |
| `tools/nsp-forwarder.nro` | 11 585 582 B | `c668d6cf665ec8f38faf6288d7767df2ca3796bb0502ac25a5ae20eeecd4bdb5` |

Checked on the Mac: `NRO0` header, size and sha256 equal to those from the GitHub releases API. The file was not run.

Steps:

1. Install the game first, as in the "Install" section above (`.nro` and `.pck` in `sdmc:/switch/PokemonBattleAdvanced/`).
2. Copy `tools/nsp-forwarder.nro` to `sdmc:/switch/` (directly in that folder, not in a subfolder).
3. Open the hbmenu in **title mode**: hold **R** while starting a game. From the Album the tool shows "Applet Mode" and refuses to run, because it needs full memory.
4. Open "NSP Forwarder Generator". On the first screen, pick the forwarder type for a regular NRO (not RetroArch).
5. In the app list, select `Pokémon Battle Advanced`. The tool lists the `.nro` files in `sdmc:/switch/` and one folder below. If the game does not appear, press **X** and browse to `sdmc:/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.nro`. Confirm with **A**.
6. On the edit screen, check:
   - `NRO Path` must be exactly `/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.nro` (with the `sdmc:` prefix the tool shows);
   - name, author and version come from the `.nro` (name "Pokemon Battle Advanced", version `0.6.2a`);
   - the `Title ID` is computed from the path, so the same path always gives the same ID. Do not change it without a reason.
7. Pick one of the options:
   - **X, Install Forwarder**: generates the NSP and installs it directly to the SD card.
   - **Y, Save Forwarder**: writes `Pokemon Battle Advanced [<TitleID>].nsp` to the SD root, for you to install later with DBI, Tinfoil or Goldleaf.
8. At the end "Success" appears. Exit with **+** and go back to the HOME menu: the icon should be there. When opened, the game starts as it does from the hbmenu (first boot with a black screen for ~20 s or more).

Requirements and risks:

- **Keys:** the tool looks for `sdmc:/switch/prod.keys`. Without that file, the code tries to derive the header key through the console's own `spl` service, so `prod.keys` should not be needed. If the `"prod.keys" File Not Found` screen appears, the derivation did not work on that system or Atmosphere version; in that case you need to dump your own console's `prod.keys` (Lockpick_RCM) and put it in `sdmc:/switch/prod.keys`. Do not look for third-party keys.
- **Sigpatches / sys-patch:** the NSP comes out without a Nintendo signature. Installing and opening it requires sigpatches or sys-patch active in Atmosphere, compatible with your firmware. This is an assumption based on how NSP forwarders work in general; the tool's code does not check for or install patches. Without them, expect an install error or "The software was closed because an error occurred".
- **Ban:** installing an unsigned NSP is the practice the NTON documentation associates with an online ban risk. Since the console stays offline, the risk is lower, but not zero if it ever connects.
- **Firmware:** the tool's README and code do not state a minimum firmware. The sister project NTON cites firmware 12.0.0 or newer for the same kind of forwarder; treat that as a reference, not a guarantee.
- **Storage:** the installed NSP lives on the SD and takes a few MB. Game data stays in the `.nro` folder, not in a system save.

Uninstalling the forwarder (the tool's code has no uninstall function; use the console's manager):

1. On the HOME menu, select the icon, press **+** or **−** and go to Options, Manage Software, Delete Software.
2. Or delete the title with DBI, Tinfoil or Goldleaf (installed titles manager).
3. Deleting the forwarder does not delete `sdmc:/switch/PokemonBattleAdvanced/`; saves and cache stay there. Remove the folder by hand if you want everything gone.
4. If you generated it with **Y**, also delete the `.nsp` from the SD root.

If the forwarder opens and closes right away: the `.nro` is not at the stored path or the SD is not inserted. Open the game from the hbmenu (R) to confirm the problem is the forwarder.

## v2: fix for the textures that did not load (phase 6)

**Use v2 instead of v1.** v1 crashes when loading 244 textures (`No loader found for resource:` and then a crash in `PackedScene::instantiate`; analysis in `docs/DEBUG-CRASH.md`). **Not tested on a real Switch.**

Folder: `dist/v2/PokemonBattleAdvanced/` (v1 in `dist/PokemonBattleAdvanced/` was left as it was).

| File | Size | sha256 |
| --- | --- | --- |
| `PokemonBattleAdvanced.nro` | 91 692 312 B | `9c19c38fc68e25c5f3cbf7a226d81ce029ff615c21a7ba8e0a2293de5bb201d2` |
| `PokemonBattleAdvanced.pck` | 594 435 560 B | `74271495b6d080fad8197498ebc0a029616cc5b62feabfbdd4fe930bf547b21e` |

- The `.nro` is **the same as v1** (same sha256): the template did not change, only the `.pck` and the scripts inside it.
- The `.pck` grew by 242 004 272 B (v1: 352 431 288 B). The FAT32 file limit is 4 294 967 295 B; 3 700 531 735 B remain. If the SD is exFAT, there is no such limit.
- Install as in the "Install" section: copy the `v2/PokemonBattleAdvanced/` folder to `sdmc:/switch/PokemonBattleAdvanced/`, **replacing the `.nro` and the `.pck` together**. The saves in `data/` stay as they are.

What changed (details in `docs/CHANGES.md`, v2 section):

- The 244 VRAM textures now go into the `.pck` in the `s3tc` and `etc2` variants. The engine uses the first variant the driver says it supports. If NVK reports only `astc`, those 244 fail again (unlikely on Maxwell; the v2 log shows what it reports).
- If a `.glb` model or scene is missing, the game logs the path (`[props] MISSING model <caminho>`) and continues with an empty object, instead of crashing.
- The log (`logs.txt`) gained lines prefixed with `[DBG]`: device features (`s3tc`, `etc2`, `astc`, `bptc`, `threads`, number of CPUs), the time at which each autoload finishes loading, and the start and end of the Prewarm. They do not change behavior.

Verified on the Mac (without the console): in the packages, all 8 764 textures have a `.ctex` file present (v1 had 8 520); in a sweep that loads 19 984 resources from the `.pck`, v2 has 4 failures (lab scripts that already failed in v1) against 590 in v1. Only the console confirms: that the textures show up, which variants NVK accepts, how long the boot takes and whether the crash is gone.

## Newer mobile versions (v15, v15b, v16, v17, v17b, v18, v18b, v19, v20)

From v9 on, only the `.pck` changes. The `.nro` for all of them is the one in `dist/v9-mobile/PokemonBattleAdvanced/`. Install the chosen `.pck` together with that `.nro`, in the same folder and with the same base name. **None of these versions was measured on the console after the build**, except v15 and v16.

| Version | `.pck` folder | Size | sha256 |
| --- | --- | --- | --- |
| v15 | `v15-mobile/PokemonBattleAdvanced/` | 594 645 856 B | `3b12d6dab954c43534a6bea1215058239992a63cdeaa3c0f38370e3afd5f8a8a` |
| v15b | `v15b-mobile/PokemonBattleAdvanced/` | 594 676 924 B | `e8651fdb8af57a39cd9ff1ac5eb00850edb43a066c3de1b42dbfe9880076b8dc` |
| v16 | `v16-mobile/PokemonBattleAdvanced/` | 594 685 244 B | `40e70bd8852e75a1f83c4cb4e86430daa6f9d28d248c11ee0a44195fb2904681` |
| v17 | `v17-mobile/PokemonBattleAdvanced/` | 594 690 220 B | `b8952f2c2487718cb825da69e16da30bb2f8d0309da47a878fea489231e21a64` |
| v17b | `v17b-mobile/PokemonBattleAdvanced/` | 594 690 460 B | `ddab27661a5ffda999ff6920d96ad82595549b75583b971a10c678cd30a46856` |
| v18 | `v18-mobile/PokemonBattleAdvanced/` | 594 694 668 B | `6206c14f5212087ac99699f3bf106dbcbc338bca518ca1be01a924eaf0da96c9` |
| v18b | `v18b-mobile/PokemonBattleAdvanced/` | 594 700 556 B | `f30d175243970705d9a1a18d657f8997b8cddf4b1fce1af17cc59d138e9c30f1` |
| v19 (game 0.9.0) | `v19-mobile/PokemonBattleAdvanced/` | 766 185 536 B | `ff69409ccc05cc8ceb818f47385bf947f4f7132d82162350ec60ff1d9e28a350` |
| v20 (game 0.9.0) | `v20-mobile/PokemonBattleAdvanced/` | 766 190 648 B | `113947c9c44580b8282feeda09ea2d534e4c6777d7cc3083f28fff6bb19790b9` |

- v15b: the dirt path and the water SDF load again (masks exported raw). Details in `docs/OPT-V15B.md`.
- v16: script cost cuts in the building fade, the move buttons, the player focus and the companion. Each cut can be turned off with `--no-cut=<chave>` (in `args.txt`) or with the file `data/no_<chave>`. Details in `docs/OPT-V16.md`.
- v17: entering interiors no longer loads each furniture model twice on the main thread, the room models come on a thread behind the loading screen, and the scene unload records its time in two parts (`[DBG7] unload_split`). Turn off as in v16 (`--no-cut=<chave>` or `data/no_<chave>`). Details in `docs/OPT-V17.md`. **Freezes when entering the Viridian Center on the console; use v17b.**
- v17b: fixes v17's `cut_room_preload`, which on the console's release template raised a `SCRIPT ERROR` while preparing the room and paused the game. Turn off as in v17. Details in `docs/OPT-V17B.md`.
- v18: when entering an interior, the overworld is kept stored, paused and hidden, and comes back whole on exit, without rebuilding the map. It uses more memory inside the interior (an estimated ~490 MB static on the Switch). Turn off with `--no-cut=cut_keep_overworld` (in `args.txt`) or with the file `data/no_cut_keep_overworld`. Details in `docs/OPT-V18.md`.
- v18b: keeps the materials of the last 4 interiors visited, so leaving an interior does not wait for pending shader compilations (the 14.8 s frame on the first exit from the Viridian Center) and coming back does not recompile. Costs about 2 MB of static memory on the Mac. Turn off with `--no-cut=cut_keep_room_mats` (in `args.txt`) or with the file `data/no_cut_keep_room_mats`. For diagnostics, `--cut=dbg8_free` or the file `data/dbg8_free` turns on the instrumented unload (slower). Details in `docs/OPT-V18B.md`.
- v19: the same port and the same cuts as v18b on game 0.9.0 (new areas, such as Cerulean Cave and Seafoam). The `.pck` is 766 MB. Works with the v9 `.nro` and with the `debug-nro3` one (same 4.7.2 engine). A 0.6.2 save continues on 0.9.0 (tested on the Mac). On the Switch, IMPORT / EXPORT in the title menu only shows a notice. Turn cuts off as in v18b. Details in `docs/OPT-V19.md`.
- v20: v19 with three new map cuts (`cut_cm_once0`, `cut_log_lazy`, `cut_wild_mark_tex`) and the `[DBG9]` log (long frames, a summary every 30 s, shader zoo and cache). The first session after switching from 0.6.2 to 0.9.0 recompiles shaders (frames of about 10 s on the loading screen); later ones do not. Each cut turns off with `--no-cut=<chave>` (in `args.txt`) or with the file `data/no_<chave>`; `--no-cut=dbg9` turns the log off. Details in `docs/OPT-V20.md`.

## Release `.nro` (recommended for play)

`dist/release-nro/` holds the release template (`-O3`) with the `[SWCLK]` line; `dist/debug-nro4/` is the matching debug build, for measuring with the profiler. Both run any `.pck` from v9 on. Install the release `.nro` with the v20 `.pck` in the same folder and with the same base name:

```
sdmc:/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.nro   (dist/release-nro/)
sdmc:/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.pck   (dist/v20-mobile/PokemonBattleAdvanced/)
```

On the console, game 0.9.0: map about 21 fps on release against about 13 fps on debug, and a boot of 30.8 s against 37.8 s on the second session. Details in `docs/RELEASE-NRO.md`.

`dist/release-nro2/` (and `dist/debug-nro5/` for debug) add the CPU/GPU clock request. To raise the clocks when the game is opened from a forwarder, put one number in `data/cpu_mhz` (for example `1785`) and, optionally, one in `data/gpu_mhz` (for example `460`). On the console, handheld, CPU 1785 + GPU 460 brought the boot to the map from 33.2 s to 19.5 s. `460` is below the 768 MHz docked default, so leave `data/gpu_mhz` out if you play docked. Details in `docs/CPU-CLOCK.md`.

## If something fails

- Console error screen: report in `sdmc:/atmosphere/crash_reports/`.
- Black or broken textures: may be missing ETC2/ASTC support in the driver; report it to try the pck with S3TC/BPTC.
- To pass arguments to the engine, create `args.txt` in the game folder.
