"""v7b sobre uma pasta com apply_v6, apply_v61 e apply_v7 aplicados: correcao do crash da v7 + last_state.txt.
Uso: python3 -I tools/apply_v7b.py <pasta do projeto>
Causa (ver docs/OPT-V7.md): cast `as MeshInstance3D` de um Object liberado guardado em meta (shadow_twin).
No template release o VM do GDScript nao valida a instancia antes do cast (chamada virtual no ponteiro solto).
Chave: data/no_last_state desliga a gravacao de user://last_state.txt.
"""
import os
import shutil
import sys

root = sys.argv[1]
here = os.path.dirname(os.path.abspath(__file__))


def sub(rel, old, new, count=1):
    p = os.path.join(root, rel)
    with open(p, encoding="utf-8") as f:
        text = f.read()
    assert text.count(old) == count, "trecho nao unico ou ausente em %s: %r (%d)" % (rel, old[:60], text.count(old))
    with open(p, "w", encoding="utf-8") as f:
        f.write(text.replace(old, new))


# camera_rig: o twin vem do meta como Variant e so e convertido depois de validado pelo ObjectID.
sub("scripts/camera_rig.gd", '''	var twin: = gi.get_meta("shadow_twin", null) as MeshInstance3D
''', '''	var twin: MeshInstance3D = null
	if gi.has_meta("shadow_twin"):
		var tv: Variant = gi.get_meta("shadow_twin")
		if is_instance_valid(tv):
			twin = tv as MeshInstance3D
		else:
			gi.remove_meta("shadow_twin")
''')

# tree_cards: mesmo padrao (o cast vinha antes do is_instance_valid)
sub("scripts/world/tree_cards.gd", '''	var shadow: = mesh.get_meta("shadow_twin", null) as MeshInstance3D
	if is_instance_valid(shadow):
''', '''	var shadow: MeshInstance3D = null
	if mesh.has_meta("shadow_twin"):
		var sv: Variant = mesh.get_meta("shadow_twin")
		if is_instance_valid(sv):
			shadow = sv as MeshInstance3D
		else:
			mesh.remove_meta("shadow_twin")
	if shadow != null:
''')

# marcas de zona para o last_state
sub("scripts/world/zone_streamer.gd", '''func _set_active(id: String, _show_name: bool) -> void :
''', '''func _set_active(id: String, _show_name: bool) -> void :
	DbgV6.mark("zone_active:" + id)
''')
sub("scripts/world/zone_streamer.gd", '''func _reap(budget_ms: float) -> void :
''', '''func _reap(budget_ms: float) -> void :
	DbgV6.mark("zone_reap:%d" % _doomed.size())
''')

shutil.copyfile(os.path.join(here, "dbg_v6.gd"), os.path.join(root, "scripts/dbg_v6.gd"))
print("apply_v7b ok")
