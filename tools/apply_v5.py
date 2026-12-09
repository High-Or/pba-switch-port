"""v5-diag sobre uma copia de work/port-v4: diagnostico de fisica, argumentos, zonas e RAM.
Uso: python3 -I tools/apply_v5.py <pasta do projeto>
Comportamento do jogo inalterado, salvo dois toggles por arquivo em user:// (data/ no SD):
  force_physics_30  -> physics_ticks_per_second=30 e max_physics_steps_per_frame=2
  zones_radius_0    -> ZoneStreamer.neighbor_range=-1 (so a zona atual e carregada)
"""
import os
import sys

root = sys.argv[1]


def sub(rel, old, new):
    p = os.path.join(root, rel)
    with open(p, encoding="utf-8") as f:
        text = f.read()
    assert text.count(old) == 1, "trecho nao unico ou ausente em %s: %r (%d)" % (rel, old[:60], text.count(old))
    with open(p, "w", encoding="utf-8") as f:
        f.write(text.replace(old, new))


T = "scripts/dbg_tick.gd"

# 1) estado do acumulador + toggle de fisica (roda mesmo sem _active, pois o arquivo e explicito)
sub(T, 'var _env_desc: = "-"\n', '''var _env_desc: = "-"

const FORCE_PHYSICS_FILE: = "user://force_physics_30"
var _forced_physics: = false
var _phys_steps_total: = 0
var _phys_steps_seen: = 0
var _acc_frames: = 0
var _acc_delta: = 0.0
var _acc_delta_max: = 0.0
var _acc_proc: = 0.0
var _acc_proc_max: = 0.0
var _acc_phys: = 0.0
var _acc_phys_max: = 0.0
var _acc_steps: = 0
var _acc_steps_max: = 0
''')

sub(T, '''func _enter_tree() -> void :
	if not _active():
		return
''', '''func _enter_tree() -> void :
	# Autoload mais tardio: roda depois de Settings._ready, entao este valor vence.
	if FileAccess.file_exists(FORCE_PHYSICS_FILE):
		Engine.physics_ticks_per_second = 30
		Engine.max_physics_steps_per_frame = 2
		_forced_physics = true
	if not _active():
		return
''')

sub(T, '''	if not _active():
		set_process(false)
		return
	_report_cfg.call_deferred()''', '''	if not _active():
		set_process(false)
		set_physics_process(false)
		return
	_report_cfg.call_deferred()''')

# 2) boot: argumentos, o que Settings aplicou, valores efetivos de motor
sub(T, '''	_log("[DBG] effective " + _effective())
''', '''	_log("[DBG] effective " + _effective())
	_log_boot_v5()
''')

sub(T, '''func _effective() -> String:''', '''func _log_boot_v5() -> void :
	var user_args: = OS.get_cmdline_user_args()
	_log("[DBG5] cmdline_args=%s" % [str(OS.get_cmdline_args())])
	_log("[DBG5] cmdline_user_args=%s" % [str(user_args)])
	_log("[DBG5] settings physics30_flag_in_user_args=%s mobile_physics_cap_flag_in_user_args=%s has_feature_mobile=%s settings.mobile_physics()=%s" % [
		"--physics-30" in user_args, "--mobile-physics-cap" in user_args,
		OS.has_feature("mobile"), Settings.mobile_physics()])
	_log("[DBG5] flag_in_cmdline_args physics30=%s mobile_physics_cap=%s" % [
		"--physics-30" in OS.get_cmdline_args(), "--mobile-physics-cap" in OS.get_cmdline_args()])
	_log("[DBG5] toggles force_physics_30=%s (aplicado=%s) zones_radius_0=%s no_prewarm=%s" % [
		FileAccess.file_exists(FORCE_PHYSICS_FILE), _forced_physics,
		FileAccess.file_exists("user://zones_radius_0"), FileAccess.file_exists("user://no_prewarm")])
	_log("[DBG5] engine %s" % _engine_cfg())


func _engine_cfg() -> String:
	return "physics_ticks_per_second=%d max_physics_steps_per_frame=%d max_fps=%d physics_jitter_fix=%.2f low_processor_usage=%s sleep_usec=%d vsync=%d physics_interpolation=%s" % [
		Engine.physics_ticks_per_second, Engine.max_physics_steps_per_frame, Engine.max_fps,
		Engine.physics_jitter_fix, OS.low_processor_usage_mode, OS.low_processor_usage_mode_sleep_usec,
		DisplayServer.window_get_vsync_mode(), get_tree().physics_interpolation]


func _effective() -> String:''')

