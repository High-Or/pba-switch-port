"""v18 sobre a arvore v17b (work/port-v17b-mobile clonada em work/port-v18-mobile).

cut_keep_overworld (ligado por padrao no Switch; desligado por --no-cut=cut_keep_overworld ou data/no_cut_keep_overworld):
  Ao entrar num interior vindo do overworld, com a tela preta, o overworld sai da arvore sem ser liberado
  (process_mode desligado, invisivel). Fora da arvore ele deixa os grupos (jogador, streamer, camera, HUD), o mundo
  fisico e o audio. Antes disso saem os companheiros, os amigos e o evento de rota, que o jogo recria ao chegar.
  Na volta ao overworld com go_to (porta), o interior e descarregado como antes, o overworld volta para a raiz e
  vira a cena atual; criaturas e ouvintes de troca de controle que estavam registrados sao registrados de novo, e
  streamer.prepare(spawn) roda como sempre (zona ja carregada nao e reconstruida).
  O overworld guardado e liberado (caminho antigo) quando: alguma flag mudou dentro do interior (NPCs, paredes e
  itens leem flags so no _ready), a volta e por go_to_at (derrota, warp), ou o destino nao e interior nem overworld.
  Interior para interior mantem o overworld guardado. Com Game.cutscene ligado o overworld nao e guardado.
  Durante o remove_child, ground_holes ignora a limpeza de coberturas dos gramados (cada uma refazia a malha do
  chao) e static_mon nao libera o pet da jaula; snowfall passa a marcar o abafamento como desfeito ao sair.
Versao dbg_v6 = v18.
"""
import os
import sys

root = sys.argv[1]


def read(rel):
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        return f.read()


def write(rel, text):
    with open(os.path.join(root, rel), "w", encoding="utf-8") as f:
        f.write(text)


def sub(rel, old, new, count=1):
    text = read(rel)
    assert text.count(old) == count, "trecho nao unico ou ausente em %s: %r (%d)" % (rel, old[:70], text.count(old))
    write(rel, text.replace(old, new))


TR = "scripts/transitions.gd"
sub(TR,
    "var _transitioning: = false\n",
    "var _transitioning: = false\n"
    "## cut_keep_overworld: overworld fora da arvore enquanto o jogador esta num interior\n"
    "var _v18_kept: Node = null\n"
    "var _v18_mode: = Node.PROCESS_MODE_INHERIT\n"
    "var _v18_creatures: Array = []\n"
    "var _v18_listeners: Array = []\n"
    "var _v18_flags: = {}\n"
    "var _v18_links: Array = []\n"
    "## verdadeiro so durante o remove_child do overworld guardado\n"
    "var v18_holding: = false\n")

sub(TR,
    "\t\tif _fader.modulate.a >= 0.99:\n"
    "\t\t\tawait _unload_current()\n"
    "\t\tawait _change_scene(scene_path)\n",
    "\t\tvar v18_back: = _v18_can_restore(scene_path)\n"
    "\t\tif _fader.modulate.a >= 0.99:\n"
    "\t\t\tif _v18_should_keep(scene_path):\n"
    "\t\t\t\tawait _v18_keep(out_nodes)\n"
    "\t\t\telse:\n"
    "\t\t\t\tawait _unload_current()\n"
    "\t\tif v18_back:\n"
    "\t\t\t_v18_restore()\n"
    "\t\telse:\n"
    "\t\t\tif _v18_kept != null and not scene_path.begins_with(\"res://scenes/interiors/\"):\n"
    "\t\t\t\t_v18_drop(\"destino \" + scene_path.get_file())\n"
    "\t\t\tawait _change_scene(scene_path)\n")

sub(TR,
    "\tawait AsyncAssets.release_abandoned()\n"
    "\tfor _i in 2:\n"
    "\t\tawait get_tree().process_frame\n"
    "\tvar sprites: = PokemonSprites.trim(PokemonSprites.party_keys(Game.party))\n",
    "\tawait AsyncAssets.release_abandoned()\n"
    "\tfor _i in 2:\n"
    "\t\tawait get_tree().process_frame\n"
    "\tif _v18_kept != null:\n"
    "\t\t# o overworld guardado ainda usa os modelos e sprites em cache\n"
    "\t\treturn\n"
    "\tvar sprites: = PokemonSprites.trim(PokemonSprites.party_keys(Game.party))\n")

