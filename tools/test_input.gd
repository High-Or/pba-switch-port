extends Node
## Teste do InputLog no desktop (copia de medicao). Ativo com --testinput --input-log.
## Injeta eventos reais via Input.parse_input_event e confere: cobertura, taxa, resumo, troca de cena, custo.

var _fails: = 0


func _ready() -> void :
	if not "--testinput" in OS.get_cmdline_user_args():
		set_process(false)
		return
	_run.call_deferred()


func _check(ok: bool, what: String) -> void :
	print("[TI] %s %s" % ["OK  " if ok else "FALHA", what])
	if not ok:
		_fails += 1


func _btn(idx: int, pressed: bool) -> void :
	var e: = InputEventJoypadButton.new()
	e.button_index = idx
	e.pressed = pressed
	Input.parse_input_event(e)


func _axis(ax: int, v: float) -> void :
	var e: = InputEventJoypadMotion.new()
	e.axis = ax
	e.axis_value = v
	Input.parse_input_event(e)


func _wait(s: float) -> void :
	await get_tree().create_timer(s).timeout


func _run() -> void :
	await get_tree().process_frame
	var L: Node = get_node("/root/InputLog")
	_check(L.on, "InputLog ligado com --input-log")
	# 1) cobertura: cada botao e eixo uma vez, espacados (150 ms) para nao cair na taxa
	for idx in [0, 1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14]:
		_btn(idx, true)
		await _wait(0.15)
		_btn(idx, false)
	for ax in [0, 4, 5, 2]:
		_axis(ax, 0.9)
		await _wait(0.15)
		_axis(ax, 0.0)
	_axis(1, 0.1)
	await _wait(0.15)
	var t: = InputEventScreenTouch.new()
	t.index = 0
	t.pressed = true
	t.position = Vector2(100, 100)
	Input.parse_input_event(t)
	await _wait(0.15)
	var k: = InputEventKey.new()
	k.physical_keycode = KEY_SPACE
	k.keycode = KEY_SPACE
	k.pressed = true
	Input.parse_input_event(k)
	await _wait(0.15)
	_check(L.lines_emitted == 14 + 4 + 1 + 1, "uma linha por evento espacado (%d)" % L.lines_emitted)
	# 2) resumo da cena: nenhum dos 18 esperados falta (vimos todos), eixo fraco (0.1) nao conta
	L.flush_scene()
	var s: String = L._summaries.back()
	print("[TI] resumo: " + s)
	_check(s.contains("not_seen=-"), "resumo sem botao ausente")
	_check(s.contains("A(1)") and s.contains("B(1)") and s.contains("ZL(1)") and s.contains("ZR(1)") and s.contains("L Stick(1)") and s.contains("touch(1)"), "contagens por botao fisico")
	_check(s.contains("extra=") and s.contains("R Stick(1)") and s.contains("key(1)"), "extras fora da lista (R Stick, key)")
	# 3) resumo com ausentes
	_btn(0, true)
	await _wait(0.15)
	_btn(0, false)
	L.flush_scene()
	s = L._summaries.back()
	print("[TI] resumo: " + s)
	_check(s.contains("seen=B(1)") and s.contains("not_seen=A,X,Y,L,R,ZL,ZR,+,-,L3,R3,D-up,D-down,D-left,D-right,L Stick,touch"), "resumo lista vistos e nao vistos")
	# 4) taxa: 300 eventos no mesmo quadro e depois 300 em 3 s
	await _wait(1.2)
	var l0: int = L.lines_emitted
	for i in 300:
		_btn(0, true)
		_btn(0, false)
	await _wait(0.3)
	var burst: int = L.lines_emitted - l0
	_check(burst >= 1 and burst <= 8, "rajada de 300 eventos no mesmo quadro gera 1..8 linhas (%d)" % burst)
	var ev0: int = L.events_seen_total
	_check(ev0 >= 300, "os eventos descartados continuam contados (events_seen_total=%d)" % ev0)
	await _wait(1.2)
	l0 = L.lines_emitted
	var t0: = Time.get_ticks_msec()
	for i in 300:
		_btn(i % 15, true)
		_btn(i % 15, false)
		await _wait(0.01)
	var secs: = (Time.get_ticks_msec() - t0) / 1000.0
	var per_s: float = (L.lines_emitted - l0) / secs
	_check(per_s <= 11.5, "taxa sustentada %.1f linhas/s em %.1f s (limite 10 + rajada 5)" % [per_s, secs])
	# 5) custo por evento no caminho descartado (sem tokens) e no caminho de linha
	await _wait(0.2)
	var e: = InputEventJoypadButton.new()
	e.button_index = 0
	e.pressed = true
	for i in 10:
		L._input(e)
	var n: = 100000
	var c0: = Time.get_ticks_usec()
	for i in n:
		L._input(e)
	var us: = (Time.get_ticks_usec() - c0) / float(n)
	print("[TI] custo _input por evento descartado: %.3f us (n=%d)" % [us, n])
	await _wait(1.0)
	var c1: = Time.get_ticks_usec()
	var m: = 200
	for i in m:
		L._emit("button", 0, 1.0, "B", "pad", e)
	var us_emit: = (Time.get_ticks_usec() - c1) / float(m)
	print("[TI] custo da linha emitida (resolve actions + log): %.1f us" % us_emit)
	# 6) troca de cena: o resumo sai sozinho ate ~1 s depois
	var before: int = L._summaries.size()
	var real: String = L._scene
	L._scene = "cena_anterior_forcada.tscn"
	await _wait(2.5)
	_check(L._scene == real or L._scene != "cena_anterior_forcada.tscn", "a cena atual foi relida pelo timer de 1 s (%s)" % L._scene)
	_check(L._summaries.size() > before, "troca de cena gera input_summary (%d -> %d)" % [before, L._summaries.size()])
	var dump: PackedStringArray = L.summary_lines()
	print("[TI] summary_lines: %d linhas" % dump.size())
	print("[TI] RESULTADO %s (%d falhas)" % ["PASSOU" if _fails == 0 else "FALHOU", _fails])
	get_tree().quit()
