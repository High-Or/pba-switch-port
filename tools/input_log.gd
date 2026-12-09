extends Node
## Telemetria de input (v8). Ligada no Switch, com data/input_log ou com --input-log; data/no_input_log desliga.
## Desligada: set_process_input(false), custo zero. Ligada: por evento so um teste de taxa (token bucket);
## o calculo das actions so roda nas linhas realmente emitidas (<= MAX_LINES_PER_S).
## Linha por evento:  [DBG6] input type=button idx=0 godot=JOY_BUTTON_A val=1.00 sw=B act=pk_back,ui_cancel dev=pad ctl=pad scene=...
## Resumo por cena:   [DBG6] input_summary scene=... events=N seen=A(3),B(1) not_seen=X,Y,... extra=R Stick
## A tabela fisica segue docs/CHANGES.md: o Godot nomeia por posicao, o Switch por rotulo.

const MAX_LINES_PER_S: = 10.0
const BURST: = 5.0
const AXIS_ON: = 0.5
const AXIS_OFF: = 0.25

const GODOT_BTN: = ["A", "B", "X", "Y", "BACK", "GUIDE", "START", "LEFT_STICK", "RIGHT_STICK", "LEFT_SHOULDER",
	"RIGHT_SHOULDER", "DPAD_UP", "DPAD_DOWN", "DPAD_LEFT", "DPAD_RIGHT", "MISC1", "PADDLE1", "PADDLE2", "PADDLE3", "PADDLE4", "TOUCHPAD"]
const GODOT_AXIS: = ["LEFT_X", "LEFT_Y", "RIGHT_X", "RIGHT_Y", "TRIGGER_LEFT", "TRIGGER_RIGHT"]
## Indice do Godot -> botao fisico do Switch (mapeamento posicional, verificado no bavvtm).
const SWITCH_BTN: = {0: "B", 1: "A", 2: "Y", 3: "X", 4: "-", 6: "+", 7: "L3", 8: "R3", 9: "L", 10: "R",
	11: "D-up", 12: "D-down", 13: "D-left", 14: "D-right"}
const SWITCH_AXIS: = {0: "L Stick", 1: "L Stick", 2: "R Stick", 3: "R Stick", 4: "ZL", 5: "ZR"}
const REQUIRED: = ["A", "B", "X", "Y", "L", "R", "ZL", "ZR", "+", "-", "L3", "R3", "D-up", "D-down", "D-left", "D-right", "L Stick", "touch"]

var on: = false
var lines_emitted: = 0
var events_seen_total: = 0
var _tokens: = BURST
var _t_ms: = 0
var _dropped: = 0
var _seen: = {}
var _seen_all: = {}
var _events: = 0
var _axis_on: = {}
var _scene: = ""
var _summaries: Array = []
var _timer: Timer


func _ready() -> void :
	on = (OS.get_name() == "Switch" or FileAccess.file_exists("user://input_log") or "--input-log" in OS.get_cmdline_user_args()) \
		and not FileAccess.file_exists("user://no_input_log")
	set_process_input(on)
	if not on:
		return
	_t_ms = Time.get_ticks_msec()
	_scene = _cur_scene()
	_timer = Timer.new()
	_timer.wait_time = 1.0
	_timer.timeout.connect(_poll)
	add_child(_timer)
	_timer.start()
	DbgTick._log("[DBG6] input_log ligado max_linhas_s=%d" % int(MAX_LINES_PER_S))


