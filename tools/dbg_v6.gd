extends Node
## v6.1: resumo e telemetria leve. Escreve user://summary_v6.txt (data/ no SD) e linhas [DBG6]
## em dbg_v3.log (via DbgTick._log). Desliga com o arquivo user://no_dbg_v6.
## Custo: 1 chamada por quadro + 6 monitores a cada 10 quadros; nenhuma linha por quadro.

const VERSION: = "v7b"
const LAST_STATE_PATH: = "user://last_state.txt"
const LAST_STATE_EVERY_MS: = 2000
const SLOW_LOAD_US: = 100000
const LS_CUTS: = ["cut_env", "cut_omni_shadow", "cut_minimap", "cut_water", "cut_fps", "cut_scale", "cut_msaa", "cut_zoo_shadow", "cut_vis_range", "cut_npc_far", "cut_grass_far", "cut_streamer", "cut_postfx", "cut_ledge", "cut_spawn_far", "cut_audio_preload"]
const PF_FRAMES: = 20
const PF_MAX_CANDS: = 24
const PF_SKIP: = ["player.gd", "game.gd", "camera_rig.gd", "touch_controls.gd", "pause_menu.gd", "hud.gd", "zone_streamer.gd", "dbg_v6.gd", "dbg_tick.gd", "settings.gd", "audio.gd", "battle.gd", "time_of_day.gd"]
const SUMMARY_PATH: = "user://summary_v6.txt"
const SUMMARY_EVERY_S: = 30.0
const SPIKE_MS: = 200.0
const SAMPLE_S: = 10.0
const SLOW_BATTLE_S: = 10.0
const AB_CUTS: = ["cut_env", "cut_omni_shadow", "cut_minimap", "cut_water", "cut_scale", "cut_msaa"]
const AB_SETTLE_S: = 2.0
const AB_PHASE_S: = 10.0
const CATS: = ["menu", "overworld", "interior", "battle"]
const CACHE_DIRS: = ["user://vulkan", "user://shader_cache", "user://vulkan_cache"]


class Stat:
	var frames: = 0
	var ms_total: = 0.0
	var ms_max: = 0.0
	var hist: = PackedInt32Array()
	var mon_n: = 0
	var proc: = 0.0
	var phys: = 0.0
	var draws: = 0.0
	var prims: = 0.0
	var nodes: = 0.0
	var fps_min: = 1.0e9
	var _w_ms: = 0.0
	var _w_n: = 0

	func _init() -> void :
		hist.resize(1200)

	func add(ms: float) -> void :
		frames += 1
		ms_total += ms
		if ms > ms_max:
			ms_max = ms
		hist[mini(int(ms * 2.0), 1199)] += 1
		_w_ms += ms
		_w_n += 1
		if _w_ms >= 1000.0:
			fps_min = minf(fps_min, _w_n * 1000.0 / _w_ms)
			_w_ms = 0.0
			_w_n = 0

	func mon(pr: float, ph: float, d: float, pm: float, n: float) -> void :
		mon_n += 1
		proc += pr
		phys += ph
		draws += d
		prims += pm
		nodes += n

	func pct(p: float) -> float:
		if frames == 0:
			return 0.0
		var target: = int(ceil(frames * p))
		var acc: = 0
		for i in 1200:
			acc += hist[i]
			if acc >= target:
				return (i + 1) * 0.5
		return 600.0

	func text() -> String:
		if frames == 0:
			return "sem quadros"
		var m: = float(maxi(mon_n, 1))
		var fmin: = "n/d" if fps_min > 1.0e8 else "%.1f" % fps_min
		return "frames=%d time_s=%.1f fps_avg=%.1f fps_min_1s=%s ms_p50=%.1f ms_p95=%.1f ms_max=%.0f process_ms=%.1f physics_ms=%.1f draws=%.0f prims=%.0f nodes=%.0f" % [
			frames, ms_total / 1000.0, frames * 1000.0 / maxf(ms_total, 1.0), fmin, pct(0.5), pct(0.95), ms_max,
			proc / m, phys / m, draws / m, prims / m, nodes / m]


