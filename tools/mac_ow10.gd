extends Node
## Harness de overworld da v10 (copia de medicao; nao entra em .pck de entrega).
## Ativo com --macow10 [--zones=start,<spawn>] [--frames=N] [--warm=N] [--sim-switch]
##   [--cut-off=a,b] [--cut-on=a,b] [--scale=0.75] [--off=mm,mesh,...] [--runs=N]
## Por zona e por configuracao imprime UMA linha:
##   [OW10] cfg=<nome> zona=.. quadros=.. quadro_ms=.. process_ms=.. fisica_ms=.. cpu_render_ms=.. gpu_render_ms=..
##          draws=.. prims=.. objetos=.. fis_ativos=.. fis_pares=.. fis_ilhas=.. nos=..
## --off liga em sequencia (bisseccao): cada item desliga um grupo (ver _apply_off), mede, e restaura.
## Precisa de --rendering-driver vulkan para o gpu_render_ms valer (Metal nao entrega).

var _frames: = 0
var _acc: = {}
var _go: = false
var _last: = 0
var _vp_rid: RID


func _ready() -> void :
	if not "--macow10" in OS.get_cmdline_user_args():
		set_process(false)
		return
	_run.call_deferred()


func _arg(prefix: String, def: String) -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with(prefix):
			return a.substr(prefix.length())
	return def


func _add(k: String, v: float) -> void :
	_acc[k] = float(_acc.get(k, 0.0)) + v


func _process(_d: float) -> void :
	if not _go:
		return
	var now: = Time.get_ticks_usec()
	_add("dt", (now - _last) / 1000.0)
	_acc["dtmax"] = maxf(float(_acc.get("dtmax", 0.0)), (now - _last) / 1000.0)
	_last = now
	_add("proc", Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0)
	_add("phys", Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.0)
	_add("draws", Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))
	_add("prims", Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME))
	_add("objs", Performance.get_monitor(Performance.RENDER_TOTAL_OBJECTS_IN_FRAME))
	_add("pact", Performance.get_monitor(Performance.PHYSICS_3D_ACTIVE_OBJECTS))
	_add("ppairs", Performance.get_monitor(Performance.PHYSICS_3D_COLLISION_PAIRS))
	_add("pisl", Performance.get_monitor(Performance.PHYSICS_3D_ISLAND_COUNT))
	_add("rcpu", RenderingServer.viewport_get_measured_render_time_cpu(_vp_rid) + RenderingServer.get_frame_setup_time_cpu())
	_add("rgpu", RenderingServer.viewport_get_measured_render_time_gpu(_vp_rid))
	_frames += 1


func _wait(n: int) -> void :
	for i in n:
		await get_tree().process_frame


func _walk(fn: Callable) -> void :
	var stack: Array = [get_tree().root]
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		for c in n.get_children():
			stack.append(c)
		fn.call(n)


func _census() -> String:
	var k: = {}
	var vis: = {}
	var st: = {"areas": 0, "mon": 0, "shapes": 0, "shapes_dis": 0, "lights_sh": 0, "casters": 0, "mm_inst": 0, "mi_vis": 0, "vr": 0, "bodies_static": 0}
	_walk(func(n: Node) -> void :
		var c: = n.get_class()
		if c in ["Area3D", "CollisionShape3D", "StaticBody3D", "CharacterBody3D", "MeshInstance3D", "MultiMeshInstance3D", "Sprite3D", "Label3D", "GPUParticles3D", "OmniLight3D", "DirectionalLight3D", "SubViewport", "CanvasLayer"]:
			k[c] = int(k.get(c, 0)) + 1
			if n is Node3D and (n as Node3D).is_visible_in_tree():
				vis[c] = int(vis.get(c, 0)) + 1
		if n is Area3D:
			st.areas += 1
			if (n as Area3D).monitoring:
				st.mon += 1
		if n is CollisionShape3D:
			st.shapes += 1
			if (n as CollisionShape3D).disabled:
				st.shapes_dis += 1
		if n is Light3D and (n as Light3D).shadow_enabled and (n as Light3D).is_visible_in_tree():
			st.lights_sh += 1
		if n is GeometryInstance3D:
			var g: = n as GeometryInstance3D
			if g.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF and g.is_visible_in_tree():
				st.casters += 1
			if g.visibility_range_end > 0.0:
				st.vr += 1
		if n is MultiMeshInstance3D and (n as MultiMeshInstance3D).multimesh:
			st.mm_inst += (n as MultiMeshInstance3D).multimesh.visible_instance_count if (n as MultiMeshInstance3D).multimesh.visible_instance_count >= 0 else (n as MultiMeshInstance3D).multimesh.instance_count
		if n is StaticBody3D:
			st.bodies_static += 1)
	var mmd: = {"big": 0, "off": 0, "n": 0, "sum": 0.0}
	_walk(func(n: Node) -> void :
		if n is MultiMeshInstance3D and (n as MultiMeshInstance3D).multimesh:
			var m: = n as MultiMeshInstance3D
			var bb: = m.get_aabb()
			mmd.n += 1
			mmd.sum += bb.size.length()
			if bb.size.length() > 40.0:
				mmd.big += 1
			if (bb.get_center()).length() > 5.0:
				mmd.off += 1)
	st["mm_n"] = mmd.n
	st["mm_aabb_gt40m"] = mmd.big
	st["mm_aabb_center_off_gt5m"] = mmd.off
	st["mm_aabb_avg_diag_x10"] = int(mmd.sum / maxf(mmd.n, 1) * 10.0)
	var parts: PackedStringArray = []
	for key in k:
		parts.append("%s=%d(vis %d)" % [key, k[key], int(vis.get(key, 0))])
	for key in st:
		parts.append("%s=%d" % [key, st[key]])
	var vp: = get_viewport()
	parts.append("vp_scale=%.3f vp_size=%s msaa=%d shadow_atlas=%d" % [vp.scaling_3d_scale, str(vp.size), vp.msaa_3d, vp.positional_shadow_atlas_size])
	return " ".join(parts)


