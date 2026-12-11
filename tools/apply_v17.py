"""v17 sobre a arvore v16 (work/port-v16-mobile clonada em work/port-v17-mobile).

Cortes (todos desligaveis por --no-cut=<chave> ou user://no_<chave>; ver docs/OPT-V17.md):
  1. prop_model: cut_room_props. _footprint_offset deixa de carregar o .glb com load() (que soltava o recurso
     ao sair da funcao e obrigava Props._scene a carregar de novo) e deixa de instanciar uma sonda na arvore.
     O .glb vem de Props._scene (cache forte, uma carga so). A caixa e calculada com as transformacoes locais
     das malhas do .glb, guardadas uma vez por caminho, na mesma ordem de multiplicacao que a arvore usa:
     o deslocamento sai identico bit a bit. Cena com no fora do padrao (no nao-Node3D no meio, top_level)
     volta para a sonda original.
  2. interior_rooms: cut_room_preload. Ao preparar a cena do comodo (tela de carregamento), le no SceneState
     os prop_model do comodo e carrega os .glb por thread (AsyncAssets), entrega ao cache de Props e grava as
     transformacoes do corte 1. A compilacao de pipelines da origem "mesh" acontece na carga da malha; em
     thread ela sai do quadro de entrada.
  3. transitions: cut_early_load (opt-in: --cut=cut_early_load ou data/cut_early_load). Pede a carga em thread da cena de destino antes de liberar a cena antiga:
     a carga corre durante a liberacao, e recursos comuns as duas cenas ficam no cache em vez de serem
     liberados e lidos de novo. No Mac a liberacao ficou mais lenta com a carga em paralelo (30 -> 43 ms) e o
     total caiu ~20 ms; por isso fica desligado por padrao.
  4. transitions: cut_unload_split. Liberacao da cena antiga em dois passos medidos (remove_child, free) no
     lugar de queue_free + um quadro; grava [DBG7] unload_split para separar saida da arvore e destruicao.
  5. world_builder: cut_dirt_cache. PathMask.dirt_paths (caminhos de terra) guardado por arquivo de zona com as
     entradas que ele le; a reconstrucao da mesma zona reaproveita a lista quando as entradas sao iguais.
  6. logs sempre ligados: [DBG7] ensure_room (ms por comodo), [DBG7] room_preload, [DBG7] go_to com o tempo e
     os contadores de compilacao de pipeline (canvas, mesh, surface, draw, specialization) por etapa.
  7. versao dbg_v6 = v17 e _log_cuts com as chaves novas.
"""
import os
import sys

root = sys.argv[1]


def read(rel):
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        return f.read()


