"""v8 sobre uma pasta que ja tem apply_v6 .. apply_v7b aplicados.
Uso: python3 -I tools/apply_v8.py <pasta do projeto>
Itens (ver docs/OPT-V8.md):
  1. congelamento de boot: cache de buracos do chao + varredura fatiada, Analytics desligado no Switch,
     medicao de cache do DbgV6 fatiada.
  2. telemetria de input (autoload InputLog) e linha de resumo por cena.
  3. profiler seguro (ProfV8) sem set_process/set_physics_process, por embrulho do codigo-fonte.
  4. patch por HTTP (autoload DevPatch, o primeiro da lista).
Cada troca exige trecho unico; o script falha alto se o alvo mudou.
"""
import os
import shutil
import sys

root = sys.argv[1]
here = os.path.dirname(os.path.abspath(__file__))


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


def copy_in(src_rel, dst_rel):
    p = os.path.join(root, dst_rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    shutil.copyfile(os.path.join(here, src_rel), p)


# ----------------------------------------------------------------------------- item 1
def item1():
    gh = "scripts/world/ground_holes.gd"
    sub(gh, '''func _ready() -> void :
	_floor = get_parent().get_node_or_null("Floor")
	add_to_group("ground_holes")
	set_holes(_scan_maps())
''', '''signal holes_ready

const CACHE_PATH: = "res://data/ground_holes_cache.json"
const SLICE_US: = 6000

var _holes_done: = false


func _ready() -> void :
	_floor = get_parent().get_node_or_null("Floor")
	add_to_group("ground_holes")
	var t0: = Time.get_ticks_usec()
	var cached: = _read_cache()
	if cached.get("ok", false):
		set_holes(cached["holes"])
		_holes_done = true
		_phase((Time.get_ticks_usec() - t0) / 1000.0, "origem=cache holes=%d" % holes.size())
		holes_ready.emit()
		return
	_scan_sliced(t0)


func _phase(ms: float, extra: String) -> void :
	var d: Node = get_node_or_null("/root/DbgV6") if is_inside_tree() else null
	if d != null:
		d.phase("ground_holes", ms, extra)


## Espera os buracos (cache ou varredura fatiada). Chamado por Transitions.go_to antes de liberar a tela.
func wait_ready() -> void :
	if not _holes_done:
		await holes_ready


## Assinatura dos mapas: nome e tamanho de cada json. Muda quando um mapa muda (inclusive via patch).
static func maps_sig() -> String:
	var dir: = DirAccess.open("res://data/maps")
	if dir == null:
		return ""
	var files: = dir.get_files()
	files.sort()
	var parts: = PackedStringArray()
	for f in files:
		if f.ends_with(".json"):
			var fa: = FileAccess.open("res://data/maps/%s" % f, FileAccess.READ)
			parts.append("%s:%d" % [f, fa.get_length() if fa != null else -1])
	return "|".join(parts).md5_text()


func _read_cache() -> Dictionary:
	if not FileAccess.file_exists(CACHE_PATH):
		return {}
	var d: Variant = JSON.parse_string(FileAccess.get_file_as_string(CACHE_PATH))
	if not d is Dictionary or str((d as Dictionary).get("sig", "")) != maps_sig():
		return {}
	var out: Array = []
	for r: Array in (d as Dictionary).get("holes", []):
		out.append(Rect2(r[0], r[1], r[2], r[3]))
	return {"ok": true, "holes": out}


## Plano B (cache ausente ou desatualizado): a mesma varredura de _scan_maps, em fatias de ~6 ms por quadro.
func _scan_sliced(t0: int) -> void :
	var out: Array = []
	var dir: = DirAccess.open("res://data/maps")
	var slice: = Time.get_ticks_usec()
	if dir != null:
		for f in dir.get_files():
			if not f.ends_with(".json"):
				continue
			var d: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://data/maps/%s" % f))
			if not d is Dictionary:
				continue
			if Time.get_ticks_usec() - slice > SLICE_US:
				await get_tree().process_frame
				slice = Time.get_ticks_usec()
			for body in Water.bodies((d as Dictionary).get("water", []), f.get_basename()):
				out.append_array(_body_holes(d, body))
				if Time.get_ticks_usec() - slice > SLICE_US:
					await get_tree().process_frame
					slice = Time.get_ticks_usec()
	set_holes(out)
	_holes_done = true
	_phase((Time.get_ticks_usec() - t0) / 1000.0, "origem=varredura holes=%d" % holes.size())
	holes_ready.emit()


func _body_holes(d: Variant, body: Variant) -> Array:
	var out: Array = []
	for rect: Rect2 in body.rects:
		if not is_zero_approx(PathMask.height_at(d, rect.get_center().x, rect.get_center().y)):
			return out
	for h: Rect2 in Water.body_holes(body):
		out.append(h)
	return out
''')
    sub(gh, '''		for body in Water.bodies((d as Dictionary).get("water", []), f.get_basename()):
			var plateau: = false
			for rect: Rect2 in body.rects:
				if not is_zero_approx(PathMask.height_at(d, rect.get_center().x, rect.get_center().y)):
					plateau = true
					break
			if plateau:
				continue
			for h: Rect2 in Water.body_holes(body):
				out.append(h)
	return out
''', '''		for body in Water.bodies((d as Dictionary).get("water", []), f.get_basename()):
			out.append_array(_body_holes(d, body))
	return out
''')

    # a tela de carga so libera depois dos buracos
    sub("scripts/transitions.gd", '''	P1Prof.span("go_to %s streamer.prepare" % _p1_tag, Time.get_ticks_usec() - _p1_prep)
	_loading.stage(1.0)
''', '''	P1Prof.span("go_to %s streamer.prepare" % _p1_tag, Time.get_ticks_usec() - _p1_prep)
	var _gh: = get_tree().get_first_node_in_group("ground_holes")
	if _gh != null and _gh.has_method("wait_ready"):
		await _gh.wait_ready()
	_loading.stage(1.0)
''')

    # Analytics: no Switch so liga com user://analytics_on (HTTPRequest em thread, 5 falhas de conexao no log)
    sub("scripts/analytics.gd", '''func _ready() -> void :
	if OS.has_feature("no_analytics"):
''', '''func _ready() -> void :
	if OS.has_feature("no_analytics") or (Settings.switch_like() and Settings.cut("cut_analytics") and not FileAccess.file_exists("user://analytics_on")):
''')

    # DbgV6: medicao de cache fatiada (abre cada arquivo; no Switch isso e lento)
    d6 = "scripts/dbg_v6.gd"
    sub(d6, '''	OS.add_logger(_err)
	_cache0 = cache_sizes()
''', '''	OS.add_logger(_err)
	_cache0 = {"pendente": 0}
''')
    sub(d6, '''	_ab_enabled = FileAccess.file_exists("user://ab_cuts")
''', '''	_boot_cache.call_deferred()
	_ab_enabled = FileAccess.file_exists("user://ab_cuts")
''')
    sub(d6, '''func cache_end() -> void :
	if not _on:
		return
	_cache1 = cache_sizes()
''', '''func _boot_cache() -> void :
	_cache0 = await cache_sizes_sliced()


func cache_end() -> void :
	if not _on:
		return
	_cache1 = await cache_sizes_sliced()
''')
    sub(d6, '''func cache_sizes() -> Dictionary:
''', '''## Mesma conta de cache_sizes(), com no maximo ~4 ms por quadro.
func cache_sizes_sliced() -> Dictionary:
	var out: = {}
	var t: = Time.get_ticks_usec()
	for p in CACHE_DIRS:
		var total: = 0
		var seen: = false
		var stack: Array = [[p, 0]]
		while not stack.is_empty():
			var cur: Array = stack.pop_back()
			var d: = DirAccess.open(cur[0])
			if d == null:
				continue
			seen = true
			for f in d.get_files():
				var fa: = FileAccess.open(String(cur[0]).path_join(f), FileAccess.READ)
				if fa != null:
					total += fa.get_length()
				if Time.get_ticks_usec() - t > 4000:
					await get_tree().process_frame
					t = Time.get_ticks_usec()
			if int(cur[1]) < 4:
				for s in d.get_directories():
					stack.append([String(cur[0]).path_join(s), int(cur[1]) + 1])
		if seen:
			out[p] = total
	if out.is_empty():
		out["ausente"] = -1
	return out


func cache_sizes() -> Dictionary:
''')


def add_autoload(name, path, first=False):
    """Acrescenta Nome="*res://..." na secao [autoload] (no fim, ou como primeiro com first=True)."""
    text = read("project.godot")
    line = '%s="*%s"\n' % (name, path)
    assert line not in text, "autoload ja existe: " + name
    head = "[autoload]\n"
    assert text.count(head) == 1
    i = text.index(head) + len(head)
    if first:
        # pula linhas em branco logo apos o cabecalho
        text = text[:i] + line + text[i:]
    else:
        j = text.index("\n\n", i) if "\n\n" in text[i:] else len(text)
        text = text[:j] + "\n" + line.rstrip("\n") + text[j:]
    write("project.godot", text)


# ----------------------------------------------------------------------------- item 2
def item2():
    copy_in("input_log.gd", "scripts/input_log.gd")
    add_autoload("InputLog", "res://scripts/input_log.gd")
    # modo simulado (so para teste no desktop): is_switch() verdadeiro sem OS.get_name() == "Switch"
    sub("scripts/controls.gd", '''static func is_switch() -> bool:
	return OS.get_name() == "Switch"
''', '''static var sim_switch: = false

static func is_switch() -> bool:
	return sim_switch or OS.get_name() == "Switch"
''')
    # secoes extras no data/summary_v6.txt (InputLog, ProfV8, DevPatch)
    sub("scripts/dbg_v6.gd", '''	L.append("-- memoria (ultimo valor; pico). 0 em tudo = monitor indisponivel neste driver")
''', '''	# o resumo "close" sai em PREDELETE, quando os outros autoloads ja sairam: reaproveita as ultimas linhas validas
	var xl: PackedStringArray = []
	for xn in ["InputLog", "ProfV8", "DevPatch"]:
		var xs: = get_node_or_null("/root/" + xn)
		if xs != null and xs.has_method("summary_lines"):
			xl.append_array(xs.summary_lines())
	if xl.is_empty():
		xl = _x8_last
	else:
		_x8_last = xl
	L.append_array(xl)
	L.append("-- memoria (ultimo valor; pico). 0 em tudo = monitor indisponivel neste driver")
''')
    sub("scripts/dbg_v6.gd", '''func summary_text(reason: String) -> String:
''', '''var _x8_last: PackedStringArray = []


func summary_text(reason: String) -> String:
''')
    sub("scripts/dbg_v6.gd", 'const VERSION: = "v7b"', 'const VERSION: = "v8"')


# ----------------------------------------------------------------------------- item 3
import json
import re

DEF = re.compile(r'^func (_process|_physics_process)\(([^)]*)\)(\s*->\s*[\w\.\[\]]+)?\s*:\s*(#.*)?$')
SKIP_PREFIX = ("scripts/dbg_", "scripts/perf/", "scripts/prof_v8", "scripts/input_log", "scripts/dev_patch")


def wrap_script(rel, sid):
    """Embrulha _process/_physics_process de coluna 0. Devolve (novo texto, funcoes embrulhadas, trocas de super)."""
    lines = read(rel).split("\n")
    out = []
    i = 0
    n_wrapped = 0
    n_super = 0
    while i < len(lines):
        m = DEF.match(lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue
        fn, args, ret = m.group(1), m.group(2), m.group(3) or ""
        kind = 0 if fn == "_process" else 1
        inner = "_p8_%s_%d" % ("process" if kind == 0 else "physics", sid)
        j = i + 1
        while j < len(lines) and (lines[j] == "" or lines[j][0] in " \t#"):
            j += 1
        body = "\n".join(lines[i + 1:j])
        # super(...) chama o metodo de mesmo nome do pai; no corpo renomeado precisa do nome explicito
        body, k = re.subn(r"\bsuper\(", "super.%s(" % fn, body)
        n_super += k
        am = re.match(r"\s*(\w+)", args)
        argname = am.group(1) if am else ""
        out.extend([
            lines[i],
            "\tif ProfV8.on:",
            "\t\tvar _p8t: = Time.get_ticks_usec()",
            "\t\t%s(%s)" % (inner, argname),
            "\t\tProfV8.add(%d, %d, Time.get_ticks_usec() - _p8t, self)" % (sid, kind),
            "\telse:",
            "\t\t%s(%s)" % (inner, argname),
            "",
            "func %s(%s)%s :" % (inner, args, ret),
        ])
        out.extend(body.split("\n") if body != "" else [])
        n_wrapped += 1
        i = j
    return "\n".join(out), n_wrapped, n_super


def item3():
    copy_in("prof_v8.gd", "scripts/prof_v8.gd")
    names = []
    total_fn = 0
    total_super = 0
    base = os.path.join(root, "scripts")
    for dirpath, dirs, files in os.walk(base):
        dirs.sort()
        for fn in sorted(files):
            if not fn.endswith(".gd"):
                continue
            rel = os.path.relpath(os.path.join(dirpath, fn), root).replace(os.sep, "/")
            if rel.startswith(SKIP_PREFIX):
                continue
            if not any(DEF.match(l) for l in read(rel).split("\n")):
                continue
            sid = len(names)
            text, nw, ns = wrap_script(rel, sid)
            names.append(rel)
            write(rel, text)
            total_fn += nw
            total_super += ns
    write("data/prof_v8_names.json", json.dumps(names))
    add_autoload("ProfV8", "res://scripts/prof_v8.gd", first=True)
    # o ABA antigo (liga/desliga set_process em listas de nos) fica fora: causa do crash com zone cleanup
    sub("scripts/dbg_v6.gd", '''_pf_enabled = FileAccess.file_exists("user://prof_scripts")''', '''_pf_enabled = false''')
    print("item 3: %d scripts, %d funcoes embrulhadas, %d trocas de super()" % (len(names), total_fn, total_super))


# ----------------------------------------------------------------------------- item 4
def item4():
    # primeiro autoload da lista (antes do ProfV8): o _init baixa e monta o patch antes dos demais scripts carregarem
    copy_in("dev_patch.gd", "scripts/dev_patch.gd")
    add_autoload("DevPatch", "res://scripts/dev_patch.gd", first=True)
    print("item 4: DevPatch autoload")


item1()
item2()
item3()
item4()
print("apply_v8 itens 1-4 ok")
