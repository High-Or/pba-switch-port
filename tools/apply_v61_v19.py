"""Versao 0.9.0 (v19) de apply_v61.py: o battle.gd da 0.9.0 tem um load() a mais
(load("res://scripts/trainers.gd") no cartao de treinador), embrulhado como os outros: 18 em vez de 17.

v6.1 sobre uma pasta ja com tools/apply_v6.py aplicado: telemetria e resumo (data/summary_v6.txt).
Uso: python3 -I tools/apply_v61.py <pasta do projeto>
Sem efeito no jogo, salvo: cut() com cache, rotacao do dbg_v3.log e wrappers de load() medidos.
"""
import os
import re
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


# 1) autoload novo, logo depois do DbgTick
shutil.copyfile(os.path.join(here, "dbg_v6.gd"), os.path.join(root, "scripts/dbg_v6.gd"))
sub("project.godot", 'DbgTick="*res://scripts/dbg_tick.gd"\n', 'DbgTick="*res://scripts/dbg_tick.gd"\nDbgV6="*res://scripts/dbg_v6.gd"\n')

# 2) settings.gd: cut() com cache e override (A/B), luzes tratadas depois do setup do no
S = "scripts/settings.gd"
sub(S, '''func switch_like() -> bool:
	return OS.get_name() == "Switch" or FileAccess.file_exists("user://switch_cuts")


## Corte de custo fixo ligado? Arquivos: no_<key> desliga, <key> liga, cut_all_off desliga tudo.
func cut(key: String, default_on: bool = true) -> bool:
	if FileAccess.file_exists("user://cut_all_off") or FileAccess.file_exists("user://no_" + key):
		return false
	if FileAccess.file_exists("user://" + key):
		return true
	return default_on and switch_like()
''', '''var cut_override: = {}
var _cut_cache: = {}
var _switch_like: = -1


func switch_like() -> bool:
	if _switch_like < 0:
		_switch_like = 1 if (OS.get_name() == "Switch" or FileAccess.file_exists("user://switch_cuts")) else 0
	return _switch_like == 1


## Corte de custo fixo ligado? Arquivos: no_<key> desliga, <key> liga, cut_all_off desliga tudo.
## O resultado fica em cache (lido do SD uma vez por corte); cut_override serve ao teste A/B.
func cut(key: String, default_on: bool = true) -> bool:
	if cut_override.has(key):
		return bool(cut_override[key])
	var ck: = key + ("1" if default_on else "0")
	if _cut_cache.has(ck):
		return bool(_cut_cache[ck])
	var v: = false
	if FileAccess.file_exists("user://cut_all_off") or FileAccess.file_exists("user://no_" + key):
		v = false
	elif FileAccess.file_exists("user://" + key):
		v = true
	else:
		v = default_on and switch_like()
	_cut_cache[ck] = v
	return v


## Reaplica os cortes que dependem de estado (qualidade/escala/MSAA/ambiente/luzes).
func apply_cuts_now() -> void :
	apply_quality()
	_apply_light_cut(get_tree().root)


func _apply_light_cut(n: Node) -> void :
	if n is OmniLight3D or n is SpotLight3D:
		var l: = n as Light3D
		if l.has_meta("q_shadow0"):
			l.shadow_enabled = bool(l.get_meta("q_shadow0")) and not cut("cut_omni_shadow")
	for c in n.get_children():
		_apply_light_cut(c)


func _cut_light(l: Light3D) -> void :
	if not is_instance_valid(l):
		return
	if not l.has_meta("q_shadow0"):
		l.set_meta("q_shadow0", l.shadow_enabled)
	if cut("cut_omni_shadow"):
		l.shadow_enabled = false
''')
sub(S, '''	if (n is OmniLight3D or n is SpotLight3D) and cut("cut_omni_shadow"):
		(n as Light3D).shadow_enabled = false
''', '''	if n is OmniLight3D or n is SpotLight3D:
		_cut_light.call_deferred(n as Light3D)
''')

# 3) dbg_tick.gd: dbg_v3.log com teto (inicio + cauda em dois arquivos), flush a cada linha
T = "scripts/dbg_tick.gd"
sub(T, '''func _log(line: String) -> void :
	print(line)
	if _file != null:
		_file.store_line(line)
		_file.flush()
''', '''const HEAD_MAX: = 524288
const TAIL_MAX: = 786432
const TAIL_PATH: = "user://dbg_v3_tail.log"
const TAIL_PREV_PATH: = "user://dbg_v3_tail_prev.log"
var _bytes: = 0
var _in_tail: = false


## Teto ~2 MB: dbg_v3.log guarda o inicio (512 KB); o resto vai para dbg_v3_tail.log (768 KB),
## que ao encher vira dbg_v3_tail_prev.log. Flush a cada linha.
func _log(line: String) -> void :
	print(line)
	if _file == null:
		return
	var n: = line.length() + 1
	_bytes += n
	if not _in_tail and _bytes > HEAD_MAX:
		_file.store_line("[DBG6] log: teto do inicio atingido, continua em dbg_v3_tail.log")
		_file.flush()
		_file = FileAccess.open(TAIL_PATH, FileAccess.WRITE)
		_in_tail = true
		_bytes = n
		if _file == null:
			return
	elif _in_tail and _bytes > TAIL_MAX:
		_file.close()
		if FileAccess.file_exists(TAIL_PREV_PATH):
			DirAccess.remove_absolute(ProjectSettings.globalize_path(TAIL_PREV_PATH))
		DirAccess.rename_absolute(ProjectSettings.globalize_path(TAIL_PATH), ProjectSettings.globalize_path(TAIL_PREV_PATH))
		_file = FileAccess.open(TAIL_PATH, FileAccess.WRITE)
		_bytes = n
		if _file == null:
			return
	_file.store_line(line)
	_file.flush()
''')

