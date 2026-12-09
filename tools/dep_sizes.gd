extends SceneTree
## Medicao: fecho de dependencias e bytes em disco das cenas do preload. Uso:
## godot --headless --path <copia> --script res://scripts/dep_sizes.gd
const SCENES: = [
	"res://scenes/interiors/pallet_town_interiors.tscn",
	"res://scenes/interiors/pallet/Bedroom.tscn",
	"res://scenes/interiors/pallet/PlayerHouse.tscn",
	"res://scenes/world/overworld.tscn",
	"res://scenes/world/zones/pallet_town.tscn",
	"res://scenes/world/zones/route_1.tscn",
]
var _seen: = {}


func _imported_size(p: String) -> int:
	var imp: = p + ".import"
	var total: = 0
	if FileAccess.file_exists(imp):
		var cf: = ConfigFile.new()
		if cf.load(imp) == OK:
			var dest: = String(cf.get_value("remap", "path", ""))
			if dest != "" and FileAccess.file_exists(dest):
				total += FileAccess.open(dest, FileAccess.READ).get_length()
			for k in cf.get_section_keys("remap"):
				if k.begins_with("path.") :
					var d2: = String(cf.get_value("remap", k))
					if FileAccess.file_exists(d2):
						total += FileAccess.open(d2, FileAccess.READ).get_length()
		return total
	if FileAccess.file_exists(p):
		return FileAccess.open(p, FileAccess.READ).get_length()
	return 0


func _walk(p: String, acc: Dictionary) -> void :
	if _seen.has(p):
		return
	_seen[p] = true
	var sz: = _imported_size(p)
	var ext: = p.get_extension()
	acc["bytes"] += sz
	acc["n"] += 1
	acc["by_ext"][ext] = acc["by_ext"].get(ext, 0) + sz
	acc["by_ext_n"][ext] = acc["by_ext_n"].get(ext, 0) + 1
	if sz > 1500000:
		acc["big"].append("%s=%.1fMB" % [p.get_file(), sz / 1048576.0])
	if ext in ["tscn", "scn", "tres", "res", "gd", "gdc", "material", "glb", "gltf"]:
		for d in ResourceLoader.get_dependencies(p):
			var parts: = String(d).split("::")
			var dp: String = parts[2] if parts.size() >= 3 else parts[0]
			if dp.begins_with("uid://"):
				var id: = ResourceUID.text_to_id(dp)
				dp = ResourceUID.get_id_path(id) if ResourceUID.has_id(id) else dp
			if dp.begins_with("res://"):
				_walk(dp, acc)


func _init() -> void :
	for s in SCENES:
		_seen.clear()
		var acc: = {"bytes": 0, "n": 0, "by_ext": {}, "by_ext_n": {}, "big": []}
		_walk(s, acc)
		var parts: = []
		for e in acc["by_ext"]:
			parts.append("%s:%d/%.1fMB" % [e, acc["by_ext_n"][e], acc["by_ext"][e] / 1048576.0])
		print("[DEP] %s total=%.1fMB n=%d | %s | big=%s" % [s.get_file(), acc["bytes"] / 1048576.0, acc["n"], " ".join(parts), ",".join(acc["big"].slice(0, 8))])
	quit()
