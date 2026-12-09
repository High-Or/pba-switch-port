# .nro debug 3 (send completo, relay no Mac, --perf-log)

Uso pessoal. Não distribua. Base: debug-nro2 + `NetSocketSwitch::send` (TCP_NODELAY, envio completo), logs `[SWNET]` incondicionais no boot, e registro `--perf-log` (CSV em `user://perf-NNN.csv`). Ver `docs/DEBUG-REMOTO.md`, seções 10 e 11. NACP, ícone e romfs iguais ao release. Não testado em Switch real. `debug-nro/` e `debug-nro2/` intactos.
