@tool
extends EditorPlugin
# Liga o EditorDebuggerPlugin e um Timer de 1 s (flush dos arquivos, polling opcional da arvore remota).

var _dbg: RefCounted
var _timer: Timer

func _enter_tree() -> void:
	_dbg = preload("debugger_plugin.gd").new()
	add_debugger_plugin(_dbg)
	_timer = Timer.new()
	_timer.wait_time = 1.0
	_timer.timeout.connect(_dbg.tick)
	add_child(_timer)
	_timer.start()

func _exit_tree() -> void:
	if _timer:
		_timer.queue_free()
		_timer = null
	if _dbg:
		remove_debugger_plugin(_dbg)
		_dbg.shutdown()
		_dbg = null