func _input(e: InputEvent) -> void :
	var kind: = ""
	var idx: = 0
	var val: = 1.0
	var phys: = ""
	var dev: = ""
	if e is InputEventJoypadButton:
		if not e.pressed:
			return
		kind = "button"
		idx = e.button_index
		phys = String(SWITCH_BTN.get(idx, "?%d" % idx))
		dev = "pad"
	elif e is InputEventJoypadMotion:
		idx = e.axis
		val = e.axis_value
		var absv: = absf(val)
		if _axis_on.get(idx, false):
			if absv < AXIS_OFF:
				_axis_on[idx] = false
			return
		if absv < AXIS_ON:
			return
		_axis_on[idx] = true
		kind = "axis"
		phys = String(SWITCH_AXIS.get(idx, "?%d" % idx))
		dev = "pad"
	elif e is InputEventScreenTouch:
		if not e.pressed:
			return
		kind = "touch"
		idx = e.index
		phys = "touch"
		dev = "touch"
	elif e is InputEventKey:
		if not e.pressed or e.echo:
			return
		kind = "key"
		idx = e.physical_keycode if e.physical_keycode != 0 else e.keycode
		phys = "key"
		dev = "kb"
	else:
		return
	_events += 1
	events_seen_total += 1
	_seen[phys] = int(_seen.get(phys, 0)) + 1
	_seen_all[phys] = int(_seen_all.get(phys, 0)) + 1
	var now: = Time.get_ticks_msec()
	_tokens = minf(BURST, _tokens +(now - _t_ms) * (MAX_LINES_PER_S / 1000.0))
	_t_ms = now
	if _tokens < 1.0:
		_dropped += 1
		return
	_tokens -= 1.0
	_emit(kind, idx, val, phys, dev, e)


func _emit(kind: String, idx: int, val: float, phys: String, dev: String, e: InputEvent) -> void :
	var gname: = ""
	if kind == "button":
		gname = "JOY_BUTTON_" + (String(GODOT_BTN[idx]) if idx < GODOT_BTN.size() else str(idx))
	elif kind == "axis":
		gname = "JOY_AXIS_" + (String(GODOT_AXIS[idx]) if idx < GODOT_AXIS.size() else str(idx))
	elif kind == "touch":
		gname = "touch#%d" % idx
	else:
		gname = OS.get_keycode_string(idx)
	var acts: = PackedStringArray()
	for a in InputMap.get_actions():
		if InputMap.event_is_action(e, a):
			acts.append(a)
	var drop: = ""
	if _dropped > 0:
		drop = " dropped=%d" % _dropped
		_dropped = 0
	lines_emitted += 1
	DbgTick._log("[DBG6] input type=%s idx=%d godot=%s val=%.2f sw=%s act=%s dev=%s ctl=%s scene=%s%s" % [
		kind, idx, gname, val, phys, ",".join(acts) if not acts.is_empty() else "-", dev, Controls.device(), _scene.get_file(), drop])


func _cur_scene() -> String:
	var cs: = get_tree().current_scene
	var s: = cs.scene_file_path if cs != null else "(sem cena)"
	var b: = get_node_or_null("/root/Battle")
	if b != null and b.get("in_battle"):
		s += "+battle"
	return s


func _poll() -> void :
	var s: = _cur_scene()
	if s != _scene:
		flush_scene()
		_scene = s


## Fecha o resumo da cena atual: botoes vistos e nao vistos entre os 18 esperados.
func flush_scene() -> void :
	var seen: PackedStringArray = []
	var miss: PackedStringArray = []
	for r in REQUIRED:
		if _seen.has(r):
			seen.append("%s(%d)" % [r, _seen[r]])
		else:
			miss.append(r)
	var extra: PackedStringArray = []
	for k in _seen:
		if not REQUIRED.has(k):
			extra.append("%s(%d)" % [k, _seen[k]])
	var line: = "scene=%s events=%d seen=%s not_seen=%s extra=%s" % [_scene.get_file(), _events,
		",".join(seen) if not seen.is_empty() else "-", ",".join(miss) if not miss.is_empty() else "-",
		",".join(extra) if not extra.is_empty() else "-"]
	DbgTick._log("[DBG6] input_summary " + line)
	_summaries.append(line)
	if _summaries.size() > 12:
		_summaries.pop_front()
	_seen = {}
	_events = 0


## Linhas para data/summary_v6.txt (DbgV6 chama se existir).
func summary_lines() -> PackedStringArray:
	var out: PackedStringArray = []
	if not on:
		return out
	var miss: PackedStringArray = []
	for r in REQUIRED:
		if not _seen_all.has(r):
			miss.append(r)
	out.append("-- input (desde o boot; max %d linhas/s; resumo por cena nas ultimas 12 cenas)" % int(MAX_LINES_PER_S))
	out.append("  eventos=%d linhas=%d nunca_vistos=%s" % [events_seen_total, lines_emitted, ",".join(miss) if not miss.is_empty() else "-"])
	for s in _summaries:
		out.append("  " + s)
	return out


func _notification(what: int) -> void :
	if on and what == NOTIFICATION_WM_CLOSE_REQUEST:
		flush_scene()