class ErrLog extends Logger:
	var mu: = Mutex.new()
	var counts: = {"error": 0, "warning": 0, "script": 0, "shader": 0, "missing": 0}
	var firsts: = {"error": [], "warning": [], "script": [], "shader": [], "missing": []}

	func _log_error(function: String, file: String, line: int, code: String, rationale: String, _editor_notify: bool, error_type: int, _script_backtraces: Array[ScriptBacktrace]) -> void :
		var kind: = "error"
		if error_type == Logger.ERROR_TYPE_WARNING:
			kind = "warning"
		elif error_type == Logger.ERROR_TYPE_SCRIPT:
			kind = "script"
		elif error_type == Logger.ERROR_TYPE_SHADER:
			kind = "shader"
		var msg: = (rationale if rationale != "" else code)
		var low: = (msg + " " + code).to_lower()
		mu.lock()
		_note(kind, "%s (%s:%d)" % [msg.left(180), file.get_file(), line])
		if "missing" in low or "no such file" in low or "not found" in low or "failed loading" in low or "failed to load" in low or "cannot open" in low:
			_note("missing", "%s (%s:%d)" % [msg.left(180), file.get_file(), line])
		mu.unlock()

	func _note(kind: String, text: String) -> void :
		counts[kind] = int(counts[kind]) + 1
		var arr: Array = firsts[kind]
		if arr.size() < 5:
			arr.append(text)


var _on: = false
var _err: ErrLog
var _last_us: = 0
var _first: = true
var _fn: = 0
var _scene_cat: = "menu"
var _cat: = ""
var _cum: = {}
var _win: = Stat.new()
var _win_t: = 0.0
var _win_done: = false
var _samples: = {}
var _scene_log: Array = []
var _summary_t: = 0.0
var _sec_t: = 0.0
var _self_us: = 0
var _self_n: = 0
var _spikes: = 0
var _spikes_suppressed: = 0
var _spike_last_ms: = -10000
var _spike_list: Array = []
var _t_init_ms: = 0

var _b_active: = false
var _b_t0: = 0
var _b_steps: Array = []
var _b_last: = "-"
var _b_ready: = false
var _b_first_frame: = false
var _b_slow_n: = 0
var _b_loads: = 0
var _b_load_us: = 0
var _b_top: Array = []
var _b_kinds: = {}
var _b_records: Array = []
var _b_count: = 0
var _loads_total: = 0
var _loads_us: = 0

var phases: Array = []
var notes: = {}
var _cache0: = {}
var _cache1: = {}

var _video_line: = ""
var _mem_last: = {}
var _mem_peak: = {}

var _mark: = "-"
var _mark_ms: = 0
var _census_pending: = true
var _census_res: = {}
var _pf_enabled: = false
var _pf_state: = 0
var _pf_n: = 0
var _pf_sum: = 0.0
var _pf_a1: = 0.0
var _pf_b: = 0.0
var _pf_cands: Array = []
var _pf_done: = {}
var _pf_nodes: Array = []
var _pf_flags: Array = []
var _pf_name: = ""
var _pf_cat: = ""
var _pf_res: = {}
var _ab_enabled: = false
var _ab_done: = false
var _ab_i: = 0
var _ab_phase: = 0
var _ab_applied: = false
var _ab_t: = 0.0
var _ab_frames: = 0
var _ab_ms: = 0.0
var _ab_res: = {}


func _enter_tree() -> void :
	_t_init_ms = Time.get_ticks_msec()
	_on = (DbgTick._active() or FileAccess.file_exists("user://dbg_v6")) and not FileAccess.file_exists("user://no_dbg_v6")
	for c in CATS:
		_cum[c] = Stat.new()
	if not _on:
		return
	_err = ErrLog.new()
	OS.add_logger(_err)
	_cache0 = cache_sizes()


func _ready() -> void :
	_ls_on = not FileAccess.file_exists("user://no_last_state")
	if not _on:
		_ls_only = true
		set_process(_ls_on)
		return
	_ab_enabled = FileAccess.file_exists("user://ab_cuts")
	_pf_enabled = FileAccess.file_exists("user://prof_scripts")
	_last_us = Time.get_ticks_usec()
	DbgTick._log("[DBG6] v61 boot init_to_autoload_ms=%d renderer=%s os=%s switch_like=%s ab_cuts=%s cache_start=%s" % [
		_t_init_ms, RenderingServer.get_current_rendering_method(), OS.get_name(), Settings.switch_like(), _ab_enabled, str(_cache0)])


