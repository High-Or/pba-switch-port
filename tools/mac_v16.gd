extends Node
## Harness de medicao da v16 (copia de medicao; nao entra em .pck de entrega).
## Ativo com -- --macv16 [--wait=N] [--mode=unload|ow] [--split] [--frames=N]
##   unload: espera o overworld e N quadros, conta nos por classe e grupo, e mede a liberacao da cena atual
##           (--split: remove_child (saida da arvore) e free() medidos em separado; sem --split: queue_free e
##           o quadro seguinte, como transitions._unload_current).
##   ow: espera o overworld e mede N quadros parados: ms por quadro de camera_rig._fade_buildings,
##       player._update_npc_focus e redesenhos (contadores [V16] via Engine meta).
## Saida: linhas [V16].

const PathMask: = preload("res://scripts/world/terrain/path_mask.gd")
const PropsV16: = preload("res://scripts/world/props.gd")

var _f: = 0


func _ready() -> void :
	if not "--macv16" in OS.get_cmdline_user_args():
		set_process(false)
		return
	_run.call_deferred()


func _arg(prefix: String, def: String) -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with(prefix):
			return a.substr(prefix.length())
	return def


func _wait_overworld() -> void :
	var t0: = Time.get_ticks_msec()
	while true:
		await get_tree().process_frame
		var cs: = get_tree().current_scene
		if cs != null and cs.scene_file_path.ends_with("overworld.tscn") and Game.get_player() != null:
			break
		if Time.get_ticks_msec() - t0 > 240000:
			print("[V16] timeout esperando overworld")
			get_tree().quit(2)
			await get_tree().create_timer(3600).timeout
	for _i in int(_arg("--wait=", "600")):
		await get_tree().process_frame


func _run() -> void :
	await _wait_overworld()
	var mode: = _arg("--mode=", "unload")
	if mode == "ow":
		await _ow()
	elif mode == "probe":
		_probe()
	elif mode == "bench":
		_bench("ow")
	elif mode == "battle":
		await _battle()
	elif mode == "goto":
		await _goto()
	elif mode == "zone":
		await _zone()
	else:
		await _unload()
	get_tree().quit(0)


func _find_script(n: Node, suffix: String, out: Array) -> Array:
	var s: Script = n.get_script()
	if s != null and s.resource_path.ends_with(suffix):
		out.append(n)
	for ch in n.get_children():
		_find_script(ch, suffix, out)
	return out


func _time(obj: Object, method: String, args: Array, reps: int) -> float:
	var t0: = Time.get_ticks_usec()
	for _i in reps:
		obj.callv(method, args)
	return (Time.get_ticks_usec() - t0) / 1000.0 / reps


