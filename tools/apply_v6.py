"""v6 sobre uma copia de work/port-v5-diag: otimizacao (batalha, custos fixos, boot, ruido de log).
Uso: python3 -I tools/apply_v6.py <pasta do projeto> [--compat]
Cada corte de custo fixo e ligado por padrao e desligavel por um arquivo em user:// (data/ no SD).
"""
import os
import sys

root = sys.argv[1]
COMPAT = "--compat" in sys.argv


def sub(rel, old, new, count=1):
    p = os.path.join(root, rel)
    with open(p, encoding="utf-8") as f:
        text = f.read()
    assert text.count(old) == count, "trecho nao unico ou ausente em %s: %r (%d)" % (rel, old[:60], text.count(old))
    with open(p, "w", encoding="utf-8") as f:
        f.write(text.replace(old, new))


# ---------------------------------------------------------------------------
# Frente 1: zoo de golpes no boot (a compilacao fria dos efeitos saia no intro da batalha)
# ---------------------------------------------------------------------------
sub("scripts/vfx.gd", "func warm_move(mv: Dictionary) -> void :\n", '''const MOVE_ZOO_CHUNK: = 6


## Aquece (compila pipelines e carrega folhas) os efeitos de todos os golpes distintos,
## num SubViewport proprio. Chamado no boot, atras da tela de carregamento.
## report(f: float) recebe a fracao 0..1.
func warm_all_moves(report: Callable = Callable()) -> void :
	if DisplayServer.get_name() == "headless":
		return
	var t0: = Time.get_ticks_msec()
	await prepare_shared()
	var seen: = {}
	var todo: Array = []
	Dex.move("tackle")
	for id in Dex._moves.keys():
		var mv: Dictionary = Dex.move(String(id))
		if mv.is_empty():
			continue
		var sig: = var_to_str([MovesData.fx_roles(mv), mv.get("anim", ""), mv.get("slam", false), mv.get("style_a", {}), mv.get("kind", "")])
		if seen.has(sig):
			continue
		seen[sig] = true
		todo.append(mv)
	var vp: = SubViewport.new()
	vp.size = Vector2i(256, 256)
	vp.msaa_3d = get_viewport().msaa_3d
	vp.own_world_3d = true
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(vp)
	vp.find_world_3d().environment = get_viewport().find_world_3d().environment
	var cam: = Camera3D.new()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.size = 24.0
	cam.position = Vector3(0, 0, 10)
	vp.add_child(cam)
	var light: = DirectionalLight3D.new()
	light.shadow_enabled = not Settings.cut("cut_zoo_shadow")
	vp.add_child(light)
	var samples: = Node3D.new()
	vp.add_child(samples)
	samples.process_mode = Node.PROCESS_MODE_DISABLED
	_ensure_fx()
	_ensure_dash()
	_ensure_recall()
	_ensure_style_a()
	var n: = 0
	for mv in todo:
		await _preload_move_textures(mv)
		await _prepare_move_frames(mv)
		_warm_root = samples
		warm_move(mv)
		_warm_root = null
		n += 1
		if n % MOVE_ZOO_CHUNK == 0:
			await get_tree().process_frame
			await RenderingServer.frame_post_draw
			for c in samples.get_children():
				c.queue_free()
			_warm_index = 0
			if report.is_valid():
				report.call(float(n) / todo.size())
	_warm_root = samples
	for mat in [_mat_core, _mat_ray, _mat_glow, _mat_beam, _mat_splat,
			_mat_aura, _mat_recall_glow, _sa_puff_mat] + _mat_dusts + _mat_splashes:
		if mat == null:
			continue
		var mesh: = MeshInstance3D.new()
		var quad: = QuadMesh.new()
		quad.size = Vector2(0.5, 0.5)
		mesh.mesh = quad
		mesh.material_override = mat
		_warm_root.add_child(mesh)
		mesh.position = _warm_at()
	_warm_root = null
	warm_impact()
	warm_dash()
	warm_recall()
	await get_tree().process_frame
	await RenderingServer.frame_post_draw
	vp.queue_free()
	print("[DBG6] move zoo moves=%d took_ms=%d" % [todo.size(), Time.get_ticks_msec() - t0])
	if report.is_valid():
		report.call(1.0)


func warm_move(mv: Dictionary) -> void :
''')

