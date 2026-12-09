"""Aplica a instrumentacao v3-diag sobre uma copia de work/port-v2.

Uso: python3 -I tools/apply_v3.py <pasta do projeto>
So instrumentacao: autoload DbgTick, flag no_prewarm, logs de cena em Transitions.
"""
import os
import sys

root = sys.argv[1]


def path(rel):
    return os.path.join(root, rel)


def sub(rel, old, new):
    p = path(rel)
    with open(p, encoding="utf-8") as f:
        text = f.read()
    assert text.count(old) == 1, "trecho nao unico ou ausente em %s: %r (%d)" % (rel, old[:60], text.count(old))
    with open(p, "w", encoding="utf-8") as f:
        f.write(text.replace(old, new))


DBG_TICK = '''extends Node
## [DBG] instrumentacao de diagnostico v3 (remover junto com o autoload DbgTick).
## Ativo so no Switch (ou com --dbg-tick, para teste no desktop).
## Cada linha vai para o stdout (logs.txt) e para user://dbg_v3.log com flush, para sobreviver ao crash.

const PERIOD: = 5.0
const LOG_PATH: = "user://dbg_v3.log"

var _file: FileAccess
var _last_scene_id: = 0
var _last_scene_path: = ""
var _env_scene_id: = 0
var _env_desc: = "-"


func _enter_tree() -> void :
	if not _active():
		return
	_file = FileAccess.open(LOG_PATH, FileAccess.WRITE)
	_log("[DBG] tick log=%s real=%s" % [LOG_PATH, ProjectSettings.globalize_path(LOG_PATH)])


func _ready() -> void :
	if not _active():
		set_process(false)
		return
	_report_cfg.call_deferred()
	var t: = Timer.new()
	t.wait_time = PERIOD
	t.one_shot = false
	t.autostart = true
	t.timeout.connect(_tick)
	add_child(t)


static func _active() -> bool:
	return OS.get_name() == "Switch" or "--dbg-tick" in OS.get_cmdline_user_args()


func _log(line: String) -> void :
	print(line)
	if _file != null:
		_file.store_line(line)
		_file.flush()


func _report_cfg() -> void :
	# Duas camadas adiadas para rodar depois do apply_quality.call_deferred() do Settings.
	await get_tree().process_frame
	var p: = "user://settings.cfg"
	var exists: = FileAccess.file_exists(p)
	var cfg: = ConfigFile.new()
	var err: = cfg.load(p)
	_log("[DBG] cfg path=%s real=%s exists=%s load_err=%d file_quality=%s file_resolution=%s" % [
		p, ProjectSettings.globalize_path(p), exists, err,
		str(cfg.get_value("options", "quality", "<ausente>")),
		str(cfg.get_value("options", "resolution", "<ausente>")),
	])
	_log("[DBG] effective " + _effective())


func _effective() -> String:
	var vp: = get_viewport()
	return "quality=%d(%s) resolution=%d scale3d=%.3f mode3d=%d msaa3d=%d shadow_atlas=%d win=%dx%d method=%s high=%s" % [
		Settings.quality, Settings.QUALITY_NAMES[Settings.quality], Settings.resolution,
		vp.scaling_3d_scale, vp.scaling_3d_mode, vp.msaa_3d, vp.positional_shadow_atlas_size,
		get_window().size.x, get_window().size.y,
		RenderingServer.get_current_rendering_method(), Settings.is_high(),
	]


func _env_info(scene: Node) -> String:
	if scene == null:
		return "-"
	if scene.get_instance_id() == _env_scene_id:
		return _env_desc
	_env_scene_id = scene.get_instance_id()
	var found: Array = scene.find_children("*", "WorldEnvironment", true, false)
	if found.is_empty():
		_env_desc = "noenv"
	else:
		var e: Environment = (found[0] as WorldEnvironment).environment
		_env_desc = "noenv" if e == null else "ssao=%s ssil=%s ssr=%s glow=%s vfog=%s" % [
			e.ssao_enabled, e.ssil_enabled, e.ssr_enabled, e.glow_enabled, e.volumetric_fog_enabled]
	return _env_desc


func _process(_d: float) -> void :
	var cs: = get_tree().current_scene
	var id: = cs.get_instance_id() if cs != null else 0
	if id == _last_scene_id:
		return
	if _last_scene_id != 0:
		_log("[DBG] scene exit name=%s path=%s t_ms=%d" % [_last_scene_path.get_file().get_basename(), _last_scene_path, Time.get_ticks_msec()])
	_last_scene_id = id
	_last_scene_path = cs.scene_file_path if cs != null else ""
	if cs != null:
		_log("[DBG] scene enter name=%s path=%s t_ms=%d" % [cs.name, _last_scene_path, Time.get_ticks_msec()])


func _tick() -> void :
	var cs: = get_tree().current_scene
	_log("[DBG] t_ms=%d static_mb=%.1f peak_mb=%.1f tex_mb=%.1f vram_mb=%.1f buf_mb=%.1f objs=%d prims=%d draws=%d fps=%d nodes=%d scene=%s path=%s env=%s %s" % [
		Time.get_ticks_msec(),
		OS.get_static_memory_usage() / 1048576.0,
		OS.get_static_memory_peak_usage() / 1048576.0,
		Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED) / 1048576.0,
		Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0,
		Performance.get_monitor(Performance.RENDER_BUFFER_MEM_USED) / 1048576.0,
		int(Performance.get_monitor(Performance.RENDER_TOTAL_OBJECTS_IN_FRAME)),
		int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)),
		int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)),
		int(Performance.get_monitor(Performance.TIME_FPS)),
		int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)),
		cs.name if cs != null else "-",
		cs.scene_file_path if cs != null else "-",
		_env_info(cs),
		_effective(),
	])
'''

