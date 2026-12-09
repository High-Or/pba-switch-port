extends SceneTree
## Gera res://data/ground_holes_cache.json (buracos do chao calculados a partir de data/maps/*.json).
## Uso: godot --headless --path <projeto> -s /caminho/absoluto/tools/make_ground_holes.gd
## Roda de novo sempre que um mapa muda; sem cache valido o jogo cai na varredura fatiada.

func _init() -> void:
	var GH: GDScript = load("res://scripts/world/ground_holes.gd")
	var node: Node3D = GH.new()
	var t0 := Time.get_ticks_usec()
	var rects: Array = node._scan_maps()
	var ms := (Time.get_ticks_usec() - t0) / 1000.0
	var rows: Array = []
	for r: Rect2 in rects:
		rows.append([r.position.x, r.position.y, r.size.x, r.size.y])
	var doc := {"sig": GH.maps_sig(), "holes": rows}
	var f := FileAccess.open("res://data/ground_holes_cache.json", FileAccess.WRITE)
	f.store_string(JSON.stringify(doc))
	f.close()
	print("[GH] buracos=%d varredura=%.0f ms sig=%s" % [rects.size(), ms, doc["sig"]])
	node.free()
	quit()