func _notification(what: int) -> void :
	if _on and (what == NOTIFICATION_WM_CLOSE_REQUEST or what == NOTIFICATION_PREDELETE):
		write_summary("close")


# ---------------------------------------------------------------- API para os hooks

func phase(name: String, ms: float, extra: String = "") -> void :
	var line: = "%s ms=%.0f %s" % [name, ms, extra]
	phases.append(line)
	if _on:
		DbgTick._log("[DBG6] boot phase " + line)


func cache_end() -> void :
	if not _on:
		return
	_cache1 = cache_sizes()
	DbgTick._log("[DBG6] boot cache_start=%s cache_end=%s" % [str(_cache0), str(_cache1)])


func step(name: String) -> void :
	if not _on:
		return
	if name == "start" or not _b_active:
		_begin_battle()
	var ms: = (Time.get_ticks_usec() - _b_t0) / 1000.0
	_b_steps.append([name, ms])
	_b_last = name
	if name == "ready_input":
		_b_ready = true
	DbgTick._log("[DBG6] battle step=%s ms=%.0f" % [name, ms])


## Marca um evento para aparecer nos picos seguintes (mark= e idade).
func mark(name: String) -> void :
	_mark = name
	_mark_ms = Time.get_ticks_msec()


func tload(path: String) -> Resource:
	var t: = Time.get_ticks_usec()
	var r: = ResourceLoader.load(path)
	var dt: = Time.get_ticks_usec() - t
	if dt > SLOW_LOAD_US and _on:
		DbgTick._log("[DBG6] slow_load ms=%.0f path=%s" % [dt / 1000.0, path])
		_mark = "load:" + path.get_file()
		_mark_ms = Time.get_ticks_msec()
	_loads_total += 1
	_loads_us += dt
	if _b_active:
		_b_loads += 1
		_b_load_us += dt
		var ext: = path.get_extension().to_lower()
		var kind: = "outros"
		if ext in ["ogg", "wav", "mp3"]:
			kind = "audio"
		elif ext in ["png", "jpg", "jpeg", "webp", "ctex", "svg"]:
			kind = "textura"
		var k: Array = _b_kinds.get(kind, [0, 0])
		k[0] = int(k[0]) + 1
		k[1] = int(k[1]) + dt
		_b_kinds[kind] = k
		if _b_top.size() < 10 or dt > int(_b_top[_b_top.size() - 1][0]):
			_b_top.append([dt, path])
			_b_top.sort_custom(func(a: Array, b: Array) -> bool: return int(a[0]) > int(b[0]))
			if _b_top.size() > 10:
				_b_top.resize(10)
	return r


# ---------------------------------------------------------------- batalha

func _begin_battle() -> void :
	_b_active = true
	_b_t0 = Time.get_ticks_usec()
	_b_steps = []
	_b_last = "-"
	_b_ready = false
	_b_first_frame = false
	_b_slow_n = 0
	_b_loads = 0
	_b_load_us = 0
	_b_top = []
	_b_kinds = {}
	_b_count += 1


func _end_battle() -> void :
	var total: = (Time.get_ticks_usec() - _b_t0) / 1000.0
	var parts: PackedStringArray = []
	for s in _b_steps:
		parts.append("%s=%.0f" % [s[0], float(s[1])])
	var top: PackedStringArray = []
	for e in _b_top:
		top.append("%.0fms:%s" % [int(e[0]) / 1000.0, String(e[1]).get_file()])
	var kinds: PackedStringArray = []
	for k in _b_kinds.keys():
		kinds.append("%s=%d/%.0fms" % [k, int(_b_kinds[k][0]), int(_b_kinds[k][1]) / 1000.0])
	var rec: = "#%d total_ms=%.0f pronta=%s passos[%s] cargas_sincronas=%d (%.0f ms) por_tipo[%s] top10[%s]" % [
		_b_count, total, _b_ready, ", ".join(parts), _b_loads, _b_load_us / 1000.0, ", ".join(kinds), "; ".join(top)]
	DbgTick._log("[DBG6] battle end " + rec)
	_b_records.append(rec)
	if _b_records.size() > 3:
		_b_records.pop_front()
	_b_active = false
	write_summary("battle_end")


