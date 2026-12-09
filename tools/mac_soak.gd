extends Node
## Teste de estabilidade no desktop (copia de medicao; nao entra em .pck de entrega).
## Ativo com --macsoak [--minutes=N]. Alterna entre zonas (ZoneStreamer.debug_goto) e batalhas selvagens
## durante N minutos (padrao 10), imprimindo [SOAK] a cada 30 s com quadro medio/maximo, zona, nos e batalhas.
## Se o processo cair, o ultimo [SOAK] mostra ate onde foi. Fim normal: [SOAK] FIM sem_queda.

var _t0: = 0
var _last: = 0
var _acc: = 0.0
var _max: = 0.0
var _n: = 0
var _go: = false
var _battles: = 0
var _hops: = 0
var _win_t: = 0


func _ready() -> void :
	if not "--macsoak" in OS.get_cmdline_user_args():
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
	if now - _win_t >= 30000000:
		var st: Node = get_tree().get_first_node_in_group("zone_streamer")
		print("[SOAK] t=%ds frame_avg=%.1fms frame_max=%.1fms nodes=%d zona=%s saltos=%d batalhas=%d mem_mb=%d" % [
			(now - _t0) / 1000000, _acc / _n, _max, int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)),
			str(st.active) if st != null else "?", _hops, _battles, int(OS.get_static_memory_usage() / 1048576)])
		_acc = 0.0
		_max = 0.0
		_n = 0
		_win_t = now


func _minutes() -> float:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--minutes="):
			return float(a.substr(10))
	return 10.0


func _wait(frames: int) -> void :
	for i in frames:
		await get_tree().process_frame


func _wild_battle() -> void :
	var p: = Dialogue.player()
	if p == null:
		return
	var best = null
	for n in get_tree().get_nodes_in_group("wild"):
		if best == null or n.global_position.distance_to(p.global_position) < best.global_position.distance_to(p.global_position):
			best = n
	if best == null:
		return
	Battle.start_battle(best)
	_battles += 1
	await _wait(900)
	if Battle.in_battle:
		Battle.end_battle("run")
	await _wait(240)


func _run() -> void :
	await _wait(8)
	await Transitions.go_to("res://scenes/world/overworld.tscn", "start", true)
	await _wait(400)
	var MonScript = load("res://scripts/stats/mon.gd")
	if Game.party.is_empty():
		var m = MonScript.create("squirtle", 5)
		m.owner = "player"
		Game.party.append(m)
	var st: Node = get_tree().get_first_node_in_group("zone_streamer")
	# debug_goto recebe o nome de um SPAWN (teleport -> prepare(spawn)), nao o id da zona
	var ids: Array = []
	if st != null:
		for z in st.atlas.zones:
			var sp: Variant = z.spawns
			var keys: Array = sp.keys() if sp is Dictionary else Array(sp)
			if not keys.is_empty():
				ids.append(String(keys[0]))
	print("[SOAK] destinos=%d primeiros=%s" % [ids.size(), str(ids.slice(0, 5))])
	_t0 = Time.get_ticks_usec()
	_last = _t0
	_win_t = _t0
	_go = true
	var limit_us: = int(_minutes() * 60.0 * 1000000.0)
	var i: = 0
	while Time.get_ticks_usec() - _t0 < limit_us:
		if st != null and not ids.is_empty():
			st.debug_goto = String(ids[i % ids.size()])
			_hops += 1
			i += 7
			await _wait(600)
		await _wild_battle()
		await _wait(300)
	_go = false
	print("[SOAK] FIM sem_queda t=%ds saltos=%d batalhas=%d" % [(Time.get_ticks_usec() - _t0) / 1000000, _hops, _battles])
	get_tree().quit()
