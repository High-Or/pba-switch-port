"""v12 sobre uma pasta que ja tem apply_v6 .. apply_v11 aplicados.
Uso: python3 -I tools/apply_v12.py <pasta do projeto>
Itens (ver docs/OPT-V12.md):
  1. criaturas: cut_cm_once (tier>=1 simula no maximo uma vez por quadro de render quando ha 2 ticks de fisica no quadro)
     e cut_cm_lod (com FPS < 20, criaturas de tier>=2 usam o dobro do intervalo). Tier 0 (perto do jogador) nao muda.
  2. spawn_zone: cut_spawn_once (no maximo um passo por quadro de render, delta acumulado).
  3. ceu: cut_sky_slow (escritas de cor do ProceduralSkyMaterial no maximo a cada 250 ms, sem escrita se a cor nao mudou;
     a ultima escrita sempre chega). Opt-in: cut_sky_rad (radiance 64) e cut_res540 (render 3D menor).
  4. loading: cut_loading_cache (bola como Control filho girado por transformada; o pai so redesenha em stage()).
  5. versao dbg_v6 = v12 e _log_cuts com as chaves novas.
Cada troca exige trecho unico; o script falha alto se o alvo mudou.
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


# ---------------------------------------------------------------- 1. creature_manager
CM = "scripts/creature_manager.gd"
sub(CM,
    "var _cb_deferred: = 0\n",
    """var _cb_deferred: = 0
var _once_cut: bool = false
var _lod_cut: bool = false
var _lod_on: bool = false
var _once_pf: int = -1
""")
sub(CM,
    """		_cb0_cut = _cb_cut and Settings.cut("cut_cm_budget_t0")
""",
    """		_cb0_cut = _cb_cut and Settings.cut("cut_cm_budget_t0")
		_once_cut = Settings.cut("cut_cm_once")
		_lod_cut = Settings.cut("cut_cm_lod")
		_lod_on = _lod_cut and Engine.get_frames_per_second() < 20.0
	# cut_cm_once: o segundo tick de fisica do mesmo quadro de render nao simula tier>=1 (o delta fica no _accum).
	var _pf: int = Engine.get_process_frames()
	var _second_tick: bool = _once_cut and _pf == _once_pf
	_once_pf = _pf
