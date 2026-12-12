# Debug .nro 3 (complete send, relay on the Mac, --perf-log)

Personal use. Do not distribute. Base: debug-nro2 + `NetSocketSwitch::send` (TCP_NODELAY, complete send), unconditional `[SWNET]` logs at boot, and `--perf-log` recording (CSV in `user://perf-NNN.csv`). See `docs/DEBUG-REMOTO.md`, sections 10 and 11. NACP, icon and romfs the same as release. Not tested on a real Switch. `debug-nro/` and `debug-nro2/` untouched.