sub(TR,
    "func _change_scene(scene_path: String) -> void :\n",
    "## cut_keep_overworld: guarda o overworld so vindo dele para um interior, fora de cena de historia.\n"
    "func _v18_should_keep(scene_path: String) -> bool:\n"
    "\tvar cs: = get_tree().current_scene\n"
    "\treturn _v18_kept == null and cs != null and cs.scene_file_path == Game.WORLD_SCENE \\\n"
    "\t\tand scene_path.begins_with(\"res://scenes/interiors/\") and not Game.cutscene \\\n"
    "\t\tand Settings.cut(\"cut_keep_overworld\")\n"
    "\n"
    "\n"
    "## Volta pelo overworld guardado: go_to para o overworld (porta), sem ponto fixo e sem flag mudada.\n"
    "## Nos outros casos de volta ao overworld, o guardado e liberado e a cena e carregada de novo.\n"
    "func _v18_can_restore(scene_path: String) -> bool:\n"
    "\tif _v18_kept == null or scene_path != Game.WORLD_SCENE:\n"
    "\t\treturn false\n"
    "\tif not is_instance_valid(_v18_kept):\n"
    "\t\t_v18_kept = null\n"
    "\t\treturn false\n"
    "\tif pending_point.is_finite():\n"
    "\t\t_v18_drop(\"go_to_at\")\n"
    "\t\treturn false\n"
    "\tif Game.state.flags != _v18_flags:\n"
    "\t\t_v18_drop(\"flags\")\n"
    "\t\treturn false\n"
    "\treturn true\n"
    "\n"
    "\n"
    "func _v18_keep(out_nodes: Array) -> void :\n"
    "\tvar ow: = get_tree().current_scene\n"
    "\tvar t0: = Time.get_ticks_usec()\n"
    "\t# o jogo recria companheiros, amigos e evento de rota na chegada\n"
    "\tfor c in out_nodes:\n"
    "\t\tif is_instance_valid(c):\n"
    "\t\t\tc.queue_free()\n"
    "\tfor c in Game.state.friend_nodes:\n"
    "\t\tGame.shed_creature(c)\n"
    "\tif Game.rescue_event != null and is_instance_valid(Game.rescue_event):\n"
    "\t\tGame.rescue_event.queue_free()\n"
    "\t_v18_creatures = Creatures._all.filter( func(c): return is_instance_valid(c) and ow.is_ancestor_of(c))\n"
    "\t_v18_listeners = Controls._device_listeners.filter( func(cb: Callable):\n"
    "\t\tvar o: = cb.get_object()\n"
    "\t\treturn o is Node and is_instance_valid(o) and ow.is_ancestor_of(o))\n"
    "\t_v18_flags = Game.state.flags.duplicate(true)\n"
    "\t# sinais de autoloads (relogio, grupo, etc.) para nos do overworld ficam desligados enquanto ele esta guardado\n"
    "\t_v18_links = []\n"
    "\tfor a: Node in get_tree().root.get_children():\n"
    "\t\tif a == ow:\n"
    "\t\t\tcontinue\n"
    "\t\tfor sg: Dictionary in a.get_signal_list():\n"
    "\t\t\tfor con: Dictionary in a.get_signal_connection_list(sg.name):\n"
    "\t\t\t\tvar o: = (con.callable as Callable).get_object()\n"
    "\t\t\t\tif o is Node and is_instance_valid(o) and (o == ow or ow.is_ancestor_of(o)):\n"
    "\t\t\t\t\t_v18_links.append(con)\n"
    "\tfor con: Dictionary in _v18_links:\n"
    "\t\t(con.signal as Signal).disconnect(con.callable)\n"
    "\t_v18_mode = ow.process_mode\n"
    "\tow.process_mode = Node.PROCESS_MODE_DISABLED\n"
    "\tif ow is Node3D:\n"
    "\t\t(ow as Node3D).visible = false\n"
    "\tv18_holding = true\n"
    "\tow.get_parent().remove_child(ow)\n"
    "\tv18_holding = false\n"
    "\t_v18_kept = ow\n"
    "\tvar ms: = (Time.get_ticks_usec() - t0) / 1000.0\n"
    "\tawait AsyncAssets.release_abandoned()\n"
    "\tfor _i in 2:\n"
    "\t\tawait get_tree().process_frame\n"
    "\tprint(\"[DBG8] keep_overworld guardar ms=%.1f criaturas=%d ouvintes=%d sinais=%d nos_na_arvore=%d\" % [ms, _v18_creatures.size(),\n"
    "\t\t_v18_listeners.size(), _v18_links.size(), int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))])\n"
    "\n"
    "\n"
    "func _v18_restore() -> void :\n"
    "\tvar t0: = Time.get_ticks_usec()\n"
    "\tvar ow: = _v18_kept\n"
    "\t_v18_kept = null\n"
    "\tvar cs: = get_tree().current_scene\n"
    "\tif cs != null:\n"
    "\t\t# tela nao estava preta e _unload_current nao rodou\n"
    "\t\tcs.get_parent().remove_child(cs)\n"
    "\t\tcs.queue_free()\n"
    "\tget_tree().root.add_child(ow)\n"
    "\tget_tree().current_scene = ow\n"
    "\tow.process_mode = _v18_mode\n"
    "\tif ow is Node3D:\n"
    "\t\t(ow as Node3D).visible = true\n"
    "\tvar n_c: = 0\n"
    "\tfor c in _v18_creatures:\n"
    "\t\tif is_instance_valid(c) and c.is_inside_tree():\n"
    "\t\t\tCreatures.add(c)\n"
    "\t\t\tn_c += 1\n"
    "\tfor con: Dictionary in _v18_links:\n"
    "\t\tvar sg: Signal = con.signal\n"
    "\t\tvar cb: Callable = con.callable\n"
    "\t\tif cb.is_valid() and not sg.is_null() and not sg.is_connected(cb):\n"
    "\t\t\tsg.connect(cb, int(con.flags))\n"
    "\t_v18_links = []\n"
    "\t# reinscreve e chama os ouvintes de troca de controle: o HUD refaz local, dicas e grupo (a cura no Centro\n"
    "\t# muda o grupo enquanto o overworld esta guardado)\n"
    "\tfor cb: Callable in _v18_listeners:\n"
    "\t\tif cb.is_valid():\n"
    "\t\t\tControls.on_device_changed(cb)\n"
    "\t\t\tcb.call(Controls._device)\n"
    "\t_v18_creatures = []\n"
    "\t_v18_listeners = []\n"
    "\tvar cam: = ow.get_node_or_null(\"CameraRig/Camera3D\") as Camera3D\n"
    "\tif cam != null:\n"
    "\t\tcam.make_current()\n"
    "\tprint(\"[DBG8] keep_overworld reinserir ms=%.1f criaturas=%d nos=%d\" % [(Time.get_ticks_usec() - t0) / 1000.0, n_c,\n"
    "\t\tint(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))])\n"
    "\n"
    "\n"
    "## Libera o overworld guardado (fora da arvore: so a destruicao).\n"
    "func _v18_drop(reason: String) -> void :\n"
    "\tvar ow: = _v18_kept\n"
    "\t_v18_kept = null\n"
    "\t_v18_creatures = []\n"
    "\t_v18_listeners = []\n"
    "\t_v18_links = []\n"
    "\tif ow == null or not is_instance_valid(ow):\n"
    "\t\treturn\n"
    "\tvar t0: = Time.get_ticks_usec()\n"
    "\tow.free()\n"
    "\tprint(\"[DBG8] keep_overworld liberar motivo=%s ms=%.1f\" % [reason, (Time.get_ticks_usec() - t0) / 1000.0])\n"
    "\n"
    "\n"
    "func _change_scene(scene_path: String) -> void :\n")