# 3) amostragem por frame e por passo de fisica
sub(T, '''func _process(_d: float) -> void :
	var cs: = get_tree().current_scene''', '''func _physics_process(_d: float) -> void :
	_phys_steps_total += 1


func _sample(d: float) -> void :
	var steps: = _phys_steps_total - _phys_steps_seen
	_phys_steps_seen = _phys_steps_total
	var pr: = Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0
	var ph: = Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.0
	_acc_frames += 1
	_acc_delta += d
	_acc_delta_max = maxf(_acc_delta_max, d)
	_acc_proc += pr
	_acc_proc_max = maxf(_acc_proc_max, pr)
	_acc_phys += ph
	_acc_phys_max = maxf(_acc_phys_max, ph)
	_acc_steps += steps
	_acc_steps_max = maxi(_acc_steps_max, steps)


func _zones_info() -> String:
	var zs: = get_tree().get_first_node_in_group("zone_streamer")
	if zs == null:
		return "zones=none"
	return "zones_active=%s zones_loaded=%d [%s] zones_neighbor_range=%.1f" % [
		zs.active, zs.loaded.size(), ", ".join(zs.loaded.keys()), zs.neighbor_range]


func _mem_info() -> String:
	var mi: = OS.get_memory_info()
	return "os_static_b=%d os_static_peak_b=%d perf_mem_static_b=%d perf_mem_static_max_b=%d mem_physical_b=%d mem_free_b=%d mem_available_b=%d mem_stack_b=%d" % [
		OS.get_static_memory_usage(), OS.get_static_memory_peak_usage(),
		int(Performance.get_monitor(Performance.MEMORY_STATIC)), int(Performance.get_monitor(Performance.MEMORY_STATIC_MAX)),
		int(mi.get("physical", -2)), int(mi.get("free", -2)), int(mi.get("available", -2)), int(mi.get("stack", -2))]


func _tick_v5() -> void :
	var n: = maxi(_acc_frames, 1)
	var t: = maxf(_acc_delta, 0.000001)
	_log("[DBG5] t_ms=%d frames=%d fps_avg=%.1f frame_ms_avg=%.1f frame_ms_max=%.1f process_ms_avg=%.2f process_ms_max=%.2f physics_ms_avg=%.2f physics_ms_max=%.2f steps_per_frame_avg=%.2f steps_per_frame_max=%d steps_per_s=%.1f %s" % [
		Time.get_ticks_msec(), _acc_frames, _acc_frames / t, 1000.0 * _acc_delta / n, _acc_delta_max * 1000.0,
		_acc_proc / n, _acc_proc_max, _acc_phys / n, _acc_phys_max,
		float(_acc_steps) / n, _acc_steps_max, _acc_steps / t, _engine_cfg()])
	_log("[DBG5] t_ms=%d nodes=%d objects=%d resources=%d orphans=%d %s %s" % [
		Time.get_ticks_msec(),
		int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)),
		int(Performance.get_monitor(Performance.OBJECT_COUNT)),
		int(Performance.get_monitor(Performance.OBJECT_RESOURCE_COUNT)),
		int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)),
		_mem_info(), _zones_info()])
	_acc_frames = 0
	_acc_delta = 0.0
	_acc_delta_max = 0.0
	_acc_proc = 0.0
	_acc_proc_max = 0.0
	_acc_phys = 0.0
	_acc_phys_max = 0.0
	_acc_steps = 0
	_acc_steps_max = 0


func _process(_d: float) -> void :
	_sample(_d)
	var cs: = get_tree().current_scene''')

sub(T, '''		_env_info(cs),
		_effective(),
	])
''', '''		_env_info(cs),
		_effective(),
	])
	_tick_v5()
''')

# 4) zonas: toggle zones_radius_0 (nenhum vizinho e pedido nem pre-carregado)
sub("scripts/world/zone_streamer.gd",
    '''func _ready() -> void :
	add_to_group("zone_streamer")
''', '''func _ready() -> void :
	add_to_group("zone_streamer")
	if FileAccess.file_exists("user://zones_radius_0"):
		neighbor_range = -1.0
		print("[zones] zones_radius_0: neighbor_range=-1 (so a zona atual)")
''')
print("apply_v5 ok")