func _battle_poll() -> void :
	var inb: bool = Battle.in_battle
	if inb and not _b_active:
		step("start_detected")
	elif not inb and _b_active:
		_end_battle()
	if _b_active:
		if not _b_first_frame:
			_b_first_frame = true
			step("first_frame")
		var el: = (Time.get_ticks_usec() - _b_t0) / 1.0e6
		if not _b_ready and el > SLOW_BATTLE_S * (_b_slow_n + 1) and _b_slow_n < 5:
			_b_slow_n += 1
			DbgTick._log("[DBG6] battle slow secs=%.1f last_step=%s intro=%s nodes=%d draws=%d loads=%d (%.0f ms) resources=%d" % [
				el, _b_last, Battle._intro, int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)),
				int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)), _b_loads, _b_load_us / 1000.0,
				int(Performance.get_monitor(Performance.OBJECT_RESOURCE_COUNT))])


# ---------------------------------------------------------------- por quadro

func _classify() -> String:
	var cs: = get_tree().current_scene
	if cs == null:
		return "menu"
	var zs: = get_tree().get_first_node_in_group("zone_streamer")
	if zs == null:
		return "menu"
	var act: = String(zs.active).to_lower()
	if act == "":
		return "menu"
	return "interior" if "interior" in act else "overworld"


var _ls_on: = false
var _ls_only: = false
var _ls_next_ms: = 0


## Estado minimo para correlacionar com um crash report: reescrito a cada 2 s e fechado (flush).
func _last_state_tick() -> void :
	var now: = Time.get_ticks_msec()
	if now < _ls_next_ms:
		return
	_ls_next_ms = now + LAST_STATE_EVERY_MS
	var cs: = get_tree().current_scene
	var zs: = get_tree().get_first_node_in_group("zone_streamer")
	var pl: Node3D = Game.get_player() if Game != null else null
	var pos: = "n/d"
	if pl != null and is_instance_valid(pl) and pl.is_inside_tree():
		var gp: = pl.global_position
		pos = "%.1f,%.1f,%.1f" % [gp.x, gp.y, gp.z]
	var cuts: PackedStringArray = []
	for k in LS_CUTS:
		if Settings.cut(k, k != "cut_vis_range"):
			cuts.append(k)
	var doomed: = -1
	if zs != null and "_doomed" in zs:
		doomed = (zs._doomed as Array).size()
	var f: = FileAccess.open(LAST_STATE_PATH, FileAccess.WRITE)
	if f == null:
		return
	f.store_string("versao=%s\nt_ms=%d\ncena=%s\nzona=%s\njogador=%s\nzonas_a_liberar=%d\nmark=%s age_ms=%d\nbatalha=%s\nnos=%d\nchaves=%s\n" % [
		VERSION, now, cs.scene_file_path if cs != null else "-", String(zs.active) if zs != null else "-", pos, doomed,
		_mark, now - _mark_ms, _b_last if _b_active else "-", int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)), " ".join(cuts)])
	f.close()


func _process(_d: float) -> void :
	if _ls_on:
		_last_state_tick()
	if _ls_only:
		return
	var t_in: = Time.get_ticks_usec()
	var ms: = (t_in - _last_us) / 1000.0
	_last_us = t_in
	if _first:
		_first = false
		return
	_fn += 1
	_battle_poll()
	if _fn % 15 == 1:
		_scene_cat = _classify()
	var cat: = "battle" if _b_active else _scene_cat
	if cat != _cat:
		_enter_cat(cat)
	var st: Stat = _cum[cat]
	st.add(ms)
	_win.add(ms)
	_win_t += ms / 1000.0
	if _fn % 10 == 0:
		var pr: = Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0
		var ph: = Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.0
		var dr: = Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)
		var pm: = Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)
		var nd: = Performance.get_monitor(Performance.OBJECT_NODE_COUNT)
		st.mon(pr, ph, dr, pm, nd)
		_win.mon(pr, ph, dr, pm, nd)
	if not _win_done and _win_t >= SAMPLE_S:
		_win_done = true
		var line: = "cat=%s %s" % [cat, _win.text()]
		_samples[cat] = line
		DbgTick._log("[DBG6] scene sample10s " + line)
	if ms > SPIKE_MS:
		_spikes += 1
		var now: = Time.get_ticks_msec()
		var entry: = "t_ms=%d ms=%.0f scene=%s battle_step=%s mark=%s age_ms=%d" % [now, ms, cat, _b_last if _b_active else "-", _mark, now - _mark_ms]
		_spike_list.append(entry)
		if _spike_list.size() > 8:
			_spike_list.pop_front()
		if now - _spike_last_ms >= 1000:
			_spike_last_ms = now
			DbgTick._log("[DBG6] spike " + entry + (" suprimidos=%d" % _spikes_suppressed if _spikes_suppressed > 0 else ""))
			_spikes_suppressed = 0
		else:
			_spikes_suppressed += 1
	_sec_t += ms
	if _sec_t >= 1000.0:
		_sec_t = 0.0
		_mem_poll()
	if _ab_enabled and not _ab_done:
		_ab_tick(ms, cat)
	if _census_pending and _win_t >= 12.0 and (cat == "overworld" or cat == "interior"):
		_census_pending = false
		_census(cat)
	if _pf_enabled and (cat == "overworld" or cat == "interior") and _win_t >= 15.0:
		_pf_tick(ms, cat)
	elif _pf_state != 0:
		_pf_abort()
	_summary_t += ms / 1000.0
	if _summary_t >= SUMMARY_EVERY_S:
		_summary_t = 0.0
		write_summary("periodic")
	_self_us += Time.get_ticks_usec() - t_in
	_self_n += 1


