extends SceneTree
## Teste (c): recurso ausente nao pode derrubar o processo.
## Uso: godot --headless --main-pack <arquivo.pck> --script <este arquivo>
## Chama Props.place com um modelo que nao existe e com o town_sign real (controle).


func _initialize() -> void :
	var props: = load("res://scripts/world/props.gd")
	var parent: = Node3D.new()
	root.add_child(parent)
	print("TEST inicio")
	var a = props.place(parent, "pallet_kit/__modelo_que_nao_existe__", Vector3(1, 2, 3))
	print("TEST ausente 1: retorno nulo=", a == null)
	var b = props.place(parent, "pallet_kit/__modelo_que_nao_existe__", Vector3.ZERO)
	print("TEST ausente 2 (nao pode ter nulo no cache): retorno nulo=", b == null)
	var c = props.place(parent, "pallet_kit/town_sign", Vector3.ZERO)
	print("TEST controle town_sign: retorno nulo=", c == null, " filhos de parent=", parent.get_child_count())
	if c != null:
		print("TEST controle town_sign: malhas=", props.meshes(c).size())
	print("TEST fim: processo seguiu vivo")
	quit(0)
