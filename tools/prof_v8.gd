extends Node
## Profiler v8: tempo por script de _process/_physics_process SEM set_process/set_physics_process nos nos.
## O codigo-fonte de cada script com callback ganha um embrulho (tools/apply_v8.py): o original passa a ser
## _p8_process_<id> e o novo _process mede e chama o original. Desligado, o embrulho custa um teste de flag e
## uma chamada extra; ligado (data/prof_scripts) soma microssegundos por script.
## Saida a cada 30 s:  [DBG6] prof ...  (cabecalho, top 15 por tempo total, top 15 por tempo por chamada,
## contagem de instancias, fisica por tipo de no) e a mesma coisa em data/summary_v6.txt (secao "profiler").
## Os tempos sao inclusivos: um script que chama super() inclui o pai, que tambem aparece na sua propria linha.

const PERIOD_S: = 30.0
const TOP_N: = 15
const MIN_CALLS_PER_CALL_RANK: = 20
const NAMES_PATH: = "res://data/prof_v8_names.json"

var on: = false
var names: PackedStringArray = []
var calls: = PackedInt64Array()
var total_us: = PackedInt64Array()
var max_us: = PackedInt64Array()
var ntype: PackedStringArray = []
var cum_calls: = PackedInt64Array()
var cum_total_us: = PackedInt64Array()
var cum_max_us: = PackedInt64Array()
var cum_frames: = 0
var probe_us: = 0.0
var report_us: = 0
var reports: = 0

var _frames: = 0
var _acc_proc: = 0.0
var _acc_phys: = 0.0
var _t: = 0.0
var _last_lines: PackedStringArray = []
var _t_start: = 0


func _init() -> void :
	on = FileAccess.file_exists("user://prof_scripts") and not FileAccess.file_exists("user://no_prof_v8")
	if not on:
		return
	var txt: = FileAccess.get_file_as_string(NAMES_PATH)
	var arr: Variant = JSON.parse_string(txt)
	if not arr is Array or (arr as Array).is_empty():
		on = false
		return
	for s in arr:
		names.append(String(s))
	var n: = names.size() * 2
	calls.resize(n)
	total_us.resize(n)
	max_us.resize(n)
	cum_calls.resize(n)
	cum_total_us.resize(n)
	cum_max_us.resize(n)
	ntype.resize(names.size())


func _ready() -> void :
	set_process(on)
	if not on:
		return
	_t_start = Time.get_ticks_msec()
	_probe()
	DbgTick._log("[DBG6] prof ligado scripts_embrulhados=%d periodo=%ds sonda_us_por_chamada=%.2f" % [names.size(), int(PERIOD_S), probe_us])


## Chamado pelo embrulho de cada script. kind 0 = _process, 1 = _physics_process.
func add(id: int, kind: int, us: int, node: Node) -> void :
	var i: = id * 2 + kind
	calls[i] += 1
	total_us[i] += us
	if us > max_us[i]:
		max_us[i] = us
	if kind == 1 and ntype[id].is_empty():
		ntype[id] = node.get_class()


## Custo do proprio instrumento: o mesmo par de leituras de relogio + add() num laco, sem trabalho no meio.
func _probe() -> void :
	var saved: = on
	var c0: = calls.duplicate()
	var t0: = total_us.duplicate()
	var m0: = max_us.duplicate()
	var node: Node = self
	var n: = 5000
	var a: = Time.get_ticks_usec()
	for i in n:
		var s: = Time.get_ticks_usec()
		add(0, 0, Time.get_ticks_usec() - s, node)
	probe_us = (Time.get_ticks_usec() - a) / float(n)
	calls = c0
	total_us = t0
	max_us = m0
	on = saved


func _process(delta: float) -> void :
	_frames += 1
	_acc_proc += Performance.get_monitor(Performance.TIME_PROCESS)
	_acc_phys += Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS)
	_t += delta
	if _t >= PERIOD_S:
		_report()
		_t = 0.0


func _label(i: int) -> String:
	var id: = i >> 1
	var nm: = names[id].trim_prefix("scripts/").trim_suffix(".gd")
	return nm + (":fis" if (i & 1) == 1 else "")


func _rank_lines(by_call: bool, c_arr: PackedInt64Array, t_arr: PackedInt64Array, m_arr: PackedInt64Array, frames: int, min_calls: int) -> PackedStringArray:
	var rows: Array = []
	for i in c_arr.size():
		if c_arr[i] < min_calls:
			continue
		var per_call: = float(t_arr[i]) / float(c_arr[i])
		rows.append([per_call if by_call else float(t_arr[i]), i])
	rows.sort_custom(func(a: Array, b: Array) -> bool: return float(a[0]) > float(b[0]))
	var out: PackedStringArray = []
	for k in mini(TOP_N, rows.size()):
		var i: int = rows[k][1]
		out.append("%s=%.3fms/q x%.1f/q %.1fus/c max=%dus" % [_label(i), float(t_arr[i]) / 1000.0 / maxf(frames, 1), float(c_arr[i]) / maxf(frames, 1), float(t_arr[i]) / float(c_arr[i]), m_arr[i]])
	return out


