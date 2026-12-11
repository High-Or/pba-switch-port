#!/usr/bin/env python3
"""Compara duas rodadas work/profiler-<hora>/ (addon profiler_export) por janela de tempo e por funcao.

Uso: python3 -I tools/compare_rounds.py <pasta A> <pasta B> [--labels A,B] [--win 30] [--top 15]
         [--track sub1,sub2,...] [--max-lines 160]

Tempo: segundos desde o primeiro registro de servers.csv de cada rodada (t=0 = inicio da gravacao).
Com --align SUB, t=0 passa a ser o primeiro quadro em que uma funcao contendo SUB aparece (por exemplo
'player.gd _process', o jogador ja no mapa); o trecho anterior (boot e loading) fica fora e a linha de cabecalho
mostra quanto tempo cada rodada levou ate ali.
Com a rota fixa (docs/ROTA-MEDICAO.md) as janelas das duas rodadas cobrem o mesmo trecho do jogo.

Imprime:
 (1) por janela: quadros gravados por segundo, frame_ms medio e p95, script_ms e physics_ms medios,
     nos (object_node_count) e draw calls medios (performance.csv), para A e B lado a lado;
 (2) top N funcoes de script por tempo total (uniao de A e B): chamadas, total, ms/chamada e delta;
 (3) funcoes acompanhadas (--track, substrings de "script funcao"; a linha nao entra na chave): chamadas e total por janela.
Unidades: ms, salvo indicado. O profiler grava so as N funcoes mais caras de cada quadro (meta.json max_funcs),
entao contagens de funcoes baratas sao um piso, nao o valor exato.
"""
import argparse
import csv
import math
import os
import sys
from collections import defaultdict

DEFAULT_TRACK = [
    "_p8_physics_6",
    "Creature._physics_body",
    "PkLoading._draw_ball",
    "dbg_v6.gd tload",
    "PartyOrbs._draw",
    "zone_streamer.gd _add_zone",
    "world_builder.gd build",
    "town_visitor.gd _spawn_companion",
]


def rows(path):
    if not os.path.isfile(path):
        return
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(line for line in f if not line.startswith("#header")):
            yield r


