"""v13 sobre uma pasta que ja tem apply_v6 .. apply_v12 aplicados.
Uso: python3 -I tools/apply_v13.py <pasta do projeto>
Itens (ver docs/OPT-V13.md):
  1. criaturas, custo por criatura:
       cut_cm_fastgate  (criatura em espera no gate de tier sai do laco antes de can_process/has_method/advances_per_frame)
       cut_cm_anim_lod  (tier >= 3, fora do frustum: _animate roda a cada 3 simulacoes com o delta acumulado)
       cut_water_cache  (lista do grupo water_platform lida uma vez por quadro de fisica em vez de uma vez por consulta)
  2. UI: cut_ui_style_cache (UiDraw.rounded reaproveita StyleBoxFlat por parametros).
  3. PartyOrbs: cut_party_orbs_cache (StyleBoxFlat privados reaproveitados; o desenho em si nao muda).
  4. dbg_v6.tload: cut_dbg_tload_lite (sem contadores quando o diagnostico esta desligado);
     cut_music_async (o preload de musica espera a leitura em thread terminar sem bloquear o quadro).
  5. versao dbg_v6 = v13 e _log_cuts com as chaves novas.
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


# ---------------------------------------------------------------- 1a. creature_manager
CM = "scripts/creature_manager.gd"
sub(CM,
    "var _once_pf: int = -1\n",
    "var _once_pf: int = -1\n"
    "var _fg_cut: bool = false\n"
    "var _anim_cut: bool = false\n")
sub(CM,
    "\t\t_lod_cut = Settings.cut(\"cut_cm_lod\")\n",
    "\t\t_lod_cut = Settings.cut(\"cut_cm_lod\")\n"
    "\t\t_fg_cut = Settings.cut(\"cut_cm_fastgate\")\n"
    "\t\t_anim_cut = Settings.cut(\"cut_cm_anim_lod\")\n")
# fastgate: antes de can_process (o tier em cache e o intervalo ainda nao venceu => so acumula o delta)
sub(CM,
    "\t\tif not c.can_process():\n\t\t\tif prof_on:\n\t\t\t\tstats.cant += 1\n\t\t\tcontinue\n",
    "\t\tif _fg_cut and throttled and _tc_cut:\n"
    "\t\t\tvar _fid: int = c.get_instance_id()\n"
    "\t\t\tvar _ft: int = int(_tier.get(_fid, 0))\n"
    "\t\t\tif _ft >= 1 and _ft < 4 and (_frame + _fid) % 4 != 0 and _frame < int(_next.get(_fid, 0)):\n"
    "\t\t\t\t_accum[_fid] = float(_accum.get(_fid, 0.0)) + delta\n"
    "\t\t\t\tif prof_on:\n"
    "\t\t\t\t\tstats.gated += 1\n"
    "\t\t\t\tcontinue\n"
    "\t\tif not c.can_process():\n\t\t\tif prof_on:\n\t\t\t\tstats.cant += 1\n\t\t\tcontinue\n")
# anim lod: marcado junto de light_roam/offscreen_far
sub(CM,
    "\t\t\tc.offscreen_far = light_roam and t >= 3\n",
    "\t\t\tc.offscreen_far = light_roam and t >= 3\n"
    "\t\t\tc.anim_lod = _anim_cut and t >= 3 and not c.sim_tier_locked()\n")

# ---------------------------------------------------------------- 1b. creature.gd
CR = "scripts/creature.gd"
sub(CR,
    "var offscreen_far: = false\n",
    "var offscreen_far: = false\n"
    "var anim_lod: = false\n"
    "var _anim_acc: = 0.0\n"
    "var _anim_n: = 0\n")
sub(CR,
    "func _animate(delta: float, moving: bool) -> void :\n",
    "func _animate(delta: float, moving: bool) -> void :\n"
    "\tif anim_lod:\n"
    "\t\t_anim_acc += delta\n"
    "\t\t_anim_n += 1\n"
    "\t\tif _anim_n % 3 != 0:\n"
    "\t\t\treturn\n"
    "\t\tdelta = _anim_acc\n"
    "\t\t_anim_acc = 0.0\n")

# ---------------------------------------------------------------- 1c. combatant: grupo water_platform por quadro de fisica
CB = "scripts/combat/combatant.gd"
sub(CB,
    "func _platform_at(p: Vector3) -> Node:\n\tfor b in body.get_tree().get_nodes_in_group(\"water_platform\"):\n",
    "static var _wp_frame: = -1\n"
    "static var _wp_on: = false\n"
    "static var _wp_list: Array = []\n"
    "\n\n"
    "func _water_platforms() -> Array:\n"
    "\tvar f: = Engine.get_physics_frames()\n"
    "\tif f == _wp_frame and _wp_on:\n"
    "\t\treturn _wp_list\n"
    "\t_wp_on = Settings.cut(\"cut_water_cache\")\n"
    "\t_wp_frame = f\n"
    "\t_wp_list = body.get_tree().get_nodes_in_group(\"water_platform\")\n"
    "\treturn _wp_list\n"
    "\n\n"
    "func _platform_at(p: Vector3) -> Node:\n\tfor b in _water_platforms():\n")
sub(CB,
    "func _platform_covers(p: Vector3) -> bool:\n\tfor b in body.get_tree().get_nodes_in_group(\"water_platform\"):\n",
    "func _platform_covers(p: Vector3) -> bool:\n\tfor b in _water_platforms():\n")

# ---------------------------------------------------------------- 2. UiDraw.rounded
UD = "scripts/ui/ui_draw.gd"
sub(UD,
    "static func rounded(ci: CanvasItem, r: Rect2, col: Color, radius: = 6.0, border: = 0.0, border_col: = Color.TRANSPARENT) -> void :\n"
    "\tvar sb: = StyleBoxFlat.new()\n"
    "\tsb.bg_color = col\n"
    "\tsb.set_corner_radius_all(int(radius))\n"
    "\tif border > 0.0:\n"
    "\t\tsb.set_border_width_all(int(border))\n"
    "\t\tsb.border_color = border_col\n"
    "\tsb.anti_aliasing = true\n"
    "\tci.draw_style_box(sb, r)\n",
    "static var _rounded_cache: Dictionary = {}\n"
    "\n\n"
    "static func rounded(ci: CanvasItem, r: Rect2, col: Color, radius: = 6.0, border: = 0.0, border_col: = Color.TRANSPARENT) -> void :\n"
    "\tvar cached: bool = Settings.cut(\"cut_ui_style_cache\")\n"
    "\tvar key: Array = [col, int(radius), int(border), border_col]\n"
    "\tif cached:\n"
    "\t\tvar hit: StyleBoxFlat = _rounded_cache.get(key)\n"
    "\t\tif hit != null:\n"
    "\t\t\tci.draw_style_box(hit, r)\n"
    "\t\t\treturn\n"
    "\tvar sb: = StyleBoxFlat.new()\n"
    "\tsb.bg_color = col\n"
    "\tsb.set_corner_radius_all(int(radius))\n"
    "\tif border > 0.0:\n"
    "\t\tsb.set_border_width_all(int(border))\n"
    "\t\tsb.border_color = border_col\n"
    "\tsb.anti_aliasing = true\n"
    "\tif cached:\n"
    "\t\tif _rounded_cache.size() >= 128:\n"
    "\t\t\t_rounded_cache.clear()\n"
    "\t\t_rounded_cache[key] = sb\n"
    "\tci.draw_style_box(sb, r)\n")

# ---------------------------------------------------------------- 3. PartyOrbs
PO = "scripts/ui/party_orbs.gd"
sub(PO,
    "func _draw() -> void :\n"
    "\tvar k: = scale_factor()\n"
    "\tvar sb: = UiKit.pill(Color(UiKit.SLATE_900, panel_alpha()), UiKit.SLATE_700, 8)\n"
    "\tsb.set_border_width_all(2)\n",
    "var _sb_cut: = false\n"
    "var _sb_cache: Dictionary = {}\n"
    "\n\n"
    "## StyleBoxFlat reaproveitado por parametros; o desenho nunca altera o estilo devolvido.\n"
    "func _sbox(bg: Color, border: Color, radius: int, width: int) -> StyleBoxFlat:\n"
    "\tif not _sb_cut:\n"
    "\t\tvar fresh: = UiKit.pill(bg, border, radius)\n"
    "\t\tfresh.set_border_width_all(width)\n"
    "\t\treturn fresh\n"
    "\tvar key: Array = [bg, border, radius, width]\n"
    "\tvar hit: StyleBoxFlat = _sb_cache.get(key)\n"
    "\tif hit != null:\n"
    "\t\treturn hit\n"
    "\tvar sb: = UiKit.pill(bg, border, radius)\n"
    "\tsb.set_border_width_all(width)\n"
    "\tif _sb_cache.size() >= 96:\n"
    "\t\t_sb_cache.clear()\n"
    "\t_sb_cache[key] = sb\n"
    "\treturn sb\n"
    "\n\n"
    "func _draw() -> void :\n"
    "\t_sb_cut = Settings.cut(\"cut_party_orbs_cache\")\n"
    "\tvar k: = scale_factor()\n"
    "\tvar sb: = _sbox(Color(UiKit.SLATE_900, panel_alpha()), UiKit.SLATE_700, 8, 2)\n")
sub(PO,
    "\tvar sb: = UiKit.pill(bg, border, radius)\n\tsb.set_border_width_all(width if border.a > 0.0 else 0)\n\treturn sb\n",
    "\treturn _sbox(bg, border, radius, width if border.a > 0.0 else 0)\n")
sub(PO,
    "\tdraw_style_box(UiKit.pill(Color(\"020617\"), Color.TRANSPARENT, 2), r)\n",
    "\tdraw_style_box(_sbox(Color(\"020617\"), Color.TRANSPARENT, 2, 0), r)\n")
sub(PO,
    "\tdraw_style_box(UiKit.pill(col, Color.TRANSPARENT, 2), Rect2(r.position,",
    "\tdraw_style_box(_sbox(col, Color.TRANSPARENT, 2, 0), Rect2(r.position,")

# ---------------------------------------------------------------- 4a. dbg_v6.tload
DV = "scripts/dbg_v6.gd"
sub(DV,
    "func tload(path: String) -> Resource:\n\tvar t: = Time.get_ticks_usec()\n",
    "var _tl_lite: = -1\n"
    "\n\n"
    "func tload(path: String) -> Resource:\n"
    "\tif _tl_lite < 0:\n"
    "\t\t_tl_lite = 0 if (FileAccess.file_exists(\"user://cut_all_off\") or FileAccess.file_exists(\"user://no_cut_dbg_tload_lite\")) else 1\n"
    "\tif _tl_lite == 1 and not _on and not _b_active:\n"
    "\t\treturn ResourceLoader.load(path)\n"
    "\tvar t: = Time.get_ticks_usec()\n")
sub(DV, "const VERSION: = \"v12\"", "const VERSION: = \"v13\"")

# ---------------------------------------------------------------- 4b. prewarm: musica sem bloquear o quadro
PW = "scripts/front/prewarm.gd"
sub(PW,
    "\t\t\tawait get_tree().process_frame\n"
    "\t\t\tvar _tm: = Time.get_ticks_msec()\n"
    "\t\t\taudio.stream(\"music/\" + String(m))\n",
    "\t\t\tawait get_tree().process_frame\n"
    "\t\t\tvar _tm: = Time.get_ticks_msec()\n"
    "\t\t\tif Settings.cut(\"cut_music_async\"):\n"
    "\t\t\t\tvar _mp: String = \"res://assets/audio/music/%s.ogg\" % m\n"
    "\t\t\t\tvar _guard: = 0\n"
    "\t\t\t\twhile ResourceLoader.load_threaded_get_status(_mp) == ResourceLoader.THREAD_LOAD_IN_PROGRESS and _guard < 900:\n"
    "\t\t\t\t\tawait get_tree().process_frame\n"
    "\t\t\t\t\t_guard += 1\n"
    "\t\t\taudio.stream(\"music/\" + String(m))\n")

# ---------------------------------------------------------------- 5. _log_cuts
ST = "scripts/settings.gd"
sub(ST,
    "\tparts.append(\"cut_dbg_lite=%s\" % DbgTick.lite())\n",
    "\tfor k in [\"cut_cm_fastgate\", \"cut_cm_anim_lod\", \"cut_water_cache\", \"cut_ui_style_cache\", \"cut_party_orbs_cache\", \"cut_dbg_tload_lite\", \"cut_music_async\"]:\n"
    "\t\tparts.append(\"%s=%s\" % [k, cut(k)])\n"
    "\tparts.append(\"cut_dbg_lite=%s\" % DbgTick.lite())\n")

print("apply_v13: ok")