func _instances() -> PackedStringArray:
	var counts: = {}
	var stack: Array = [get_tree().root]
	var seen_total: = 0
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		for c in n.get_children():
			stack.append(c)
		if n.is_processing() or n.is_physics_processing():
			seen_total += 1
			var s: Variant = n.get_script()
			var key: String = (s as Script).resource_path.get_file() if s != null and (s as Script).resource_path != "" else "native:" + n.get_class()
			counts[key] = int(counts.get(key, 0)) + 1
	var rows: Array = []
	for k in counts:
		rows.append([int(counts[k]), k])
	rows.sort_custom(func(a: Array, b: Array) -> bool: return int(a[0]) > int(b[0]))
	var out: PackedStringArray = []
	out.append("com_callback=%d" % seen_total)
	for k in mini(10, rows.size()):
		out.append("%s x%d" % [rows[k][1], rows[k][0]])
	return out


func _phys_by_type(frames: int) -> String:
	var by: = {}
	for id in names.size():
		var i: = id * 2 + 1
		if calls[i] > 0:
			var tname: String = ntype[id] if not ntype[id].is_empty() else "?"
			by[tname] = float(by.get(tname, 0.0)) + float(total_us[i])
	var rows: Array = []
	for k in by:
		rows.append([float(by[k]), k])
	rows.sort_custom(func(a: Array, b: Array) -> bool: return float(a[0]) > float(b[0]))
	var parts: PackedStringArray = []
	for r in rows:
		parts.append("%s=%.3fms/q" % [r[1], float(r[0]) / 1000.0 / maxf(frames, 1)])
	return ", ".join(parts) if not parts.is_empty() else "sem scripts de fisica ativos"


func _report() -> void :
	var r0: = Time.get_ticks_usec()
	var frames: = maxi(_frames, 1)
	var wrapped_proc: = 0.0
	var wrapped_phys: = 0.0
	var calls_per_frame: = 0.0
	for i in calls.size():
		if (i & 1) == 0:
			wrapped_proc += total_us[i]
		else:
			wrapped_phys += total_us[i]
		calls_per_frame += calls[i]
	wrapped_proc = wrapped_proc / 1000.0 / frames
	wrapped_phys = wrapped_phys / 1000.0 / frames
	calls_per_frame /= frames
	var proc_ms: = _acc_proc / frames * 1000.0
	var phys_ms: = _acc_phys / frames * 1000.0
	var lines: PackedStringArray = []
	lines.append("[DBG6] prof t=%ds quadros=%d janela_s=%.1f process_ms=%.2f fisica_ms=%.2f embrulhado_process_ms=%.2f embrulhado_fisica_ms=%.2f chamadas_por_quadro=%.0f sonda_us=%.2f sobrecusto_est_ms=%.2f" % [
		(Time.get_ticks_msec() - _t_start) / 1000, _frames, _t, proc_ms, phys_ms, wrapped_proc, wrapped_phys, calls_per_frame, probe_us, calls_per_frame * probe_us / 1000.0])
	lines.append("[DBG6] prof top_total " + " | ".join(_rank_lines(false, calls, total_us, max_us, frames, 1)))
	lines.append("[DBG6] prof top_por_chamada(>=%d chamadas) " % MIN_CALLS_PER_CALL_RANK + " | ".join(_rank_lines(true, calls, total_us, max_us, frames, MIN_CALLS_PER_CALL_RANK)))
	lines.append("[DBG6] prof instancias " + " | ".join(_instances()))
	lines.append("[DBG6] prof fisica_por_tipo " + _phys_by_type(frames))
	for i in calls.size():
		cum_calls[i] += calls[i]
		cum_total_us[i] += total_us[i]
		if max_us[i] > cum_max_us[i]:
			cum_max_us[i] = max_us[i]
		calls[i] = 0
		total_us[i] = 0
		max_us[i] = 0
	cum_frames += frames
	_frames = 0
	_acc_proc = 0.0
	_acc_phys = 0.0
	reports += 1
	report_us = Time.get_ticks_usec() - r0
	lines.append("[DBG6] prof relatorio_us=%d" % report_us)
	_last_lines = lines
	for l in lines:
		DbgTick._log(l)


## Linhas para data/summary_v6.txt: ultima janela e acumulado desde o boot.
func summary_lines() -> PackedStringArray:
	var out: PackedStringArray = []
	if not on:
		return out
	out.append("-- profiler v8 (data/prof_scripts; %d janelas de %ds; sonda %.2f us/chamada; tempos inclusivos)" % [reports, int(PERIOD_S), probe_us])
	for l in _last_lines:
		out.append("  " + l.trim_prefix("[DBG6] "))
	out.append("  acumulado (%d quadros) top_total: %s" % [cum_frames, " | ".join(_rank_lines(false, cum_calls, cum_total_us, cum_max_us, cum_frames, 1))])
	out.append("  acumulado top_por_chamada: %s" % " | ".join(_rank_lines(true, cum_calls, cum_total_us, cum_max_us, cum_frames, MIN_CALLS_PER_CALL_RANK)))
	return out