def write(rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def sub(rel, old, new, count=1):
    text = read(rel)
    assert text.count(old) == count, "trecho nao unico ou ausente em %s: %r (%d)" % (rel, old[:70], text.count(old))
    write(rel, text.replace(old, new))


# ---------------------------------------------------------------- 1. prop_model: cut_room_props
PM = "scripts/interiors/prop_model.gd"
sub(PM,
    "func _footprint_offset(path: String) -> Vector3:\n"
    "\tvar scene: = load(path) as PackedScene\n",
    "func _footprint_offset(path: String) -> Vector3:\n"
    "\tif not Engine.is_editor_hint():\n"
    "\t\tvar st: = get_node_or_null(\"/root/Settings\")\n"
    "\t\tif st != null and st.cut(\"cut_room_props\"):\n"
    "\t\t\treturn _v17_offset(path)\n"
    "\tvar scene: = load(path) as PackedScene\n")
sub(PM,
    "func _register_fader() -> void :\n",
    "## cut_room_props: por caminho de .glb, [transformacoes locais do filho da raiz ate a malha, AABB da malha].\n"
    "## [null] marca cena que a conta nao cobre (no nao-Node3D no caminho, top_level); ela usa a sonda.\n"
    "static var _v17_chains: = {}\n"
    "\n\n"
    "static func v17_chain(path: String, scene: PackedScene) -> Array:\n"
    "\tif _v17_chains.has(path):\n"
    "\t\treturn _v17_chains[path]\n"
    "\tif scene == null:\n"
    "\t\treturn [null]\n"
    "\tvar top: Node = scene.instantiate()\n"
    "\tvar out: Array = []\n"
    "\tvar ok: = top is Node3D\n"
    "\tvar stack: Array = [[top, []]]\n"
    "\twhile ok and not stack.is_empty():\n"
    "\t\tvar e: Array = stack.pop_back()\n"
    "\t\tvar n: Node = e[0]\n"
    "\t\tvar chain: Array = e[1]\n"
    "\t\tif n is MeshInstance3D:\n"
    "\t\t\tout.append([chain, (n as MeshInstance3D).get_aabb()])\n"
    "\t\tfor c in n.get_children():\n"
    "\t\t\tif c is Node3D:\n"
    "\t\t\t\tif not (n is Node3D) or (c as Node3D).top_level:\n"
    "\t\t\t\t\tok = false\n"
    "\t\t\t\t\tbreak\n"
    "\t\t\t\tstack.append([c, chain + [(c as Node3D).transform]])\n"
    "\t\t\telse:\n"
    "\t\t\t\tstack.append([c, chain])\n"
    "\ttop.free()\n"
    "\tvar res: Array = out if ok else [null]\n"
    "\t_v17_chains[path] = res\n"
    "\treturn res\n"
    "\n\n"
    "## Mesmo resultado de _footprint_offset sem sonda: global da sonda = global deste no * local da sonda, e cada\n"
    "## malha = global do pai * local, na ordem em que Node3D compoe. A cena vem do cache de Props (uma carga so).\n"
    "func _v17_offset(path: String) -> Vector3:\n"
    "\tvar scene: = Props._scene(path)\n"
    "\tif scene == null:\n"
    "\t\treturn Vector3.ZERO\n"
    "\tvar chains: = v17_chain(path, scene)\n"
    "\tif chains.size() == 1 and chains[0] == null:\n"
    "\t\tvar probe: Node3D = scene.instantiate()\n"
    "\t\tadd_child(probe)\n"
    "\t\tprobe.transform = Transform3D.IDENTITY\n"
    "\t\tprobe.scale = Vector3.ONE * model_scale * model_stretch\n"
    "\t\tprobe.rotation_degrees.y = rot\n"
    "\t\tvar pb: = Props.bounds(probe)\n"
    "\t\tremove_child(probe)\n"
    "\t\tprobe.free()\n"
    "\t\treturn Vector3(pb.get_center().x, pb.position.y, pb.get_center().z) - global_position\n"
    "\tvar t: = Node3D.new()\n"
    "\tt.transform = Transform3D.IDENTITY\n"
    "\tt.scale = Vector3.ONE * model_scale * model_stretch\n"
    "\tt.rotation_degrees.y = rot\n"
    "\tvar g0: = global_transform * t.transform\n"
    "\tt.free()\n"
    "\tvar box: = AABB()\n"
    "\tvar first: = true\n"
    "\tfor e in chains:\n"
    "\t\tvar g: = g0\n"
    "\t\tfor x: Transform3D in e[0]:\n"
    "\t\t\tg = g * x\n"
    "\t\tvar b: AABB = g * (e[1] as AABB)\n"
    "\t\tbox = b if first else box.merge(b)\n"
    "\t\tfirst = false\n"
    "\treturn Vector3(box.get_center().x, box.position.y, box.get_center().z) - global_position\n"
    "\n\n"
    "func _register_fader() -> void :\n")

# ---------------------------------------------------------------- 2. interior_rooms: cut_room_preload + log
IR = "scripts/interiors/interior_rooms.gd"
sub(IR,
    "const AsyncAssets: = preload(\"res://scripts/async_assets.gd\")\n",
    "const AsyncAssets: = preload(\"res://scripts/async_assets.gd\")\n"
    "const V17PropModel: = preload(\"res://scripts/interiors/prop_model.gd\")\n"
    "const V17Props: = preload(\"res://scripts/world/props.gd\")\n")
sub(IR,
    "\t\t\t\tif packed != null:\n"
    "\t\t\t\t\tvar tree: = Engine.get_main_loop() as SceneTree\n",
    "\t\t\t\tif packed != null:\n"
    "\t\t\t\t\tif Settings.cut(\"cut_room_preload\"):\n"
    "\t\t\t\t\t\tawait _v17_preload_props(packed)\n"
    "\t\t\t\t\tvar tree: = Engine.get_main_loop() as SceneTree\n")
sub(IR,
    "func prepare_arrival_async(spawn: = \"\", point: = Vector3.INF) -> void :\n",
    "## cut_room_preload: os .glb dos prop_model do comodo vem por thread durante a preparacao (tela de\n"
    "## carregamento). Ficam no cache de Props, e as transformacoes das malhas ficam prontas para cut_room_props.\n"
    "static func _v17_preload_props(packed: PackedScene) -> void :\n"
    "\tvar t0: = Time.get_ticks_msec()\n"
    "\tvar st: = packed.get_state()\n"
    "\tvar paths: = {}\n"
    "\tfor i in st.get_node_count():\n"
    "\t\tvar pm: Script = null\n"
    "\t\tvar props: = {}\n"
    "\t\tfor j in st.get_node_property_count(i):\n"
    "\t\t\tvar pn: = String(st.get_node_property_name(i, j))\n"
    "\t\t\tvar pv = st.get_node_property_value(i, j)\n"
    "\t\t\tif pn == \"script\" and pv is Script and (pv as Script).resource_path == \"res://scripts/interiors/prop_model.gd\":\n"
    "\t\t\t\tpm = pv\n"
    "\t\t\telif pn == \"base\" or pn == \"model\":\n"
    "\t\t\t\tprops[pn] = String(pv)\n"
    "\t\tif pm == null:\n"
    "\t\t\tcontinue\n"
    "\t\tvar base: = String(props.get(\"base\", pm.get_property_default_value(\"base\")))\n"
    "\t\tvar model: = String(props.get(\"model\", pm.get_property_default_value(\"model\")))\n"
    "\t\tif model != \"\":\n"
    "\t\t\tpaths[base + model + \".glb\"] = true\n"
    "\tvar n: = 0\n"
    "\tfor p: String in paths:\n"
    "\t\tif not ResourceLoader.exists(p):\n"
    "\t\t\tcontinue\n"
    "\t\tvar res: = await AsyncAssets.resource(p)\n"
    "\t\tif res is PackedScene:\n"
    "\t\t\tV17Props.adopt({p: res})\n"
    "\t\t\tif Settings.cut(\"cut_room_props\"):\n"
    "\t\t\t\tV17PropModel.v17_chain(p, res)\n"
    "\t\t\tn += 1\n"
    "\tprint(\"[DBG7] room_preload cena=%s modelos=%d ms=%d\" % [packed.resource_path.get_file(), n, Time.get_ticks_msec() - t0])\n"
    "\n\n"
    "func prepare_arrival_async(spawn: = \"\", point: = Vector3.INF) -> void :\n")
sub(IR,
    "\tlive = scene.instantiate()\n"
    "\tadd_child(live)\n"
    "\tbuilt[room_name] = live\n",
    "\tvar v17_t: = Time.get_ticks_usec()\n"
    "\tlive = scene.instantiate()\n"
    "\tadd_child(live)\n"
    "\tbuilt[room_name] = live\n"
    "\tprint(\"[DBG7] ensure_room %s ms=%.1f\" % [room_name, (Time.get_ticks_usec() - v17_t) / 1000.0])\n")

# ---------------------------------------------------------------- 3/4/6. transitions
TR = "scripts/transitions.gd"
sub(TR,
    "var _transitioning: = false\n",
    "var _transitioning: = false\n"
    "## cut_early_load: caminho cuja carga em thread ja foi pedida antes da liberacao da cena antiga.\n"
    "var _v17_early: = \"\"\n"
    "\n\n"
    "static func _v17_pipes() -> PackedInt32Array:\n"
    "\treturn PackedInt32Array([int(Performance.get_monitor(Performance.PIPELINE_COMPILATIONS_CANVAS)), \n"
    "\t\tint(Performance.get_monitor(Performance.PIPELINE_COMPILATIONS_MESH)), \n"
    "\t\tint(Performance.get_monitor(Performance.PIPELINE_COMPILATIONS_SURFACE)), \n"
    "\t\tint(Performance.get_monitor(Performance.PIPELINE_COMPILATIONS_DRAW)), \n"
    "\t\tint(Performance.get_monitor(Performance.PIPELINE_COMPILATIONS_SPECIALIZATION))])\n"
    "\n\n"
    "static func _v17_delta(a: PackedInt32Array, b: PackedInt32Array) -> String:\n"
    "\treturn \"canvas+%d mesh+%d surface+%d draw+%d spec+%d\" % [b[0] - a[0], b[1] - a[1], b[2] - a[2], b[3] - a[3], b[4] - a[4]]\n")
sub(TR,
    "\tvar _p1_all: = Time.get_ticks_usec()\n",
    "\tvar _p1_all: = Time.get_ticks_usec()\n"
    "\tvar v17_p0: = _v17_pipes()\n"
    "\tvar v17_p1: = v17_p0\n"
    "\tvar v17_scene_ms: = 0\n")
sub(TR,
    "\t\tvar _p1_load: = Time.get_ticks_usec()\n"
    "\t\tif _fader.modulate.a >= 0.99:\n"
    "\t\t\tawait _unload_current()\n",
    "\t\tvar _p1_load: = Time.get_ticks_usec()\n"
    "\t\tif _v17_early == \"\" and Settings.cut(\"cut_early_load\", false) and ResourceLoader.load_threaded_request(scene_path) == OK:\n"
    "\t\t\t_v17_early = scene_path\n"
    "\t\tif _fader.modulate.a >= 0.99:\n"
    "\t\t\tawait _unload_current()\n")
sub(TR,
    "\t\tP1Prof.span(\"go_to %s scene-in-tree\" % _p1_tag, Time.get_ticks_usec() - _p1_load)\n",
    "\t\tP1Prof.span(\"go_to %s scene-in-tree\" % _p1_tag, Time.get_ticks_usec() - _p1_load)\n"
    "\t\tv17_p1 = _v17_pipes()\n"
    "\t\tv17_scene_ms = int((Time.get_ticks_usec() - _p1_load) / 1000)\n")
sub(TR,
    "\tP1Prof.span(\"go_to %s TOTAL (fades included)\" % _p1_tag, Time.get_ticks_usec() - _p1_all)\n",
    "\tP1Prof.span(\"go_to %s TOTAL (fades included)\" % _p1_tag, Time.get_ticks_usec() - _p1_all)\n"
    "\tprint(\"[DBG7] go_to %s total_ms=%d cena_ms=%d pipelines_ate_cena: %s | pipelines_total: %s\" % [_p1_tag, \n"
    "\t\t(Time.get_ticks_usec() - _p1_all) / 1000, v17_scene_ms, _v17_delta(v17_p0, v17_p1), _v17_delta(v17_p0, _v17_pipes())])\n")
sub(TR,
    "\t\tif is_instance_valid(old):\n"
    "\t\t\told.queue_free()\n"
    "\t\twhile is_instance_valid(old):\n",
    "\t\tif is_instance_valid(old) and not reap and Settings.cut(\"cut_unload_split\"):\n"
    "\t\t\t# cut_unload_split: saida da arvore e destruicao medidas em separado (mesma ordem de notificacoes).\n"
    "\t\t\tvar s_a: = Time.get_ticks_usec()\n"
    "\t\t\tvar s_par: = old.get_parent()\n"
    "\t\t\tif s_par != null:\n"
    "\t\t\t\ts_par.remove_child(old)\n"
    "\t\t\tvar s_b: = Time.get_ticks_usec()\n"
    "\t\t\told.free()\n"
    "\t\t\tprint(\"[DBG7] unload_split remove_ms=%.1f free_ms=%.1f\" % [(s_b - s_a) / 1000.0, (Time.get_ticks_usec() - s_b) / 1000.0])\n"
    "\t\tif is_instance_valid(old):\n"
    "\t\t\told.queue_free()\n"
    "\t\twhile is_instance_valid(old):\n")
sub(TR,
    "func _change_scene(scene_path: String) -> void :\n"
    "\tif ResourceLoader.load_threaded_request(scene_path) != OK:\n",
    "func _change_scene(scene_path: String) -> void :\n"
    "\tvar early: = _v17_early == scene_path\n"
    "\t_v17_early = \"\"\n"
    "\tif not early and ResourceLoader.load_threaded_request(scene_path) != OK:\n")

# ---------------------------------------------------------------- 5. world_builder: cut_dirt_cache
WB = "scripts/world/world_builder.gd"
sub(WB,
    "func _paths() -> void :\n"
    "\t_lawn()\n"
    "\tvar dirt: Array = PathMask.dirt_paths(data)\n",
    "## cut_dirt_cache: dirt_paths depende so de paths, paving, bridges e look.street_paving. Guarda as entradas e o\n"
    "## resultado por arquivo de zona; a reconstrucao da zona reaproveita se as entradas forem iguais (comparacao profunda).\n"
    "static var _v17_dirt: = {}\n"
    "\n\n"
    "func _v17_dirt_paths() -> Array:\n"
    "\tif not Settings.cut(\"cut_dirt_cache\"):\n"
    "\t\treturn PathMask.dirt_paths(data)\n"
    "\tvar inputs: = [data.get(\"paths\", []), data.get(\"paving\", []), data.get(\"bridges\", []), \n"
    "\t\tstr(data.get(\"look\", {}).get(\"street_paving\", \"\"))]\n"
    "\tvar hit: Array = _v17_dirt.get(map_file, [])\n"
    "\tif not hit.is_empty() and hit[0] == inputs:\n"
    "\t\treturn (hit[1] as Array).duplicate(true)\n"
    "\tvar out: = PathMask.dirt_paths(data)\n"
    "\t_v17_dirt[map_file] = [inputs.duplicate(true), out.duplicate(true)]\n"
    "\treturn out\n"
    "\n\n"
    "func _paths() -> void :\n"
    "\t_lawn()\n"
    "\tvar dirt: Array = _v17_dirt_paths()\n")

# ---------------------------------------------------------------- 7. versao e _log_cuts
DV = "scripts/dbg_v6.gd"
sub(DV, "const VERSION: = \"v16\"", "const VERSION: = \"v17\"")
ST = "scripts/settings.gd"
sub(ST,
    "\tfor k in [\"cut_fade_lite\", \"cut_move_btn_dirty\", \"cut_focus_lite\", \"cut_companion_preload\"]:\n"
    "\t\tparts.append(\"%s=%s\" % [k, cut(k)])\n",
    "\tfor k in [\"cut_fade_lite\", \"cut_move_btn_dirty\", \"cut_focus_lite\", \"cut_companion_preload\"]:\n"
    "\t\tparts.append(\"%s=%s\" % [k, cut(k)])\n"
    "\tfor k in [\"cut_room_props\", \"cut_room_preload\", \"cut_unload_split\", \"cut_dirt_cache\"]:\n"
    "\t\tparts.append(\"%s=%s\" % [k, cut(k)])\n"
    "\tparts.append(\"cut_early_load=%s\" % cut(\"cut_early_load\", false))\n")

print("apply_v17: ok")
