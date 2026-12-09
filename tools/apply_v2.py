#!/usr/bin/env python3
"""Aplica as mudancas da v2 (docs/CHANGES.md, secao v2) numa copia do projeto da v1.

Uso: python3 -I tools/apply_v2.py <pasta_do_projeto_copia>
A pasta deve ser uma copia de work/port. Nunca rode sobre work/port (v1).
Cada substituicao exige exatamente 1 ocorrencia; senao aborta.
Roda uma vez por copia: se ja aplicado, aborta na primeira checagem.
"""
import os
import re
import sys

root = sys.argv[1]
if os.path.basename(os.path.normpath(root)) == "port":
    sys.exit("recuso rodar sobre 'port' (v1); use uma copia")


def p(rel):
    return os.path.join(root, rel)


def sub(rel, old, new, count=1):
    s = open(p(rel), encoding="utf-8").read()
    n = s.count(old)
    if n != count:
        sys.exit("FALHA %s: esperado %d ocorrencia(s), achei %d de:\n%s" % (rel, count, n, old))
    open(p(rel), "w", encoding="utf-8").write(s.replace(old, new))
    print("ok", rel)


# ---- C1: preset com as duas familias de VRAM ----
sub("export_presets.cfg", "texture_format/s3tc_bptc=false", "texture_format/s3tc_bptc=true")
sub("export_presets.cfg", "texture_format/etc2_astc=true", "texture_format/etc2_astc=true")  # confere que segue true

# ---- C2: importar tambem BPTC/S3TC no projeto (ETC2/ASTC ja estava ligado) ----
sub(
    "project.godot",
    "textures/vram_compression/import_etc2_astc=true\n",
    "textures/vram_compression/import_etc2_astc=true\ntextures/vram_compression/import_s3tc_bptc=true\n",
)

# ---- C2: forca a reimportacao dos .import que so tem path.s3tc ----
reimport = []
for dp, dn, fn in os.walk(root):
    dn[:] = [d for d in dn if d != ".godot"]
    for name in fn:
        if not name.endswith(".import"):
            continue
        fp = os.path.join(dp, name)
        txt = open(fp, encoding="utf-8").read()
        if re.search(r"^path=", txt, re.M) or not re.search(r"^path\.s3tc=", txt, re.M):
            continue
        reimport.append(fp)
        dests = re.findall(r'"(res://\.godot/imported/[^"]+)"', txt)
        txt = re.sub(r"^path\.s3tc=.*\n", "", txt, flags=re.M)
        txt = re.sub(r"^dest_files=.*\n", "", txt, flags=re.M)
        txt = re.sub(r"^metadata=\{.*?^\}\n", "", txt, flags=re.M | re.S)
        open(fp, "w", encoding="utf-8").write(txt)
        for d in dests:
            real = p(d[len("res://"):])
            for victim in (real, re.sub(r"\.s3tc\.ctex$", ".md5", real)):
                if os.path.exists(victim):
                    os.remove(victim)
print("reimport forcado em", len(reimport), "arquivos .import")
if len(reimport) != 244:
    sys.exit("esperava 244, achei %d" % len(reimport))

# ---- C3: recurso ausente nao derruba o processo ----
sub(
    "scripts/world/props.gd",
    """		var t: = Time.get_ticks_usec()
		_scenes[path] = load(path)
		P1Prof.span("props first load %s" % path.trim_prefix("res://assets/models/"), Time.get_ticks_usec() - t)
	return _scenes[path]""",
    """		var t: = Time.get_ticks_usec()
		var loaded: = load(path) as PackedScene
		if loaded == null:
			push_error("props: model failed to load, using empty placeholder: %s" % path)
			print("[props] MISSING model ", path)
			return null
		_scenes[path] = loaded
		P1Prof.span("props first load %s" % path.trim_prefix("res://assets/models/"), Time.get_ticks_usec() - t)
	return _scenes[path]""",
)
sub(
    "scripts/world/props.gd",
    """	var inst: Node3D = _scene(model_path(id, String(opts.get("root", "")))).instantiate()
""",
    """	var packed: = _scene(model_path(id, String(opts.get("root", ""))))
	var inst: Node3D = packed.instantiate() if packed != null else Node3D.new()
""",
)
sub(
    "scripts/world/world_builder.gd",
    """		src = load(Props.HGSS_ROOT + id + ".glb").instantiate()
""",
    """		var _packed: = load(Props.HGSS_ROOT + id + ".glb") as PackedScene
		if _packed == null:
			push_error("world_builder: canopy model failed to load: %s" % (Props.HGSS_ROOT + id + ".glb"))
			return
		src = _packed.instantiate()
""",
)
sub(
    "scripts/world/world_builder.gd",
    """	var src: Node3D = load(Props.ROOT + id + ".glb").instantiate()
""",
    """	var _packed: = load(Props.ROOT + id + ".glb") as PackedScene
	if _packed == null:
		push_error("world_builder: scatter model failed to load: %s" % (Props.ROOT + id + ".glb"))
		return
	var src: Node3D = _packed.instantiate()
""",
)
sub(
    "scripts/world/zone_streamer.gd",
    """func _add_zone(id: String, scene: PackedScene) -> void :
""",
    """func _add_zone(id: String, scene: PackedScene) -> void :
	if scene == null:
		push_error("zones: no scene to add for %s" % id)
		return
""",
)