""")
sub(CM,
    """		if _cb_cut and Time.get_ticks_usec() - _cb_t0 > _cb_budget and (t >= 1 or""",
    """		if _second_tick and t >= 1:
			_accum[id] = float(_accum.get(id, 0.0)) + delta
			if prof_on:
				stats.gated += 1
			continue
		if _cb_cut and Time.get_ticks_usec() - _cb_t0 > _cb_budget and (t >= 1 or""")
sub(CM,
    """		elif _cr_cut and t == 2:
			_iv = int(_iv * 1.5)
""",
    """		elif _cr_cut and t == 2:
			_iv = int(_iv * 1.5)
		if _lod_on and t >= 2:
			_iv *= 2
""")

# ---------------------------------------------------------------- 2. spawn_zone
SZ = "scripts/spawn_zone.gd"
sub(SZ,
    "var _far_acc: = 0.0\n",
    """var _far_acc: = 0.0
var _once_pf: int = -1
var _once_acc: = 0.0
""")
sub(SZ,
    """func _p8_physics_24(delta: float) -> void :
	if not _sprites_ready:
		return
""",
    """func _p8_physics_24(delta: float) -> void :
	if not _sprites_ready:
		return
	if _filled and Settings.cut("cut_spawn_once"):
		var _pf: int = Engine.get_process_frames()
		if _pf == _once_pf:
			_once_acc += delta
			return
		_once_pf = _pf
		delta += _once_acc
		_once_acc = 0.0
""")

# ---------------------------------------------------------------- 3. ceu
TOD = "scripts/world/time_of_day.gd"
sub(TOD,
    """		_sky_set(_env, "sky_top_color", d["sky_top"])
		_sky_set(_env, "sky_horizon_color", d["sky_horizon"])
""",
    """		_sky_write(d["sky_top"], d["sky_horizon"])
""")
sub(TOD,
    """func _sky_set(env: Environment, prop: String, c: Color) -> void :""",
    """const SKY_EVERY_MS: = 250
var _sky_ms: = 0
var _sky_pend: = false
var _sky_pt: = Color.BLACK
var _sky_ph: = Color.BLACK


func _cdiff(a: Color, b: Color) -> float:
	return maxf(absf(a.r - b.r), maxf(absf(a.g - b.g), absf(a.b - b.b)))


## cut_sky_slow: cada escrita de cor no ProceduralSkyMaterial refaz o radiance do ceu na GPU (Setup Sky).
## Escreve no maximo a cada SKY_EVERY_MS, nunca se a cor nao mudou e sempre quando o salto e grande;
## a ultima escrita fica pendente e chega pelo _process. data/no_cut_sky_slow devolve a escrita por quadro.
func _sky_write(top: Color, hor: Color) -> void :
	if not Settings.cut("cut_sky_slow"):
		_sky_set(_env, "sky_top_color", top)
		_sky_set(_env, "sky_horizon_color", hor)
		return
	var now: = Time.get_ticks_msec()
	var jump: = _cdiff(top, _sky_color(_env, "sky_top_color")) > 0.06 or _cdiff(hor, _sky_color(_env, "sky_horizon_color")) > 0.06
	if jump or now - _sky_ms >= SKY_EVERY_MS:
		_sky_apply(top, hor, now)
	else:
		_sky_pend = true
		_sky_pt = top
		_sky_ph = hor


func _sky_apply(top: Color, hor: Color, now: int) -> void :
	_sky_pend = false
	_sky_ms = now
	if _env == null:
		return
	if _cdiff(top, _sky_color(_env, "sky_top_color")) > 0.002:
		_sky_set(_env, "sky_top_color", top)
	if _cdiff(hor, _sky_color(_env, "sky_horizon_color")) > 0.002:
		_sky_set(_env, "sky_horizon_color", hor)


func _sky_set(env: Environment, prop: String, c: Color) -> void :""")
sub(TOD,
    """	_budget_t += delta
	if _budget_t >= (1.0 if Settings.cut("cut_lamp_slow") else 0.3):""",
    """	if _sky_pend and Time.get_ticks_msec() - _sky_ms >= SKY_EVERY_MS:
		_sky_apply(_sky_pt, _sky_ph, Time.get_ticks_msec())
	_budget_t += delta
	if _budget_t >= (1.0 if Settings.cut("cut_lamp_slow") else 0.3):""")
sub(TOD,
    """	_env = _env_node.environment
	var key: = _env.resource_path
""",
    """	_env = _env_node.environment
	if _env.sky != null and Settings.cut("cut_sky_rad", false):
		_env.sky.radiance_size = Sky.RADIANCE_SIZE_64
	var key: = _env.resource_path
""")

ST = "scripts/settings.gd"
sub(ST,
    """	var edge: = maxf(short_edge, 1.0)
	if cut("cut_scale"):
""",
    """	var edge: = maxf(short_edge, 1.0)
	if cut("cut_res540", false):
		return minf(0.6, 540.0 / edge)
	if cut("cut_scale"):
""")

# ---------------------------------------------------------------- 4. loading
PL = "scripts/ui/kit/pk_loading.gd"
sub(PL,
    "var _spin: = 0.0\n",
    """var _spin: = 0.0
var _ball_node: Control
var _cache: = false
""")
sub(PL,
    """	UiKit.connect_version(queue_redraw)
	visible = false
""",
    """	UiKit.connect_version(queue_redraw)
	visible = false
	_cache = Settings.cut("cut_loading_cache")
	if _cache:
		_ball_node = Control.new()
		_ball_node.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_ball_node.size = Vector2(22.0, 22.0)
		_ball_node.pivot_offset = Vector2(11.0, 11.0)
		_ball_node.draw.connect(_draw_ball)
		add_child(_ball_node)
		UiKit.connect_version(_ball_node.queue_redraw)
""")
sub(PL,
    """	if _held >= SHOW_AFTER and not visible:
		visible = true
	if visible:
		_redraw()
""",
    """	if _held >= SHOW_AFTER and not visible:
		visible = true
		if _cache:
			_redraw()
	if _cache:
		if visible:
			_ball_node.rotation = _spin
	elif visible:
		_redraw()
""")
sub(PL,
    """func _draw() -> void :
	UiDraw.glass(self, Rect2(Vector2.ZERO, size), 0.72, 14)
	var determined: = progress >= 0.0
	var ball_y: = 24.0 if determined else size.y * 0.5
	var ball: = Vector2(27.0, ball_y)
	draw_set_transform(ball, _spin, Vector2.ONE)
	UiDraw.item_icon(self, "poke_ball", Rect2(-11.0, -11.0, 22.0, 22.0))
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
""",
    """## cut_loading_cache: a bola e um Control filho; girar o no reaproveita os comandos de desenho em cache.
func _draw_ball() -> void :
	UiDraw.item_icon(_ball_node, "poke_ball", Rect2(0.0, 0.0, 22.0, 22.0))


func _draw() -> void :
	UiDraw.glass(self, Rect2(Vector2.ZERO, size), 0.72, 14)
	var determined: = progress >= 0.0
	var ball_y: = 24.0 if determined else size.y * 0.5
	var ball: = Vector2(27.0, ball_y)
	if _cache:
		_ball_node.position = ball - Vector2(11.0, 11.0)
	else:
		draw_set_transform(ball, _spin, Vector2.ONE)
		UiDraw.item_icon(self, "poke_ball", Rect2(-11.0, -11.0, 22.0, 22.0))
		draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
""")

# ---------------------------------------------------------------- 5. versao e log
sub("scripts/dbg_v6.gd", 'const VERSION: = "v11"', 'const VERSION: = "v12"')
sub(ST,
    """	for k in ["cut_cm_budget_t0", "cut_spawn_slice", "cut_prep_followers"]:
		parts.append("%s=%s" % [k, cut(k)])
""",
    """	for k in ["cut_cm_budget_t0", "cut_spawn_slice", "cut_prep_followers"]:
		parts.append("%s=%s" % [k, cut(k)])
	for k in ["cut_cm_once", "cut_cm_lod", "cut_spawn_once", "cut_sky_slow", "cut_loading_cache"]:
		parts.append("%s=%s" % [k, cut(k)])
	for k in ["cut_sky_rad", "cut_res540"]:
		parts.append("%s=%s" % [k, cut(k, false)])
""")
print("apply_v12 ok")
