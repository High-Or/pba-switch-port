extends Node
## Harness de profile no desktop (so em copia de trabalho; nao entra em .pck de entrega).
## Ativo com o argumento de usuario --macprof. Abre o Overworld (Pallet Town), faz o inventario
## de custo de render e bisseciona desligando um grupo por vez, medindo CPU/GPU por frame.
## Saida: linhas "[PROF] ...". Termina com quit().

const WARM_FRAMES: = 25
const MEASURE_FRAMES: = 90
const TARGET: = "res://scenes/world/overworld.tscn"

var _pairs: Array = []
var _vp_rids: Array = []
var _results: Array = []


func _ready() -> void :
	if not "--macprof" in OS.get_cmdline_user_args():
		set_process(false)
		return
	_run.call_deferred()


func _run() -> void :
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = 0
	for i in 8:
		await get_tree().process_frame
	print("[PROF] method=%s driver=%s adapter=%s win=%s vp=%s scale3d=%.3f msaa=%d" % [
		RenderingServer.get_current_rendering_method(), RenderingServer.get_video_adapter_api_version(),
		RenderingServer.get_video_adapter_name(), str(get_window().size), str(get_viewport().get_visible_rect().size),
		get_viewport().scaling_3d_scale, get_viewport().msaa_3d])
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
	var cs: = get_tree().current_scene
	print("[PROF] scene=%s nodes=%d" % [cs.scene_file_path if cs else "-", int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))])
	_inventory()
	_enable_measure()
	var base: = await _measure("baseline")
	var groups: = _groups()
	_pairs = []
	for rnd in 3:
		for g in groups:
			var b0: = await _measure("pre")
			var restore: Array = Callable(self, g[1]).call()
			for i in 6:
				await get_tree().process_frame
			var m: = await _measure(String(g[0]))
			for r in restore:
				(r as Callable).call()
			for i in 6:
				await get_tree().process_frame
			var b1: = await _measure("post")
			_pairs.append([String(g[0]), 0.5 * (b0.gpu_ms + b1.gpu_ms) - m.gpu_ms, 0.5 * (b0.cpu_ms + b1.cpu_ms) - m.cpu_ms,
				0.5 * (b0.draws + b1.draws) - m.draws, 0.5 * (b0.gpu_ms + b1.gpu_ms), m.gpu_ms, absf(b0.gpu_ms - b1.gpu_ms)])
	_print_pairs()
	get_tree().quit()


func _print_pairs() -> void :
	var names: Array = []
	for p in _pairs:
		if not names.has(p[0]):
			names.append(p[0])
	print("[PROF] ---- ganho GPU pareado (media de 3 rodadas; ABA) ----")
	for n in names:
		var s: = 0.0
		var c: = 0.0
		var d: = 0.0
		var base_s: = 0.0
		var lo: = 1e9
		var hi: = -1e9
		var k: = 0
		var drift: = 0.0
		for p in _pairs:
			if p[0] == n:
				s += p[1]
				c += p[2]
				d += p[3]
				base_s += p[4]
				lo = minf(lo, p[1])
				hi = maxf(hi, p[1])
				drift += p[6]
				k += 1
		print("[PROF] pair %-30s dGPU=%+6.2fms [min %+5.2f max %+5.2f] dCPU=%+6.2fms ddraws=%+5.0f base_gpu=%5.2f drift=%4.2f" % [n, s / k, lo, hi, c / k, d / k, base_s / k, drift / k])


func _enable_measure() -> void :
	_vp_rids = [get_viewport().get_viewport_rid()]
	for v in get_tree().root.find_children("*", "SubViewport", true, false):
		_vp_rids.append((v as SubViewport).get_viewport_rid())
	for r in _vp_rids:
		RenderingServer.viewport_set_measure_render_time(r, true)