func _enter_cat(cat: String) -> void :
	if _cat != "":
		DbgTick._log("[DBG6] scene leave=%s enter=%s t_ms=%d" % [_cat, cat, Time.get_ticks_msec()])
		_scene_log.append("%d:%s>%s" % [Time.get_ticks_msec(), _cat, cat])
		if _scene_log.size() > 12:
			_scene_log.pop_front()
	_cat = cat
	_census_pending = true
	_win = Stat.new()
	_win_t = 0.0
	_win_done = false


# ---------------------------------------------------------------- custo por script

func _script_key(n: Node) -> String:
	var s: Script = n.get_script() as Script
	return s.resource_path.get_file() if s != null and s.resource_path != "" else "native:" + n.get_class()


## Censo: nos totais e nos que processam, por script (uma vez por entrada em cena, apos 12 s).
func _census(cat: String) -> void :
	var t: = Time.get_ticks_usec()
	var by: = {}
	var stack: Array = [get_tree().root]
	var total: = 0
	var proc: = 0
	var phys: = 0
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		total += 1
		var p: = n.is_processing()
		var ph: = n.is_physics_processing()
		if p or ph:
			var k: = _script_key(n)
			var e: Array = by.get(k, [0, 0])
			e[0] = int(e[0]) + 1
			by[k] = e
			proc += 1 if p else 0
			phys += 1 if ph else 0
		for c in n.get_children():
			stack.append(c)
	var rows: Array = []
	for k in by:
		rows.append([int(by[k][0]), k])
	rows.sort_custom(func(a: Array, b: Array) -> bool: return int(a[0]) > int(b[0]))
	var txt: PackedStringArray = []
	for i in mini(8, rows.size()):
		txt.append("%s x%d" % [rows[i][1], rows[i][0]])
	_census_res[cat] = "nos=%d processando=%d fisica=%d scripts_ativos=%d top: %s (censo %.0f ms)" % [total, proc, phys, rows.size(), ", ".join(txt), (Time.get_ticks_usec() - t) / 1000.0]
	_pf_cands = []
	for r in rows:
		var k: String = r[1]
		if k.begins_with("native:") or PF_SKIP.has(k) or _pf_done.has(cat + "/" + k):
			continue
		_pf_cands.append(k)
		if _pf_cands.size() >= PF_MAX_CANDS:
			break
	DbgTick._log("[DBG6] census cat=%s %s" % [cat, _census_res[cat]])


func _pf_collect(key: String) -> Array:
	var out: Array = []
	var stack: Array = [get_tree().root]
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		if (n.is_processing() or n.is_physics_processing()) and _script_key(n) == key:
			out.append(n)
		for c in n.get_children():
			stack.append(c)
	return out


func _pf_restore() -> void :
	for i in _pf_nodes.size():
		var n: Node = _pf_nodes[i]
		if is_instance_valid(n):
			n.set_process(bool(_pf_flags[i][0]))
			n.set_physics_process(bool(_pf_flags[i][1]))
	_pf_nodes = []
	_pf_flags = []


