# Debug .nro (template_debug) for profiler, monitors and remote fs

Personal use. Do not distribute.

| Item | Value |
| --- | --- |
| File | `PokemonBattleAdvanced.nro` |
| Size | 87 702 808 B |
| sha256 | `6f071bbad4a1d052e7dec96309e733a2a9ea2e4ab0b8c1516951b048379f8f53` |
| Base | bavvtm/godot-platform-switch `30230a1`, Godot 4.7.2-stable, `./build.sh godot debug` |
| Build | 13 min 33 s (SCons), 8 CPUs in colima; log in `work/build-debug.log` |
| Same as release | NACP, icon and romfs (byte for byte) |
| Different | target `template_debug`: `-O2`, `DEBUG_ENABLED`, `DEBUG_MEMORY_ENABLED`; release uses `-Os` |

Accepts `--remote-debug`, `--remote-fs`, `--remote-fs-password` and `--profiling`. The message "compiled without debug" does not exist in this binary.

**Not tested on a real Switch.** Only the `.nro` was generated and inspected (`NRO0` header, `strings`).

How to use: `docs/DEBUG-REMOTO.md`. Sending: `tools-nxlink/run-debug.sh [debug|remotefs|plain] [IP]`.
The NetLoader writes the `.nro` to `sdmc:/switch/<pasta>/`; in `debug` mode it replaces the release `.nro` in the `PokemonBattleAdvanced` folder. Send the release again with `run.sh` after the tests.
The earlier `.nro` and `.pck` files in `dist/` were not changed (the release sha256 is still `9c19c38f…01d2`).