func _measure(label: String) -> Dictionary:
	for i in WARM_FRAMES:
		await get_tree().process_frame
	var cpu: = 0.0
	var gpu: = 0.0
	var gpu_main: = 0.0
	var frame: = 0.0
	var draws: = 0.0
	var prims: = 0.0
	var objs: = 0.0
	var t_prev: = Time.get_ticks_usec()
	for i in MEASURE_FRAMES:
		await RenderingServer.frame_post_draw
		var t: = Time.get_ticks_usec()
		frame += (t - t_prev) / 1000.0
		t_prev = t
		var main_rid: RID = _vp_rids[0]
		gpu_main += RenderingServer.viewport_get_measured_render_time_gpu(main_rid)
		for r in _vp_rids:
			cpu += RenderingServer.viewport_get_measured_render_time_cpu(r)
			gpu += RenderingServer.viewport_get_measured_render_time_gpu(r)
		draws += Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)
		prims += Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)
		objs += Performance.get_monitor(Performance.RENDER_TOTAL_OBJECTS_IN_FRAME)
	var n: = float(MEASURE_FRAMES)
	var res: = {"label": label, "frame_ms": frame / n, "cpu_ms": cpu / n, "gpu_ms": gpu / n, "gpu_main_ms": gpu_main / n,
		"draws": draws / n, "prims": prims / n, "objs": objs / n}
	_results.append(res)
	print("[PROF] %-26s frame=%6.2fms cpu=%6.2fms gpu=%6.2fms (main %6.2f) draws=%5.0f prims=%8.0f objs=%5.0f" % [
		label, res.frame_ms, res.cpu_ms, res.gpu_ms, res.gpu_main_ms, res.draws, res.prims, res.objs])
	return res


func _print_table() -> void :
	var base: Dictionary = _results[0]
	print("[PROF] ---- ganho de GPU (ms por frame) contra baseline gpu=%.2f ----" % base.gpu_ms)
	for r in _results:
		print("[PROF] gain %-26s dGPU=%+7.2fms dCPU=%+7.2fms ddraws=%+5.0f" % [r.label, r.gpu_ms - base.gpu_ms, r.cpu_ms - base.cpu_ms, r.draws - base.draws])


# ---------- inventario ----------

func _shader_of(m: Material) -> String:
	if m is ShaderMaterial and m.shader != null:
		return m.shader.resource_path if m.shader.resource_path != "" else "inline:%d" % m.shader.code.hash()
	if m is BaseMaterial3D:
		return "StandardMaterial3D"
	return "-"


func _all(n: Node, out: Array) -> void :
	out.append(n)
	for c in n.get_children():
		_all(c, out)


