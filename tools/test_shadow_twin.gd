extends SceneTree
## Teste do twin liberado: set_fade e a leitura do meta nao podem tocar um Object solto.
## Uso: godot --headless --path <projeto> --script tools/test_shadow_twin.gd

func _initialize() -> void :
	var TC: = load("res://scripts/world/tree_cards.gd")
	var mesh: = MeshInstance3D.new()
	var mat: = ShaderMaterial.new()
	mat.shader = TC.TRANSPARENT if "TRANSPARENT" in TC else Shader.new()
	mesh.material_override = mat
	root.add_child(mesh)
	var shadow: = MeshInstance3D.new()
	root.add_child(shadow)
	mesh.set_meta("shadow_twin", shadow)
	TC.set_fade(mesh, 0.5)
	print("TWIN vivo: visible=", shadow.visible)
	shadow.free()
	TC.set_fade(mesh, 0.0)
	print("TWIN liberado: has_meta=", mesh.has_meta("shadow_twin"))
	var ok: = not mesh.has_meta("shadow_twin")
	print("TWIN resultado=", "OK" if ok else "FALHA")
	quit(0 if ok else 1)
