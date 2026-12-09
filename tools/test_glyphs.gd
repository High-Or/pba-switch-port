extends Node
## Prova dos glifos do Switch em Controls (SWITCH_BUTTON_GLYPHS / SWITCH_AXIS_GLYPHS), no desktop.
## Copia de medicao (autoload, ativo com --testglyphs). Roda Controls.event_label com sim_switch
## desligado (nomes Xbox) e ligado (rotulos do console, tabela de docs/CHANGES.md).

const EXPECT_SWITCH_BTN: = {0: "B", 1: "A", 2: "Y", 3: "X", 4: "-", 6: "+", 7: "L3", 8: "R3", 9: "L", 10: "R",
	11: "D-pad ↑", 12: "D-pad ↓", 13: "D-pad ←", 14: "D-pad →"}
const EXPECT_SWITCH_AXIS: = {0: "L Stick", 1: "L Stick", 2: "R Stick", 3: "R Stick", 4: "ZL", 5: "ZR"}
var fails: = 0


func _ready() -> void :
	if not "--testglyphs" in OS.get_cmdline_user_args():
		set_process(false)
		return
	_run.call_deferred()


func _ck(ok: bool, what: String) -> void :
	print("[GLIFOS] %s %s" % ["OK  " if ok else "FALHA", what])
	if not ok:
		fails += 1


func _run() -> void :
	await get_tree().process_frame
	_ck(not Controls.is_switch(), "desktop real: is_switch() falso (os=%s)" % OS.get_name())
	var b0: = InputEventJoypadButton.new()
	b0.button_index = JOY_BUTTON_A
	_ck(Controls.event_label(b0) == "A", "desktop: JOY_BUTTON_A mostra '%s' (nome Xbox)" % Controls.event_label(b0))
	var m0: = InputEventJoypadMotion.new()
	m0.axis = JOY_AXIS_TRIGGER_LEFT
	_ck(Controls.event_label(m0) == "LT", "desktop: gatilho esquerdo mostra '%s'" % Controls.event_label(m0))
	Controls.sim_switch = true
	_ck(Controls.is_switch(), "sim_switch liga is_switch()")
	for idx in EXPECT_SWITCH_BTN:
		var e: = InputEventJoypadButton.new()
		e.button_index = idx
		var got: String = Controls.event_label(e)
		_ck(got == EXPECT_SWITCH_BTN[idx], "botao %d -> '%s' (esperado '%s')" % [idx, got, EXPECT_SWITCH_BTN[idx]])
	for ax in EXPECT_SWITCH_AXIS:
		var m: = InputEventJoypadMotion.new()
		m.axis = ax
		m.axis_value = 1.0
		var got2: String = Controls.event_label(m)
		_ck(got2 == EXPECT_SWITCH_AXIS[ax], "eixo %d -> '%s' (esperado '%s')" % [ax, got2, EXPECT_SWITCH_AXIS[ax]])
	_ck(Controls.default_btn("pk_ok", JOY_BUTTON_A) == JOY_BUTTON_B, "confirmar (pk_ok) troca A<->B no Switch")
	_ck(Controls.stick_label() == "L Stick", "stick_label do Switch")
	_ck(Controls.button_glyphs() == Controls.SWITCH_BUTTON_GLYPHS, "button_glyphs() devolve a tabela do Switch")
	Controls.sim_switch = false
	print("[GLIFOS] RESULTADO %s (%d falhas)" % ["PASSOU" if fails == 0 else "FALHOU", fails])
	get_tree().quit(0 if fails == 0 else 1)