with open(path("scripts/dbg_tick.gd"), "w", encoding="utf-8") as f:
    f.write(DBG_TICK)

# 1) autoload (ultimo da lista)
sub("project.godot",
    'DbgAfter_DiscordPresence="*res://scripts/dbg_mark.gd"\n',
    'DbgAfter_DiscordPresence="*res://scripts/dbg_mark.gd"\nDbgTick="*res://scripts/dbg_tick.gd"\n')

# 2) flag para pular o prewarm
sub("scripts/front/prewarm.gd",
    'static func wanted() -> bool:\n\treturn DisplayServer.get_name() != "headless" and not Engine.is_editor_hint()\n',
    'static func wanted() -> bool:\n'
    '\tif DisplayServer.get_name() == "headless" or Engine.is_editor_hint():\n'
    '\t\treturn false\n'
    '\tif FileAccess.file_exists("user://no_prewarm") or "--no-prewarm" in OS.get_cmdline_args() or "--no-prewarm" in OS.get_cmdline_user_args():\n'
    '\t\tprint("[DBG] prewarm skipped t_ms=%d" % Time.get_ticks_msec())\n'
    '\t\treturn false\n'
    '\treturn true\n')

# 3) logs de cena em Transitions
sub("scripts/transitions.gd",
    '\tvar _p1_tag: String = scene_path.get_file().get_basename()\n',
    '\tvar _p1_tag: String = scene_path.get_file().get_basename()\n'
    '\tprint("[DBG] transition go_to target=%s spawn=%s t_ms=%d" % [scene_path, spawn, Time.get_ticks_msec()])\n')
sub("scripts/transitions.gd",
    '\tvar old: = get_tree().current_scene\n\tif old != null:\n\t\told.queue_free()\n',
    '\tvar old: = get_tree().current_scene\n\tif old != null:\n'
    '\t\tprint("[DBG] transition unload name=%s path=%s t_ms=%d" % [old.name, old.scene_file_path, Time.get_ticks_msec()])\n'
    '\t\told.queue_free()\n')
sub("scripts/transitions.gd",
    '\tget_tree().change_scene_to_packed(packed)\n',
    '\tprint("[DBG] transition change_scene_to_packed path=%s t_ms=%d" % [scene_path, Time.get_ticks_msec()])\n'
    '\tget_tree().change_scene_to_packed(packed)\n')
print("apply_v3 ok")
