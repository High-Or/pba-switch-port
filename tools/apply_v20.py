"""v20: FPS do mapa e quadros longos da abertura, sobre a arvore v19 (ver docs/OPT-V20.md).
Uso: python3 -I tools/apply_v20.py <pasta do projeto>

Cortes novos (padrao ligado no Switch; --no-cut=<chave> ou data/no_<chave> desliga, --cut=<chave> liga no Mac):
- cut_cm_once0: o segundo tick de fisica do mesmo quadro de render tambem deixa de simular criaturas de
  tier 0 (o delta fica no _accum e entra no tick seguinte). Entre dois ticks do mesmo quadro nada e desenhado.
- cut_log_lazy: linhas de entrada de controle ("[DBG6] input type=") vao para o log do SD sem flush;
  a proxima linha comum faz o flush de todas.
- cut_wild_mark_tex: a textura do balao das criaturas selvagens (wild_mark) fica num cache estatico em vez
  de ser lida do .pck a cada balao.
Log [DBG9] (chave dbg9, padrao ligado no Switch; --no-cut=dbg9 ou data/no_dbg9 desliga e o no fica sem _process):
- quadro de mais de 400 ms com tempo de process e fisica, pipelines compilados, cena e transicao;
- resumo a cada 30 s (quadros/s, criaturas por tier, flushes do log);
- shader do zoo cujo quadro passou de 500 ms; pastas e arquivos do cache de shader e de pipeline no
  inicio e no fim do prewarm.
"""
import os
import re
import sys

root = sys.argv[1]


def read(rel):
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        return f.read()


def write(rel, text):
    with open(os.path.join(root, rel), "w", encoding="utf-8") as f:
        f.write(text)


def sub(rel, old, new, count=1):
    text = read(rel)
    assert text.count(old) == count, "trecho nao unico ou ausente em %s: %r (%d)" % (rel, old[:70], text.count(old))
    write(rel, text.replace(old, new))


