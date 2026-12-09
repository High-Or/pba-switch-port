# .nro debug (template_debug) para profiler, monitores e remote fs

Uso pessoal. Não distribua.

| Item | Valor |
| --- | --- |
| Arquivo | `PokemonBattleAdvanced.nro` |
| Tamanho | 87 702 808 B |
| sha256 | `6f071bbad4a1d052e7dec96309e733a2a9ea2e4ab0b8c1516951b048379f8f53` |
| Base | bavvtm/godot-platform-switch `30230a1`, Godot 4.7.2-stable, `./build.sh godot debug` |
| Build | 13 min 33 s (SCons), 8 CPUs no colima; log em `work/build-debug.log` |
| Igual ao release | NACP, ícone e romfs (byte a byte) |
| Diferente | alvo `template_debug`: `-O2`, `DEBUG_ENABLED`, `DEBUG_MEMORY_ENABLED`; o release usa `-Os` |

Aceita `--remote-debug`, `--remote-fs`, `--remote-fs-password` e `--profiling`. A mensagem "compiled without debug" não existe neste binário.

**Não testado em Switch real.** Só o `.nro` foi gerado e inspecionado (cabeçalho `NRO0`, `strings`).

Como usar: `docs/DEBUG-REMOTO.md`. Envio: `~/switch-ports/tools-nxlink/run-debug.sh [debug|remotefs|plain] [IP]`.
O NetLoader grava o `.nro` em `sdmc:/switch/<pasta>/`; em modo `debug` ele substitui o `.nro` release da pasta `PokemonBattleAdvanced`. Reenvie o release com `run.sh` depois dos testes.
Os `.nro` e `.pck` de `dist/` anteriores não foram alterados (o sha256 do release continua `9c19c38f…01d2`).