func _pf_abort() -> void :
	_pf_restore()
	_pf_state = 0
	_pf_n = 0
	_pf_sum = 0.0


## ABA opt-in (data/prof_scripts): mede o quadro com e sem o processamento de cada script
## (20 quadros por fase), um script por vez, so no overworld/interior.
func _pf_tick(ms: float, cat: String) -> void :
	if _pf_state == 0:
		if _pf_cands.is_empty():
			return
		_pf_name = _pf_cands.pop_front()
		_pf_cat = cat
		_pf_nodes = _pf_collect(_pf_name)
		if _pf_nodes.is_empty():
			_pf_nodes = []
			return
		_pf_state = 1
		_pf_n = 0
		_pf_sum = 0.0
		return
	if _pf_state == 2 and _pf_n < 2:
		_pf_n += 1
		return
	_pf_sum += ms
	_pf_n += 1
	var need: = PF_FRAMES + (2 if _pf_state == 2 else 0)
	if _pf_n < need:
		return
	var avg: = _pf_sum / PF_FRAMES
	_pf_n = 0
	_pf_sum = 0.0
	if _pf_state == 1:
		_pf_a1 = avg
		_pf_flags = []
		for n in _pf_nodes:
			_pf_flags.append([n.is_processing(), n.is_physics_processing()])
			n.set_process(false)
			n.set_physics_process(false)
		_pf_state = 2
	elif _pf_state == 2:
		_pf_b = avg
		_pf_restore_keep()
		_pf_state = 3
	else:
		var delta: = (_pf_a1 + avg) / 2.0 - _pf_b
		var cnt: = _pf_nodes_count
		var d: Dictionary = _pf_res.get(_pf_cat, {})
		d[_pf_name] = [delta, cnt]
		_pf_res[_pf_cat] = d
		_pf_done[_pf_cat + "/" + _pf_name] = true
		_pf_state = 0
		_pf_nodes = []
		_pf_flags = []


var _pf_nodes_count: = 0


func _pf_restore_keep() -> void :
	_pf_nodes_count = _pf_nodes.size()
	for i in _pf_nodes.size():
		var n: Node = _pf_nodes[i]
		if is_instance_valid(n):
			n.set_process(bool(_pf_flags[i][0]))
			n.set_physics_process(bool(_pf_flags[i][1]))


# ---------------------------------------------------------------- memoria

func _mem_poll() -> void :
	var vals: = {
		"textura_mem_b": Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED),
		"buffer_mem_b": Performance.get_monitor(Performance.RENDER_BUFFER_MEM_USED),
		"video_mem_b": Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED),
		"rs_textura_b": float(RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TEXTURE_MEM_USED)),
		"rs_buffer_b": float(RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_BUFFER_MEM_USED)),
		"rs_video_b": float(RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED)),
		"recursos": Performance.get_monitor(Performance.OBJECT_RESOURCE_COUNT),
		"orfaos": Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT),
		"objetos": Performance.get_monitor(Performance.OBJECT_COUNT),
		"static_b": Performance.get_monitor(Performance.MEMORY_STATIC),
	}
	for k in vals.keys():
		_mem_last[k] = vals[k]
		_mem_peak[k] = maxf(float(_mem_peak.get(k, 0.0)), float(vals[k]))


func cache_sizes() -> Dictionary:
	var out: = {}
	for p in CACHE_DIRS:
		var b: = _dir_bytes(p, 0)
		if b >= 0:
			out[p] = b
	if out.is_empty():
		out["ausente"] = -1
	return out


func _dir_bytes(path: String, depth: int) -> int:
	var d: = DirAccess.open(path)
	if d == null:
		return -1
	var total: = 0
	for f in d.get_files():
		var fa: = FileAccess.open(path.path_join(f), FileAccess.READ)
		if fa != null:
			total += fa.get_length()
	if depth < 4:
		for s in d.get_directories():
			var sb: = _dir_bytes(path.path_join(s), depth + 1)
			if sb > 0:
				total += sb
	return total


# ---------------------------------------------------------------- A/B de cortes

