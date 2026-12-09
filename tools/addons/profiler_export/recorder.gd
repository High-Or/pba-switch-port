@tool
extends RefCounted
# Grava uma sessao em <base>/profiler-AAAAMMDD-HHMMSS/. Formatos conferidos no 4.7.2-stable:
#  performance:profile_frame  [valores de Performance.get_monitor(0..MONITOR_MAX-1) + monitores custom]; a engine so envia 1x/s
#  servers:profile_frame      [frame, frame_time, process_time, physics_time, physics_frame_time, script_time,
#                              n_servers, (nome, 2*k, (func, tempo)*k)*, 5*m, (sig_id, calls, self, total, internal)*m]  (s)
#  servers:profile_total      mesmo formato, acumulado do periodo (enviado ao desligar o profiler)
#  servers:function_signature [nome "res://x.gd::linha::func", id]
#  visual:profile_frame       [frame, 3*n, (area, cpu_ms, gpu_ms)*]
#  visual:hardware_info       [cpu, gpu]
#  scene:scene_tree           lista plana pre-ordem [child_count, nome, classe_ou_script(res://x.gd se o no tem script), id, scene_file, view_flags]*

const TIME_MS_MONITORS := ["time_process", "time_physics_process", "time_navigation_process"]

var dir := ""
var max_funcs := 256
var native := false
var want_servers := true

var _t0 := 0
var _files := {}
var _perf_cols: PackedStringArray = []
var _perf_custom: PackedStringArray = []
var _perf_hdr_n := -1
var _sigs := {}                 # id -> nome
var _msg_counts := {}           # msg -> [n, elementos]
var _enable_sends := 0
var _perf_since_enable := 0
var _servers_frames := 0
var _visual_frames := 0
var _perf_rows := 0
var _handle_usec := 0
var _handle_n := 0
var _hw := ["", ""]
var _scene_raw_saved := false
var _scene_snaps := 0
var _scene_last := {}
var _finished := false

# Acumuladores do resumo
var _fn := {}                   # sig -> [calls, self_s, total_s, internal_s, frames, max_total_s]
var _srv := {}                  # "servidor/funcao" -> [soma_ms, n, max_ms]
var _frame_ms: Array = []
var _vis_cpu: Array = []
var _vis_gpu: Array = []
var _vis_area := {}             # area -> [cpu_sum, gpu_sum, n]

func _init(base: String, p_max_funcs: int, p_native: bool) -> void:
	max_funcs = clampi(p_max_funcs, 16, 512)
	native = p_native
	_t0 = Time.get_ticks_msec()
	var ts := Time.get_datetime_string_from_system().replace("-", "").replace(":", "").replace("T", "-")
	dir = base.path_join("profiler-" + ts)
	var n := 1
	while DirAccess.dir_exists_absolute(dir):
		n += 1
		dir = base.path_join("profiler-%s-%d" % [ts, n])
	var names := ClassDB.class_get_enum_constants("Performance", "Monitor")
	for nm in names:
		if nm == "MONITOR_MAX":
			continue
		_perf_cols.append(String(nm).trim_prefix("MONITOR_").to_lower())

func has_data() -> bool:
	return _servers_frames + _visual_frames + _perf_rows + _scene_snaps > 0

func note_enable_sent() -> void:
	_enable_sends += 1
	_perf_since_enable = 0
	_sigs.clear()

func _now() -> int:
	return Time.get_ticks_msec() - _t0

func _f(name: String, header: String) -> FileAccess:
	if not _files.has(name):
		DirAccess.make_dir_recursive_absolute(dir)  # so cria a pasta quando ha dado
		var f := FileAccess.open(dir.path_join(name), FileAccess.WRITE)
		if f == null:
			push_error("profiler_export: nao abriu " + dir.path_join(name))
			return null
		f.store_line(header)
		_files[name] = f
	return _files[name]

func _q(s: String) -> String:
	if s.contains(",") or s.contains("\"") or s.contains("\n"):
		return "\"" + s.replace("\"", "\"\"") + "\""
	return s

func _ms(x: float) -> String:
	return "%.4f" % (x * 1000.0)

func count_message(msg: String, data: Array) -> void:
	var c: Array = _msg_counts.get(msg, [0, 0])
	c[0] += 1
	c[1] += data.size()
	_msg_counts[msg] = c

