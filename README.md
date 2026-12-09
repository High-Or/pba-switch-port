# pba-switch-port

An experimental port of the fan game **Pokémon Battle Advanced** (PBA, built with Godot 4.7) to the **Nintendo Switch running homebrew** (Atmosphere), shipped as a `.nro` plus a `.pck`. This repository holds the documentation, tooling and patch scripts. It does not hold the game.

> **Notice.** This is a personal project. It is not affiliated with the game's author, Nintendo or Game Freak. **No game files, `.pck`, `.nro` or builds are in this repository.** To reproduce the work you need your own legitimate copy of the game and a Switch with homebrew. The `tools/apply_v*.py` scripts contain only short anchor snippets of the original code, used to locate where each change goes.

**About the game.** Pokémon Battle Advanced is a real-time, HD-2D Pokémon fan prototype based on FireRed/LeafGreen, made by The Daigan. The official page, with downloads and devlogs, is on itch.io: <https://thedaigan.itch.io/pba>. This port is based on version **0.6.2a**. Support the original author there.

Most documents under `docs/` are written in Portuguese.

## What is being done

The game already boots and runs on the Switch. The current phase is **optimization**: making it run well (frame rate, load time, battles) on the Tegra X1.

- **Build base:** [bavvtm/godot-platform-switch](https://github.com/bavvtm/godot-platform-switch) (MIT), Godot 4.7.2, Mobile renderer (Vulkan through Mesa NVK), compiled in Docker.
- **`.pck` optimizations:** `tools/apply_vN.py` scripts apply named cuts to a copy of the project. Each cut has a `data/no_<cut>` switch to turn it off, and cuts that change the look are opt-in. Details: `docs/OPT-V6.md` to `docs/OPT-V12.md`.
- **Measuring on the console without editing game code:** a debug build of the Godot template with `--remote-debug` over Wi-Fi (through `nxlink`), an editor plugin that records the profiler to CSV (`tools/addons/profiler_export`), a TCP relay that works around a debugger connection drop (`tools/debug_relay.py`), and a `--perf-log` option that writes monitors to a CSV on the SD card. Full flow: `docs/DEBUG-REMOTO.md`.
- **Testing without pulling the SD card:** `tools-nxlink/` sends the `.nro` through the hbmenu NetLoader and captures the log.

## Progress

Frame time after boot (median per 30 s window, measured on the Switch with the remote profiler):

| Version | Median | Notes |
|---|---|---|
| v10 | 107 to 189 ms | baseline of the profiler round |
| v11 | 87 to 95 ms | telemetry only with a key, sliced spawn fill, far fewer log errors |
| v12 | 54 to 61 ms (about 17 fps) | one creature step per frame, simulation LOD, cached loading screen, sky updated every 250 ms |
| v13 | pending measurement | cheaper creature gate and far animation, cached UI styles (party orbs, HUD), music preload without a blocking frame |

The rounds mix scenes (overworld, battle, zone change) and are not a controlled A/B test, so read them as direction only. The `docs/` files hold the details and what is still unverified on the console.

Done so far: release and debug template builds; Switch controls mapped (A confirms, B goes back, and so on); stubs for what the Switch lacks (Discord, WebRTC); stable remote debugging through the relay; `.pck` versions v6 to v13.

## Plan

1. **v13:** lower the cost per creature (about 4 ms per call today), find the slow frames at scene and battle transitions, and measure the opt-in `cut_res540` and `cut_sky_rad` to see whether the GPU is now the limit.
2. **Boot:** spread out `Prewarm._warm_shader_zoo` and `vfx.warm_all_moves` without stutter on the first attack.
3. **Switch button glyphs** in the UI instead of keyboard keys.
4. **A standalone NSP** (see below).
5. **Newer game version (0.7.2):** reapply the optimizations if the pack format allows it.

## Installing on a Switch

You need a Switch with Atmosphere and the hbmenu, an SD card with about 1 GB free, and your own copy of the game. Because the game is third party, this repository gives you the build recipe, not the files.

1. **Build the files.** Follow `docs/BUILD.md` to build the `.nro` (the Godot Switch template plus `elf2nro`, `nacptool` and an icon). Export the game with Godot 4.7.2 and apply the patches with `tools/build_v13_pck.sh`, as described in `docs/OPT-V13.md`.
2. **Copy to the SD card.** Put both files in the same folder; they must come from the same build, so always replace them together:
   ```
   sdmc:/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.nro
   sdmc:/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.pck
   ```
3. **Optional `args.txt`** in the same folder, for engine arguments. A working example: `-- --physics-30 --mobile-physics-cap`.
4. **Launch in title mode.** Open the hbmenu by holding **R** while starting a game (applet mode gives the homebrew much less memory and is a poor fit for this game), then start *Pokémon Battle Advanced*.
5. **Save data and logs** go to `sdmc:/switch/PokemonBattleAdvanced/data/`. Files named `data/no_<cut>` turn optimizations off; `--perf-log` writes `perf-NNN.csv` there.

For development, `tools-nxlink/run.sh` sends a new `.nro` over Wi-Fi: press **R** in the title-mode game to open the hbmenu, then **Y** to start the NetLoader. The `.pck` still goes through the SD card (about 594 MB).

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