# ---- instrumentacao [DBG]: nenhuma mudanca de comportamento ----
open(p("scripts/dbg_boot.gd"), "w", encoding="utf-8").write('''extends Node
## [DBG] instrumentacao de diagnostico (remover junto com os autoloads DbgBoot e DbgAfter_*).
## Primeiro autoload: imprime features de VRAM, threads e CPUs antes de qualquer outro autoload.


func _init() -> void :
	print("[DBG] boot t_ms=%d os=%s s3tc=%s etc2=%s astc=%s bptc=%s threads=%s processors=%d" % [
		Time.get_ticks_msec(),
		OS.get_name(),
		OS.has_feature("s3tc"),
		OS.has_feature("etc2"),
		OS.has_feature("astc"),
		OS.has_feature("bptc"),
		OS.has_feature("threads"),
		OS.get_processor_count(),
	])
''')
s = open(p("project.godot"), encoding="utf-8").read()
m = re.search(r"\[autoload\]\n\n((?:[A-Za-z0-9_]+=\"[^\"\n]+\"\n)+)", s)
if not m:
    sys.exit("secao [autoload] nao encontrada")
lines = m.group(1).splitlines()
out = ['DbgBoot="*res://scripts/dbg_boot.gd"']
for ln in lines:
    out.append(ln)
    out.append('DbgAfter_%s="*res://scripts/dbg_mark.gd"' % ln.split("=", 1)[0])
s = s.replace(m.group(0), "[autoload]\n\n" + "\n".join(out) + "\n")
open(p("project.godot"), "w", encoding="utf-8").write(s)
print("ok project.godot autoloads DBG:", len(out) - len(lines))
names = [ln.split("=", 1)[0] for ln in lines]
order = ", ".join('"%s"' % n for n in names)
open(p("scripts/dbg_mark.gd"), "w", encoding="utf-8").write('''extends Node
## [DBG] marcador de autoload (remover junto com os autoloads DbgAfter_*).
## O Godot carrega e instancia todos os autoloads em ordem, e so depois chama os _ready.
## "loaded": o autoload anterior terminou de carregar/compilar e rodar _init. "ready": terminou o _ready dele.

const ORDER: = [%s]
static var _created: = 0
var _idx: = 0


func _init() -> void :
	_idx = _created
	_created += 1
	print("[DBG] autoload loaded: %%s t_ms=%%d" %% [ORDER[_idx] if _idx < ORDER.size() else "?", Time.get_ticks_msec()])


func _ready() -> void :
	print("[DBG] autoload ready: %%s t_ms=%%d" %% [ORDER[_idx] if _idx < ORDER.size() else "?", Time.get_ticks_msec()])
''' % order)

sub(
    "scripts/front/prewarm.gd",
    """func start() -> void :
	progressed.emit(0.0)
""",
    """func start() -> void :
	print("[DBG] prewarm start t_ms=%d" % Time.get_ticks_msec())
	progressed.emit(0.0)
""",
)
sub(
    "scripts/front/prewarm.gd",
    """	P1Prof.span("boot prewarm shader zoo", Time.get_ticks_usec() - _p1)
""",
    """	P1Prof.span("boot prewarm shader zoo", Time.get_ticks_usec() - _p1)
	print("[DBG] prewarm shader zoo done t_ms=%d" % Time.get_ticks_msec())
""",
)
sub(
    "scripts/front/prewarm.gd",
    """	await _preload_scenes()
	progressed.emit(1.0)
""",
    """	await _preload_scenes()
	print("[DBG] prewarm end t_ms=%d" % Time.get_ticks_msec())
	progressed.emit(1.0)
""",
)
print("v2 aplicada em", root)