# Devolve true quando convem reenviar o "enable" (o jogo ainda nao respondeu com servers:profile_frame).
func handle(msg: String, data: Array) -> bool:
	if _finished:
		return false
	var t := Time.get_ticks_usec()
	count_message(msg, data)
	var retry := false
	match msg:
		"performance:profile_frame":
			_performance(data)
			_perf_rows += 1
			_perf_since_enable += 1
			if want_servers and _servers_frames == 0 and _perf_since_enable >= 3 and _enable_sends < 6:
				retry = true
		"performance:profile_names":
			if data.size() >= 1 and data[0] is Array:
				_perf_custom = PackedStringArray(data[0])
		"servers:function_signature":
			if data.size() >= 2:
				_sigs[int(data[1])] = String(data[0])
		"servers:profile_frame":
			_servers(data, false)
		"servers:profile_total":
			_servers(data, true)
		"visual:profile_frame":
			_visual(data)
		"visual:hardware_info":
			if data.size() >= 2:
				_hw = [String(data[0]), String(data[1])]
		"scene:scene_tree":
			_scene(data)
	_handle_usec += Time.get_ticks_usec() - t
	_handle_n += 1
	return retry

func _performance(d: Array) -> void:
	var n_std := _perf_cols.size()
	var n_cust := maxi(0, d.size() - n_std)
	if _perf_hdr_n != d.size():
		var cols: PackedStringArray = ["t_ms"]
		for c in _perf_cols:
			cols.append(c + "_ms" if c in TIME_MS_MONITORS else c)
		for i in n_cust:
			cols.append("custom_" + (_perf_custom[i] if i < _perf_custom.size() else str(i)))
		var f := _f("performance.csv", ",".join(cols))
		if f and _perf_hdr_n != -1:
			f.store_line("#header," + ",".join(cols))
		_perf_hdr_n = d.size()
	var f2 := _f("performance.csv", "")
	if f2 == null:
		return
	var row: PackedStringArray = [str(_now())]
	for i in d.size():
		var v = d[i]
		if v == null:
			row.append("")
		elif i < n_std and _perf_cols[i] in TIME_MS_MONITORS:
			row.append(_ms(float(v)))
		else:
			row.append(str(snappedf(float(v), 0.0001)))
	f2.store_line(",".join(row))

func _servers(d: Array, final: bool) -> void:
	if d.size() < 7:
		return
	var sfx := "_total" if final else ""
	var t := _now()
	var frame := int(d[0])
	if not final:
		_servers_frames += 1
		_frame_ms.append(float(d[1]) * 1000.0)
	var f := _f("servers%s.csv" % sfx, "t_ms,frame,frame_ms,process_ms,physics_ms,physics_frame_ms,script_ms")
	if f:
		f.store_line("%d,%d,%s,%s,%s,%s,%s" % [t, frame, _ms(d[1]), _ms(d[2]), _ms(d[3]), _ms(d[4]), _ms(d[5])])
	var idx := 7
	var ns := int(d[6])
	var ff := _f("servers_funcs%s.csv" % sfx, "t_ms,frame,server,function,ms")
	for _s in ns:
		if idx + 2 > d.size():
			return
		var sname := String(d[idx])
		var sub := int(d[idx + 1])
		idx += 2
		for j in sub / 2:
			if idx + 2 > d.size():
				return
			var fname := String(d[idx])
			var ms := float(d[idx + 1]) * 1000.0
			idx += 2
			if ff:
				ff.store_line("%d,%d,%s,%s,%.4f" % [t, frame, _q(sname), _q(fname), ms])
			if not final:
				var k := sname + "/" + fname
				var a: Array = _srv.get(k, [0.0, 0, 0.0])
				a[0] += ms
				a[1] += 1
				a[2] = maxf(a[2], ms)
				_srv[k] = a
	if idx >= d.size():
		return
	var nf := int(d[idx]) / 5
	idx += 1
	var sf := _f("script_funcs%s.csv" % sfx, "t_ms,frame,script,line,function,calls,self_ms,total_ms,internal_ms")
	for _i in nf:
		if idx + 5 > d.size():
			return
		var sig := int(d[idx])
		var calls := int(d[idx + 1])
		var self_s := float(d[idx + 2])
		var tot_s := float(d[idx + 3])
		var int_s := float(d[idx + 4])
		idx += 5
		var name: String = _sigs.get(sig, "sig#%d" % sig)
		var p := name.split("::")
		var script := ""
		var line := "0"
		var fn := name
		if p.size() == 3:
			script = p[0]; line = p[1]; fn = p[2]
		elif p.size() == 4:
			script = p[0] + "::" + p[1]; line = p[2]; fn = p[3]
		if sf:
			sf.store_line("%d,%d,%s,%s,%s,%d,%.4f,%.4f,%.4f" % [t, frame, _q(script), line, _q(fn), calls, self_s * 1000.0, tot_s * 1000.0, int_s * 1000.0])
		if not final:
			var a: Array = _fn.get(name, [0, 0.0, 0.0, 0.0, 0, 0.0])
			a[0] += calls
			a[1] += self_s
			a[2] += tot_s
			a[3] += int_s
			a[4] += 1
			a[5] = maxf(a[5], tot_s)
			_fn[name] = a

