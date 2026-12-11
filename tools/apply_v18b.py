"""v18b sobre a arvore v18 (work/port-v18-mobile clonada em work/port-v18b-mobile).

cut_keep_room_mats (ligado por padrao no Switch; desligado por --no-cut=cut_keep_room_mats ou
data/no_cut_keep_room_mats): antes de liberar um interior, os materiais das malhas, particulas e itens de tela dele
(com next_pass) sao guardados por caminho de cena, no maximo 4 interiores. Assim o shader de cada material nao morre com
o interior. A liberacao de um shader espera as compilacoes de pipeline dele que ainda estao na fila
(PipelineHashMapRD::clear_pipelines), e no Switch a primeira saida do Centro de Viridian ficou 13,5 s nesse free().
Como efeito, a volta ao mesmo interior nao recompila pipelines.

dbg8_free (desligado por padrao; --cut=dbg8_free ou data/dbg8_free): descarga instrumentada da cena. Guarda
referencias fracas aos recursos usados (propriedades gravadas e variaveis de script, ate 3 niveis, materiais das
superficies), libera por partes (netos, filhos, raiz) com o tempo de cada uma e imprime [DBG8] free_*: recursos que
morreram por tipo, partes mais lentas e compilacoes de pipeline pedidas desde o fim da chegada. Sem ele, a descarga
de interior imprime so [DBG8] free_pipelines (contadores, custo desprezivel).
Versao dbg_v6 = v18b.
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
    "var v18_holding: = false\n",
    "var v18_holding: = false\n"
    "## dbg8_free: contadores de compilacao de pipeline no fim da chegada na cena atual\n"
    "var _v18b_pipes_arrive: = PackedInt32Array()\n")

# contadores de pipeline no fim de cada go_to
sub(TR,
    "\t\t(Time.get_ticks_usec() - _p1_all) / 1000, v17_scene_ms, _v17_delta(v17_p0, v17_p1), _v17_delta(v17_p0, _v17_pipes())])\n",
    "\t\t(Time.get_ticks_usec() - _p1_all) / 1000, v17_scene_ms, _v17_delta(v17_p0, v17_p1), _v17_delta(v17_p0, _v17_pipes())])\n"
    "\t_v18b_pipes_arrive = _v17_pipes()\n")

# liberacao instrumentada
sub(TR,
    "\t\t\tvar s_b: = Time.get_ticks_usec()\n"
    "\t\t\told.free()\n",
    "\t\t\tvar s_b: = Time.get_ticks_usec()\n"
    "\t\t\tif Settings.cut(\"dbg8_free\", false):\n"
    "\t\t\t\t_v18b_free_traced(old)\n"
    "\t\t\telse:\n"
    "\t\t\t\tif v18b_path.begins_with(\"res://scenes/interiors/\") and _v18b_pipes_arrive.size() == 5:\n"
    "\t\t\t\t\tprint(\"[DBG8] free_pipelines desde_chegada: %s materiais_guardados=%d\" % [_v17_delta(_v18b_pipes_arrive, _v17_pipes()), v18b_mats.size()])\n"
    "\t\t\t\told.free()\n")

sub(TR,
    "## cut_keep_overworld: guarda o overworld so vindo dele para um interior, fora de cena de historia.\n",
    "## dbg8_free: guarda referencias fracas aos recursos usados por o (propriedades gravadas e variaveis de script).\n"
    "static func _v18b_collect(o: Object, seen: Dictionary, depth: int) -> void :\n"
    "\tfor pr: Dictionary in o.get_property_list():\n"
    "\t\tif int(pr.type) != TYPE_OBJECT or (int(pr.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_SCRIPT_VARIABLE)) == 0:\n"
    "\t\t\tcontinue\n"
    "\t\tvar v = o.get(pr.name)\n"
    "\t\tif v is Resource and not (v is Script) and not (v is PackedScene):\n"
    "\t\t\t_v18b_add(v, seen, depth)\n"
    "\tif o is Mesh:\n"
    "\t\tfor i in (o as Mesh).get_surface_count():\n"
    "\t\t\tvar m: = (o as Mesh).surface_get_material(i)\n"
    "\t\t\tif m != null:\n"
    "\t\t\t\t_v18b_add(m, seen, depth)\n"
    "\n"
    "\n"
    "static func _v18b_add(r: Resource, seen: Dictionary, depth: int) -> void :\n"
    "\tvar id: = r.get_instance_id()\n"
    "\tif seen.has(id):\n"
    "\t\treturn\n"
    "\tvar tag: = r.resource_path.get_file() if r.resource_path != \"\" else r.resource_name\n"
    "\tif r is ShaderMaterial and (r as ShaderMaterial).shader != null:\n"
    "\t\tvar sp: = (r as ShaderMaterial).shader.resource_path\n"
    "\t\ttag += \"<\" + (sp.get_file() if sp != \"\" else \"codigo\") + \">\"\n"
    "\tseen[id] = [weakref(r), r.get_class(), tag]\n"
    "\tif depth < 3:\n"
    "\t\t_v18b_collect(r, seen, depth + 1)\n"
    "\n"
    "\n"
    "## dbg8_free: free() por partes (netos, filhos, raiz) com tempo e recursos que morreram por tipo.\n"
    "func _v18b_free_traced(old: Node) -> void :\n"
    "\tvar t0: = Time.get_ticks_usec()\n"
    "\tvar pipes: = _v17_pipes()\n"
    "\tvar seen: = {}\n"
    "\t_v18b_collect(old, seen, 0)\n"
    "\tfor n: Node in old.find_children(\"*\", \"\", true, false):\n"
    "\t\t_v18b_collect(n, seen, 0)\n"
    "\tvar res0: = int(Performance.get_monitor(Performance.OBJECT_RESOURCE_COUNT))\n"
    "\tvar walk_ms: = (Time.get_ticks_usec() - t0) / 1000.0\n"
    "\tvar parts: Array = []\n"
    "\tvar t1: = Time.get_ticks_usec()\n"
    "\tfor c: Node in old.get_children():\n"
    "\t\tfor g: Node in c.get_children():\n"
    "\t\t\tvar gn: = String(c.name) + \"/\" + String(g.name) + \":\" + g.get_class()\n"
    "\t\t\tvar gc: = g.find_children(\"*\", \"\", true, false).size() + 1\n"
    "\t\t\tvar a: = Time.get_ticks_usec()\n"
    "\t\t\tg.free()\n"
    "\t\t\tparts.append([(Time.get_ticks_usec() - a) / 1000.0, gn, gc])\n"
    "\t\tvar cn: = String(c.name) + \":\" + c.get_class()\n"
    "\t\tvar b: = Time.get_ticks_usec()\n"
    "\t\tc.free()\n"
    "\t\tparts.append([(Time.get_ticks_usec() - b) / 1000.0, cn, 1])\n"
    "\tvar r0: = Time.get_ticks_usec()\n"
    "\told.free()\n"
    "\tvar root_ms: = (Time.get_ticks_usec() - r0) / 1000.0\n"
    "\tvar free_ms: = (Time.get_ticks_usec() - t1) / 1000.0\n"
    "\tvar dead: = {}\n"
    "\tvar names: PackedStringArray = []\n"
    "\tvar n_dead: = 0\n"
    "\tfor id in seen:\n"
    "\t\tvar e: Array = seen[id]\n"
    "\t\tif (e[0] as WeakRef).get_ref() == null:\n"
    "\t\t\tn_dead += 1\n"
    "\t\t\tdead[e[1]] = int(dead.get(e[1], 0)) + 1\n"
    "\t\t\tif names.size() < 24 and (String(e[1]).contains(\"Material\") or String(e[1]).contains(\"Shader\") \\\n"
    "\t\t\t\t\tor String(e[1]) in [\"Environment\", \"Sky\", \"ArrayMesh\", \"ImageTexture\", \"CompressedTexture2D\"]):\n"
    "\t\t\t\tnames.append(\"%s:%s\" % [e[1], e[2]])\n"
    "\tparts.sort_custom( func(x, y): return x[0] > y[0])\n"
    "\tvar slow: PackedStringArray = []\n"
    "\tfor i in mini(10, parts.size()):\n"
    "\t\tslow.append(\"%s(%d nos)=%.1f\" % [parts[i][1], parts[i][2], parts[i][0]])\n"
    "\tprint(\"[DBG8] free_detalhe coleta_ms=%.1f free_ms=%.1f raiz_ms=%.1f partes=%d recursos_vistos=%d mortos=%d recursos_monitor=%d->%d\" % [\n"
    "\t\twalk_ms, free_ms, root_ms, parts.size(), seen.size(), n_dead, res0, int(Performance.get_monitor(Performance.OBJECT_RESOURCE_COUNT))])\n"
    "\tprint(\"[DBG8] free_mortos_por_tipo %s\" % [dead])\n"
    "\tprint(\"[DBG8] free_mortos %s\" % [\", \".join(names)])\n"
    "\tprint(\"[DBG8] free_lentos %s\" % [\", \".join(slow)])\n"
    "\tprint(\"[DBG8] free_pipelines desde_chegada: %s | durante_free: %s\" % [\n"
    "\t\t_v17_delta(_v18b_pipes_arrive, pipes) if _v18b_pipes_arrive.size() == 5 else \"?\", _v17_delta(pipes, _v17_pipes())])\n"
    "\n"
    "\n"
    "## cut_keep_overworld: guarda o overworld so vindo dele para um interior, fora de cena de historia.\n")

# cut_keep_room_mats: materiais do interior descarregado ficam guardados (por cena, ate 4 interiores)
sub(TR,
    "var _v18b_pipes_arrive: = PackedInt32Array()\n",
    "var _v18b_pipes_arrive: = PackedInt32Array()\n"
    "## cut_keep_room_mats: caminho do interior -> materiais da ultima instancia descarregada (ordem = uso)\n"
    "var _v18b_room_mats: = {}\n")

sub(TR,
    "\t\tvar reap: = Settings.cut(\"cut_unload_reap\", false)\n",
    "\t\tvar reap: = Settings.cut(\"cut_unload_reap\", false)\n"
    "\t\tvar v18b_path: = old.scene_file_path\n"
    "\t\tvar v18b_mats: Array = []\n"
    "\t\tif v18b_path.begins_with(\"res://scenes/interiors/\") and Settings.cut(\"cut_keep_room_mats\"):\n"
    "\t\t\tv18b_mats = _v18b_collect_mats(old)\n")

sub(TR,
    "\t\t\tu_n0, int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)), u_o0, int(Performance.get_monitor(Performance.OBJECT_COUNT)), reap])\n",
    "\t\t\tu_n0, int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)), u_o0, int(Performance.get_monitor(Performance.OBJECT_COUNT)), reap])\n"
    "\t\tif not v18b_mats.is_empty():\n"
    "\t\t\t_v18b_keep_mats(v18b_path, v18b_mats)\n")

sub(TR,
    "## dbg8_free: guarda referencias fracas aos recursos usados por o (propriedades gravadas e variaveis de script).\n",
    "## cut_keep_room_mats: materiais usados pelas malhas e itens de tela da cena (com next_pass).\n"
    "## Guardados, o shader de cada um nao e liberado junto com o interior: a liberacao de um shader espera as\n"
    "## compilacoes de pipeline dele em andamento, e no Switch isso travou a primeira saida por 13,5 s.\n"
    "static func _v18b_collect_mats(old: Node) -> Array:\n"
    "\tvar t0: = Time.get_ticks_usec()\n"
    "\tvar seen: = {}\n"
    "\tvar mats: Array = []\n"
    "\tfor g: Node in old.find_children(\"*\", \"GeometryInstance3D\", true, false):\n"
    "\t\tvar gi: = g as GeometryInstance3D\n"
    "\t\t_v18b_mat(gi.material_override, seen, mats)\n"
    "\t\t_v18b_mat(gi.material_overlay, seen, mats)\n"
    "\t\tif gi is MeshInstance3D:\n"
    "\t\t\tvar mi: = gi as MeshInstance3D\n"
    "\t\t\tfor i in mi.get_surface_override_material_count():\n"
    "\t\t\t\t_v18b_mat(mi.get_surface_override_material(i), seen, mats)\n"
    "\t\t\tif mi.mesh != null:\n"
    "\t\t\t\tfor i in mi.mesh.get_surface_count():\n"
    "\t\t\t\t\t_v18b_mat(mi.mesh.surface_get_material(i), seen, mats)\n"
    "\t\telif gi is GPUParticles3D:\n"
    "\t\t\tvar gp: = gi as GPUParticles3D\n"
    "\t\t\t_v18b_mat(gp.process_material, seen, mats)\n"
    "\t\t\tfor i in gp.draw_passes:\n"
    "\t\t\t\t_v18b_mesh_mats(gp.get_draw_pass_mesh(i), seen, mats)\n"
    "\t\telif gi is CPUParticles3D:\n"
    "\t\t\t_v18b_mesh_mats((gi as CPUParticles3D).mesh, seen, mats)\n"
    "\tfor c: Node in old.find_children(\"*\", \"CanvasItem\", true, false):\n"
    "\t\t_v18b_mat((c as CanvasItem).material, seen, mats)\n"
    "\tif Settings.cut(\"dbg8_free\", false):\n"
    "\t\tprint(\"[DBG8] room_mats coleta_ms=%.1f materiais=%d\" % [(Time.get_ticks_usec() - t0) / 1000.0, mats.size()])\n"
    "\treturn mats\n"
    "\n"
    "\n"
    "static func _v18b_mesh_mats(m: Mesh, seen: Dictionary, mats: Array) -> void :\n"
    "\tif m != null:\n"
    "\t\tfor i in m.get_surface_count():\n"
    "\t\t\t_v18b_mat(m.surface_get_material(i), seen, mats)\n"
    "\n"
    "\n"
    "static func _v18b_mat(m: Material, seen: Dictionary, mats: Array) -> void :\n"
    "\twhile m != null and not seen.has(m.get_instance_id()):\n"
    "\t\tseen[m.get_instance_id()] = true\n"
    "\t\tmats.append(m)\n"
    "\t\tm = m.next_pass\n"
    "\n"
    "\n"
    "## Troca o conjunto guardado da cena (o anterior so e solto depois que o novo segura os mesmos shaders) e\n"
    "## mantem no maximo 4 interiores, soltando o usado ha mais tempo.\n"
    "func _v18b_keep_mats(path: String, mats: Array) -> void :\n"
    "\t_v18b_room_mats.erase(path)\n"
    "\t_v18b_room_mats[path] = mats\n"
    "\twhile _v18b_room_mats.size() > 4:\n"
    "\t\t_v18b_room_mats.erase(_v18b_room_mats.keys()[0])\n"
    "\n"
    "\n"
    "## dbg8_free: guarda referencias fracas aos recursos usados por o (propriedades gravadas e variaveis de script).\n")

sub("scripts/settings.gd",
    "\tparts.append(\"cut_keep_overworld=%s\" % cut(\"cut_keep_overworld\"))\n",
    "\tparts.append(\"cut_keep_overworld=%s\" % cut(\"cut_keep_overworld\"))\n"
    "\tparts.append(\"dbg8_free=%s\" % cut(\"dbg8_free\", false))\n"
    "\tparts.append(\"cut_keep_room_mats=%s\" % cut(\"cut_keep_room_mats\"))\n")

sub("scripts/dbg_v6.gd", "const VERSION: = \"v18\"", "const VERSION: = \"v18b\"")

print("apply_v18b: ok")