func _ab_tick(ms: float, cat: String) -> void :
	if cat != "overworld":
		if _ab_applied:
			_ab_clear()
		return
	var cut: String = AB_CUTS[_ab_i]
	var on_first: = (_ab_i % 2 == 0)
	var want_on: = (_ab_phase == 0) == on_first
	if not _ab_applied:
		Settings.cut_override[cut] = want_on
		Settings.apply_cuts_now()
		_ab_applied = true
		_ab_t = 0.0
		_ab_frames = 0
		_ab_ms = 0.0
		return
	_ab_t += ms / 1000.0
	if _ab_t > AB_SETTLE_S:
		_ab_frames += 1
		_ab_ms += ms
	if _ab_t >= AB_SETTLE_S + AB_PHASE_S:
		var fps: = _ab_frames * 1000.0 / maxf(_ab_ms, 1.0)
		var res: Dictionary = _ab_res.get(cut, {})
		res["on" if want_on else "off"] = fps
		_ab_res[cut] = res
		DbgTick._log("[DBG6] ab cut=%s %s fps=%.1f ms_avg=%.1f" % [cut, "on" if want_on else "off", fps, _ab_ms / maxf(_ab_frames, 1)])
		_ab_clear()
		_ab_phase += 1
		if _ab_phase >= 2:
			_ab_phase = 0
			_ab_i += 1
			if _ab_i >= AB_CUTS.size():
				_ab_done = true
				DbgTick._log("[DBG6] ab done")
				write_summary("ab_done")


func _ab_clear() -> void :
	Settings.cut_override.clear()
	Settings.apply_cuts_now()
	_ab_applied = false


# ---------------------------------------------------------------- resumo

func _cuts_text() -> String:
	var parts: PackedStringArray = []
	for k in ["cut_env", "cut_omni_shadow", "cut_minimap", "cut_water", "cut_fps", "cut_scale", "cut_msaa", "cut_zoo_shadow"]:
		parts.append("%s=%s" % [k, "ON" if Settings.cut(k) else "off"])
	parts.append("cut_vis_range=%s" % ("ON" if Settings.cut("cut_vis_range", false) else "off"))
	return " ".join(parts)


func _fmt_mem(k: String) -> String:
	var a: = float(_mem_last.get(k, 0.0))
	var b: = float(_mem_peak.get(k, 0.0))
	if a < 0.0 or a > 1.0e12 or b > 1.0e12:
		return "%s=invalido(estouro do contador do driver)" % k
	return "%s=%.0f(pico %.0f)" % [k, a, b]