func _inventory() -> void :
	var nodes: Array = []
	_all(get_tree().root, nodes)
	var cls: = {}
	var shaders: = {}
	var mm_inst: = 0
	var mm_nodes: = 0
	var lights: Array = []
	var parts: Array = []
	var vps: Array = []
	var probes: = 0
	var tris: = 0
	var tex_total: = 0
	for n in nodes:
		var c: String = n.get_class()
		cls[c] = int(cls.get(c, 0)) + 1
		if n is MeshInstance3D and n.mesh != null and n.visible:
			for s in n.mesh.get_surface_count():
				var m: Material = n.get_active_material(s)
				var key: = _shader_of(m)
				shaders[key] = int(shaders.get(key, 0)) + 1
			tris += n.mesh.get_faces().size() / 3 if n.mesh.get_surface_count() > 0 and n.mesh.get_faces().size() < 600000 else 0
		elif n is MultiMeshInstance3D:
			mm_nodes += 1
			if n.multimesh != null:
				mm_inst += n.multimesh.visible_instance_count if n.multimesh.visible_instance_count >= 0 else n.multimesh.instance_count
				if n.multimesh.mesh != null:
					var key2: = _shader_of(n.multimesh.mesh.surface_get_material(0)) if n.multimesh.mesh.get_surface_count() > 0 else "-"
					shaders["MM:" + key2] = int(shaders.get("MM:" + key2, 0)) + 1
		elif n is Light3D:
			lights.append("%s %s shadow=%s range=%s" % [n.get_class(), n.name, n.shadow_enabled, str(n.get("omni_range") if n is OmniLight3D else (n.get("spot_range") if n is SpotLight3D else "dir"))])
		elif n is GPUParticles3D:
			var pm: = "mat=%s" % _shader_of(n.process_material) if n.process_material != null else "mat=-"
			parts.append("%s amount=%d emitting=%s lifetime=%.1f %s draw_pass=%s" % [n.name, n.amount, n.emitting, n.lifetime, pm, _shader_of(n.draw_pass_1.surface_get_material(0)) if n.draw_pass_1 != null and n.draw_pass_1.get_surface_count() > 0 else "-"])
		elif n is SubViewport:
			vps.append("%s size=%s update=%d own_world=%s" % [n.get_path(), str(n.size), n.render_target_update_mode, n.own_world_3d])
		elif n is ReflectionProbe or n is VoxelGI or n is LightmapGI:
			probes += 1
	print("[PROF] INV total_nodes=%d mesh_tris~=%d multimesh_nodes=%d multimesh_instances=%d probes=%d" % [nodes.size(), tris, mm_nodes, mm_inst, probes])
	var top: Array = cls.keys()
	top.sort_custom( func(a, b): return cls[a] > cls[b])
	var line: = ""
	for k in top.slice(0, 14):
		line += "%s=%d " % [k, cls[k]]
	print("[PROF] INV classes: " + line)
	var sk: Array = shaders.keys()
	sk.sort_custom( func(a, b): return shaders[a] > shaders[b])
	for k in sk.slice(0, 25):
		print("[PROF] INV shader %-60s surfaces=%d" % [k, shaders[k]])
	for l in lights:
		print("[PROF] INV light " + l)
	for p in parts:
		print("[PROF] INV particles " + p)
	for v in vps:
		print("[PROF] INV subviewport " + v)
	var env: Environment = null
	for w in get_tree().root.find_children("*", "WorldEnvironment", true, false):
		env = (w as WorldEnvironment).environment
	if env != null:
		print("[PROF] INV env bg=%d sky=%s ambient_src=%d ssao=%s ssil=%s ssr=%s glow=%s fog=%s vfog=%s tonemap=%d adjust=%s" % [
			env.background_mode, env.sky != null, env.ambient_light_source, env.ssao_enabled, env.ssil_enabled, env.ssr_enabled,
			env.glow_enabled, env.fog_enabled, env.volumetric_fog_enabled, env.tonemap_mode, env.adjustment_enabled])
	print("[PROF] INV shadow dir_size=%s atlas=%s" % [str(ProjectSettings.get_setting("rendering/lights_and_shadows/directional_shadow/size")), str(ProjectSettings.get_setting("rendering/lights_and_shadows/positional_shadow/atlas_size"))])


# ---------- bisseccao ----------

func _hide_where(pred: Callable) -> Array:
	var nodes: Array = []
	_all(get_tree().root, nodes)
	var changed: Array = []
	for n in nodes:
		if n is VisualInstance3D and pred.call(n) and n.visible:
			n.visible = false
			changed.append(n)
	print("[PROF]   (%d nos ocultos)" % changed.size())
	return _restore_visible(changed)


func _uses_shader(n: Node, needle: String) -> bool:
	if n is MeshInstance3D and n.mesh != null:
		if n.material_override != null and _shader_of(n.material_override).contains(needle):
			return true
		for s in n.mesh.get_surface_count():
			var m: Material = n.get_active_material(s)
			if m != null and _shader_of(m).contains(needle):
				return true
	if n is MultiMeshInstance3D and n.multimesh != null and n.multimesh.mesh != null:
		for s in n.multimesh.mesh.get_surface_count():
			var m2: Material = n.multimesh.mesh.surface_get_material(s)
			if n.material_override != null:
				m2 = n.material_override
			if m2 != null and _shader_of(m2).contains(needle):
				return true
	return false


func _env() -> Environment:
	for w in get_tree().root.find_children("*", "WorldEnvironment", true, false):
		return (w as WorldEnvironment).environment
	return null


func _restore_visible(changed: Array) -> Array:
	var restore: Array = []
	for n in changed:
		restore.append(_make_vis(n))
	return restore


func _make_vis(n: Node) -> Callable:
	return func(): if is_instance_valid(n): n.set("visible", true)


