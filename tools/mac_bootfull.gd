extends Node
## Harness de medicao (copia de medicao; nao entra em .pck de entrega).
## Ativo com --macbootfull. Mede o boot completo na janela: quadros, e o instante em que o menu/titulo
## fica jogavel (FrontEnd.state == TITLE). Sai com [MBF] e encerra o processo.
## Opcoes (apos --): --macbootfull [--hold=N quadros depois do titulo]

var _on: = false
var _last: = 0
var _frames: Array = []
var _t_title: = -1
var _t0: = 0


func _ready() -> void :
	if not "--macbootfull" in OS.get_cmdline_user_args():
		set_process(false)
		return
	_on = true
	_t0 = Time.get_ticks_msec()
	_last = Time.get_ticks_usec()


func _process(_d: float) -> void :
	if not _on:
		return
	var now: = Time.get_ticks_usec()
	_frames.append([(now - _last) / 1000.0, Time.get_ticks_msec() - _t0])
	_last = now
	var cs: = get_tree().current_scene
	if _t_title < 0 and cs != null and "state" in cs and cs.has_method("_open_menu"):
		# S.TITLE e S.MENU: o titulo aceita pk_ok quando state == TITLE
		var st = cs.get("state")
		if st != null and int(st) >= 1 and not (is_instance_valid(cs.get("_prewarm"))):
			_t_title = Time.get_ticks_msec() - _t0
			# aperta pk_ok para abrir o menu e espera um pouco
			var ev: = InputEventAction.new()
			ev.action = "pk_ok"
			ev.pressed = true
			Input.parse_input_event(ev)
	if _t_title >= 0 and Time.get_ticks_msec() - _t0 > _t_title + 3000:
		_finish()


func _finish() -> void :
	_on = false
	var over200: = 0
	var over500: = 0
	var mx: = 0.0
	var mx_t: = 0
	for f in _frames:
		if f[0] > 200.0:
			over200 += 1
		if f[0] > 500.0:
			over500 += 1
		if f[0] > mx:
			mx = f[0]
			mx_t = f[1]
	var sorted: = _frames.duplicate()
	sorted.sort_custom( func(a, b): return a[0] > b[0])
	var top: = []
	for i in mini(8, sorted.size()):
		top.append("%.0f@%d" % [sorted[i][0], sorted[i][1]])
	print("[MBF] titulo_jogavel_ms=%d frames=%d max=%.0f@%d over200=%d over500=%d top8=%s" % [_t_title, _frames.size(), mx, mx_t, over200, over500, ",".join(top)])
	get_tree().quit()