func _visual(d: Array) -> void:
	# cpu_msec/gpu_msec sao TIMESTAMPS acumulados desde o inicio do quadro (confirmado em rendering_server_default.cpp e
	# editor_visual_profiler.cpp: duracao da area i = areas[i+1] - areas[i]; total do quadro = ultima area).
	if d.size() < 2:
		return
	_visual_frames += 1
	var t := _now()
	var frame := int(d[0])
	var n := int(d[1]) / 3
	var names: PackedStringArray = []
	var cpu_ts: PackedFloat64Array = []
	var gpu_ts: PackedFloat64Array = []
	var idx := 2
	for _i in n:
		if idx + 3 > d.size():
			break
		names.append(String(d[idx]))
		cpu_ts.append(float(d[idx + 1]))
		gpu_ts.append(float(d[idx + 2]))
		idx += 3
	var f := _f("visual.csv", "t_ms,frame,area,cpu_ms,gpu_ms,cpu_ts_ms,gpu_ts_ms")
	for i in names.size():
		var c := 0.0
		var g := 0.0
		if i + 1 < names.size():
			c = cpu_ts[i + 1] - cpu_ts[i]
			g = gpu_ts[i + 1] - gpu_ts[i]
		if f:
			f.store_line("%d,%d,%s,%.4f,%.4f,%.4f,%.4f" % [t, frame, _q(names[i]), c, g, cpu_ts[i], gpu_ts[i]])
		var a: Array = _vis_area.get(names[i], [0.0, 0.0, 0])
		a[0] += c
		a[1] += g
		a[2] += 1
		_vis_area[names[i]] = a
	if names.size() > 0:
		_vis_cpu.append(cpu_ts[names.size() - 1])
		_vis_gpu.append(gpu_ts[names.size() - 1])

func _scene(d: Array) -> void:
	if not _scene_raw_saved:
		_scene_raw_saved = true
		var rf := FileAccess.open(dir.path_join("scene_tree_first_raw.txt"), FileAccess.WRITE)
		if rf:
			rf.store_string(str(d.slice(0, 60)))
	var counts := {}
	var nodes := 0
	var idx := 0
	var by_script := 0
	while idx + 6 <= d.size():
		var cls := String(d[idx + 2])
		counts[cls] = int(counts.get(cls, 0)) + 1
		nodes += 1
		idx += 6
	_scene_snaps += 1
	_scene_last = counts
	var t := _now()
	var f := _f("scene.csv", "t_ms,nodes,array_len,leftover")
	if f:
		f.store_line("%d,%d,%d,%d" % [t, nodes, d.size(), d.size() - idx])
	var fc := _f("scene_classes.csv", "t_ms,class_or_script,count")
	if fc:
		for k in counts:
			fc.store_line("%d,%s,%d" % [t, _q(String(k)), counts[k]])

func flush() -> void:
	for k in _files:
		_files[k].flush()

static func _pct(a: Array, p: float) -> float:
	if a.is_empty():
		return 0.0
	var s := a.duplicate()
	s.sort()
	return float(s[mini(s.size() - 1, int(ceil(p * s.size())) - 1)])

func _mean(a: Array) -> float:
	if a.is_empty():
		return 0.0
	var s := 0.0
	for x in a:
		s += x
	return s / a.size()

