"""v10 sobre uma pasta que ja tem apply_v6 .. apply_v9 aplicados.
Uso: python3 -I tools/apply_v10.py <pasta do projeto>
Itens (ver docs/OPT-V10.md):
  1. batalha: assets_warm preguicoso (cut_warm_lazy) e cache de contorno por resource_path.
  2. picos: marcas de zona no DbgV6, log do reap, reap profundo (opt-in), musicas curtas no prewarm (cut_music_preload).
  3. overworld: orcamento de tempo do creature_manager (cut_cm_budget), cache da lista de exclusao da agua (cut_water_skip),
     post_fx desligavel (cut_postfx_off, opt-in).
  4. logs: [DBG6] ow_probe (30 s de overworld, janelas de 5 s).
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


# ---------------------------------------------------------------- 1. assets_warm preguicoso
sub("scripts/vfx.gd",
    "\tvar _w_moves: = 0\n",
    "\tvar _w_moves: = 0\n\tvar _w_tex: = 0\n\tvar _w_sheets: = 0\n\tvar _w_outl: = 0\n")

sub("scripts/vfx.gd",
    """		var sheets: Dictionary = c.call("_pmd")
		var textures: Array = [spr.texture]
		for a in sheets.values():
			if a is Dictionary and a.get("texture") != null:
				textures.append(a.texture)
		if needs_outlines:
""",
    """		var sheets: Dictionary = c.call("_pmd")
		var _lazy: = Settings.cut("cut_warm_lazy")
		var textures: Array = [spr.texture]
		_w_sheets += sheets.size()
		for a in sheets.values():
			if a is Dictionary and a.get("texture") != null and not _lazy:
				textures.append(a.texture)
		_w_tex += textures.size()
		if needs_outlines and _lazy:
			if is_instance_valid(spr):
				await SpriteOutlines.prepare_sheet(spr.texture, spr.hframes, spr.vframes)
				_w_outl += 1
			_defer_outlines(sheets)
		if needs_outlines and not _lazy:
""")

sub("scripts/vfx.gd",
    """	print("[DBG6] warm icons=%d shared=%d moves=%d(skip %d, n=%d) sprites=%d mats_vp=%d total=%d ms" % [
		(_w1 - _w0) / 1000, (_w2 - _w1) / 1000, (_w3 - _w2) / 1000, _w_skip, _w_moves, (_w4 - _w3) / 1000, (_w5 - _w4) / 1000, (_w5 - _w0) / 1000])
""",
    """	print("[DBG6] warm icons=%d shared=%d moves=%d(skip %d, n=%d) sprites=%d mats_vp=%d total=%d ms lazy=%s sheets=%d tex_sampled=%d outl_now=%d" % [
		(_w1 - _w0) / 1000, (_w2 - _w1) / 1000, (_w3 - _w2) / 1000, _w_skip, _w_moves, (_w4 - _w3) / 1000, (_w5 - _w4) / 1000, (_w5 - _w0) / 1000,
		Settings.cut("cut_warm_lazy"), _w_sheets, _w_tex, _w_outl])
""")

sub("scripts/vfx.gd",
    "func prepare_shared() -> void :\n",
    """## Contornos das demais folhas de animacao: espera o fim da intro e prepara uma folha por quadro.
func _defer_outlines(sheets: Dictionary) -> void :
	var tree: = get_tree()
	var guard: = 0
	while guard < 1800:
		var cs: = tree.current_scene
		if cs == null or not bool(cs.get("in_battle")) or not bool(cs.get("_intro")):
			break
		guard += 1
		await tree.process_frame
	var n: = 0
	var t0: = Time.get_ticks_msec()
	for a in sheets.values():
		if a is Dictionary and a.get("texture") != null:
			await SpriteOutlines.prepare_sheet(a.texture, int(a.frames), int(a.dirs))
			n += 1
			await tree.process_frame
	print("[DBG6] warm_outlines_deferred sheets=%d ms=%d wait_frames=%d" % [n, Time.get_ticks_msec() - t0, guard])