sub("scripts/front/prewarm.gd", "const SHADER_FRACTION: = 0.1\n", "const SHADER_FRACTION: = 0.1\nconst MOVE_ZOO_END: = 0.6\n")
sub("scripts/front/prewarm.gd", '''	progressed.emit(SHADER_FRACTION)
	await _preload_scenes()
''', '''	progressed.emit(SHADER_FRACTION)
	if vfx != null and not FileAccess.file_exists("user://no_move_zoo"):
		var _pm: = Time.get_ticks_usec()
		await vfx.warm_all_moves(func(f: float) -> void : progressed.emit(SHADER_FRACTION + (MOVE_ZOO_END - SHADER_FRACTION) * f))
		P1Prof.span("boot prewarm move zoo", Time.get_ticks_usec() - _pm)
		print("[DBG6] prewarm move zoo done t_ms=%d" % Time.get_ticks_msec())
	progressed.emit(MOVE_ZOO_END)
	await _preload_scenes()
''')
sub("scripts/front/prewarm.gd", "SHADER_FRACTION + (1.0 - SHADER_FRACTION)", "MOVE_ZOO_END + (1.0 - MOVE_ZOO_END)", count=3)
# ---------------------------------------------------------------------------
# Frente 3: cortes de custo fixo no console. Cada corte tem um arquivo em user://:
#   no_<corte>   desliga o corte;  <corte>  liga (necessario fora do Switch e para cortes opt-in)
#   cut_all_off  desliga todos;    switch_cuts  trata esta maquina como Switch (teste no PC)
# Cortes: cut_env cut_omni_shadow cut_minimap cut_water cut_fps cut_scale cut_msaa (padrao ligado no
# Switch) e cut_vis_range (opt-in, padrao desligado).
# ---------------------------------------------------------------------------
S = "scripts/settings.gd"
sub(S, "func _ready() -> void :\n", '''func switch_like() -> bool:
	return OS.get_name() == "Switch" or FileAccess.file_exists("user://switch_cuts")


## Corte de custo fixo ligado? Arquivos: no_<key> desliga, <key> liga, cut_all_off desliga tudo.
func cut(key: String, default_on: bool = true) -> bool:
	if FileAccess.file_exists("user://cut_all_off") or FileAccess.file_exists("user://no_" + key):
		return false
	if FileAccess.file_exists("user://" + key):
		return true
	return default_on and switch_like()


func _log_cuts() -> void :
	var parts: PackedStringArray = []
	for k in ["cut_env", "cut_omni_shadow", "cut_minimap", "cut_water", "cut_fps", "cut_scale", "cut_msaa", "cut_zoo_shadow"]:
		parts.append("%s=%s" % [k, cut(k)])
	parts.append("cut_vis_range=%s" % cut("cut_vis_range", false))
	print("[DBG6] cuts switch_like=%s os=%s %s" % [switch_like(), OS.get_name(), " ".join(parts)])


func _ready() -> void :
''')
sub(S, "	load_cfg()\n	if \"--zoom-battle\"", '''	load_cfg()
	if cut("cut_fps"):
		Engine.max_fps = 60
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED)
	_log_cuts.call_deferred()
	if "--zoom-battle"''')
sub(S, "func render_scale(short_edge: float) -> float:\n	var edge: = maxf(short_edge, 1.0)\n",
    "func render_scale(short_edge: float) -> float:\n	var edge: = maxf(short_edge, 1.0)\n	if cut(\"cut_scale\"):\n		return minf(LOW_RENDER_SCALE, LOW_MAX_RENDER_HEIGHT / edge)\n")
