extends Node
## Harness de batalha no desktop (so copia de medicao; nao entra em .pck de entrega).
## Ativo com --macbattle. Abre o Overworld, forca uma batalha selvagem e imprime
## [MB] com frame_ms por janela de 30 frames. Use com janela (renderer real).

var _t0: = 0
var _frames: = 0
var _last: = 0
var _acc: = 0.0
var _max: = 0.0
var _n: = 0
var _go: = false


func _ready() -> void :
	if not "--macbattle" in OS.get_cmdline_user_args():
		set_process(false)
		return
	_run.call_deferred()


func _process(_d: float) -> void :
	if not _go:
		return
	var now: = Time.get_ticks_usec()
	var d: = (now - _last) / 1000.0
	_last = now
	_acc += d
	_max = maxf(_max, d)
	_n += 1
	if _n == 30:
		print("[MB] t=%.1fs frame_avg=%.1fms frame_max=%.1fms draws=%d nodes=%d battle=%s intro=%s" % [
			(now - _t0) / 1e6, _acc / _n, _max,
			int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)),
			int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)), Battle.in_battle, Battle._intro])
		_acc = 0.0
		_max = 0.0
		_n = 0


func _run() -> void :
	for i in 8:
		await get_tree().process_frame
	if "--prewarm" in OS.get_cmdline_user_args():
		var pw: Node = load("res://scripts/front/prewarm.gd").new()
		add_child(pw)
		var tp: = Time.get_ticks_msec()
		await pw.start()
		print("[MB] prewarm took %d ms" % (Time.get_ticks_msec() - tp))
		pw.queue_free()
	await Transitions.go_to("res://scenes/world/overworld.tscn", "start", true)
	for i in 300:
		await get_tree().process_frame
	var MonScript = load("res://scripts/stats/mon.gd")
	if Game.party.is_empty():
		var m = MonScript.create("squirtle", 5)
		m.owner = "player"
		Game.party.append(m)
	print("[MB] party=%d wild=%d" % [Game.party.size(), get_tree().get_nodes_in_group("wild").size()])
	var p: = Dialogue.player()
	var best = null
	for n in get_tree().get_nodes_in_group("wild"):
		if best == null or n.global_position.distance_to(p.global_position) < best.global_position.distance_to(p.global_position):
			best = n
	if best == null:
		print("[MB] sem selvagem")
		get_tree().quit()
		return
	print("[MB] battle with %s" % best.species)
	_t0 = Time.get_ticks_usec()
	_last = _t0
	_go = true
	var t: = Time.get_ticks_usec()
	Battle.start_battle(best)
	print("[MB] start_battle returned after %.1f ms (sync part)" % ((Time.get_ticks_usec() - t) / 1000.0))
	if "--freewild" in OS.get_cmdline_user_args():
		# prova da origem do erro de lambda: libera 1 selvagem escondido durante o fade de 0.3 s
		await get_tree().process_frame
		var victim = null
		for n in get_tree().get_nodes_in_group("wild"):
			if n != best:
				victim = n
				break
		if victim != null:
			print("[MB] free de %s durante o fade" % victim.name)
			victim.free()
	var stall: = 0
	var stall_at: = 1
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--stall="):
			stall = int(a.substr(8))
		elif a.begins_with("--stall-at="):
			stall_at = int(a.substr(11))
	var limit: = 40.0
	var fr: = 0
	while (Time.get_ticks_usec() - _t0) / 1e6 < limit:
		await get_tree().process_frame
		fr += 1
		if stall > 0 and fr == stall_at:
			print("[MB] stall %d ms no quadro %d" % [stall, fr])
			OS.delay_msec(stall)
	get_tree().quit()