func finish() -> void:
	if _finished:
		return
	_finished = true
	if not has_data():
		return   # sessao sem dados de profiler: nao cria pasta
	for k in _files:
		_files[k].flush()
	var sl: PackedStringArray = []
	sl.append("Visual: GPU zerada = a API grafica nao entregou timestamps de GPU; so a CPU vale.")
	sl.append("Sessao: %s  duracao: %.1f s" % [dir.get_file(), _now() / 1000.0])
	sl.append("GPU/CPU reportados: %s / %s" % [_hw[1], _hw[0]])
	sl.append("Quadros servers: %d  quadros visual: %d  mensagens tratadas: %d" % [_servers_frames, _visual_frames, _handle_n])
	if not _frame_ms.is_empty():
		var over := 0
		for x in _frame_ms:
			if x > 100.0:
				over += 1
		sl.append("frame_ms: media %.1f  p95 %.1f  max %.1f  quadros>100ms: %d" % [_mean(_frame_ms), _pct(_frame_ms, 0.95), _pct(_frame_ms, 1.0), over])
	if not _vis_cpu.is_empty():
		sl.append("render por quadro (ultimo timestamp): CPU media %.2f p95 %.2f ms | GPU media %.2f p95 %.2f ms" % [_mean(_vis_cpu), _pct(_vis_cpu, 0.95), _mean(_vis_gpu), _pct(_vis_gpu, 0.95)])
	sl.append("")
	sl.append("Top 20 funcoes de script por tempo total acumulado (s). Cada quadro traz so as %d mais caras: soma e limite inferior." % max_funcs)
	var keys := _fn.keys()
	keys.sort_custom(func(a, b): return _fn[a][2] > _fn[b][2])
	for i in mini(20, keys.size()):
		var a: Array = _fn[keys[i]]
		sl.append("%2d. total %8.3f  self %8.3f  calls %8d  quadros %5d  %s" % [i + 1, a[2], a[1], a[0], a[4], keys[i]])
	sl.append("")
	sl.append("Top 20 funcoes de servidor por tempo acumulado (ms)")
	var sk := _srv.keys()
	sk.sort_custom(func(a, b): return _srv[a][0] > _srv[b][0])
	for i in mini(20, sk.size()):
		var a2: Array = _srv[sk[i]]
		sl.append("%2d. %10.1f ms  n %5d  max %7.2f  %s" % [i + 1, a2[0], a2[1], a2[2], sk[i]])
	if not _scene_last.is_empty():
		sl.append("")
		sl.append("Nos por classe ou script (ultimo snapshot da arvore remota)")
		var ck := _scene_last.keys()
		ck.sort_custom(func(a, b): return _scene_last[a] > _scene_last[b])
		for i in mini(20, ck.size()):
			sl.append("%2d. %6d  %s" % [i + 1, _scene_last[ck[i]], ck[i]])
	var sf := FileAccess.open(dir.path_join("summary.txt"), FileAccess.WRITE)
	if sf:
		sf.store_string("\n".join(sl) + "\n")
	var mc := FileAccess.open(dir.path_join("messages.csv"), FileAccess.WRITE)
	if mc:
		mc.store_line("message,count,array_elements")
		for k in _msg_counts:
			mc.store_line("%s,%d,%d" % [_q(String(k)), _msg_counts[k][0], _msg_counts[k][1]])
	var meta := {
		"godot": Engine.get_version_info().get("string", ""),
		"duration_s": _now() / 1000.0,
		"cpu": _hw[0], "gpu": _hw[1],
		"max_funcs": max_funcs, "native_calls": native,
		"enable_sends": _enable_sends,
		"servers_frames": _servers_frames, "visual_frames": _visual_frames,
		"handler_total_ms": _handle_usec / 1000.0,
		"handler_mean_us": (float(_handle_usec) / _handle_n) if _handle_n > 0 else 0.0,
		"scene_snapshots": _scene_snaps,
	}
	var mf := FileAccess.open(dir.path_join("meta.json"), FileAccess.WRITE)
	if mf:
		mf.store_string(JSON.stringify(meta, "  "))
	for k in _files:
		_files[k].close()
	_files.clear()
	print("profiler_export: sessao gravada em ", dir)