var _restore: Array = []


func _tog(n: Object, prop: String, v: Variant, deferred: bool = false) -> void :
	_restore.append([n, prop, n.get(prop)])
	if deferred:
		n.set_deferred(prop, v)
	else:
		n.set(prop, v)


func _do_restore() -> void :
	for e in _restore:
		if is_instance_valid(e[0]):
			e[0].set_deferred(e[1], e[2])
	_restore.clear()


## Desliga um grupo. Devolve false se o nome for desconhecido.
func _apply_off(name: String) -> bool:
	match name:
		"none":
			pass
		"mm":
			_walk(func(n: Node) -> void :
				if n is MultiMeshInstance3D and (n as Node3D).visible:
					_tog(n, "visible", false))
		"mesh":
			_walk(func(n: Node) -> void :
				if n.get_class() == "MeshInstance3D" and (n as Node3D).visible:
					_tog(n, "visible", false))
		"sprites":
			_walk(func(n: Node) -> void :
				if (n is Sprite3D or n is Label3D or n is AnimatedSprite3D) and (n as Node3D).visible:
					_tog(n, "visible", false))
		"particles":
			_walk(func(n: Node) -> void :
				if n is GPUParticles3D and (n as Node3D).visible:
					_tog(n, "visible", false))
		"lights":
			_walk(func(n: Node) -> void :
				if n is Light3D and not n is DirectionalLight3D and (n as Node3D).visible:
					_tog(n, "visible", false))
		"sunshadow":
			_walk(func(n: Node) -> void :
				if n is DirectionalLight3D and (n as Light3D).shadow_enabled:
					_tog(n, "shadow_enabled", false))
		"castshadow":
			_walk(func(n: Node) -> void :
				if n is GeometryInstance3D and (n as GeometryInstance3D).cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:
					_tog(n, "cast_shadow", GeometryInstance3D.SHADOW_CASTING_SETTING_OFF))
		"areas":
			_walk(func(n: Node) -> void :
				if n is Area3D:
					_tog(n, "monitoring", false, true)
					_tog(n, "monitorable", false, true))
		"shapes":
			_walk(func(n: Node) -> void :
				if n is CollisionShape3D and not (n as CollisionShape3D).disabled:
					_tog(n, "disabled", true, true))
		"canvas":
			_walk(func(n: Node) -> void :
				if n is CanvasLayer and (n as CanvasLayer).visible:
					_tog(n, "visible", false))
		"minimap":
			_walk(func(n: Node) -> void :
				if n is SubViewport:
					_tog(n, "render_target_update_mode", SubViewport.UPDATE_DISABLED))
		"visrange60":
			_walk(func(n: Node) -> void :
				if n is MeshInstance3D and (n as GeometryInstance3D).visibility_range_end <= 0.0:
					_tog(n, "visibility_range_end", 60.0))
		"mmrange40", "mmrange60", "mmrange80":
			var r: = float(name.substr(7))
			_walk(func(n: Node) -> void :
				if n is MultiMeshInstance3D and (n as MultiMeshInstance3D).visibility_range_end <= 0.0 and (n as MultiMeshInstance3D).get_aabb().size.length() < 40.0:
					_tog(n, "visibility_range_end", r))
		"meshrange40", "meshrange60", "meshrange80":
			var r2: = float(name.substr(9))
			_walk(func(n: Node) -> void :
				if n.get_class() == "MeshInstance3D" and (n as GeometryInstance3D).visibility_range_end <= 0.0 and (n as MeshInstance3D).get_aabb().size.length() < 40.0:
					_tog(n, "visibility_range_end", r2))
		"postfx":
			_walk(func(n: Node) -> void :
				var sc: Script = n.get_script()
				if sc != null and String(sc.resource_path).ends_with("post_fx.gd"):
					var p: = n.get_parent()
					if p is CanvasLayer and (p as CanvasLayer).visible:
						_tog(p, "visible", false)
					elif n is CanvasItem and (n as CanvasItem).visible:
						_tog(n, "visible", false))
		_:
			return false
	return true


