extends Node
## Harness de overworld no desktop (copia de medicao; nao entra em .pck de entrega).
## Ativo com --macow [--zones=start,<spawn>,...] [--frames=N] [--warm=N] [--sim-switch].
## Por zona: espera --warm quadros, zera o ProfV8, mede --frames quadros e imprime
##   [OW] zona=... process_ms=.. fisica_ms=.. quadro_ms=.. nos=.. (media de Performance.TIME_PROCESS / TIME_PHYSICS_PROCESS)
##   [OW] censo ... (tipos de no) e as linhas "[DBG6] prof ..." do ProfV8 (precisa de user://prof_scripts).
## --sim-switch liga Settings._switch_like (os cortes so existem no Switch).
## --cut-off=a,b desliga esses cortes (Settings.cut_override) para medir "antes".

var _frames: = 0
var _acc_p: = 0.0
var _acc_f: = 0.0
var _acc_dt: = 0.0
var _max_dt: = 0.0
var _go: = false
var _last: = 0


func _ready() -> void :
	if not "--macow" in OS.get_cmdline_user_args():
		set_process(false)
		return
	_run.call_deferred()


func _arg(prefix: String, def: String) -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with(prefix):
			return a.substr(prefix.length())
	return def


func _process(_d: float) -> void :
	if not _go:
		return
	var now: = Time.get_ticks_usec()
	var dt: = (now - _last) / 1000.0
	_last = now
	_acc_dt += dt
	_max_dt = maxf(_max_dt, dt)
	_acc_p += Performance.get_monitor(Performance.TIME_PROCESS)
	_acc_f += Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS)
	_frames += 1


func _wait(n: int) -> void :
	for i in n:
		await get_tree().process_frame


func _census() -> String:
	var counts: = {}
	var vis_counts: = {}
	var stack: Array = [get_tree().root]
	var mon_on: = 0
	var areas: = 0
	var proc: = 0
	var phys: = 0
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		for c in n.get_children():
			stack.append(c)
		var k: = n.get_class()
		if k in ["Area3D", "CollisionShape3D", "StaticBody3D", "CharacterBody3D", "RigidBody3D", "MeshInstance3D", "Label3D", "GPUParticles3D", "CPUParticles3D", "Sprite3D", "AnimatedSprite3D", "OmniLight3D", "SpotLight3D", "MultiMeshInstance3D", "Timer"]:
			counts[k] = int(counts.get(k, 0)) + 1
			if n is Node3D and (n as Node3D).is_visible_in_tree():
				vis_counts[k] = int(vis_counts.get(k, 0)) + 1
		if n is Area3D:
			areas += 1
			if (n as Area3D).monitoring:
				mon_on += 1
		if n.is_processing():
			proc += 1
		if n.is_physics_processing():
			phys += 1
	var parts: PackedStringArray = []
	for k in counts:
		parts.append("%s=%d(vis %d)" % [k, counts[k], int(vis_counts.get(k, 0))])
	return "%s area_monitoring=%d/%d com_process=%d com_physics=%d" % [" ".join(parts), mon_on, areas, proc, phys]


func _measure(tag: String, frames: int) -> void :
	await _wait(2)
	if ProfV8.on:
		ProfV8._report()
	_frames = 0
	_acc_p = 0.0
	_acc_f = 0.0
	_acc_dt = 0.0
	_max_dt = 0.0
	_last = Time.get_ticks_usec()
	_go = true
	await _wait(frames)
	_go = false
	var n: = maxi(_frames, 1)
	var pm: = _acc_p / n * 1000.0
	var fm: = _acc_f / n * 1000.0
	print("[OW] zona=%s quadros=%d process_ms=%.3f fisica_ms=%.3f soma_ms=%.3f quadro_ms=%.2f quadro_max_ms=%.1f nos=%d" % [
		tag, n, pm, fm, pm + fm, _acc_dt / n, _max_dt, int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))])
	print("[OW] censo zona=%s %s" % [tag, _census()])
	if ProfV8.on:
		ProfV8._report()


func _run() -> void :
	await _wait(8)
	if "--nolimit" in OS.get_cmdline_user_args():
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
		Engine.max_fps = 0
	if "--sim-switch" in OS.get_cmdline_user_args():
		Settings._switch_like = 1
	for c in _arg("--cut-off=", "").split(",", false):
		Settings.cut_override[c] = false
	for c in _arg("--cut-on=", "").split(",", false):
		Settings.cut_override[c] = true
	print("[OW] user_dir=%s switch_like=%s prof=%s" % [OS.get_user_data_dir(), Settings.switch_like(), ProfV8.on])
	await Transitions.go_to("res://scenes/world/overworld.tscn", "start", true)
	await _wait(int(_arg("--warm=", "300")))
	var MonScript = load("res://scripts/stats/mon.gd")
	if Game.party.is_empty():
		var m = MonScript.create("squirtle", 5)
		m.owner = "player"
		Game.party.append(m)
	var frames: = int(_arg("--frames=", "600"))
	var zones: = _arg("--zones=", "start").split(",", false)
	var st: Node = get_tree().get_first_node_in_group("zone_streamer")
	for z in zones:
		if z != "start" and st != null:
			st.debug_goto = z
			await _wait(int(_arg("--warm=", "300")) * 2)
		await _measure(z, frames)
	get_tree().quit()
