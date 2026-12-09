#!/usr/bin/env python3
"""Resume uma pasta work/profiler-<hora>/ gravada pelo addon profiler_export.

Uso: tools/profiler_summary.py [pasta] [--top N] [--slow-ms 100] [--max-lines 150]
Sem pasta: usa a mais recente work/profiler-*. Saida limitada a --max-lines linhas.

Imprime: (1) top N funcoes de script por tempo total (e self), (2) render CPU x GPU por quadro (media, p95),
(3) janelas com quadro > --slow-ms (funcoes de script dentro delas e um instantaneo dos monitores),
(4) resumo dos servidores e da contagem de nos por script/classe quando existirem.
Unidades: ms, salvo indicado.
"""
import argparse
import csv
import glob
import math
import os
import sys
from collections import defaultdict

BASE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "work"))


def rows(path):
    if not os.path.isfile(path):
        return
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.DictReader(line for line in f if not line.startswith("#header"))
        for row in r:
            yield row


def pct(values, p):
    if not values:
        return 0.0
    s = sorted(values)
    return s[min(len(s) - 1, max(0, math.ceil(p * len(s)) - 1))]


def mean(values):
    return sum(values) / len(values) if values else 0.0


def fnum(x, default=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", nargs="?")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--slow-ms", type=float, default=100.0)
    ap.add_argument("--max-lines", type=int, default=150)
    a = ap.parse_args()

    d = a.dir
    if not d:
        c = sorted(glob.glob(os.path.join(BASE, "profiler-2*")), key=os.path.getmtime)
        if not c:
            sys.exit("nenhuma pasta work/profiler-* encontrada")
        d = c[-1]
    out = []
    w = out.append
    w("Pasta: %s" % d)

    # ---- quadros (servers.csv) ----
    frames = []  # (t_ms, frame, frame_ms, process_ms, physics_ms, script_ms)
    for r in rows(os.path.join(d, "servers.csv")):
        frames.append((fnum(r["t_ms"]), int(fnum(r["frame"])), fnum(r["frame_ms"]), fnum(r["process_ms"]),
                       fnum(r["physics_ms"]), fnum(r["script_ms"])))
    if frames:
        fm = [f[2] for f in frames]
        dur = (frames[-1][0] - frames[0][0]) / 1000.0
        w("Quadros: %d em %.1f s (%.1f quadros/s gravados)" % (len(frames), dur, len(frames) / dur if dur > 0 else 0))
        w("frame_ms  media %.2f  p95 %.2f  p99 %.2f  max %.2f" % (mean(fm), pct(fm, .95), pct(fm, .99), max(fm)))
        w("process_ms media %.2f p95 %.2f | physics_ms media %.2f p95 %.2f | script_ms media %.2f p95 %.2f" % (
            mean([f[3] for f in frames]), pct([f[3] for f in frames], .95),
            mean([f[4] for f in frames]), pct([f[4] for f in frames], .95),
            mean([f[5] for f in frames]), pct([f[5] for f in frames], .95)))
    else:
        w("servers.csv ausente ou vazio (profiler 'servers' nao respondeu).")

    # ---- funcoes de script ----
    agg = defaultdict(lambda: [0.0, 0.0, 0, 0, 0.0])  # total, self, calls, frames, max_total_no_quadro
    per_frame = defaultdict(list)  # frame -> [(total, key)]
    for r in rows(os.path.join(d, "script_funcs.csv")):
        key = "%s:%s %s" % (r["script"], r["line"], r["function"])
        tot, slf, calls = fnum(r["total_ms"]), fnum(r["self_ms"]), int(fnum(r["calls"]))
        x = agg[key]
        x[0] += tot
        x[1] += slf
        x[2] += calls
        x[3] += 1
        x[4] = max(x[4], tot)
        per_frame[int(fnum(r["frame"]))].append((tot, key))
    w("")
    w("== Top %d funcoes de script por tempo total (ms acumulados; cada quadro traz so as N mais caras) ==" % a.top)
    if agg:
        w("%-3s %10s %10s %9s %7s %8s %8s  %s" % ("#", "total", "self", "calls", "quadros", "ms/call", "max/qdr", "script:linha funcao"))
        for i, (k, v) in enumerate(sorted(agg.items(), key=lambda kv: -kv[1][0])[:a.top]):
            w("%-3d %10.1f %10.1f %9d %7d %8.4f %8.3f  %s" % (i + 1, v[0], v[1], v[2], v[3], v[0] / v[2] if v[2] else 0, v[4], k))
        w("-- ordenado por self (top 5):")
        for i, (k, v) in enumerate(sorted(agg.items(), key=lambda kv: -kv[1][1])[:5]):
            w("   %d. self %.1f ms  calls %d  %s" % (i + 1, v[1], v[2], k))
    else:
        w("(sem dados de script: profiler 'servers' desligado ou sem funcoes)")

    # ---- servidores ----
    srv = defaultdict(lambda: [0.0, 0, 0.0])
    for r in rows(os.path.join(d, "servers_funcs.csv")):
        k = "%s/%s" % (r["server"], r["function"])
        ms = fnum(r["ms"])
        x = srv[k]
        x[0] += ms
        x[1] += 1
        x[2] = max(x[2], ms)
    if srv:
        w("")
        w("== Servidores (top 8 por tempo acumulado) ==")
        for i, (k, v) in enumerate(sorted(srv.items(), key=lambda kv: -kv[1][0])[:8]):
            w("   %d. %9.1f ms  n %d  max %.2f  %s" % (i + 1, v[0], v[1], v[2], k))

    # ---- render CPU x GPU (visual.csv: *_ts_ms sao timestamps acumulados; total do quadro = ultima area) ----
    last = {}
    areas = defaultdict(lambda: [0.0, 0.0, 0])
    for r in rows(os.path.join(d, "visual.csv")):
        fr = int(fnum(r["frame"]))
        last[fr] = (fnum(r["cpu_ts_ms"]), fnum(r["gpu_ts_ms"]))
        x = areas[r["area"]]
        x[0] += fnum(r["cpu_ms"])
        x[1] += fnum(r["gpu_ms"])
        x[2] += 1
    w("")
    w("== Render (Visual Profiler) ==")
    if last:
        cpu = [v[0] for v in last.values()]
        gpu = [v[1] for v in last.values()]
        w("quadros %d | CPU de render: media %.2f  p95 %.2f  max %.2f ms | GPU: media %.2f  p95 %.2f  max %.2f ms" % (
            len(last), mean(cpu), pct(cpu, .95), max(cpu), mean(gpu), pct(gpu, .95), max(gpu)))
        if max(gpu) <= 0:
            w("GPU = 0 em todos os quadros: a API grafica nao entregou timestamps de GPU; o dado de GPU nao vale.")
        top = sorted(areas.items(), key=lambda kv: -(kv[1][0] + kv[1][1]))[:6]
        for k, v in top:
            w("   area %-34s CPU media %.3f  GPU media %.3f ms" % (k[:34], v[0] / v[2], v[1] / v[2]))
    else:
        w("(sem visual.csv)")

    # ---- janelas lentas ----
    w("")
    w("== Janelas com quadro > %.0f ms ==" % a.slow_ms)
    perf = list(rows(os.path.join(d, "performance.csv")))
    slow = [f for f in frames if f[2] > a.slow_ms]
    if not frames:
        w("(sem servers.csv)")
    elif not slow:
        w("nenhum quadro acima de %.0f ms (max %.1f ms)" % (a.slow_ms, max(f[2] for f in frames)))
    else:
        wins = []
        cur = [slow[0]]
        for f in slow[1:]:
            if f[0] - cur[-1][0] <= 500:
                cur.append(f)
            else:
                wins.append(cur)
                cur = [f]
        wins.append(cur)
        w("%d quadros lentos em %d janelas (mostrando as %d piores por quadro maximo)" % (len(slow), len(wins), min(len(wins), 15)))
        for win in sorted(wins, key=lambda g: -max(x[2] for x in g))[:15]:
            t0, t1 = win[0][0], win[-1][0]
            worst = max(win, key=lambda x: x[2])
            w("- t=%.1fs..%.1fs  %d quadros  pior %.0f ms (quadro %d: process %.0f, physics %.0f, script %.0f)" % (
                t0 / 1000, t1 / 1000, len(win), worst[2], worst[1], worst[3], worst[4], worst[5]))
            fa = defaultdict(float)
            for x in win:
                for tot, k in per_frame.get(x[1], []):
                    fa[k] += tot
            for k, v in sorted(fa.items(), key=lambda kv: -kv[1])[:3]:
                w("    script %8.1f ms  %s" % (v, k))
            if perf:
                near = min(perf, key=lambda r: abs(fnum(r["t_ms"]) - t0))
                keys = ("time_fps", "object_node_count", "render_total_draw_calls_in_frame", "memory_static")
                w("    monitores (t=%.1fs): %s" % (fnum(near["t_ms"]) / 1000, ", ".join("%s=%s" % (k, near.get(k, "?")) for k in keys)))

    # ---- arvore remota ----
    sc = {}
    for r in rows(os.path.join(d, "scene_classes.csv")):
        sc.setdefault(r["t_ms"], {})[r.get("class_or_script") or r.get("class", "?")] = int(fnum(r["count"]))
    if sc:
        lastsnap = sc[sorted(sc, key=fnum)[-1]]
        w("")
        w("== Nos por classe ou script (ultimo snapshot; total %d) ==" % sum(lastsnap.values()))
        for k, v in sorted(lastsnap.items(), key=lambda kv: -kv[1])[:10]:
            w("   %6d  %s" % (v, k))

    if len(out) > a.max_lines:
        out = out[:a.max_lines - 1] + ["... saida cortada em %d linhas (--max-lines)" % a.max_lines]
    print("\n".join(out))


if __name__ == "__main__":
    main()
