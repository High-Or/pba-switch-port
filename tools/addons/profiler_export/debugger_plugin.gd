@tool
extends EditorDebuggerPlugin
# Captura os dados de profiler de sessoes remotas e grava em work/profiler-<hora>/ (ver recorder.gd).
#
# Por que o sinal debug_data e nao so _capture: no 4.7.2 o ScriptEditorDebugger entrega ao plugin (_has_capture/_capture)
# apenas mensagens que NAO tem handler embutido. performance:profile_frame, servers:profile_frame, servers:function_signature,
# visual:profile_frame, visual:hardware_info, scene:scene_tree ja tem handler, entao nunca chegam a _capture. Mas
# _parse_message emite debug_data(msg, data) para TODA mensagem antes de despachar. O no ScriptEditorDebugger nao e exposto ao
# GDScript como classe, mas e achado na arvore do editor (get_class() == "ScriptEditorDebugger") e o sinal conecta por nome.
#
# Ajustes (variavel de ambiente ou Project Settings do projeto aberto no editor):
#   PROFILER_EXPORT_DIR         diretorio-base (padrao: pasta pai do projeto, ex.: work/)
#   PROFILER_EXPORT_MAX_FUNCS   funcoes de script por quadro, 16..512 (padrao 256)
#   PROFILER_EXPORT_NATIVE      1 = incluir chamadas nativas no profiler de scripts (padrao 0)
#   PROFILER_EXPORT_SCENE_S     intervalo em s para pedir a arvore remota (padrao 0 = desligado)
#   PROFILER_EXPORT_OFF         1 = nao ligar os profilers sozinho (so grava o que o editor ligar)
#   PROFILER_EXPORT_ENABLE      lista dos profilers a ligar (padrao "servers,visual"; "" ou "none" liga so os monitores)

const Recorder := preload("recorder.gd")

var _recs := {}          # session_id -> Recorder
var _hooked := {}        # instance_id do ScriptEditorDebugger -> indice
var _scene_next := 0.0

func _has_capture(prefix: String) -> bool:
	# So mensagens sem handler embutido chegam aqui (contadas em messages.csv).
	return prefix in ["servers", "performance", "visual", "scene", "profiler"]

func _capture(message: String, data: Array, session_id: int) -> bool:
	_rec_for(session_id).count_message("capture:" + message, data)
	return true

func _setup_session(session_id: int) -> void:
	var s := get_session(session_id)
	if s == null:
		return
	s.started.connect(_on_started.bind(session_id))
	s.stopped.connect(_on_stopped.bind(session_id))
	_hook_debugger_nodes()
	if s.is_active():
		_on_started(session_id)

func _hook_debugger_nodes() -> void:
	var found: Array[Node] = []
	_find_by_class(EditorInterface.get_base_control(), "ScriptEditorDebugger", found)
	for i in found.size():
		var n := found[i]
		if _hooked.has(n.get_instance_id()):
			continue
		if not n.has_signal("debug_data"):
			push_warning("profiler_export: ScriptEditorDebugger sem sinal debug_data")
			continue
		n.connect("debug_data", _on_debug_data.bind(i))
		_hooked[n.get_instance_id()] = i

func _find_by_class(n: Node, cls: String, out: Array[Node]) -> void:
	if n.get_class() == cls:
		out.append(n)
		return
	for c in n.get_children():
		_find_by_class(c, cls, out)

func _rec_for(sid: int):
	if not _recs.has(sid):
		_recs[sid] = Recorder.new(_base_dir(), _cfg_int("MAX_FUNCS", 256), _cfg_int("NATIVE", 0) == 1)
	return _recs[sid]

func _on_started(sid: int) -> void:
	# Um recorder por sessao: _on_stopped o fecha. started pode chegar depois dos primeiros dados; nao rotaciona aqui.
	var r = _rec_for(sid)
	_scene_next = 0.0
	if _cfg_int("OFF", 0) == 0:
		_enable_profilers(sid, r)

func _enable_profilers(sid: int, r) -> void:
	var s := get_session(sid)
	if s == null:
		return
	# profiler "servers" = servidores + script functions; "scripts" so existe no LocalDebugger (--debug local).
	var which := OS.get_environment("PROFILER_EXPORT_ENABLE")
	var list := (which if which != "" else "servers,visual").split(",")
	r.want_servers = "servers" in list
	if r.want_servers:
		s.toggle_profiler("servers", true, [r.max_funcs, r.native])
	if "visual" in list:
		s.toggle_profiler("visual", true)
	r.note_enable_sent()

func _on_stopped(sid: int) -> void:
	if _recs.has(sid):
		_recs[sid].finish()
		_recs.erase(sid)

func _on_debug_data(msg: String, data: Array, sid: int) -> void:
	var r = _rec_for(sid)
	var need_retry: bool = r.handle(msg, data)
	if need_retry and _cfg_int("OFF", 0) == 0:
		_enable_profilers(sid, r)

func tick() -> void:
	var now := Time.get_ticks_msec() / 1000.0
	for sid in _recs.keys():
		_recs[sid].flush()
		var iv := _cfg_int("SCENE_S", 0)
		if iv > 0 and now >= _scene_next:
			var s := get_session(sid)
			if s and s.is_active():
				s.send_message("scene:request_scene_tree")
	if _cfg_int("SCENE_S", 0) > 0 and now >= _scene_next:
		_scene_next = now + _cfg_int("SCENE_S", 0)

func shutdown() -> void:
	for sid in _recs.keys():
		_recs[sid].finish()
	_recs.clear()

func _cfg_int(key: String, def: int) -> int:
	var v := OS.get_environment("PROFILER_EXPORT_" + key)
	if v != "":
		return int(v)
	var ps := "profiler_export/" + key.to_lower()
	if ProjectSettings.has_setting(ps):
		return int(ProjectSettings.get_setting(ps))
	return def

func _base_dir() -> String:
	var d := OS.get_environment("PROFILER_EXPORT_DIR")
	if d != "":
		return d
	return ProjectSettings.globalize_path("res://").path_join("..").simplify_path()