func summary_text(reason: String) -> String:
	var L: PackedStringArray = []
	var vp: Viewport = get_viewport() if is_inside_tree() else null
	var wnd: Window = get_window() if is_inside_tree() else null
	var win: = wnd.size if wnd != null else Vector2i.ZERO
	var sc: = vp.scaling_3d_scale if vp != null else 1.0
	L.append("== summary_v6 %s == motivo=%s t_ms=%d" % [VERSION, reason, Time.get_ticks_msec()])
	L.append("variante=%s renderer_real=%s os=%s switch_like=%s mobile_feature=%s" % [
		"compat" if str(ProjectSettings.get_setting("rendering/renderer/rendering_method")) == "gl_compatibility" else "mobile",
		RenderingServer.get_current_rendering_method(), OS.get_name(), Settings.switch_like(), OS.has_feature("mobile")])
	L.append("cortes: " + _cuts_text())
	var vline: = "video: escala3d=%.2f janela=%dx%d render=%dx%d quality=%d resolution=%d max_fps=%d vsync=%d msaa=%d taa=%s physics_hz=%d steps_max=%d" % [
		sc, win.x, win.y, roundi(win.x * sc), roundi(win.y * sc), Settings.quality, Settings.resolution, Engine.max_fps,
		DisplayServer.window_get_vsync_mode(), vp.msaa_3d if vp != null else -1, vp.use_taa if vp != null else false, Engine.physics_ticks_per_second, Engine.max_physics_steps_per_frame]
	if vp != null:
		_video_line = vline
	L.append(_video_line if vp == null and _video_line != "" else vline)
	L.append("-- boot (init_to_autoload_ms=%d)" % _t_init_ms)
	for p in phases:
		L.append("  " + p)
	L.append("  cache_inicio=%s cache_fim=%s" % [str(_cache0), str(_cache1)])
	L.append("-- cenas (acumulado; fps_min_1s = pior janela de 1 s)")
	for c in CATS:
		L.append("  %s: %s" % [c, (_cum[c] as Stat).text()])
	L.append("-- primeiros 10 s de cada entrada em cena (ultima de cada)")
	for c in CATS:
		L.append("  %s: %s" % [c, String(_samples.get(c, "sem amostra"))])
	L.append("  trocas: " + " ".join(_scene_log))
	L.append("-- censo de nos (12 s apos entrar em cena; ultima de cada)")
	for c in ["overworld", "interior"]:
		L.append("  %s: %s" % [c, String(_census_res.get(c, "sem censo"))])
	L.append("-- top 5 de custo por script (ABA ms/quadro; so com data/prof_scripts; ruido ~ +-3 ms; ordem por ganho)")
	for c in ["overworld", "interior"]:
		var d: Dictionary = _pf_res.get(c, {})
		var rows: Array = []
		for k in d:
			rows.append([float(d[k][0]), k, int(d[k][1])])
		rows.sort_custom(func(a: Array, b: Array) -> bool: return float(a[0]) > float(b[0]))
		var parts: PackedStringArray = []
		for i in mini(5, rows.size()):
			parts.append("%s %+.1f ms (x%d)" % [rows[i][1], rows[i][0], rows[i][2]])
		L.append("  %s (%d scripts medidos): %s" % [c, rows.size(), "; ".join(parts) if not parts.is_empty() else "sem dados"])
	L.append("-- batalhas (%d; ultimas 3)" % _b_count)
	for r in _b_records:
		L.append("  " + r)
	if _b_active:
		L.append("  em andamento: ultimo_passo=%s pronta=%s passos=%s" % [_b_last, _b_ready, str(_b_steps)])
	L.append("  cargas_sincronas_total=%d (%.0f ms) via wrappers em battle/vfx/pokemon_sprites/async_assets/audio" % [_loads_total, _loads_us / 1000.0])
	L.append("-- picos > %.0f ms: %d (ultimos %d)" % [SPIKE_MS, _spikes, _spike_list.size()])
	for s in _spike_list:
		L.append("  " + s)
	if _ab_enabled:
		L.append("-- A/B por corte no overworld (fps on / off; concluido=%s)" % _ab_done)
		for c in AB_CUTS:
			var r: Dictionary = _ab_res.get(c, {})
			if r.has("on") and r.has("off"):
				L.append("  %s on=%.1f off=%.1f ganho=%+.1f fps" % [c, float(r["on"]), float(r["off"]), float(r["on"]) - float(r["off"])])
			else:
				L.append("  %s incompleto %s" % [c, str(r)])
	L.append("-- memoria (ultimo valor; pico). 0 em tudo = monitor indisponivel neste driver")
	L.append("  " + " ".join([_fmt_mem("textura_mem_b"), _fmt_mem("buffer_mem_b"), _fmt_mem("video_mem_b")]))
	L.append("  " + " ".join([_fmt_mem("rs_textura_b"), _fmt_mem("rs_buffer_b"), _fmt_mem("rs_video_b")]))
	L.append("  " + " ".join([_fmt_mem("recursos"), _fmt_mem("orfaos"), _fmt_mem("objetos"), _fmt_mem("static_b")]))
	var mi: = OS.get_memory_info()
	L.append("  os_memory_info physical=%s free=%s available=%s" % [str(mi.get("physical", "n/d")), str(mi.get("free", "n/d")), str(mi.get("available", "n/d"))])
	L.append("-- erros e avisos (contagem; 5 primeiros de cada)")
	_err.mu.lock()
	for k in ["script", "shader", "missing", "error", "warning"]:
		L.append("  %s: %d" % [k, int(_err.counts[k])])
		for m in _err.firsts[k]:
			L.append("    - " + String(m))
	_err.mu.unlock()
	L.append("-- custo do proprio resumo: %.1f us/quadro medios (%d quadros)" % [float(_self_us) / maxf(_self_n, 1), _self_n])
	return "\n".join(L) + "\n"


func write_summary(reason: String) -> void :
	if not _on or _err == null:
		return
	var text: = summary_text(reason)
	var f: = FileAccess.open(SUMMARY_PATH, FileAccess.WRITE)
	if f == null:
		return
	f.store_string(text)
	f.close()
