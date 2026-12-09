"""v7 sobre uma pasta com apply_v6.py e apply_v61.py aplicados: CPU do overworld, prewarm unico, audio no boot.
Uso: python3 -I tools/apply_v7.py <pasta do projeto>
Cada corte e ligado por padrao no Switch e desligavel por data/no_<corte> (user://no_<corte>).
Cortes: cut_npc_far cut_grass_far cut_streamer cut_postfx cut_ledge cut_spawn_far cut_audio_preload.
Chave extra: data/prewarm_every_time restaura o prewarm a cada recarga do titulo.
"""
import os
import sys

root = sys.argv[1]


def sub(rel, old, new, count=1):
    p = os.path.join(root, rel)
    with open(p, encoding="utf-8") as f:
        text = f.read()
    assert text.count(old) == count, "trecho nao unico ou ausente em %s: %r (%d)" % (rel, old[:60], text.count(old))
    with open(p, "w", encoding="utf-8") as f:
        f.write(text.replace(old, new))


# ---------------------------------------------------------------------------
# Auxiliar em Settings: distancia ao jogador (posicao em cache por quadro)
# ---------------------------------------------------------------------------
S = "scripts/settings.gd"
sub(S, "## Reaplica os cortes que dependem de estado", '''var _pp_frame: = -1
var _pp: = Vector3.ZERO
var _pp_ok: = false


## Distancia ao quadrado entre n e o jogador (no plano XZ). Sem jogador: -1.
func player_dist2(n: Node3D) -> float:
	var f: = Engine.get_process_frames()
	if f != _pp_frame:
		_pp_frame = f
		var p: Node3D = Game.get_player()
		_pp_ok = p != null and p.is_inside_tree()
		if _pp_ok:
			_pp = p.global_position
	if not _pp_ok or not n.is_inside_tree():
		return -1.0
	var d: = n.global_position - _pp
	return d.x * d.x + d.z * d.z


## Reaplica os cortes que dependem de estado''')

# ---------------------------------------------------------------------------
# NPCs: parados alem de 40 m; de 18 a 40 m a cada 3 quadros (com o delta acumulado)
# ---------------------------------------------------------------------------
sub("scripts/npc.gd", '''func _process(delta: float) -> void :
	if not debug_physics_move:
		_advance(delta)
''', '''var _far_acc: = 0.0
var _far_n: = 0


func _process(delta: float) -> void :
	if not debug_physics_move:
		if Settings.cut("cut_npc_far") and _walk_target == null and not talking and not scripted:
			var d2: = Settings.player_dist2(self)
			if d2 > 1600.0:
				return
			if d2 > 324.0:
				_far_acc += delta
				_far_n += 1
				if _far_n % 3 != 0:
					return
				delta = _far_acc
			_far_acc = 0.0
		_advance(delta)
''')

# ---------------------------------------------------------------------------
# Grama alta: longe do jogador processa a cada 6 quadros
# ---------------------------------------------------------------------------
sub("scripts/tall_grass.gd", '''func _process(delta: float) -> void :
	if Engine.is_editor_hint():
		return
	_rustle_cd''', '''var _cut_acc: = 0.0
var _cut_n: = 0


func _process(delta: float) -> void :
	if Engine.is_editor_hint():
		return
	if Settings.cut("cut_grass_far") and _steps_live == false and _walk.is_empty() and _covers.is_empty():
		var reach_far: = maxf(size.x, size.y) / 2.0 + 30.0
		var d2: = Settings.player_dist2(self)
		if d2 > reach_far * reach_far:
			_cut_acc += delta
			_cut_n += 1
			if _cut_n % 6 != 0:
				return
			delta = _cut_acc
		_cut_acc = 0.0
	_rustle_cd''')

# ---------------------------------------------------------------------------
# Streamer de zonas: pedidos/descargas a cada 6 quadros
# ---------------------------------------------------------------------------
sub("scripts/world/zone_streamer.gd", '''	_request_nearby(p.global_position)
	_unload_far(p.global_position)

''', '''	if Settings.cut("cut_streamer") and Engine.get_process_frames() % 6 != 0:
		return
	_request_nearby(p.global_position)
	_unload_far(p.global_position)

''')

# ---------------------------------------------------------------------------
# post_fx: so reenvia os parametros quando mudam
# ---------------------------------------------------------------------------
sub("scripts/world/post_fx.gd", '''func _process(_d: float) -> void :
	_mat.set_shader_parameter("vignette", vignette)
''', '''var _sig: Array = []


func _process(_d: float) -> void :
	if Settings.cut("cut_postfx"):
		var sig: Array = [vignette, vignette_softness, grain, shadow_tint, highlight_tint, toning]
		if sig == _sig:
			return
		_sig = sig
	_mat.set_shader_parameter("vignette", vignette)
''')

