extends Node
## Harness de custo no desktop (copia de medicao; nao entra em .pck de entrega).
## Ativo com --maccost [--frames=N] [--battle]. Abre o Overworld, espera estabilizar e mede N quadros
## (padrao 1500): tempo medio de quadro, TIME_PROCESS e TIME_PHYSICS_PROCESS do motor (ms por quadro).
## Rode com --disable-vsync para o quadro refletir o custo e nao o limite de 60 Hz.
## Saida: [COST] avg_ms p95_ms max_ms process_ms physics_ms nodes.

var _frames: Array = []
var _proc: = 0.0
var _phys: = 0.0
var _go: = false
var _last: = 0


func _ready() -> void :
	if not "--maccost" in OS.get_cmdline_user_args():
		set_process(false)
		return
	_run.call_deferred()


func _process(_d: float) -> void :
	if not _go:
		return
	var now: = Time.get_ticks_usec()
	_frames.append((now - _last) / 1000.0)
	_last = now
	_proc += Performance.get_monitor(Performance.TIME_PROCESS)
	_phys += Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS)


var _prof_c0: = 0


func _prof_calls(pf: Node) -> int:
	var s: = 0
	for v in pf.calls:
		s += v
	for v in pf.cum_calls:
		s += v
	return s


func _arg(prefix: String, def: int) -> int:
	for a in OS.get_cmdline_user_args():
		if a.begins_with(prefix):
			return int(a.substr(prefix.length()))
	return def


func _run() -> void :
	for i in 8:
		await get_tree().process_frame
	await Transitions.go_to("res://scenes/world/overworld.tscn", "start", true)
	for i in 400:
		await get_tree().process_frame
	if "--battle" in OS.get_cmdline_user_args():
		var MonScript = load("res://scripts/stats/mon.gd")
		if Game.party.is_empty():
			var m = MonScript.create("squirtle", 5)
			m.owner = "player"
			Game.party.append(m)
		var p: = Dialogue.player()
		var best = null
		for n in get_tree().get_nodes_in_group("wild"):
			if best == null or n.global_position.distance_to(p.global_position) < best.global_position.distance_to(p.global_position):
				best = n
		if best != null:
			Battle.start_battle(best)
			for i in 400:
				await get_tree().process_frame
	var n_frames: = _arg("--frames=", 1500)
	# o jogo limita o FPS (Settings): sem tirar o limite o quadro mede o teto, nao o custo
	Engine.max_fps = 0
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	for i in 120:
		await get_tree().process_frame
	var pf0: Node = get_node_or_null("/root/ProfV8")
	if pf0 != null and pf0.on:
		_prof_c0 = _prof_calls(pf0)
	_last = Time.get_ticks_usec()
	_go = true
	while _frames.size() < n_frames:
		await get_tree().process_frame
	_go = false
	var pf: Node = get_node_or_null("/root/ProfV8")
	if pf != null and pf.on:
		var c1: = _prof_calls(pf)
		var pcf: = float(c1 - _prof_c0) / _frames.size()
		print("[COST] profiler: chamadas_embrulhadas_por_quadro=%.0f sonda_us_por_chamada=%.2f custo_estimado_ms_por_quadro=%.3f" % [pcf, pf.probe_us, pcf * pf.probe_us / 1000.0])
	var sorted: = _frames.duplicate()
	sorted.sort()
	var sum: = 0.0
	for f in _frames:
		sum += f
	var n: = _frames.size()
	print("[COST] frames=%d avg_ms=%.3f p95_ms=%.3f max_ms=%.2f process_ms=%.3f physics_ms=%.3f nodes=%d prof=%s" % [
		n, sum / n, sorted[int(n * 0.95)], sorted[n - 1], _proc * 1000.0 / n, _phys * 1000.0 / n,
		int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)), str(get_node_or_null("/root/ProfV8") != null and get_node("/root/ProfV8").on)])
	get_tree().quit()
