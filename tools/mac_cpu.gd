extends Node
## Harness de CPU no desktop (so em copia de trabalho; nao entra em .pck de entrega).
## Ativo com --maccpu. Abre o Overworld, mede custo de processamento por frame (P) e por passo de fisica (S)
## e bisseciona por script desligando set_process/set_physics_process. Use com --headless (renderer dummy)
## para isolar a CPU. Saida: linhas "[CPU] ...".

const WARM: = 20
const FRAMES: = 60
const TARGET: = "res://scenes/world/overworld.tscn"

var _phys_sum: = 0.0
var _phys_n: = 0


func _ready() -> void :
	if not "--maccpu" in OS.get_cmdline_user_args():
		set_process(false)
		set_physics_process(false)
		return
	_run.call_deferred()


func _physics_process(_d: float) -> void :
	_phys_sum += Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS)
	_phys_n += 1


func _run() -> void :
	Engine.max_fps = 0
	OS.low_processor_usage_mode_sleep_usec = 0
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	for i in 8:
		await get_tree().process_frame
	print("[CPU] display=%s method=%s ticks=%d max_steps=%d" % [DisplayServer.get_name(), RenderingServer.get_current_rendering_method(),
		Engine.physics_ticks_per_second, Engine.max_physics_steps_per_frame])
	var target: = TARGET
	var spawn: = "start"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--scene="):
			target = a.substr(8)
		elif a.begins_with("--spawn="):
			spawn = a.substr(8)
	await Transitions.go_to(target, spawn, true)
	for i in 240:
		await get_tree().process_frame
	_inventory()
	var base: = await _measure("baseline")
	for hz in [30, 120, 240, 60]:
		Engine.physics_ticks_per_second = hz
		var mh: = await _measure("physics_hz_%d" % hz)
		print("[CPU] HZ %d wall=%.3fms steps/frame=%.2f" % [hz, mh.wall_ms, mh.steps_per_frame])
	# grupos globais
	if "--base-only" in OS.get_cmdline_user_args():
		get_tree().quit()
		return
	if "--phys-split" in OS.get_cmdline_user_args():
		await _phys_split()
		get_tree().quit()
		return
	var phys_off: = await _with_physics_server_off()
	var keys: = _script_keys()
	print("[CPU] scripts com process/physics: %d" % keys.size())
	var rows: Array = []
	for k in keys.keys():
		var nodes: Array = keys[k]
		var before: = await _measure("pre")
		var restore: = _disable(nodes)
		var m: = await _measure(String(k))
		for r in restore:
			(r as Callable).call()
		var after: = await _measure("post")
		var ref_p: float = 0.5 * (before.p_ms + after.p_ms)
		var ref_s: float = 0.5 * (before.s_ms + after.s_ms)
		rows.append([String(k), nodes.size(), ref_p - m.p_ms, m.steps_per_frame])
	rows.sort_custom(func(a, b): return a[2] > b[2])
	print("[CPU] ---- ganho por script (ms por frame de processo / ms por passo de fisica), ordenado ----")
	for r in rows.slice(0, 30):
		print("[CPU] top %-58s nos=%4d dWall=%+6.3fms steps/frame=%.2f" % [r[0].get_file() if r[0].contains("/") else r[0], r[1], r[2], r[3]])
	get_tree().quit()


func _measure(label: String) -> Dictionary:
	for i in WARM:
		await get_tree().process_frame
	_phys_sum = 0.0
	_phys_n = 0
	var p: = 0.0
	var t0: = Time.get_ticks_usec()
	for i in FRAMES:
		await get_tree().process_frame
		p += Performance.get_monitor(Performance.TIME_PROCESS)
	var wall: = (Time.get_ticks_usec() - t0) / 1000.0 / FRAMES
	var res: = {"label": label, "p_ms": wall, "s_ms": 0.0,
		"wall_ms": wall, "steps_per_frame": float(_phys_n) / FRAMES}
	if label == "baseline" or label.begins_with("physics") or label.begins_with("ALL") or label.begins_with("tree"):
		print("[CPU] %-34s P=%6.3fms/frame  S=%6.3fms/step  wall=%6.3fms/frame  steps/frame=%.2f" % [label, res.p_ms, res.s_ms, res.wall_ms, res.steps_per_frame])
	return res