## A/B de _fade_buildings e _update_npc_focus com Settings.cut_override (mesmo processo, mesmo estado),
## e conferencia no a no de _fl_target contra _fade_target (v16), fora e dentro do ramo de batalha.
func _bench(tag: String) -> void :
	var reps: = int(_arg("--reps=", "300"))
	var rigs: = _find_script(get_tree().root, "camera_rig.gd", [])
	var pl: Node = Game.get_player()
	if rigs.is_empty():
		print("[V16] bench sem camera_rig")
		return
	var rig: Node = rigs[0]
	var lite: = rig.has_method("_fl_target")
	for k in ["cut_fade_lite", "cut_focus_lite"]:
		Settings.cut_override.erase(k)
	var res: PackedStringArray = []
	for on in [false, true, false, true]:
		Settings.cut_override["cut_fade_lite"] = on
		Settings.cut_override["cut_focus_lite"] = on
		res.append("on=%s fade_ms=%.3f focus_ms=%.3f" % [on, _time(rig, "_fade_buildings", [0.0], reps), _time(pl, "_update_npc_focus", [], reps)])
	Settings.cut_override.erase("cut_fade_lite")
	Settings.cut_override.erase("cut_focus_lite")
	print("[V16] bench %s v16=%s fading=%d battle=%s | %s" % [tag, lite, rig._fading.size(), rig._in_battle(), " | ".join(res)])
	if not lite:
		return
	var f: Vector3 = rig.global_position
	var nodes: Array = PropsV16.faders_near(f, 80.0)
	var bad: = 0
	var n_build: = 0
	for branch in [false, true]:
		var old_fixed = rig._fixed
		if branch:
			rig._fixed = true
		rig._fl_prep()
		for n in nodes:
			if not is_instance_valid(n):
				continue
			if n.is_in_group("fade_building"):
				n_build += 1
			for at in [f, f + Vector3(3, 0, -2)]:
				if rig._fade_target(n, at) != rig._fl_target(n, at):
					bad += 1
		rig._fixed = old_fixed
	print("[V16] bench igualdade nos=%d (fade_building=%d) avaliacoes=%d divergencias=%d" % [nodes.size(), n_build / 2, nodes.size() * 4, bad])
	var live: Array = []
	for n in nodes:
		if is_instance_valid(n):
			live.append(n)
	var ta: = 0.0
	var tb: = 0.0
	for _r in 5:
		var a: = Time.get_ticks_usec()
		for n in live:
			rig._fade_target(n, f)
		ta += (Time.get_ticks_usec() - a) / 1000.0
		a = Time.get_ticks_usec()
		rig._fl_prep()
		for n in live:
			rig._fl_target(n, f)
		tb += (Time.get_ticks_usec() - a) / 1000.0
	print("[V16] bench alvo nos=%d fade_target_ms=%.2f fl_target_ms=%.2f (media de 5 passadas, fora de batalha)" % [live.size(), ta / 5.0, tb / 5.0])


## Batalha selvagem forcada (como tools/mac_battle.gd); conta sinais draw dos MoveButton por janela,
## alternando cut_move_btn_dirty, e roda o bench dentro da batalha.
func _battle() -> void :
	if Game.party.is_empty():
		var m = load("res://scripts/stats/mon.gd").create("squirtle", 5)
		m.owner = "player"
		Game.party.append(m)
	var p: Node = Game.get_player()
	var best = null
	for n in get_tree().get_nodes_in_group("wild"):
		if best == null or n.global_position.distance_to(p.global_position) < best.global_position.distance_to(p.global_position):
			best = n
	if best == null:
		print("[V16] battle sem selvagem")
		return
	Battle.start_battle(best)
	for _i in int(_arg("--settle=", "360")):
		await get_tree().process_frame
	var huds: = _find_script(get_tree().root, "battle_hud.gd", [])
	var btns: Array = []
	for h in huds:
		for c in h.get_children():
			if c.has_method("move_id") and c.has_method("glyph") and c.has_method("cooldown_state"):
				btns.append(c)
	var counter: = {"n": 0}
	for b in btns:
		b.draw.connect( func(): counter.n += 1)
	var win: = int(_arg("--frames=", "240"))
	for on in [false, true, false, true]:
		Settings.cut_override["cut_move_btn_dirty"] = on
		counter.n = 0
		var t0: = Time.get_ticks_usec()
		for _i in win:
			await get_tree().process_frame
		print("[V16] battle on=%s botoes=%d quadros=%d draws=%d ms_por_quadro=%.2f in_battle=%s" % [on, btns.size(), win, counter.n, (Time.get_ticks_usec() - t0) / 1000.0 / win, Battle.in_battle])
	if "--pixcheck" in OS.get_cmdline_user_args():
		for on in [true, false, "controle"]:
			Settings.cut_override["cut_move_btn_dirty"] = on is String or bool(on)
			var diff_px: = 0
			var samples: = 0
			for _s in 12:
				for _i in 17:
					await get_tree().process_frame
				await RenderingServer.frame_post_draw
				var a: Image = get_viewport().get_texture().get_image()
				for b in btns:
					if on is String:
						b.flash = 1.0
					b.queue_redraw()
				await RenderingServer.frame_post_draw
				var c: Image = get_viewport().get_texture().get_image()
				for b in btns:
					if not b.is_visible_in_tree():
						continue
					var k: = Vector2(a.get_size()) / get_viewport().get_visible_rect().size
					var gr: Rect2 = b.get_global_rect().grow(-1.0)
					var r: = Rect2i(Rect2(gr.position * k, gr.size * k)).intersection(Rect2i(Vector2i.ZERO, a.get_size()))
					for y in range(r.position.y, r.end.y, 2):
						for x in range(r.position.x, r.end.x, 2):
							var d: = a.get_pixel(x, y) - c.get_pixel(x, y)
							if absf(d.r) + absf(d.g) + absf(d.b) > 0.06:
								diff_px += 1
				samples += 1
			print("[V16] pixcheck on=%s amostras=%d px_diferentes=%d (quadro normal vs redesenho forcado, retangulos dos botoes)" % [on, samples, diff_px])
	Settings.cut_override.erase("cut_move_btn_dirty")
	_bench("batalha")