# ---------------------------------------------------------------------------
# Ledge: fisica so com o jogador a menos de 10 m
# ---------------------------------------------------------------------------
sub("scripts/world/ledge.gd", '''func _physics_process(_d: float) -> void :
	if _player == null:
		return
''', '''func _physics_process(_d: float) -> void :
	if _player == null:
		return
	if Settings.cut("cut_ledge"):
		var reach: = 10.0 + length * 0.5
		var d2: = Settings.player_dist2(self)
		if d2 > reach * reach:
			return
''')

# ---------------------------------------------------------------------------
# Zonas de spawn: a cada 4 passos de fisica quando o jogador esta a mais de 60 m
# ---------------------------------------------------------------------------
sub("scripts/spawn_zone.gd", '''func _physics_process(delta: float) -> void :
	if not _sprites_ready:
		return
''', '''var _far_acc: = 0.0


func _physics_process(delta: float) -> void :
	if not _sprites_ready:
		return
	if Settings.cut("cut_spawn_far") and _filled:
		var d2: = Settings.player_dist2(self)
		if d2 > 3600.0:
			_far_acc += delta
			if (Engine.get_physics_frames() + get_instance_id()) % 4 != 0:
				return
			delta = _far_acc
		_far_acc = 0.0
''')

# ---------------------------------------------------------------------------
# Prewarm uma vez por sessao + audio da batalha carregado no boot
# ---------------------------------------------------------------------------
P = "scripts/front/prewarm.gd"
sub(P, "static func wanted() -> bool:\n", "static var _done: = false\n\n\nstatic func wanted() -> bool:\n")
sub(P, '''		print("[DBG] prewarm skipped t_ms=%d" % Time.get_ticks_msec())
		return false
	return true
''', '''		print("[DBG] prewarm skipped t_ms=%d" % Time.get_ticks_msec())
		return false
	if _done and not FileAccess.file_exists("user://prewarm_every_time"):
		print("[DBG6] prewarm ja feito nesta sessao, pulando t_ms=%d" % Time.get_ticks_msec())
		return false
	return true


const AUDIO_PRELOAD_DIRS: = ["sfx/battle", "sfx/ui", "sfx/capture", "sfx/moves", "sfx/pokemon"]


## Carrega no boot (atras da tela de carregamento) os sons que a batalha pediria de forma sincrona.
func _preload_audio() -> void :
	var audio: = get_node_or_null("/root/Audio")
	if audio == null:
		return
	var n: = 0
	for d in AUDIO_PRELOAD_DIRS:
		for f in ResourceLoader.list_directory("res://assets/audio/" + d + "/"):
			if String(f).ends_with("/"):
				continue
			var slot: String = d + "/" + String(f).get_basename()
			audio.stream(slot)
			n += 1
			if n % 8 == 0:
				await get_tree().process_frame
	DbgV6.notes["audio_preload_count"] = n
''')
sub(P, '''	DbgV6.phase("prewarm_total", Time.get_ticks_msec() - _t_pw)
''', '''	if Settings.cut("cut_audio_preload"):
		var _pa: = Time.get_ticks_msec()
		await _preload_audio()
		DbgV6.phase("audio_preload", Time.get_ticks_msec() - _pa, "slots=%s" % str(DbgV6.notes.get("audio_preload_count", "?")))
	DbgV6.phase("prewarm_total", Time.get_ticks_msec() - _t_pw)
	_done = true
''')
# ---------------------------------------------------------------------------
# Telemetria v7: dbg_v6.gd novo (marcas nos picos, cargas lentas, censo, ABA opt-in por script)
# ---------------------------------------------------------------------------
import shutil

here = os.path.dirname(os.path.abspath(__file__))
shutil.copyfile(os.path.join(here, "dbg_v6.gd"), os.path.join(root, "scripts/dbg_v6.gd"))
sub("scripts/battle.gd", '''func _an_on_move(user: Node, move: Dictionary) -> void :
	if not allies.has(user):
		return
''', '''func _an_on_move(user: Node, move: Dictionary) -> void :
	DbgV6.mark("move:" + String(move.get("id", "")))
	if not allies.has(user):
		return
''')
sub("scripts/vfx.gd", "func _prepare_move_frames(mv: Dictionary) -> void :\n", '''func _prepare_move_frames(mv: Dictionary) -> void :
	DbgV6.mark("move_frames:" + String(mv.get("id", "")))
''')
sub("scripts/vfx.gd", "func warm_move(mv: Dictionary) -> void :\n", '''func warm_move(mv: Dictionary) -> void :
	DbgV6.mark("warm_move:" + String(mv.get("id", "")))
''')
sub("scripts/vfx.gd", "func _preload_move_textures(mv: Dictionary) -> void :\n", '''func _preload_move_textures(mv: Dictionary) -> void :
	DbgV6.mark("move_tex:" + String(mv.get("id", "")))
''')
print("apply_v7 ok")
