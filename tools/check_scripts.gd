extends Node
## Carrega TODOS os .gd de res://scripts e confere se compilam (copia de medicao; autoload ativo com --checkscripts).
## Um script que falha em compilar devolve can_instantiate() falso (ou load nulo) e imprime SCRIPT ERROR.

var _bad: = 0
var _n: = 0


func _ready() -> void :
	if not "--checkscripts" in OS.get_cmdline_user_args():
		set_process(false)
		return
	_run.call_deferred()


func _walk(path: String, out: Array) -> void :
	var d: = DirAccess.open(path)
	if d == null:
		return
	for f in d.get_files():
		if f.ends_with(".gd"):
			out.append(path.path_join(f))
	for s in d.get_directories():
		_walk(path.path_join(s), out)


func _run() -> void :
	await get_tree().process_frame
	var files: Array = []
	_walk("res://scripts", files)
	files.sort()
	var live: Dictionary = {}
	for n in get_tree().root.get_children():
		var sc: Variant = n.get_script()
		if sc != null:
			live[(sc as Script).resource_path] = true
	for p in files:
		if live.has(p):
			continue
		var s: Variant = ResourceLoader.load(p, "", ResourceLoader.CACHE_MODE_IGNORE)
		_n += 1
		var ok: bool = s != null and s is GDScript and ((s as GDScript).can_instantiate() or (s as GDScript).is_abstract())
		if not ok:
			_bad += 1
			print("[CHK] FALHA ao compilar %s" % p)
	print("[CHK] scripts=%d falhas=%d" % [_n, _bad])
	get_tree().quit(0 if _bad == 0 else 1)