func _with_physics_server_off() -> Dictionary:
	PhysicsServer3D.set_active(false)
	var m: = await _measure("physics_server_3d_off")
	PhysicsServer3D.set_active(true)
	var all_nodes: Array = []
	_all(get_tree().root, all_nodes)
	var restore: = _disable(all_nodes.filter(func(n): return n.is_processing() or n.is_physics_processing()))
	var m2: = await _measure("ALL_script_process_off")
	for r in restore:
		(r as Callable).call()
	var cs: = get_tree().current_scene
	var old_mode: = cs.process_mode
	cs.process_mode = Node.PROCESS_MODE_DISABLED
	var m3: = await _measure("tree_current_scene_disabled")
	cs.process_mode = old_mode
	return m


func _disable(nodes: Array) -> Array:
	var restore: Array = []
	for n in nodes:
		if not is_instance_valid(n):
			continue
		var p: bool = n.is_processing()
		var q: bool = n.is_physics_processing()
		if p:
			n.set_process(false)
		if q:
			n.set_physics_process(false)
		restore.append(func():
			if is_instance_valid(n):
				n.set_process(p)
				n.set_physics_process(q))
	return restore


func _script_keys() -> Dictionary:
	var out: Dictionary = {}
	var all_nodes: Array = []
	_all(get_tree().root, all_nodes)
	for n in all_nodes:
		if n == self:
			continue
		if n.is_processing() or n.is_physics_processing():
			var s: Script = n.get_script()
			var key: String = s.resource_path if s != null and s.resource_path != "" else "native:" + n.get_class()
			if not out.has(key):
				out[key] = []
			out[key].append(n)
	return out


func _all(n: Node, out: Array) -> void :
	out.append(n)
	for c in n.get_children():
		_all(c, out)


func _inventory() -> void :
	var all_nodes: Array = []
	_all(get_tree().root, all_nodes)
	var proc: = 0
	var phys: = 0
	var sb: = 0
	var cs: = 0
	var rigid: = 0
	var char_b: = 0
	var area: = 0
	var lbl: = 0
	var spr: = 0
	for n in all_nodes:
		if n.is_processing():
			proc += 1
		if n.is_physics_processing():
			phys += 1
		if n is StaticBody3D:
			sb += 1
		elif n is RigidBody3D:
			rigid += 1
		elif n is CharacterBody3D:
			char_b += 1
		elif n is Area3D:
			area += 1
		if n is CollisionShape3D and not n.disabled:
			cs += 1
		if n is Label3D:
			lbl += 1
		if n is Sprite3D:
			spr += 1
	print("[CPU] INV nodes=%d processing=%d physics_processing=%d static=%d rigid=%d character=%d area=%d shapes_on=%d label3d=%d sprite3d=%d" % [
		all_nodes.size(), proc, phys, sb, rigid, char_b, area, cs, lbl, spr])
	print("[CPU] INV physics3d active_objects=%d collision_pairs=%d islands=%d" % [
		int(Performance.get_monitor(Performance.PHYSICS_3D_ACTIVE_OBJECTS)), int(Performance.get_monitor(Performance.PHYSICS_3D_COLLISION_PAIRS)),
		int(Performance.get_monitor(Performance.PHYSICS_3D_ISLAND_COUNT))])


func _phys_split() -> void :
	Engine.physics_ticks_per_second = 240
	Engine.max_physics_steps_per_frame = 64
	var all_nodes: Array = []
	_all(get_tree().root, all_nodes)
	var phys_nodes: = all_nodes.filter(func(n): return n != self and n.is_physics_processing())
	for rnd in 2:
		var a: = await _measure("hz240_base")
		PhysicsServer3D.set_active(false)
		var b: = await _measure("hz240_server_off")
		PhysicsServer3D.set_active(true)
		var restore: = _disable(phys_nodes)
		var c: = await _measure("hz240_phys_scripts_off")
		PhysicsServer3D.set_active(false)
		var d: = await _measure("hz240_both_off")
		PhysicsServer3D.set_active(true)
		for r in restore:
			(r as Callable).call()
		print("[CPU] SPLIT base=%.3f(%.2f st/fr) server_off=%.3f scripts_off=%.3f both_off=%.3f" % [a.wall_ms, a.steps_per_frame, b.wall_ms, c.wall_ms, d.wall_ms])