# 4) wrappers medidos para load() nos scripts da batalha
n_wrapped = 0
pat = re.compile(r"(?<![A-Za-z0-9_.])load\(")
for rel in ["scripts/battle.gd", "scripts/vfx.gd", "scripts/pokemon_sprites.gd", "scripts/async_assets.gd", "scripts/audio.gd"]:
    p = os.path.join(root, rel)
    with open(p, encoding="utf-8") as f:
        text = f.read()
    new, k = pat.subn("DbgV6.tload(", text)
    n_wrapped += k
    with open(p, "w", encoding="utf-8") as f:
        f.write(new)
assert n_wrapped == 18, n_wrapped

# 5) etapas da batalha
B = "scripts/battle.gd"
sub(B, "	in_battle = true\n	Game.talking = false\n", '	in_battle = true\n	DbgV6.step("start")\n	Game.talking = false\n')
sub(B, "	await _wild_appears(w)\n", '	DbgV6.step("arena_ready")\n	await _wild_appears(w)\n	DbgV6.step("wild_appeared")\n')
sub(B, "	var sel: = await _choose_leads(idx, idx2)\n", '	var sel: = await _choose_leads(idx, idx2)\n	DbgV6.step("leads_chosen")\n')
sub(B, "	var warm_started: = Time.get_ticks_msec()\n	await Vfx.warm_combatants(allies + [wild] + extra_foes)\n",
    '	var warm_started: = Time.get_ticks_msec()\n	DbgV6.step("assets_warm_begin")\n	await Vfx.warm_combatants(allies + [wild] + extra_foes)\n	DbgV6.step("assets_warm_done")\n')
sub(B, "		hud.intro.bars(false)\n	_intro = false\n", '		hud.intro.bars(false)\n	_intro = false\n	DbgV6.step("ready_input")\n')

# 6) boot: fases e contagens
sub("scripts/vfx.gd", 'print("[DBG6] move zoo moves=%d took_ms=%d" % [todo.size(), Time.get_ticks_msec() - t0])',
    'print("[DBG6] move zoo moves=%d took_ms=%d" % [todo.size(), Time.get_ticks_msec() - t0])\n\tDbgV6.notes["move_zoo_moves"] = todo.size()')
P = "scripts/front/prewarm.gd"
sub(P, "	shaders.append_array(_inline_shaders())\n", '	shaders.append_array(_inline_shaders())\n	DbgV6.notes["shader_zoo_count"] = shaders.size()\n')
sub(P, '''	progressed.emit(0.0)
	var vfx: = get_node_or_null("/root/Vfx")
	if vfx != null:
		await vfx.prepare_shared()
	var _p1: = Time.get_ticks_usec()
''', '''	progressed.emit(0.0)
	var _t_pw: = Time.get_ticks_msec()
	var vfx: = get_node_or_null("/root/Vfx")
	if vfx != null:
		await vfx.prepare_shared()
	DbgV6.phase("prepare_shared", Time.get_ticks_msec() - _t_pw)
	var _p1: = Time.get_ticks_usec()
''')
sub(P, '	P1Prof.span("boot prewarm shader zoo", Time.get_ticks_usec() - _p1)\n',
    '	P1Prof.span("boot prewarm shader zoo", Time.get_ticks_usec() - _p1)\n	DbgV6.phase("shader_zoo", (Time.get_ticks_usec() - _p1) / 1000.0, "shaders=%s" % str(DbgV6.notes.get("shader_zoo_count", "?")))\n')
sub(P, '		P1Prof.span("boot prewarm move zoo", Time.get_ticks_usec() - _pm)\n',
    '		P1Prof.span("boot prewarm move zoo", Time.get_ticks_usec() - _pm)\n		DbgV6.phase("move_zoo", (Time.get_ticks_usec() - _pm) / 1000.0, "moves=%s" % str(DbgV6.notes.get("move_zoo_moves", "?")))\n')
sub(P, '''	await _preload_scenes()
	print("[DBG] prewarm end t_ms=%d" % Time.get_ticks_msec())
''', '''	var _ps: = Time.get_ticks_msec()
	await _preload_scenes()
	DbgV6.phase("preload_scenes", Time.get_ticks_msec() - _ps)
	DbgV6.phase("prewarm_total", Time.get_ticks_msec() - _t_pw)
	DbgV6.cache_end()
	print("[DBG] prewarm end t_ms=%d" % Time.get_ticks_msec())
''')
print("apply_v61 ok (load() embrulhados: %d)" % n_wrapped)
