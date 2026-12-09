"""v9 sobre uma pasta que ja tem apply_v6 .. apply_v8 aplicados.
Uso: python3 -I tools/apply_v9.py <pasta do projeto>
Itens (ver docs/OPT-V9.md):
  1. boot: preload das cenas em segundo plano (cut_bg_preload) e fatiamento do move zoo por tempo (cut_zoo_budget).
  2. batalha: lambdas de _fade_body e _hop_to trocados por metodos com bind (erro "Lambda capture ... was freed").
Cada troca exige trecho unico; o script falha alto se o alvo mudou.
"""
import os
import sys

root = sys.argv[1]


def read(rel):
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        return f.read()


def write(rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def sub(rel, old, new, count=1):
    text = read(rel)
    assert text.count(old) == count, "trecho nao unico ou ausente em %s: %r (%d)" % (rel, old[:70], text.count(old))
    write(rel, text.replace(old, new))


# ---------------------------------------------------------------- 2. batalha: lambdas
sub("scripts/battle.gd",
    """	tw.tween_method( func(t: float):
		if is_instance_valid(c):
			c.global_position = from.lerp(to, t) + Vector3(0, sin(t * PI) * 0.9, 0), 0.0, 1.0, secs)
	await tw.finished
""",
    """	tw.tween_method(_hop_step.bind(c, from, to), 0.0, 1.0, secs)
	await tw.finished


func _hop_step(t: float, c, from: Vector3, to: Vector3) -> void :
	if is_instance_valid(c):
		c.global_position = from.lerp(to, t) + Vector3(0, sin(t * PI) * 0.9, 0)
""")

sub("scripts/battle.gd",
    """		tw.chain().tween_callback( func():
			if is_instance_valid(c) and _hidden.has(c):
				c.visible = false)
""",
    """		tw.chain().tween_callback(_fade_hide.bind(c))


func _fade_hide(c) -> void :
	if is_instance_valid(c) and _hidden.has(c):
		c.visible = false
""")

# ---------------------------------------------------------------- 1. boot: move zoo por tempo
sub("scripts/vfx.gd",
    """		if n % MOVE_ZOO_CHUNK == 0:
			await get_tree().process_frame""",
    """		if n % MOVE_ZOO_CHUNK == 0 or (_zoo_budget_us > 0 and Time.get_ticks_usec() - _zoo_slice_t0 > _zoo_budget_us):
			_zoo_slice_t0 = Time.get_ticks_usec()
			await get_tree().process_frame""")
sub("scripts/vfx.gd",
    "const MOVE_ZOO_CHUNK: = 6\n",
    """const MOVE_ZOO_CHUNK: = 6
var _zoo_budget_us: int = 150000 if Settings.cut("cut_zoo_budget") else 0
var _zoo_slice_t0: int = 0
""")

# ---------------------------------------------------------------- 1. boot: preload em segundo plano
sub("scripts/front/prewarm.gd",
    """	var _ps: = Time.get_ticks_msec()
	await _preload_scenes()
	DbgV6.phase("preload_scenes", Time.get_ticks_msec() - _ps)
""",
    """	var _ps: = Time.get_ticks_msec()
	if Settings.cut("cut_bg_preload"):
		_preload_scenes_bg()
		DbgV6.phase("preload_scenes_bg_start", Time.get_ticks_msec() - _ps)
	else:
		await _preload_scenes()
		DbgV6.phase("preload_scenes", Time.get_ticks_msec() - _ps)
""")
sub("scripts/front/prewarm.gd",
    """func _preload_scenes() -> void :
""",
    """class BgLoad extends Node:
	var paths: Array = []
	var t0: int = 0
	var done: Dictionary = {}

	func _process(_d: float) -> void :
		if Prewarm._released:
			queue_free()
			return
		for p in paths:
			if done.has(p):
				continue
			var st: = ResourceLoader.load_threaded_get_status(p)
			if st == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
				continue
			done[p] = true
			if st == ResourceLoader.THREAD_LOAD_LOADED:
				var res: = ResourceLoader.load_threaded_get(p)
				if res and not Prewarm._released:
					Prewarm._kept[p] = res
			print("[DBG6] preload_bg %s status=%d t_ms=%d dur_ms=%d" % [String(p).get_file(), st, Time.get_ticks_msec(), Time.get_ticks_msec() - t0])
		if done.size() >= paths.size():
			DbgV6.phase("preload_scenes_bg", Time.get_ticks_msec() - t0)
			queue_free()


func _preload_scenes_bg() -> void :
	var b: = BgLoad.new()
	b.name = "PrewarmBgLoad"
	b.t0 = Time.get_ticks_msec()
	for path in WARM_SCENES:
		if ResourceLoader.load_threaded_request(path) == OK:
			b.paths.append(path)
	get_tree().root.add_child(b)


func _preload_scenes() -> void :
""")

# ---------------------------------------------------------------- 3. batalha: assets_warm
VFX = "scripts/vfx.gd"
sub(VFX, """		seen[sig] = true
		todo.append(mv)
""", """		seen[sig] = true
		todo.append(mv)
		_zoo_sigs[sig] = true
""")
sub(VFX, "var _zoo_slice_t0: int = 0\n", "var _zoo_slice_t0: int = 0\nvar _zoo_sigs: Dictionary = {}\n")
sub(VFX, """	for c in combatants:
		if is_instance_valid(c):
			await preload("res://scripts/pokemon_sprites.gd").prepare_icon(String(c.species), 72, 0.85, true)""", """	var _w0: = Time.get_ticks_usec()
	var _w_skip: = 0
	var _w_moves: = 0
	for c in combatants:
		if is_instance_valid(c):
			await preload("res://scripts/pokemon_sprites.gd").prepare_icon(String(c.species), 72, 0.85, true)""")
sub(VFX, """	await prepare_shared()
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
	light.shadow_enabled = true""", """	var _w1: = Time.get_ticks_usec()
	await prepare_shared()
	var _w2: = Time.get_ticks_usec()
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
	light.shadow_enabled = true""")
sub(VFX, """			needs_outlines = needs_outlines or bool(style.get("live_wire", false)) or not style.get("dash_wire", {}).is_empty()
			await _preload_move_textures(mv)""", """			needs_outlines = needs_outlines or bool(style.get("live_wire", false)) or not style.get("dash_wire", {}).is_empty()
			_w_moves += 1
			if _zoo_sigs.has(var_to_str([MovesData.fx_roles(mv), mv.get("anim", ""), mv.get("slam", false), mv.get("style_a", {}), mv.get("kind", "")])) and Settings.cut("cut_battle_warm_skip"):
				_w_skip += 1
				continue
			await _preload_move_textures(mv)""")
sub(VFX, """			_warm_root = null
			await get_tree().process_frame
	for c in combatants:
		if not is_instance_valid(c):
			continue
		var spr: Sprite3D = c.get("sprite")""", """			_warm_root = null
			await get_tree().process_frame
	var _w3: = Time.get_ticks_usec()
	for c in combatants:
		if not is_instance_valid(c):
			continue
		var spr: Sprite3D = c.get("sprite")""")
sub(VFX, """	_ensure_fx()
	_ensure_dash()
	_ensure_recall()
	_ensure_style_a()
	_warm_root = samples

	for mat in""", """	var _w4: = Time.get_ticks_usec()
	_ensure_fx()
	_ensure_dash()
	_ensure_recall()
	_ensure_style_a()
	_warm_root = samples

	for mat in""")
sub(VFX, """	_warm_root = null
	await get_tree().process_frame
	await RenderingServer.frame_post_draw
	vp.queue_free()


func prepare_shared() -> void :""", """	_warm_root = null
	await get_tree().process_frame
	await RenderingServer.frame_post_draw
	vp.queue_free()
	var _w5: = Time.get_ticks_usec()
	print("[DBG6] warm icons=%d shared=%d moves=%d(skip %d, n=%d) sprites=%d mats_vp=%d total=%d ms" % [
		(_w1 - _w0) / 1000, (_w2 - _w1) / 1000, (_w3 - _w2) / 1000, _w_skip, _w_moves, (_w4 - _w3) / 1000, (_w5 - _w4) / 1000, (_w5 - _w0) / 1000])


func prepare_shared() -> void :""")

# ---------------------------------------------------------------- 4. overworld (so no Switch, cada corte vetavel por data/no_<chave>)
NP = "scripts/ui/wild_nameplate.gd"
sub(NP, """func _p8_process_235(_delta: float) -> void :
	visible = false
""", """static var _np_k: int = -1
static var _np_v: bool = false


static func _np_cut() -> bool:
	var k: = Engine.get_process_frames() >> 7
	if k != _np_k:
		_np_k = k
		_np_v = Settings.cut("cut_nameplate_far")
	return _np_v


func _p8_process_235(_delta: float) -> void :
	if not requested and _np_cut():
		if visible:
			visible = false
		return
	if _np_cut() and (Engine.get_process_frames() + get_instance_id()) % 3 != 0 and is_instance_valid(body) and Settings.player_dist2(body) > 900.0:
		visible = false
		return
	visible = false
""")

WS = "scripts/world/wind_streaks.gd"
sub(WS, """func _p8_process_280(delta: float) -> void :
	_watch_zone()
""", """var _wh_acc: float = 0.0
var _wh_n: int = 0
var _wh_cut: bool = false


func _p8_process_280(delta: float) -> void :
	_wh_n += 1
	if _wh_n % 120 == 1:
		_wh_cut = Settings.cut("cut_wind_half")
	if _wh_cut:
		_wh_acc += delta
		if _wh_n % 2 != 0:
			return
		delta = _wh_acc
		_wh_acc = 0.0
	_watch_zone()
""")

CM = "scripts/creature_manager.gd"
sub(CM, """func _p8_physics_6(delta: float) -> void :
	var t_loop: = Time.get_ticks_usec() if prof_on else 0
	_frame += 1
""", """var _tc_cut: bool = false


func _p8_physics_6(delta: float) -> void :
	var t_loop: = Time.get_ticks_usec() if prof_on else 0
	_frame += 1
	if _frame % 120 == 1:
		_tc_cut = Settings.cut("cut_tier_cache")
""")
sub(CM, """			t = _tier_for(c, cam)
			if prof_on:
				stats.tier_us""", """			var _t_old: int = int(_tier.get(id, 0))
			if _tc_cut and _t_old > 0 and (_frame + id) % 4 != 0:
				t = _t_old
			else:
				t = _tier_for(c, cam)
			if prof_on:
				stats.tier_us""")

ST = "scripts/settings.gd"
sub(ST, """	var ck: = key + ("1" if default_on else "0")
	if _cut_cache.has(ck):
		return bool(_cut_cache[ck])
""", """	var fast: Dictionary = _cut_fast_on if default_on else _cut_fast_off
	var hit = fast.get(key)
	if hit != null:
		return hit
""")
sub(ST, """	_cut_cache[ck] = v
	return v
""", """	fast[key] = v
	return v
""")
sub(ST, "func cut(key: String, default_on: bool = true) -> bool:\n",
    "var _cut_fast_on: Dictionary = {}\nvar _cut_fast_off: Dictionary = {}\n\n\nfunc cut(key: String, default_on: bool = true) -> bool:\n")

sub("scripts/world/water_reflections.gd", "		if _cut_n % 3 != 0:\n", "		if _cut_n % (6 if Settings.cut(\"cut_water6\") else 3) != 0:\n")
sub("scripts/spawn_zone.gd", "		if d2 > 3600.0:\n", "		if d2 > (1600.0 if Settings.cut(\"cut_spawn_near\") else 3600.0):\n")
sub("scripts/tall_grass.gd", "		var reach_far: = maxf(size.x, size.y) / 2.0 + 30.0\n",
    "		var reach_far: = maxf(size.x, size.y) / 2.0 + (14.0 if Settings.cut(\"cut_grass_near\") else 30.0)\n")
sub("scripts/camera_rig.gd", "	_fade_occluders()\n	_fade_buildings(delta)\n", """	if Settings.cut("cut_cam_half"):
		_ch_acc += delta
		_ch_n += 1
		if _ch_n % 2 == 0:
			_fade_occluders()
			_fade_buildings(_ch_acc)
			_ch_acc = 0.0
	else:
		_fade_occluders()
		_fade_buildings(delta)
""")
sub("scripts/camera_rig.gd", "const FADE_RADIUS: = 18.0\n", "const FADE_RADIUS: = 18.0\nvar _ch_acc: float = 0.0\nvar _ch_n: int = 0\n")
sub("scripts/world/time_of_day.gd", "	if _budget_t >= 0.3:\n", "	if _budget_t >= (1.0 if Settings.cut(\"cut_lamp_slow\") else 0.3):\n")

sub(CM, """		_next[id] = _frame + tier_interval(t, float(Engine.physics_ticks_per_second))
		if c is Creature:""", """		var _iv: int = tier_interval(t, float(Engine.physics_ticks_per_second))
		if _cr_cut and t == 1:
			_iv *= 2
		elif _cr_cut and t == 2:
			_iv = int(_iv * 1.5)
		_next[id] = _frame + _iv
		if c is Creature:""")
sub(CM, "var _tc_cut: bool = false\n", "var _tc_cut: bool = false\nvar _cr_cut: bool = false\n")
sub(CM, "		_tc_cut = Settings.cut(\"cut_tier_cache\")\n", "		_tc_cut = Settings.cut(\"cut_tier_cache\")\n		_cr_cut = Settings.cut(\"cut_creature_range\")\n")

sub(CM, "player.global_position.distance_to(p) < NEAR_FULL_RATE:", "player.global_position.distance_to(p) < NEAR_FULL_RATE * (0.7 if _cr_cut else 1.0):")
sub(CM, "		if d >= TIER_DIST[t]:\n", "		if d >= TIER_DIST[t] * (0.65 if _cr_cut else 1.0):\n")

print("apply_v9: ok")
