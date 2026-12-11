extends Node
## Harness de medicao (copia de medicao; nao entra em .pck de entrega).
## Ativo com --macbuddy. Abre o Overworld, cria dois companheiros de NPC (npc_companion.gd) com um treinador
## de teste parado: um a 5 m do jogador e outro a 30 m. Depois de 600 quadros de fisica imprime quantas
## simulacoes cada um recebeu e o tier final. Saida: [BUDDY] near_sims near_tier far_sims far_tier.

var _sims: = {}


func _ready() -> void :
	if not "--macbuddy" in OS.get_cmdline_user_args():
		set_process(false)
		return
	_run.call_deferred()


func _mk_trainer(at: Vector3, parent: Node) -> Node3D:
	var gs: = GDScript.new()
	gs.source_code = "extends Node3D\nvar talking: = false\nvar row: = 0\n"
	gs.reload()
	var t: = Node3D.new()
	t.set_script(gs)
	parent.add_child(t)
	t.global_position = at
	return t


func _mk_buddy(trainer: Node3D, parent: Node, nm: String) -> Node:
	var b = load("res://scenes/creature.tscn").instantiate()
	b.set_script(load("res://scripts/world/npc_companion.gd"))
	b.name = nm
	b.species = "Pidgey"
	b.level = 4
	b.trainer_owned = true
	b.is_wild = false
	b.move_speed = 1.6
	b.trainer = trainer
	b.position = trainer.position + Vector3(0.7, 0, 0.6)
	parent.add_child(b)
	return b


func _run() -> void :
	for i in 8:
		await get_tree().process_frame
	await Transitions.go_to("res://scenes/world/overworld.tscn", "start", true)
	for i in 300:
		await get_tree().process_frame
	var p: Node3D = Game.get_player()
	var parent: Node = p.get_parent()
	var near: = _mk_buddy(_mk_trainer(p.global_position + Vector3(5, 0, 0), parent), parent, "BuddyNear")
	var far: = _mk_buddy(_mk_trainer(p.global_position + Vector3(30, 0, 0), parent), parent, "BuddyFar")
	for i in 30:
		await get_tree().physics_frame
	var n0: = [_count(near), _count(far)]
	for i in 600:
		await get_tree().physics_frame
	var cm: Node = get_node("/root/Creatures")
	var tiers: Dictionary = cm.get("_tier")
	print("[BUDDY] near_sims=%d near_tier=%d far_sims=%d far_tier=%d buddy_ok=%s" % [
		_count(near) - n0[0], int(tiers.get(near.get_instance_id(), -1)),
		_count(far) - n0[1], int(tiers.get(far.get_instance_id(), -1)),
		far.has_method("buddy_lod_ok") and far.buddy_lod_ok()])
	get_tree().quit()


## Conta simulacoes pela meta _sim_n, que a copia de medicao incrementa em Creature.sim (ver docs/OPT-V14.md).
func _count(b: Node) -> int:
	return int(b.get_meta("_sim_n", 0))