def fnum(x, default=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def pct(values, p):
    if not values:
        return 0.0
    s = sorted(values)
    return s[min(len(s) - 1, max(0, math.ceil(p * len(s)) - 1))]


def mean(values):
    return sum(values) / len(values) if values else 0.0


class Round:
    def __init__(self, d, win, align=""):
        self.d = d
        self.win = win
        self.t0 = None
        self.dur = 0.0
        self.lead = 0.0  # s do inicio da gravacao ate o alinhamento
        t_align = None
        if align:
            for r in rows(os.path.join(d, "script_funcs.csv")):
                if align in "%s %s" % (r["script"].replace("res://scripts/", ""), r["function"]):
                    t_align = fnum(r["t_ms"])
                    break
            if t_align is None:
                sys.exit("%s: --align %r nao aparece em script_funcs.csv" % (d, align))
        self.frames = defaultdict(list)  # janela -> [(frame_ms, script_ms, physics_ms)]
        self.perf = defaultdict(list)  # janela -> [(nodes, draws)]
        self.funcs = defaultdict(lambda: [0, 0.0, 0.0])  # key -> calls, total, self
        self.funcs_win = defaultdict(lambda: [0, 0.0])  # (janela, key) -> calls, total
        for r in rows(os.path.join(d, "servers.csv")):
            t = fnum(r["t_ms"])
            if self.t0 is None:
                self.t0 = t
                if t_align is not None:
                    self.lead = (t_align - t) / 1000.0
                    self.t0 = t_align
            if t < self.t0:
                continue
            self.dur = max(self.dur, (t - self.t0) / 1000.0)
            self.frames[self._w(t)].append((fnum(r["frame_ms"]), fnum(r["script_ms"]), fnum(r["physics_ms"])))
        if self.t0 is None:
            sys.exit("%s: servers.csv ausente ou vazio" % d)
        for r in rows(os.path.join(d, "performance.csv")):
            t = fnum(r["t_ms"])
            if t < self.t0:
                continue
            self.perf[self._w(t)].append((fnum(r.get("object_node_count")), fnum(r.get("render_total_draw_calls_in_frame"))))
        for r in rows(os.path.join(d, "script_funcs.csv")):
            t = fnum(r["t_ms"])
            if t < self.t0:
                continue
            # sem a linha: o numero muda entre versoes do mesmo script
            key = "%s %s" % (r["script"].replace("res://scripts/", ""), r["function"])
            calls, tot, slf = int(fnum(r["calls"])), fnum(r["total_ms"]), fnum(r["self_ms"])
            f = self.funcs[key]
            f[0] += calls
            f[1] += tot
            f[2] += slf
            fw = self.funcs_win[(self._w(t), key)]
            fw[0] += calls
            fw[1] += tot

    def _w(self, t_ms):
        return int(max(0.0, (t_ms - self.t0) / 1000.0) // self.win)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--labels", default="A,B")
    ap.add_argument("--win", type=float, default=30.0)
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--track", default=",".join(DEFAULT_TRACK))
    ap.add_argument("--max-lines", type=int, default=160)
    ap.add_argument("--align", default="", help="t=0 no 1o quadro com esta funcao (ex.: 'player.gd _process'); antes disso fica fora")
    a = ap.parse_args()
    la, lb = (a.labels.split(",") + ["A", "B"])[:2]
    ra, rb = Round(a.a, a.win, a.align), Round(a.b, a.win, a.align)
    out = []
    w = out.append
    w("%s: %s (%.0f s)  |  %s: %s (%.0f s)  |  janela %.0f s" % (la, a.a, ra.dur, lb, a.b, rb.dur, a.win))
    if a.align:
        w("alinhado em %r: %s comeca %.1f s apos o inicio da gravacao, %s %.1f s (delta %+.1f s)" % (
            a.align, la, ra.lead, lb, rb.lead, rb.lead - ra.lead))

    # (1) janelas
    w("")
    w("== Por janela (A | B) ==")
    w("%-9s | %-44s | %-44s" % ("janela", la + ": q/s frame(med/p95) script phys nos draws", lb + ": q/s frame(med/p95) script phys nos draws"))
    nwin = max(list(ra.frames) + list(rb.frames)) + 1

    def cell(r, i):
        fr = r.frames.get(i, [])
        if not fr:
            return "-"
        pf = r.perf.get(i, [])
        return "%4.1f %6.1f/%6.1f %5.1f %5.1f %6.0f %4.0f" % (
            len(fr) / a.win, mean([x[0] for x in fr]), pct([x[0] for x in fr], .95),
            mean([x[1] for x in fr]), mean([x[2] for x in fr]),
            mean([p[0] for p in pf]), mean([p[1] for p in pf]))

    for i in range(nwin):
        w("%4d-%-4d | %-44s | %-44s" % (i * a.win, (i + 1) * a.win, cell(ra, i), cell(rb, i)))

    # (2) top funcoes
    w("")
    w("== Top %d funcoes por total (uniao) ==" % a.top)
    w("%-52s %7s %9s %7s | %7s %9s %7s | %9s" % ("funcao", la + " calls", "total", "ms/call", lb + " calls", "total", "ms/call", "delta"))
    keys = set(k for k, _ in sorted(ra.funcs.items(), key=lambda kv: -kv[1][1])[:a.top])
    keys |= set(k for k, _ in sorted(rb.funcs.items(), key=lambda kv: -kv[1][1])[:a.top])
    zero = [0, 0.0, 0.0]
    for k in sorted(keys, key=lambda k: -max(ra.funcs.get(k, zero)[1], rb.funcs.get(k, zero)[1])):
        fa, fb = ra.funcs.get(k, zero), rb.funcs.get(k, zero)
        w("%-52s %7d %9.1f %7.3f | %7d %9.1f %7.3f | %+9.1f" % (
            k[:52], fa[0], fa[1], fa[1] / fa[0] if fa[0] else 0, fb[0], fb[1], fb[1] / fb[0] if fb[0] else 0, fb[1] - fa[1]))

    # (3) funcoes acompanhadas por janela
    track = [s for s in a.track.split(",") if s]
    if track:
        w("")
        w("== Acompanhadas por janela: chamadas/total ms (A | B) ==")
        for s in track:
            line = []
            for i in range(nwin):
                ca = [ra.funcs_win[(i, k)] for (j, k) in list(ra.funcs_win) if j == i and s in k]
                cb = [rb.funcs_win[(i, k)] for (j, k) in list(rb.funcs_win) if j == i and s in k]
                if not ca and not cb:
                    continue
                line.append("%d:%d/%.0f|%d/%.0f" % (i * a.win, sum(c[0] for c in ca), sum(c[1] for c in ca),
                                                     sum(c[0] for c in cb), sum(c[1] for c in cb)))
            w("%s: %s" % (s, "  ".join(line) if line else "(sem registros)"))

    for i, line in enumerate(out):
        if i >= a.max_lines:
            print("... saida cortada em %d linhas (--max-lines)" % a.max_lines)
            break
        print(line)


if __name__ == "__main__":
    main()