sub(TR,
    "\t\tif _v17_early == \"\" and Settings.cut(\"cut_early_load\", false) and ResourceLoader.load_threaded_request(scene_path) == OK:\n",
    "\t\tif _v17_early == \"\" and not (_v18_kept != null and scene_path == Game.WORLD_SCENE) \\\n"
    "\t\t\t\tand Settings.cut(\"cut_early_load\", false) and ResourceLoader.load_threaded_request(scene_path) == OK:\n")

sub("scripts/world/props.gd",
    "\t\t\t\tif not is_instance_valid(arr[i]):\n"
    "\t\t\t\t\tarr.remove_at(i)\n"
    "\t\t\t\telse:\n"
    "\t\t\t\t\tout[arr[i]] = true\n",
    "\t\t\t\tif not is_instance_valid(arr[i]):\n"
    "\t\t\t\t\tarr.remove_at(i)\n"
    "\t\t\t\telif (arr[i] as Node).is_inside_tree():\n"
    "\t\t\t\t\t# fora da arvore: prop do overworld guardado (cut_keep_overworld); volta a contar na reinsercao\n"
    "\t\t\t\t\tout[arr[i]] = true\n")

sub("scripts/world/ground_holes.gd",
    "func set_cover(id: String, rects: Array) -> void :\n"
    "\tif rects.is_empty():\n",
    "func set_cover(id: String, rects: Array) -> void :\n"
    "\t# overworld saindo da arvore para ser guardado (cut_keep_overworld): as coberturas continuam valendo\n"
    "\tif rects.is_empty() and Transitions.v18_holding:\n"
    "\t\treturn\n"
    "\tif rects.is_empty():\n")

sub("scripts/world/static_mon.gd",
    "func _exit_tree() -> void :\n"
    "\tif caged and is_instance_valid(_pet):\n",
    "func _exit_tree() -> void :\n"
    "\tif caged and is_instance_valid(_pet) and not Transitions.v18_holding:\n")

sub("scripts/world/snowfall.gd",
    "\tif _amb_ducked and _amb_idx != -1:\n"
    "\t\tAudioServer.set_bus_volume_db(_amb_idx, _amb_base_db)\n",
    "\tif _amb_ducked and _amb_idx != -1:\n"
    "\t\tAudioServer.set_bus_volume_db(_amb_idx, _amb_base_db)\n"
    "\t\t_amb_ducked = false\n")

sub("scripts/settings.gd",
    "\tparts.append(\"cut_unload_reap=%s\" % cut(\"cut_unload_reap\", false))\n",
    "\tparts.append(\"cut_unload_reap=%s\" % cut(\"cut_unload_reap\", false))\n"
    "\tparts.append(\"cut_keep_overworld=%s\" % cut(\"cut_keep_overworld\"))\n")

sub("scripts/dbg_v6.gd", "const VERSION: = \"v17b\"", "const VERSION: = \"v18\"")

print("apply_v18: ok")