func prepare_shared() -> void :
""")

sub("scripts/sprite_outlines.gd",
    """static func _key(texture: Texture2D, columns: int, rows: int) -> String:
	return "%d:%d:%d" % [texture.get_instance_id(), columns, rows]
""",
    """static func _key(texture: Texture2D, columns: int, rows: int) -> String:
	var rp: = texture.resource_path
	if rp != "" and Settings.cut("cut_warm_lazy"):
		return "%s:%d:%d" % [rp, columns, rows]
	return "%d:%d:%d" % [texture.get_instance_id(), columns, rows]
""")

# ---------------------------------------------------------------- 2. picos
sub("scripts/world/zone_streamer.gd",
    "\tSpikeLog.mark(\"zone_border:%s\" % id)\n",
    "\tSpikeLog.mark(\"zone_border:%s\" % id)\n\tDbgV6.mark(\"zone_border:%s\" % id)\n")
sub("scripts/world/zone_streamer.gd",
    "\tSpikeLog.mark(\"zone_add:%s\" % id)\n",
    "\tSpikeLog.mark(\"zone_add:%s\" % id)\n\tDbgV6.mark(\"zone_inst:%s\" % id)\n")
sub("scripts/world/zone_streamer.gd",
    "\t\tSpikeLog.mark(\"zone_unload:%s\" % id)\n",
    "\t\tSpikeLog.mark(\"zone_unload:%s\" % id)\n\t\tDbgV6.mark(\"zone_unload:%s\" % id)\n")
sub("scripts/world/zone_streamer.gd",
    "\t\tvar _p1_a: = Time.get_ticks_usec()\n\t\tget_parent().add_child(z)\n",
    "\t\tvar _p1_a: = Time.get_ticks_usec()\n\t\tDbgV6.mark(\"zone_addchild:%s\" % id)\n\t\tget_parent().add_child(z)\n")

sub("scripts/world/zone_streamer.gd",
    """	return n.get_class() == "Node3D" and (n.get_script() == null or n.name == "World" or _doomed_ids.values().has(n))
""",
    """	if n.get_class() == "Node3D" and (n.get_script() == null or n.name == "World" or _doomed_ids.values().has(n)):
		return true
	return n.get_child_count() > 24 and Settings.cut("cut_reap_deep", false)
""")

sub("scripts/world/zone_streamer.gd",
    """			n.free()
			continue
		_doomed.append([n, true])
""",
    """			var _f0: = Time.get_ticks_usec()
			n.free()
			var _fd: = Time.get_ticks_usec() - _f0
			_reap_free_max = maxi(_reap_free_max, _fd)
			_reap_free_n += 1
			continue
		_doomed.append([n, true])
""")
sub("scripts/world/zone_streamer.gd",
    """	if _doomed.is_empty():
		_doomed_ids.clear()
""",
    """	_reap_ms += (Time.get_ticks_usec() - t0) / 1000.0
	_reap_calls += 1
	if _doomed.is_empty():
		_doomed_ids.clear()
		if _reap_calls > 0 and _reap_free_n > 0:
			print("[DBG6] reap calls=%d ms=%.1f frees=%d max_free_us=%d" % [_reap_calls, _reap_ms, _reap_free_n, _reap_free_max])
		_reap_calls = 0
		_reap_ms = 0.0
		_reap_free_n = 0
		_reap_free_max = 0
""")
sub("scripts/world/zone_streamer.gd",
    "const REAP_MS: = 2.0\n",
    "const REAP_MS: = 2.0\nvar _reap_calls: = 0\nvar _reap_ms: = 0.0\nvar _reap_free_n: = 0\nvar _reap_free_max: = 0\n")

sub("scripts/front/prewarm.gd",
    "const AUDIO_PRELOAD_DIRS: = [\"sfx/battle\", \"sfx/ui\", \"sfx/capture\", \"sfx/moves\", \"sfx/pokemon\"]\n",
    "const AUDIO_PRELOAD_DIRS: = [\"sfx/battle\", \"sfx/ui\", \"sfx/capture\", \"sfx/moves\", \"sfx/pokemon\"]\n"
    "const MUSIC_PRELOAD: = [\"title\", \"pallet_town\", \"route_1\", \"battle_wild\", \"victory\"]\n")
sub("scripts/front/prewarm.gd",
    """	var n: = 0
	for d in AUDIO_PRELOAD_DIRS:
""",
    """	var n: = 0
	if Settings.cut("cut_music_preload"):
		for m in MUSIC_PRELOAD:
			ResourceLoader.load_threaded_request("res://assets/audio/music/%s.ogg" % m)
	for d in AUDIO_PRELOAD_DIRS:
""")
sub("scripts/front/prewarm.gd",
    "\tDbgV6.notes[\"audio_preload_count\"] = n\n",
    """	if Settings.cut("cut_music_preload"):
		for m in MUSIC_PRELOAD:
			await get_tree().process_frame
			var _tm: = Time.get_ticks_msec()
			audio.stream("music/" + String(m))
			n += 1
			print("[DBG6] music_preload %s ms=%d" % [m, Time.get_ticks_msec() - _tm])
	DbgV6.notes["audio_preload_count"] = n
""")

# ---------------------------------------------------------------- 3. overworld
sub("scripts/creature_manager.gd",
    "var _tc_cut: bool = false\nvar _cr_cut: bool = false\n",
    "var _tc_cut: bool = false\nvar _cr_cut: bool = false\nvar _cb_cut: bool = false\nvar _cb_defer: = {}\nvar _cb_deferred: = 0\n")
sub("scripts/creature_manager.gd",
    """		_cr_cut = Settings.cut("cut_creature_range")
	var cam: = _camera()
""",
    """		_cr_cut = Settings.cut("cut_creature_range")
		_cb_cut = Settings.cut("cut_cm_budget")
	var _cb_t0: = Time.get_ticks_usec()
	var _cb_budget: float = 5000.0 * float(Engine.get_meta("cut_time_scale", 1.0))
	var cam: = _camera()
""")
sub("scripts/creature_manager.gd",
    """		var dt: float = delta + float(_accum.get(id, 0.0))
		_accum[id] = 0.0
""",
    """		if _cb_cut and t >= 1 and Time.get_ticks_usec() - _cb_t0 > _cb_budget:
			var _dn: int = int(_cb_defer.get(id, 0))
			if _dn < 4:
				_cb_defer[id] = _dn + 1
				_accum[id] = float(_accum.get(id, 0.0)) + delta
				_next[id] = _frame + 1
				_cb_deferred += 1
				continue
		_cb_defer.erase(id)
		var dt: float = delta + float(_accum.get(id, 0.0))
		_accum[id] = 0.0
""")

sub("scripts/world/water_reflections.gd",
    """	var skip: Array[RID] = []
	for b in _bodies():
		if b is CollisionObject3D:
			skip.append(b.get_rid())
	q.exclude = skip
""",
    """	q.exclude = _skip_rids()
""")
sub("scripts/world/water_reflections.gd",
    "func _bodies() -> Array:\n",
    """var _skip_frame: = -1
var _skip_cache: Array[RID] = []


func _skip_rids() -> Array[RID]:
	var f: = Engine.get_process_frames()
	if f == _skip_frame and Settings.cut("cut_water_skip"):
		return _skip_cache
	var skip: Array[RID] = []
	for b in _bodies():
		if b is CollisionObject3D:
			skip.append(b.get_rid())
	_skip_frame = f
	_skip_cache = skip
	return skip


