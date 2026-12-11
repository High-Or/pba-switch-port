extends Node
## Harness de medicao (copia de medicao; nao entra em .pck de entrega).
## Ativo com --loaddraws [--frames=N]. Cria um PkLoading, chama begin() e conta, por N quadros (padrao 300),
## quantas vezes a bola e o painel emitem "draw". Saida: [LOADDRAWS] frames ball_draws panel_draws node.

var _ld: Control
var _ball_draws: = 0
var _panel_draws: = 0
var _n: = 0
var _frames: = 300


func _ready() -> void :
	if not "--loaddraws" in OS.get_cmdline_user_args():
		set_process(false)
		return
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--frames="):
			_frames = int(a.get_slice("=", 1))
	_run.call_deferred()


func _run() -> void :
	var layer: = CanvasLayer.new()
	get_tree().root.add_child(layer)
	_ld = preload("res://scripts/ui/kit/pk_loading.gd").new()
	layer.add_child(_ld)
	_ld.draw.connect( func() -> void : _panel_draws += 1)
	var ball: CanvasItem = _ld.get("_ball_node")
	if ball != null:
		ball.draw.connect( func() -> void : _ball_draws += 1)
	_ld.begin()
	set_process(true)


func _process(_d: float) -> void :
	if _ld == null:
		return
	_n += 1
	if _n == _frames:
		var ball: CanvasItem = _ld.get("_ball_node")
		print("[LOADDRAWS] frames=%d ball_draws=%d panel_draws=%d node=%s visible=%s" % [_n, _ball_draws, _panel_draws, ball.get_class() if ball != null else "none", _ld.visible])
		get_tree().quit()