func _measure(cfg: String, zone: String, frames: int) -> void :
	if "--nolimit" in OS.get_cmdline_user_args():
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
		Engine.max_fps = 0
	await _wait(6)
	if ProfV8.on:
		ProfV8._report()
	_acc = {}
	_frames = 0
	_last = Time.get_ticks_usec()
	_go = true
	await _wait(frames)
	_go = false
	var n: = float(maxi(_frames, 1))
	print("[OW10] cfg=%s zona=%s quadros=%d quadro_ms=%.2f quadro_max_ms=%.1f process_ms=%.2f fisica_ms=%.2f cpu_render_ms=%.2f gpu_render_ms=%.2f draws=%.0f prims=%.0f objetos=%.0f fis_ativos=%.0f fis_pares=%.0f fis_ilhas=%.0f nos=%d" % [
		cfg, zone, int(n), _acc.get("dt", 0.0) / n, _acc.get("dtmax", 0.0), _acc.get("proc", 0.0) / n, _acc.get("phys", 0.0) / n,
		_acc.get("rcpu", 0.0) / n, _acc.get("rgpu", 0.0) / n, _acc.get("draws", 0.0) / n, _acc.get("prims", 0.0) / n, _acc.get("objs", 0.0) / n,
		_acc.get("pact", 0.0) / n, _acc.get("ppairs", 0.0) / n, _acc.get("pisl", 0.0) / n, int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))])
	if ProfV8.on:
		ProfV8._report()


func _run() -> void :
	await _wait(8)
	var ua: = OS.get_cmdline_user_args()
	if "--nolimit" in ua:
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
		Engine.max_fps = 0
	if "--sim-switch" in ua:
		Settings._switch_like = 1
	for c in _arg("--cut-off=", "").split(",", false):
		Settings.cut_override[c] = false
	for c in _arg("--cut-on=", "").split(",", false):
		Settings.cut_override[c] = true
	if _arg("--time-scale=", "") != "":
		Engine.set_meta("cut_time_scale", float(_arg("--time-scale=", "1")))
	var winsz: = _arg("--win=", "")
	if winsz != "":
		var p: = winsz.split("x")
		DisplayServer.window_set_size(Vector2i(int(p[0]), int(p[1])))
	_vp_rid = get_viewport().get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(_vp_rid, true)
	print("[OW10] user_dir=%s switch_like=%s driver=%s method=%s" % [OS.get_user_data_dir(), Settings.switch_like(), RenderingServer.get_current_rendering_driver_name(), RenderingServer.get_current_rendering_method()])
	await Transitions.go_to("res://scenes/world/overworld.tscn", "start", true)
	await _wait(int(_arg("--warm=", "300")))
	var MonScript = load("res://scripts/stats/mon.gd")
	if Game.party.is_empty():
		var m = MonScript.create("squirtle", 5)
		m.owner = "player"
		Game.party.append(m)
	var sc: = _arg("--scale=", "")
	if sc != "":
		get_viewport().scaling_3d_scale = float(sc)
	var frames: = int(_arg("--frames=", "600"))
	var zones: = _arg("--zones=", "start").split(",", false)
	var offs: = _arg("--off=", "none").split(",", false)
	var runs: = int(_arg("--runs=", "1"))
	var stz: Node = get_tree().get_first_node_in_group("zone_streamer")
	for z in zones:
		if z != "start" and stz != null:
			stz.debug_goto = z
			await _wait(int(_arg("--warm=", "300")) * 2)
		print("[OW10] censo zona=%s %s" % [z, _census()])
		for r in runs:
			for o in offs:
				_restore.clear()
				if not _apply_off(o):
					print("[OW10] off desconhecido: %s" % o)
					continue
				await _wait(4)
				await _measure("%s#%d" % [o, r], z, frames)
				if _arg("--shot=", "") != "":
					var img: = get_viewport().get_texture().get_image()
					img.save_png("%s_%s.png" % [_arg("--shot=", ""), o])
				_do_restore()
				await _wait(4)
	get_tree().quit()
