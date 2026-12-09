extends Node
## Harness de medicao no desktop (copia de medicao; nao entra em .pck de entrega).
## Ativo com --macboot. Mede cada quadro durante Transitions.go_to(overworld) e 120 quadros depois.
## Opcoes (apos --): --macboot [--wait=N quadros extras] [--noprewarm]
## Saida: [MBOOT] go_to_ms, maior quadro, contagem de quadros >200 ms e >500 ms, 8 maiores quadros.

var _go: = false
var _last: = 0
var _frames: Array = []


func _ready() -> void :
	if not "--macboot" in OS.get_cmdline_user_args():
		set_process(false)
		return
	_run.call_deferred()


func _process(_d: float) -> void :
	if not _go:
		return
	var now: = Time.get_ticks_usec()
	_frames.append((now - _last) / 1000.0)
	_last = now


func _run() -> void :
	for i in 10:
		await get_tree().process_frame
	_last = Time.get_ticks_usec()
	_go = true
	var t0: = Time.get_ticks_msec()
	await Transitions.go_to("res://scenes/world/overworld.tscn", "start", true)
	var t1: = Time.get_ticks_msec()
	for i in 180:
		await get_tree().process_frame
	_go = false
	var sorted: = _frames.duplicate()
	sorted.sort()
	sorted.reverse()
	var over200: = 0
	var over500: = 0
	for f: float in _frames:
		if f > 200.0:
			over200 += 1
		if f > 500.0:
			over500 += 1
	var top: = []
	for i in mini(8, sorted.size()):
		top.append("%.0f" % sorted[i])
	print("[MBOOT] go_to_ms=%d frames=%d max=%.0f over200=%d over500=%d top8=%s" % [t1 - t0, _frames.size(), sorted[0], over200, over500, ",".join(top)])
	get_tree().quit()