func _make_shadow(n: Light3D) -> Callable:
	return func(): if is_instance_valid(n): n.shadow_enabled = true


func _groups() -> Array:
	return [
		["hide:water_reflection", "_g_reflection"],
		["hide:water_surface", "_g_water"],
		["hide:ground_plane", "_g_ground"],
		["hide:path_organic", "_g_path"],
		["hide:multimesh_all", "_g_multimesh"],
		["hide:particles", "_g_particles"],
		["hide:cloud_shadow", "_g_cloud"],
		["hide:ALL_3d_geometry", "_g_all3d"],
		["shadows_off", "_g_shadows"],
		["env_effects_off", "_g_env"],
		["sky_to_color(no_radiance)", "_g_sky"],
		["hide:canvas_layers(HUD,PostFX)", "_g_canvas"],
		["scale3d_0.5", "_g_scale"],
	]


func _g_reflection() -> Array:
	return _hide_where( func(n): return _uses_shader(n, "water_reflection"))


func _g_water() -> Array:
	return _hide_where( func(n): return _uses_shader(n, "water.gdshader"))


func _g_ground() -> Array:
	return _hide_where( func(n): return _uses_shader(n, "ground.gdshader"))


func _g_path() -> Array:
	return _hide_where( func(n): return _uses_shader(n, "path_organic"))


func _g_multimesh() -> Array:
	return _hide_where( func(n): return n is MultiMeshInstance3D)


func _g_particles() -> Array:
	return _hide_where( func(n): return n is GPUParticles3D)


func _g_cloud() -> Array:
	return _hide_where( func(n): return n.name == "CloudShadow")


func _g_all3d() -> Array:
	return _hide_where( func(n): return n is MeshInstance3D or n is MultiMeshInstance3D or n is GPUParticles3D)


func _g_shadows() -> Array:
	var nodes: Array = []
	_all(get_tree().root, nodes)
	var restore: Array = []
	for n in nodes:
		if n is Light3D and n.shadow_enabled:
			n.shadow_enabled = false
			restore.append(_make_shadow(n))
	print("[PROF]   (%d luzes sem sombra)" % restore.size())
	return restore


var _env_old: Array = []


func _g_env() -> Array:
	var e: = _env()
	_env_old = [e.ssao_enabled, e.ssil_enabled, e.ssr_enabled, e.glow_enabled, e.fog_enabled, e.volumetric_fog_enabled, e.adjustment_enabled]
	e.ssao_enabled = false
	e.ssil_enabled = false
	e.ssr_enabled = false
	e.glow_enabled = false
	e.fog_enabled = false
	e.volumetric_fog_enabled = false
	e.adjustment_enabled = false
	return [_env_back]


func _env_back() -> void :
	var e: = _env()
	e.ssao_enabled = _env_old[0]
	e.ssil_enabled = _env_old[1]
	e.ssr_enabled = _env_old[2]
	e.glow_enabled = _env_old[3]
	e.fog_enabled = _env_old[4]
	e.volumetric_fog_enabled = _env_old[5]
	e.adjustment_enabled = _env_old[6]


var _sky_old: Array = []


func _g_sky() -> Array:
	var e: = _env()
	_sky_old = [e.background_mode, e.ambient_light_source]
	e.background_mode = Environment.BG_COLOR
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	return [_sky_back]


func _sky_back() -> void :
	var e: = _env()
	e.background_mode = _sky_old[0]
	e.ambient_light_source = _sky_old[1]


func _g_canvas() -> Array:
	var changed: Array = []
	for l in get_tree().root.find_children("*", "CanvasLayer", true, false):
		if l.visible:
			l.visible = false
			changed.append(l)
	print("[PROF]   (%d canvas layers ocultos)" % changed.size())
	return _restore_visible(changed)


var _scale_old: = 1.0


func _g_scale() -> Array:
	_scale_old = get_viewport().scaling_3d_scale
	get_viewport().scaling_3d_scale = 0.5
	return [_scale_back]


func _scale_back() -> void :
	get_viewport().scaling_3d_scale = _scale_old