## Transicao real com fade (tela preta -> _unload_current); os logs [DBG6] unload_* saem do jogo.
func _goto() -> void :
	var t0: = Time.get_ticks_msec()
	await Transitions.go_to("res://scenes/interiors/pallet_town_interiors.tscn", "", true, 0.3)
	for _i in 60:
		await get_tree().process_frame
	var cs: = get_tree().current_scene
	print("[V16] goto ms=%d cena=%s" % [Time.get_ticks_msec() - t0, cs.scene_file_path if cs != null else "?"])


## Zona com town_visitor (companion): instancia, mede o pior quadro em 120 e conta companions criados.
func _zone() -> void :
	var path: = _arg("--zone=", "res://scenes/world/zones/viridian_city.tscn")
	var comp0: = _find_script(get_tree().root, "npc_companion.gd", []).size()
	var cached0: = ResourceLoader.has_cached("res://scripts/world/npc_companion.gd")
	var z: Node = load(path).instantiate()
	get_tree().current_scene.add_child(z)
	var fr: Array = []
	var last: = Time.get_ticks_usec()
	for i in 120:
		await get_tree().process_frame
		var now: = Time.get_ticks_usec()
		fr.append([(now - last) / 1000.0, i])
		last = now
	fr.sort_custom( func(a, b): return a[0] > b[0])
	var worst: = "%s" % [fr.slice(0, 4).map( func(e): return "q%d=%.1f" % [e[1], e[0]])]
	var comp1: = _find_script(get_tree().root, "npc_companion.gd", []).size()
	print("[V16] zone %s script_em_cache_antes=%s companions=%d->%d piores_quadros_ms=%s" % [path.get_file(), cached0, comp0, comp1, worst])


func _count(n: Node, by_class: Dictionary) -> int:
	var c: = 1
	var k: = n.get_class()
	var s: Script = n.get_script()
	if s != null and s.resource_path != "":
		k += ":" + s.resource_path.get_file()
	by_class[k] = int(by_class.get(k, 0)) + 1
	for ch in n.get_children(true):
		c += _count(ch, by_class)
	return c


func _unload() -> void :
	var cs: = get_tree().current_scene
	var by_class: = {}
	var total: = _count(cs, by_class)
	var keys: = by_class.keys()
	keys.sort_custom( func(a, b): return int(by_class[a]) > int(by_class[b]))
	var top: PackedStringArray = []
	for k in keys.slice(0, 14):
		top.append("%s=%d" % [k, by_class[k]])
	print("[V16] unload nos=%d objetos=%d | %s" % [total, Performance.get_monitor(Performance.OBJECT_COUNT), " ".join(top)])
	var groups: = {}
	for g in ["wild", "npc", "fade_occluder", "fade_building", "creature", "statue", "companion", "friend"]:
		groups[g] = get_tree().get_nodes_in_group(g).size()
	print("[V16] grupos %s" % [groups])
	if "--split" in OS.get_cmdline_user_args():
		var t0: = Time.get_ticks_usec()
		cs.get_parent().remove_child(cs)
		var t1: = Time.get_ticks_usec()
		cs.free()
		var t2: = Time.get_ticks_usec()
		print("[V16] unload split remove_child_ms=%.1f free_ms=%.1f objetos_depois=%d" % [(t1 - t0) / 1000.0, (t2 - t1) / 1000.0, Performance.get_monitor(Performance.OBJECT_COUNT)])
	else:
		var t0: = Time.get_ticks_usec()
		await get_tree().process_frame
		var t1: = Time.get_ticks_usec()
		cs.queue_free()
		await get_tree().process_frame
		var t2: = Time.get_ticks_usec()
		await get_tree().process_frame
		var t3: = Time.get_ticks_usec()
		print("[V16] unload queue_free quadro_antes_ms=%.1f quadro_free_ms=%.1f quadro_depois_ms=%.1f" % [(t1 - t0) / 1000.0, (t2 - t1) / 1000.0, (t3 - t2) / 1000.0])


