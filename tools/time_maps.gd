extends SceneTree
## Mede, por mapa, o custo de parse JSON e de Water.bodies (o trabalho de ground_holes._ready).
## Uso: godot --headless --path <projeto> -s res://tools/time_maps.gd (copiar para o projeto de medicao).

func _init() -> void:
	var Water = load("res://scripts/world/water.gd")
	var PathMask = load("res://scripts/world/terrain/path_mask.gd")
	var dir := DirAccess.open("res://data/maps")
	var tot_parse := 0.0
	var tot_rest := 0.0
	var worst := 0.0
	var rows := []
	for f in dir.get_files():
		if not f.ends_with(".json"):
			continue
		var t0 := Time.get_ticks_usec()
		var txt := FileAccess.get_file_as_string("res://data/maps/%s" % f)
		var t1 := Time.get_ticks_usec()
		var d: Variant = JSON.parse_string(txt)
		var t2 := Time.get_ticks_usec()
		var n := 0
		for body in Water.bodies((d as Dictionary).get("water", []), f.get_basename()):
			for rect: Rect2 in body.rects:
				PathMask.height_at(d, rect.get_center().x, rect.get_center().y)
			n += Water.body_holes(body).size()
		var t3 := Time.get_ticks_usec()
		rows.append([(t3 - t0) / 1000.0, f, (t1 - t0) / 1000.0, (t2 - t1) / 1000.0, (t3 - t2) / 1000.0, n])
		tot_parse += (t2 - t0) / 1000.0
		tot_rest += (t3 - t2) / 1000.0
	rows.sort_custom(func(a, b): return a[0] > b[0])
	for r in rows.slice(0, 8):
		print("[MAP] %-28s total=%.1f read=%.1f parse=%.1f bodies=%.1f holes=%d" % [r[1], r[0], r[2], r[3], r[4], r[5]])
	print("[MAP] soma read+parse=%.0f ms, bodies+holes=%.0f ms, arquivos=%d" % [tot_parse, tot_rest, rows.size()])
	quit()
