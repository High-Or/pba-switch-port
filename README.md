# pba-switch-port

An experimental port of the fan game **Pokémon Battle Advanced** (PBA, built with Godot 4.7) to the **Nintendo Switch running homebrew** (Atmosphere), shipped as a `.nro` plus a `.pck`. This repository holds the documentation, tooling and patch scripts. It does not hold the game.

> **Notice.** This is a personal project. It is not affiliated with the game's author, Nintendo or Game Freak. **No game files, `.pck`, `.nro` or builds are in this repository.** To reproduce the work you need your own legitimate copy of the game and a Switch with homebrew. The `tools/apply_v*.py` scripts contain only short anchor snippets of the original code, used to locate where each change goes.

**About the game.** Pokémon Battle Advanced is a real-time, HD-2D Pokémon fan prototype based on FireRed/LeafGreen, made by The Daigan. The official page, with downloads and devlogs, is on itch.io: <https://thedaigan.itch.io/pba>. This port currently targets game version **0.9.0** (from v19 on; v6 to v18b were built on 0.6.2a). Support the original author there.

The documents under `docs/` are written in English.

## What is being done

The game already boots and runs on the Switch. The current phase is **optimization**: making it run well (frame rate, load time, battles) on the Tegra X1.

- **Build base:** [bavvtm/godot-platform-switch](https://github.com/bavvtm/godot-platform-switch) (MIT), Godot 4.7.2, Mobile renderer (Vulkan through Mesa NVK), compiled in Docker. The game ships as a Godot 4.7.1 package; the port re-exports it as `.pck` format 4 for 4.7.2.
- **Current version:** game 0.9.0 with the v1..v20 optimization chain, run with the **release** template `.nro` (`-O3`). v19 moved the whole chain to 0.9.0: 18 patches applied unchanged, 5 adapted, none dropped (`docs/OPT-V19.md`).
- **`.pck` optimizations:** `tools/apply_vN.py` scripts apply named cuts to a copy of the project. Each cut has a `data/no_<cut>` switch to turn it off, and cuts that change the look are opt-in. Details: `docs/OPT-V6.md` to `docs/OPT-V20.md`. Cuts can also be set per run with `--cut=<cut>` and `--no-cut=<cut>` arguments, which take priority over the `data/` files.
- **Measuring on the console without editing game code:** a debug build of the Godot template with `--remote-debug` over Wi-Fi (through `nxlink`), an editor plugin that records the profiler to CSV (`tools/addons/profiler_export`), a TCP relay that works around a debugger connection drop (`tools/debug_relay.py`), and a `--perf-log` option that writes monitors to a CSV on the SD card. Full flow: `docs/DEBUG-REMOTO.md`.
- **Testing without pulling the SD card:** `tools-nxlink/` sends the `.nro` through the hbmenu NetLoader and captures the log on the PC. A new `.pck` goes over FTP (an FTP server homebrew running on the console, same Wi-Fi network) straight into the game folder. A test cycle is: copy the `.pck` over FTP, open the hbmenu NetLoader, send the `.nro` with `nxlink`, read the log.
- **Clock readout:** both templates print a `[SWCLK]` line with the CPU, GPU and memory clocks and the dock/handheld mode at boot and every 10 s (`docs/RELEASE-NRO.md`).
- **Clock request:** the game can raise the CPU (and optionally the GPU) clock itself through `clkrst`, with `--cpu=<MHz>`/`--gpu=<MHz>` or the files `data/cpu_mhz`/`data/gpu_mhz`, and keeps it applied every 10 s. Results and caveats: `docs/CPU-CLOCK.md`.

## Progress

Frame time after boot (median per 30 s window, measured on the Switch with the remote profiler):

| Version | Median | Notes |
|---|---|---|
| v10 | 107 to 189 ms | baseline of the profiler round |
| v11 | 87 to 95 ms | telemetry only with a key, sliced spawn fill, far fewer log errors |
| v12 | 54 to 61 ms (about 17 fps) | one creature step per frame, simulation LOD, cached loading screen, sky updated every 250 ms |
| v13 | 92 to 120 ms | the round went into a city instead of a route, so it is not A/B with v12. Regressions found: the loading screen stayed up about 44 s longer (music preload waited behind threaded scene loads) and redrew its ball every frame (`PkLoading._draw_ball` 2951 calls, 11.7 s, against 628 calls, 1.0 s in v12); NPC companions always simulated at full rate. Party orbs drew 496 times against 2451 |
| v14 | 79 to 100 ms after 90 s | first round on the fixed route (`docs/ROTA-MEDICAO.md`). The map appeared at 70.8 s (v13: 83.7 s). Loading ball as a `Node2D`, boot music loaded as in v12, NPC companions in the distance LOD. Still open: the loading panel redrew every frame (`PkLoading._draw` 1240 calls, 4.9 s) and party orbs cost 4.8 ms per draw |
| v15 | 59 to 68 ms after 90 s | fixed route, round 104706 (0–90 s: 6 to 22 ms). Costliest script calls: `camera_rig._fade_buildings` 5.9 ms per call, `MoveButton._draw` 3.3 ms per call, `player._process` 2.6 ms. Round 105158 with 540p and `cut_sky_rad`: GPU average 6.3 → 4.7 ms with no gain in frame time, so the GPU is not the limit and script time dominates. The same round froze for 13.7 s after a lost battle (t≈241 s) |
| v15b | pending measurement | dirt path and water SDF masks packed raw again (they were missing from the `.pck` since the first build) |
| v16 | 22.4 s frame entering the Viridian Pokémon Center | cheaper building fade, move buttons redraw only on change, cheaper NPC focus, companion script loaded on a thread, logged overworld unload (sliced unload is opt-in) |
| v17 | pending measurement | entering a building no longer loads each furniture model twice on the main thread; the room's models load on a thread behind the loading screen; the scene unload is logged in two parts; dirt paths cached per zone. On v16 the Viridian Pokémon Center entry froze for 22.4 s (6.3 s of script in `ensure_room`) and the overworld unload took 8.5 s |
| v17b | froze entering the Viridian Pokémon Center (`SCRIPT ERROR` in `_v17_preload_props`) on v17 | fixes `cut_room_preload`: v17 read the furniture defaults with a call that only works in editor builds, so on the console's release template the room preload failed. The v17 unload split shows the 7.3 s are spent freeing the scene (`free_ms`), not removing it from the tree |
| v18 | pending measurement | keeps the overworld alive and hidden inside interiors (`cut_keep_overworld`), so leaving a building no longer rebuilds the map. On the Mac, leaving the Viridian Pokémon Center went from 1.8–3.6 s to 1.2 s; in the Center, static memory goes from 289 MB to 471 MB |
| v18b | pending measurement | keeps the materials of the last 4 interiors alive (`cut_keep_room_mats`), so freeing an interior no longer waits for pending pipeline compilations of its shaders (the 14.8 s frame on the first exit from the Viridian Center) and a second visit compiles nothing. On the Mac, about 2 MB more static memory |
| v19 | see v20 | the same port and cuts as v18b, moved to game version 0.9.0 (new areas such as Cerulean Cave and Seafoam). 18 patches applied unchanged, 5 adapted, none dropped. On the Mac release build, the Viridian Center and Pallet house times are within about 10 % of v18b, and a 0.6.2 save continues on 0.9.0. The `.pck` is 766 MB |
| v20 | overworld about 21 fps (46 ms median) on the release `.nro` | the two ~10 s frames of the first v19 boot were shader compilation in the boot prewarm with the old shader cache; they do not repeat on the second boot. Per-creature cost is the same as v18. Tier-0 creatures skip the second physics tick of a render frame, input log lines no longer flush the SD each time, the wild creature balloon texture is loaded once, and new `[DBG9]` lines log long frames with their pipeline compilations |

The rounds mix scenes (overworld, battle, zone change) and are not a controlled A/B test, so read them as direction only. The `docs/` files hold the details and what is still unverified on the console.

### Release template vs debug template (game 0.9.0, v20 `.pck`, measured on the console)

| Measure | Release `.nro` (`-O3`) | Debug `.nro` |
|---|---|---|
| Overworld | about 21 fps (46 ms median frame) | about 13 fps (76 ms median frame) |
| Boot to map (second boot) | 30.8 s | 37.8 s |
| Entering an interior | 1.6 to 2.7 s | |
| Leaving an interior | 1.75 to 2.0 s | |

The first boot after a content change is slower because the shader cache is rebuilt; the boot numbers above are from the second boot. The release template has no remote debugger or profiler, so profiling rounds still use the debug template. Build details and the `[SWCLK]` line: `docs/RELEASE-NRO.md`.

Done so far: release and debug template builds; Switch controls mapped (A confirms, B goes back, and so on); stubs for what the Switch lacks (Discord, WebRTC); stable remote debugging through the relay; `.pck` versions v6 to v18b on game 0.6.2a, and v19 and v20 on game 0.9.0; the release template measured against the debug template on the console; the `[SWCLK]` clock line; a tool that compares two profiler rounds (`tools/compare_rounds.py`).

## Plan

Open items:

1. **Clocks:** done for handheld. CPU 1785 MHz + GPU 460 MHz cut the boot to the map from 33.2 s to 19.5 s and the map frame from 47.8 ms to 36.0 ms (`docs/CPU-CLOCK.md`). Still open: docked numbers, the `restaurar` line on exit, temperature and battery.
2. **Battle entry:** the first frames of a battle still cost about 0.6 to 1.3 s each (`docs/OPT-V20.md`, section 1.2).
3. **A standalone NSP** with the `.pck` inside (see below).
4. **Switch button glyphs** in the UI instead of keyboard keys.
5. **A license** for this repository's code.
6. **Newer game versions:** v19 moved the port to 0.9.0 with `tools/rebuild_v19_tree.sh`; a later version follows the same steps (`docs/OPT-V19.md`).

## Installing on a Switch

You need a Switch with Atmosphere and the hbmenu, an SD card with about 1 GB free, and your own copy of the game. Because the game is third party, this repository gives you the build recipe, not the files.

1. **Build the files.** Follow `docs/BUILD.md` to build the `.nro` (the Godot Switch template plus `elf2nro`, `nacptool` and an icon). Use the **release** template for play (`target=template_release`, see `docs/RELEASE-NRO.md`); the debug template is only for profiling. Export the game with Godot 4.7.2 and apply the patches with `tools/build_v20_pck.sh` (game 0.9.0, current) or `tools/build_v18b_pck.sh` (game 0.6.2a), as described in `docs/OPT-V19.md` and `docs/OPT-V20.md`.
2. **Copy to the SD card.** Put both files in the same folder with the same base name. The `.nro` and the `.pck` must match the same engine version (4.7.2); any v9 or later `.pck` works with the current `.nro`:
   ```
   sdmc:/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.nro
   sdmc:/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.pck
   ```
3. **Optional `args.txt`** in the same folder, for engine arguments. A working example: `-- --physics-30 --mobile-physics-cap`.
4. **Launch in title mode.** Open the hbmenu by holding **R** while starting a game (applet mode gives the homebrew much less memory and is a poor fit for this game), then start *Pokémon Battle Advanced*.
5. **Save data and logs** go to `sdmc:/switch/PokemonBattleAdvanced/data/`. Files named `data/no_<cut>` turn optimizations off; `--perf-log` writes `perf-NNN.csv` there.
6. **Optional clock boost** (needs the `.nro` from `dist/release-nro2/` or later). To raise the clocks when the game is opened from a forwarder, put one number in `data/cpu_mhz` (for example `1785`) and, optionally, one in `data/gpu_mhz` (for example `460`). `460` is below the 768 MHz docked default, so leave `data/gpu_mhz` out if you play docked. Details: `docs/CPU-CLOCK.md`.

For development, `tools-nxlink/run.sh` sends a new `.nro` over Wi-Fi: press **R** in the title-mode game to open the hbmenu, then **Y** to start the NetLoader. The `.pck` (about 766 MB for game 0.9.0) goes over FTP to the same folder, or through the SD card. The first boot after a new game version rebuilds the shader cache and is about 10 s slower in two frames; that cost does not repeat.

## Building an NSP

An NSP lets the game start from the Home screen like an installed title. Two approaches:

- **Forwarder NSP (works today, no PC keys).** Run [TooTallNate/switch-nsp-forwarder](https://github.com/TooTallNate/switch-nsp-forwarder) on the console, pick the `.nro` and install the forwarder. It only launches the `.nro` from the SD card, so the `.pck` stays where it is and the path is fixed at generation time. Notes in `docs/BUILD.md`, phase 3b. The forwarder is unsigned, so the console needs sigpatches (for example sys-patch). Forwarders carry ban risk if you go online, so keep the console offline.
- **Standalone NSP with the `.pck` inside (not done, not verified).** In principle you can pack the `.nro` as the main executable and the `.pck` in the RomFS with `hacbrewpack`. That needs your own console `prod.keys` (dumped with Lockpick_RCM) and the same sigpatches. The open points are whether the engine can read the `.pck` from `romfs:/`, and how the memory limit behaves as an installed title. We have not tried it.

## Layout

| Folder | Contents |
|---|---|
| `docs/` | plan, build, per-version optimizations (`OPT-V*.md`), remote debugging, diagnostics and research notes |
| `tools/` | patch scripts (`apply_v*.py`), `.pck` build, profiler plugin, debug relay, CSV summary |
| `tools-nxlink/` | `.nro` upload through `nxlink` with log capture |
| `build-env/` | Dockerfile of the build environment |
| `dist/` | READMEs only; binaries stay out of Git |

Start with `docs/PLAN.md` (decisions and sources), `docs/BUILD.md` (how to build) and `docs/DEBUG-REMOTO.md` (how to measure).

## License

No license is set for this repository's code yet. The `godot-platform-switch` base is MIT, and the game belongs to its original author.