DBG9 = r'''extends Node
## [DBG9] (v20): quadro longo, resumo a cada 30 s, quadro lento do zoo de shaders e estado do cache.
## Desliga com --no-cut=dbg9 ou o arquivo data/no_dbg9 (o no fica sem _process).
## Custo ligado: 5 monitores por quadro; uma linha so em quadro de mais de 400 ms e a cada 30 s.

const LONG_MS: = 400.0
const ZOO_MS: = 500
const SUMMARY_MS: = 30000
const CUTS: = ["cut_cm_once", "cut_cm_once0", "cut_log_lazy", "cut_wild_mark_tex", "cut_audio_preload"]
const PIPES: = [Performance.PIPELINE_COMPILATIONS_CANVAS, Performance.PIPELINE_COMPILATIONS_MESH, Performance.PIPELINE_COMPILATIONS_SURFACE, Performance.PIPELINE_COMPILATIONS_DRAW, Performance.PIPELINE_COMPILATIONS_SPECIALIZATION]

var on: = false
var _pipes: = PackedInt32Array([0, 0, 0, 0, 0])
var _sum_t: = 0
var _sum_frames: = 0
var _sum_long: = 0
var _sum_max_ms: = 0.0


func _ready() -> void :
	process_mode = Node.PROCESS_MODE_ALWAYS
	on = Settings.cut("dbg9")
	if not on:
		set_process(false)
		return
	var cuts: = PackedStringArray()
	for k in CUTS:
		cuts.append("%s=%d" % [k, int(Settings.cut(k))])
	_log("[DBG9] boot %s %s track_call_stacks=%s fisica_hz=%d" % [DbgV6.VERSION, " ".join(cuts), str(ProjectSettings.get_setting("debug/settings/gdscript/always_track_call_stacks", "?")), Engine.physics_ticks_per_second])
	cache_line("inicio")
	_pipes = _read_pipes()
	_sum_t = Time.get_ticks_msec()


func _log(line: String) -> void :
	DbgTick._log(line)


func _read_pipes() -> PackedInt32Array:
	var r: = PackedInt32Array()
	for m in PIPES:
		r.append(int(Performance.get_monitor(m)))
	return r


func _process(delta: float) -> void :
	var ms: = delta * 1000.0
	var p: = _read_pipes()
	_sum_frames += 1
	_sum_max_ms = maxf(_sum_max_ms, ms)
	if ms > LONG_MS:
		_sum_long += 1
		var d: = PackedStringArray()
		for i in p.size():
			d.append(str(p[i] - _pipes[i]))
		var sc: Node = get_tree().current_scene
		_log("[DBG9] longo ms=%d process_ms=%.1f fisica_ms=%.1f pipes(canvas,mesh,surface,draw,spec)=%s cena=%s cat=%s transicao=%s t_ms=%d" % [int(ms), Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0, Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.0, ",".join(d), (sc.name if sc != null else "-"), DbgV6._scene_cat, str(Transitions.busy()), Time.get_ticks_msec()])
	_pipes = p
	var now: = Time.get_ticks_msec()
	if now - _sum_t >= SUMMARY_MS:
		_summary(now)


func _summary(now: int) -> void :
	var secs: = float(now - _sum_t) / 1000.0
	var hist: = {}
	for id in Creatures._tier:
		var t: int = int(Creatures._tier[id])
		hist[t] = int(hist.get(t, 0)) + 1
	var keys: = hist.keys()
	keys.sort()
	var hs: = PackedStringArray()
	for k in keys:
		hs.append("%d:%d" % [k, hist[k]])
	_log("[DBG9] resumo cat=%s qps=%.1f max_ms=%d longos=%d criaturas=%d tiers=%s log_lazy=%d log_flush=%d flush_ms=%.1f flush_max_ms=%.1f" % [DbgV6._scene_cat, _sum_frames / secs, int(_sum_max_ms), _sum_long, Creatures._all.size(), ",".join(hs), DbgTick.lazy_lines, DbgTick.flushes, DbgTick.flush_us / 1000.0, DbgTick.flush_max_us / 1000.0])
	_sum_t = now
	_sum_frames = 0
	_sum_long = 0
	_sum_max_ms = 0.0


## Chamado pelo zoo de shaders depois do quadro de cada shader.
func zoo_frame(i: int, shader: Shader, ms: int) -> void :
	if ms > ZOO_MS:
		_log("[DBG9] zoo_lento i=%d shader=%s ms=%d" % [i, shader.resource_path.get_file() if shader.resource_path != "" else "inline", ms])


func _count(path: String, depth: int, acc: Array) -> void :
	var d: = DirAccess.open(path)
	if d == null:
		return
	for f in d.get_files():
		acc[0] += 1
		if acc[0] > 20000:
			return
	if depth <= 0:
		return
	for s in d.get_directories():
		acc[1] += 1
		_count(path.path_join(s), depth - 1, acc)


## Pastas e arquivos do cache de shader; arquivos do cache de pipeline com tamanho.
func cache_line(tag: String) -> void :
	var t0: = Time.get_ticks_usec()
	var acc: = [0, 0]
	_count("user://shader_cache", 4, acc)
	var pipes: = PackedStringArray()
	var vd: = DirAccess.open("user://vulkan")
	if vd != null:
		for f in vd.get_files():
			var fa: = FileAccess.open("user://vulkan".path_join(f), FileAccess.READ)
			pipes.append("%s:%d" % [f, fa.get_length() if fa != null else -1])
	_log("[DBG9] cache %s shader_cache pastas=%d arquivos=%d vulkan=[%s] cache_dir=%s us=%d t_ms=%d" % [tag, acc[1], acc[0], " ".join(pipes), OS.get_cache_dir(), Time.get_ticks_usec() - t0, Time.get_ticks_msec()])
'''

assert 'config/version="0.9.0"' in read("project.godot"), "esperava a arvore 0.9.0"
assert 'const VERSION: = "v19"' in read("scripts/dbg_v6.gd"), "esperava a arvore v19"

# --- autoload Dbg9 (depois de DbgV6, que ele le)
PG = "project.godot"
sub(PG, 'DbgV6="*res://scripts/dbg_v6.gd"\n', 'DbgV6="*res://scripts/dbg_v6.gd"\nDbg9="*res://scripts/dbg9.gd"\n')
write("scripts/dbg9.gd", DBG9)

