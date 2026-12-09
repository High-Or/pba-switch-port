extends SceneTree
## Varredura H-C: carrega cada recurso da lista e imprime os que falham.
## Uso: godot --headless --main-pack <arquivo.pck> --script <este arquivo> -- <lista.txt>
## Cada linha da lista: "<R|V>\t<res://caminho>". Saida: "FAIL <tipo> <caminho>" e um resumo "SWEEP ...".


func _initialize() -> void :
	var args: = OS.get_cmdline_user_args()
	if args.is_empty():
		print("SWEEP erro: faltou a lista")
		quit(2)
		return
	var f: = FileAccess.open(args[0], FileAccess.READ)
	if f == null:
		print("SWEEP erro: nao abri a lista ", args[0])
		quit(2)
		return
	var total: = {}
	var failed: = {}
	var n: = 0
	var t0: = Time.get_ticks_msec()
	while not f.eof_reached():
		var line: = f.get_line().strip_edges()
		if line.is_empty():
			continue
		var parts: = line.split("\t")
		if parts.size() != 2:
			continue
		var kind: = parts[0]
		var path: = parts[1]
		var ext: = path.get_extension().to_lower()
		var key: = "%s:%s" % [kind, ext]
		total[key] = int(total.get(key, 0)) + 1
		var res: = ResourceLoader.load(path)
		var why: = ""
		if res == null:
			why = "null"
		elif res is GDScript and not (res as GDScript).can_instantiate():
			why = "script-sem-compilar"
		elif res is PackedScene and not (res as PackedScene).can_instantiate():
			why = "cena-sem-estado"
		if why != "":
			failed[key] = int(failed.get(key, 0)) + 1
			print("FAIL ", key, " ", path, " (", why, ")")
		n += 1
		if n % 2000 == 0:
			print("SWEEP progresso ", n, " t=", (Time.get_ticks_msec() - t0) / 1000.0, "s")
	var nf: = 0
	for k in failed:
		nf += int(failed[k])
	print("SWEEP total=", n, " falhas=", nf)
	print("SWEEP por tipo total=", total)
	print("SWEEP por tipo falhas=", failed)
	print("SWEEP tempo=", (Time.get_ticks_msec() - t0) / 1000.0, "s")
	quit(0 if nf == 0 else 1)