sub(S, "	env.adjustment_enabled = rd\n", '''	if cut("cut_env"):
		env.ssao_enabled = false
		env.ssil_enabled = false
		env.ssr_enabled = false
		env.glow_enabled = false
		env.volumetric_fog_enabled = false
	env.adjustment_enabled = rd
''')
sub(S, "		a.dof_blur_near_enabled = false\n", "		a.dof_blur_near_enabled = false\n		if cut(\"cut_env\"):\n			a.auto_exposure_enabled = false\n")
sub(S, "			vp.msaa_3d = Viewport.MSAA_2X if is_high() else Viewport.MSAA_DISABLED\n",
    "			vp.msaa_3d = Viewport.MSAA_2X if is_high() and not cut(\"cut_msaa\") else Viewport.MSAA_DISABLED\n			if cut(\"cut_msaa\"):\n				vp.use_taa = false\n")
sub(S, "func _on_node_added(n: Node) -> void :\n", '''func _on_node_added(n: Node) -> void :
	if (n is OmniLight3D or n is SpotLight3D) and cut("cut_omni_shadow"):
		(n as Light3D).shadow_enabled = false
''')

# minimapa: de 20 Hz para 5 Hz
sub("scripts/ui/minimap.gd", "	if UPDATE_HZ > 0.0:\n		_update_t -= delta\n", '''	if UPDATE_HZ > 0.0:
		_update_t -= delta
''')
sub("scripts/ui/minimap.gd", "			_update_t = 1.0 / UPDATE_HZ\n", "			_update_t = 1.0 / (5.0 if Settings.cut(\"cut_minimap\") else UPDATE_HZ)\n")

# reflexos na agua: processa a cada 3 quadros
sub("scripts/world/water_reflections.gd", "func _process(delta: float) -> void :\n	var env: = _active_env()\n", '''var _cut_acc: = 0.0
var _cut_n: = 0


func _process(delta: float) -> void :
	if Settings.cut("cut_water"):
		_cut_acc += delta
		_cut_n += 1
		if _cut_n % 3 != 0:
			return
		delta = _cut_acc
		_cut_acc = 0.0
	var env: = _active_env()
''')

# alcance de render dos props (opt-in)
sub("scripts/world/props.gd", "		var vr: = float(opts.get(\"vis_range\", 0.0))\n",
    "		var vr: = float(opts.get(\"vis_range\", 0.0))\n		if vr <= 0.0 and Settings.cut(\"cut_vis_range\", false):\n			vr = 70.0\n")
# ---------------------------------------------------------------------------
# Frente 5: ruido de log. FAT32 nao substitui o destino no rename: remove e repete uma vez.
# ---------------------------------------------------------------------------
sub("scripts/state/save_game.gd", '''	if err != OK:
		push_warning("[save] rename failed: %s" % error_string(err))
	return err == OK
''', '''	if err != OK and FileAccess.file_exists(sp):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(sp))
		err = DirAccess.rename_absolute(ProjectSettings.globalize_path(tmp), ProjectSettings.globalize_path(sp))
		if err != OK:
			err = DirAccess.copy_absolute(ProjectSettings.globalize_path(tmp), ProjectSettings.globalize_path(sp))
	if err != OK:
		push_warning("[save] rename failed: %s" % error_string(err))
	return err == OK
''')
sub("scripts/challenges/daily_upload.gd", "	if DirAccess.rename_absolute(path + \".tmp\", path) != OK:\n",
    "	if FileAccess.file_exists(path):\n		DirAccess.remove_absolute(path)\n	if DirAccess.rename_absolute(path + \".tmp\", path) != OK:\n")
sub("scripts/world/world_builder.gd", 'push_error("world_builder: missing path mask %s — run tools/gen_masks.gd" % path)',
    'push_warning("world_builder: missing path mask %s" % path)')
# ---------------------------------------------------------------------------
# Frente 2: variante Compatibility (GLES3). Mesmo .nro; so o renderer do projeto muda.
# ---------------------------------------------------------------------------
if COMPAT:
    sub("project.godot", 'renderer/rendering_method="mobile"', 'renderer/rendering_method="gl_compatibility"\nrenderer/rendering_method.mobile="gl_compatibility"')
print("apply_v6 ok")