# --- cut_cm_once0 (creature_manager)
CM = "scripts/creature_manager.gd"
sub(CM, "var _buddy_cut: bool = false\n", "var _buddy_cut: bool = false\nvar _once0_cut: bool = false\n")
sub(CM, '\t\t_buddy_cut = Settings.cut("cut_npc_buddy_lod")\n',
    '\t\t_buddy_cut = Settings.cut("cut_npc_buddy_lod")\n'
    '\t\t_once0_cut = _once_cut and Settings.cut("cut_cm_once0")\n')
sub(CM, "\t\tif _second_tick and t >= 1:\n",
    "\t\t# cut_cm_once0: tambem o tier 0. Entre dois ticks do mesmo quadro de render nada e desenhado.\n"
    "\t\tif _second_tick and (t >= 1 or (_once0_cut and c is Creature)):\n")

# --- cut_log_lazy (dbg_tick)
DT = "scripts/dbg_tick.gd"
sub(DT, "\t_file.store_line(line)\n\t_file.flush()\n",
    "\t_file.store_line(line)\n"
    "\tif _lazy < 0:\n"
    "\t\t_lazy = 1 if Settings.cut(\"cut_log_lazy\") else 0\n"
    "\tif _lazy == 1 and line.begins_with(\"[DBG6] input type=\"):\n"
    "\t\tlazy_lines += 1\n"
    "\t\treturn\n"
    "\tvar _ft: = Time.get_ticks_usec()\n"
    "\t_file.flush()\n"
    "\tvar _fd: = Time.get_ticks_usec() - _ft\n"
    "\tflushes += 1\n"
    "\tflush_us += _fd\n"
    "\tflush_max_us = maxi(flush_max_us, _fd)\n")
sub(DT, "func _log(line: String) -> void :\n",
    "## cut_log_lazy: -1 = ainda nao lido. Contadores lidos pelo [DBG9].\n"
    "var _lazy: = -1\nvar lazy_lines: = 0\nvar flushes: = 0\nvar flush_us: = 0\nvar flush_max_us: = 0\n\n\n"
    "func _log(line: String) -> void :\n")

# --- cut_wild_mark_tex (wild_mark)
WM = "scripts/wild_mark.gd"
sub(WM, "var _frames: = 4\n",
    "var _frames: = 4\n\n## cut_wild_mark_tex: textura por efeito, lida do .pck uma vez.\nstatic var _tex_cache: = {}\n")
sub(WM, '\tvar tex: Texture2D = load(PmdFx.DIR + fx + ".png")\n',
    '\tvar tex: Texture2D = _tex_cache.get(fx)\n'
    '\tif tex == null:\n'
    '\t\ttex = load(PmdFx.DIR + fx + ".png")\n'
    '\t\tif tex != null and Settings.cut("cut_wild_mark_tex"):\n'
    '\t\t\t_tex_cache[fx] = tex\n')

# --- [DBG9] no zoo de shaders e no fim do prewarm
PW = "scripts/front/prewarm.gd"
sub(PW, "\t\tvp.add_child(mi)\n\t\tawait get_tree().process_frame\n",
    "\t\tvp.add_child(mi)\n"
    "\t\tvar _d9t: = Time.get_ticks_msec()\n"
    "\t\tawait get_tree().process_frame\n"
    "\t\tif Dbg9.on:\n"
    "\t\t\tDbg9.zoo_frame(i, shader, Time.get_ticks_msec() - _d9t)\n")
pw = read(PW)
m = re.search(r'\n(\t+)print\("\[DBG\] prewarm end t_ms=%d" % Time\.get_ticks_msec\(\)\)\n', pw)
assert m and pw.count('print("[DBG] prewarm end') == 1, "prewarm end ausente"
ind = m.group(1)
sub(PW, m.group(0), m.group(0) + ind + "if Dbg9.on:\n" + ind + "\tDbg9.cache_line(\"fim_prewarm\")\n")

DV = "scripts/dbg_v6.gd"
sub(DV, 'const VERSION: = "v19"', 'const VERSION: = "v20"')
print("apply_v20 ok")