## Partes de town_visitor._spawn_companion medidas em separado.
func _probe() -> void :
	var cached_scene: = ResourceLoader.has_cached("res://scenes/creature.tscn")
	var cached_script: = ResourceLoader.has_cached("res://scripts/world/npc_companion.gd")
	var t0: = Time.get_ticks_usec()
	var ps: PackedScene = load("res://scenes/creature.tscn")
	var t1: = Time.get_ticks_usec()
	var buddy = ps.instantiate()
	var t2: = Time.get_ticks_usec()
	var sc: Script = load("res://scripts/world/npc_companion.gd")
	var t3: = Time.get_ticks_usec()
	buddy.set_script(sc)
	var t4: = Time.get_ticks_usec()
	buddy.species = "pidgey"
	buddy.is_wild = false
	buddy.trainer_owned = true
	var par: = get_tree().current_scene
	par.add_child(buddy)
	var t5: = Time.get_ticks_usec()
	print("[V16] probe companion cache_cena=%s cache_script=%s load_cena_ms=%.2f instantiate_ms=%.2f load_script_ms=%.2f set_script_ms=%.2f add_child_ms=%.2f" % [
		cached_scene, cached_script, (t1 - t0) / 1000.0, (t2 - t1) / 1000.0, (t3 - t2) / 1000.0, (t4 - t3) / 1000.0, (t5 - t4) / 1000.0])
	var b2 = ps.instantiate()
	var t6: = Time.get_ticks_usec()
	b2.set_script(sc)
	var t7: = Time.get_ticks_usec()
	print("[V16] probe segunda set_script_ms=%.2f" % [(t7 - t6) / 1000.0])
	b2.free()
	# Caminho (v15b): decode das mascaras e _paths() inteiro de cada world_builder carregado.
	var dec_ms: = 0.0
	var n_masks: = 0
	for f in DirAccess.get_files_at("res://data/masks"):
		if not f.ends_with(".png"):
			continue
		var a: = Time.get_ticks_usec()
		var img: Image = PathMask.load_mask("res://data/masks/" + f)
		dec_ms += (Time.get_ticks_usec() - a) / 1000.0
		n_masks += 1 if img != null else 0
	print("[V16] probe mascaras decodificadas=%d decode_total_ms=%.1f" % [n_masks, dec_ms])
	for wb in _builders(get_tree().current_scene, []):
		var a: = Time.get_ticks_usec()
		wb._paths()
		print("[V16] probe _paths %s ms=%.1f" % [String(wb.map_file).get_file(), (Time.get_ticks_usec() - a) / 1000.0])


func _builders(n: Node, out: Array) -> Array:
	var s: Script = n.get_script()
	if s != null and s.resource_path.ends_with("world_builder.gd"):
		out.append(n)
	for ch in n.get_children():
		_builders(ch, out)
	return out


func _ow() -> void :
	var frames: = int(_arg("--frames=", "600"))
	Engine.set_meta("v16_count", {})
	var t0: = Time.get_ticks_usec()
	for _i in frames:
		await get_tree().process_frame
	var dt: = (Time.get_ticks_usec() - t0) / 1000.0
	var c: Dictionary = Engine.get_meta("v16_count", {})
	var parts: PackedStringArray = []
	for k in c.keys():
		parts.append("%s=%s" % [k, c[k]])
	print("[V16] ow quadros=%d ms_por_quadro=%.2f %s" % [frames, dt / frames, " ".join(parts)])