func _bodies() -> Array:
""")

sub("scripts/world/post_fx.gd",
    "\t_rect = ColorRect.new()\n",
    "\tif Settings.cut(\"cut_postfx_off\", false):\n\t\tvisible = false\n\t_rect = ColorRect.new()\n")

# ---------------------------------------------------------------- 4. logs
sub("scripts/dbg_v6.gd", 'const VERSION: = "v8"', 'const VERSION: = "v10"')
sub("scripts/dbg_v6.gd",
    "\t_win_t += ms / 1000.0\n",
    "\t_win_t += ms / 1000.0\n\t_ow_probe()\n")
sub("scripts/dbg_v6.gd",
    "\t_win_t = 0.0\n\t_win_done = false\n",
    "\t_win_t = 0.0\n\t_win_done = false\n\t_ow_idx = 0\n\t_ow_acc = {}\n\t_ow_n = 0\n")
sub("scripts/dbg_v6.gd",
    "# ---------------------------------------------------------------- custo por script\n",
    """const OW_PROBE_S: = 30.0
const OW_STEP_S: = 5.0
var _ow_acc: = {}
var _ow_n: = 0
var _ow_idx: = 0
var _ow_rid_on: = false


## 30 s de overworld, janelas de 5 s: draws, prims, objetos, fisica ativa, tempo de render CPU/GPU (so com prof_scripts).
func _ow_probe() -> void :
	if _cat != "overworld" or _win_t > OW_PROBE_S + 1.0 or _fn % 10 != 0:
		return
	var rid: = get_viewport().get_viewport_rid()
	var rt: = ProfV8.on
	if rt and not _ow_rid_on:
		_ow_rid_on = true
		RenderingServer.viewport_set_measure_render_time(rid, true)
	var m: = {
		"fps": Engine.get_frames_per_second(),
		"draws": Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
		"prims": Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME),
		"objs": Performance.get_monitor(Performance.RENDER_TOTAL_OBJECTS_IN_FRAME),
		"fis_ativos": Performance.get_monitor(Performance.PHYSICS_3D_ACTIVE_OBJECTS),
		"fis_pares": Performance.get_monitor(Performance.PHYSICS_3D_COLLISION_PAIRS),
		"fis_ilhas": Performance.get_monitor(Performance.PHYSICS_3D_ISLAND_COUNT),
		"proc": Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0,
		"phys": Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.0,
		"rcpu": RenderingServer.viewport_get_measured_render_time_cpu(rid) if rt else -1.0,
		"rgpu": RenderingServer.viewport_get_measured_render_time_gpu(rid) if rt else -1.0,
	}
	for k in m:
		_ow_acc[k] = float(_ow_acc.get(k, 0.0)) + float(m[k])
	_ow_n += 1
	if _win_t >= (_ow_idx + 1) * OW_STEP_S:
		var d: = float(maxi(_ow_n, 1))
		var a: = _ow_acc
		DbgTick._log("[DBG6] ow_probe janela=%d t=%.0fs n=%d fps=%.0f draws=%.0f prims=%.0f objs=%.0f fis_ativos=%.0f fis_pares=%.0f fis_ilhas=%.0f process_ms=%.1f physics_ms=%.1f render_cpu_ms=%.2f render_gpu_ms=%.2f" % [
			_ow_idx + 1, _win_t, _ow_n, a.fps / d, a.draws / d, a.prims / d, a.objs / d, a.fis_ativos / d, a.fis_pares / d, a.fis_ilhas / d,
			a.proc / d, a.phys / d, a.rcpu / d, a.rgpu / d])
		_ow_acc = {}
		_ow_n = 0
		_ow_idx += 1


# ---------------------------------------------------------------- custo por script
""")

# ---------------------------------------------------------------- settings: lista de cortes no log
sub("scripts/settings.gd",
    "\tparts.append(\"cut_vis_range=%s\" % cut(\"cut_vis_range\", false))\n",
    "\tparts.append(\"cut_vis_range=%s\" % cut(\"cut_vis_range\", false))\n"
    "\tfor k in [\"cut_warm_lazy\", \"cut_cm_budget\", \"cut_water_skip\", \"cut_music_preload\"]:\n"
    "\t\tparts.append(\"%s=%s\" % [k, cut(k)])\n"
    "\tfor k in [\"cut_reap_deep\", \"cut_postfx_off\"]:\n"
    "\t\tparts.append(\"%s=%s\" % [k, cut(k, false)])\n")
print("apply_v10 ok")
