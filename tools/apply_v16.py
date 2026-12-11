"""v16 sobre a arvore v15b (work/port-v15b-mobile clonada em work/port-v16-mobile).

Cortes (todos desligaveis por --no-cut=<chave> ou user://no_<chave>; ver docs/OPT-V16.md):
  1. camera_rig: cut_fade_lite. _fade_buildings prepara eixos da camera, tan do pitch, viewport e fov uma
     vez por chamada e calcula o vao (_cam_span) num PackedFloat32Array reaproveitado. Mesmo resultado
     (inclusive o arredondamento em float32), sem alocacao por no.
  2. battle_hud: cut_move_btn_dirty. O laco que chama queue_redraw() em todo filho todo quadro deixa o
     MoveButton decidir, em chamada adiada (fim do quadro), se a assinatura (tudo o que _draw le) mudou.
     Animacao, safari e preparo redesenham sempre; rede de seguranca: redesenho forcado a cada 30 quadros.
  3. player: cut_focus_lite. _update_npc_focus le global_position e facing_vector() uma vez (copia exata
     da funcao com as duas leituras em variaveis locais).
  4. town_visitor: cut_companion_preload. O script npc_companion.gd sem cache vem por AsyncAssets.resource
     (carga em thread, como o resto do projeto) em vez de load() sincrono no quadro do spawn.
  5. transitions: log sempre ligado [DBG6] unload_free (ms, quadros, nos e objetos antes e depois) e
     cut_unload_reap (OPT-IN, padrao desligado): com a tela preta, tira a cena antiga da arvore e libera
     folhas em lotes de 6 ms por quadro antes do queue_free.
  6. versao dbg_v6 = v16 e _log_cuts com as chaves novas.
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


# ---------------------------------------------------------------- 1. camera_rig: cut_fade_lite
CR = "scripts/camera_rig.gd"
sub(CR,
    "\tvar at: = target.global_position if is_instance_valid(target) else f\n"
    "\tfor n in _fading.keys():\n",
    "\tvar at: = target.global_position if is_instance_valid(target) else f\n"
    "\tvar lite: = Settings.cut(\"cut_fade_lite\")\n"
    "\tif lite:\n"
    "\t\t_fl_prep()\n"
    "\tfor n in _fading.keys():\n")
sub(CR,
    "\t\tvar want: = _fade_target(n, f)\n",
    "\t\tvar want: = _fl_target(n, f) if lite else _fade_target(n, f)\n")
sub(CR,
    "\t\t\twant = maxf(want, _fade_target(n, target.global_position))\n",
    "\t\t\twant = maxf(want, _fl_target(n, target.global_position) if lite else _fade_target(n, target.global_position))\n")
sub(CR,
    "func _fade_buildings(delta: float) -> void :\n",
    "## cut_fade_lite: o que _fade_target/_in_battle_view recalculavam por no fica calculado uma vez por chamada.\n"
    "var _fl_d: = Vector3.ZERO\n"
    "var _fl_s: = Vector3.ZERO\n"
    "var _fl_tan: = 1.0\n"
    "var _fl_tree_tan: = 0.1\n"
    "var _fl_battle: = false\n"
    "var _fl_along: = 0.0\n"
    "var _fl_halfw: = 0.0\n"
    "var _fl_sp: = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])\n"
    "\n\n"
    "func _fl_prep() -> void :\n"
    "\tvar b: = global_transform.basis\n"
    "\t_fl_d = Vector3(b.z.x, 0.0, b.z.z).normalized()\n"
    "\t_fl_s = Vector3(b.x.x, 0.0, b.x.z).normalized()\n"
    "\t_fl_tan = tan(deg_to_rad(pitch_deg))\n"
    "\t_fl_tree_tan = maxf(tan(deg_to_rad(pitch_deg + _pitch_off)), 0.1)\n"
    "\t_fl_battle = _in_battle()\n"
    "\t_fl_along = cos(deg_to_rad(pitch_deg)) * _dist\n"
    "\tvar size: = get_viewport().get_visible_rect().size if is_inside_tree() else Vector2(16, 9)\n"
    "\tvar aspect: = maxf(size.x / maxf(size.y, 1.0), 16.0 / 9.0)\n"
    "\t_fl_halfw = _dist * tan(deg_to_rad(camera.fov) * 0.5) * aspect + 1.0\n"
    "\n\n"
    "## Igual a _cam_span(r, f, _fl_d, _fl_s), escrito em _fl_sp (float32, como o original) sem alocar.\n"
    "func _fl_span(r: Rect2, f: Vector3) -> void :\n"
    "\tvar d: = _fl_d\n"
    "\tvar s: = _fl_s\n"
    "\tvar cx: = r.position.x + r.size.x * 0.5 - f.x\n"
    "\tvar cz: = r.position.y + r.size.y * 0.5 - f.z\n"
    "\tvar hx: = r.size.x * 0.5\n"
    "\tvar hz: = r.size.y * 0.5\n"
    "\tvar ac: = cx * d.x + cz * d.z\n"
    "\tvar ar: = absf(hx * d.x) + absf(hz * d.z)\n"
    "\tvar sc: = cx * s.x + cz * s.z\n"
    "\tvar sr: = absf(hx * s.x) + absf(hz * s.z)\n"
    "\t_fl_sp[0] = ac - ar\n"
    "\t_fl_sp[1] = ac + ar\n"
    "\t_fl_sp[2] = sc - sr\n"
    "\t_fl_sp[3] = sc + sr\n"
    "\n\n"
    "func _fl_view(n: Node3D, f: Vector3) -> bool:\n"
    "\tvar r: Rect2\n"
    "\tif n.has_meta(\"rect\"):\n"
    "\t\tr = n.get_meta(\"rect\")\n"
    "\telse:\n"
    "\t\tvar p: = n.global_position\n"
    "\t\tr = Rect2(p.x - 1.0, p.z - 1.0, 2.0, 2.0)\n"
    "\t_fl_span(r, f)\n"
    "\tif _fl_sp[1] < 0.5 or _fl_sp[0] > _fl_along + 2.0:\n"
    "\t\treturn false\n"
    "\treturn _fl_sp[3] > - _fl_halfw and _fl_sp[2] < _fl_halfw\n"
    "\n\n"
    "## Mesma decisao de _fade_target, com os valores de _fl_prep().\n"
    "func _fl_target(n: Node3D, f: Vector3) -> float:\n"
    "\tvar d: = _fl_d\n"
    "\tvar s_axis: = _fl_s\n"
    "\tif n.is_in_group(\"fade_building\") and n.has_meta(\"rect\"):\n"
    "\t\tvar r: Rect2 = n.get_meta(\"rect\")\n"
    "\t\tvar height: float = n.get_meta(\"height\", 5.0)\n"
    "\t\t_fl_span(r, f)\n"
    "\t\tvar back_dist: = float(_fl_sp[0])\n"
    "\t\tvar hidden: bool = back_dist > 0.0 and back_dist < height / _fl_tan and _fl_sp[2] < 0.0 and _fl_sp[3] > 0.0\n"
    "\t\treturn 1.0 - building_alpha if hidden else 0.0\n"
    "\tif _fl_battle:\n"
    "\t\treturn 1.0 if _fl_view(n, f) else 0.0\n"
    "\tvar alpha: = float(n.get_meta(\"occluder_alpha\", tree_occluder_alpha)) if n.has_meta(\"tree_card\") else occluder_alpha\n"
    "\tif n.get_meta(\"fade_foreground\", false) and _fl_view(n, f):\n"
    "\t\treturn 1.0 - alpha\n"
    "\tvar p: = n.global_position\n"
    "\tvar off: = p - f\n"
    "\tvar along: = off.x * d.x + off.z * d.z\n"
    "\tvar side: = off.x * s_axis.x + off.z * s_axis.z\n"
    "\tvar cover: = along > 0.8 and along < _dist * 0.8\n"
    "\tif n.has_meta(\"rect\"):\n"
    "\t\tvar r2: Rect2 = n.get_meta(\"rect\")\n"
    "\t\tif r2.has_point(Vector2(f.x, f.z)):\n"
    "\t\t\tcover = true\n"
    "\t\telse:\n"
    "\t\t\t_fl_span(r2, f)\n"
    "\t\t\tif n.has_meta(\"tree_card\"):\n"
    "\t\t\t\tvar reach: = float(n.get_meta(\"height\", 100.0)) / _fl_tree_tan\n"
    "\t\t\t\tcover = _fl_sp[1] > 0.8 and _fl_sp[0] < minf(_dist * 0.8, reach)\n"
    "\t\t\tcover = cover and _fl_sp[2] < 0.0 and _fl_sp[3] > 0.0\n"
    "\telse:\n"
    "\t\tcover = cover and absf(side) < occluder_half_width\n"
    "\treturn 1.0 - alpha if cover else 0.0\n"
    "\n\n"
    "func _fade_buildings(delta: float) -> void :\n")

# ---------------------------------------------------------------- 2. battle_hud: cut_move_btn_dirty
BH = "scripts/ui/battle_hud.gd"
sub(BH,
    "\tfor c in get_children():\n"
    "\t\tc.queue_redraw()\n",
    "\tvar mbd: = Settings.cut(\"cut_move_btn_dirty\")\n"
    "\tfor c in get_children():\n"
    "\t\tif mbd and c is MoveButton:\n"
    "\t\t\tc.v16_redraw_if_dirty.call_deferred()\n"
    "\t\t\tcontinue\n"
    "\t\tc.queue_redraw()\n")
sub(BH,
    "\t\treturn 1.0 if _cooling or _hold_locked() else 0.0\n",
    "\t\treturn 1.0 if _cooling or _hold_locked() else 0.0\n"
    "\n"
    "\tvar _v16_sig: Array = []\n"
    "\tvar _v16_n: = 0\n"
    "\n"
    "\t## cut_move_btn_dirty: chamado adiado (depois de todos os _process do quadro e antes do desenho), para a\n"
    "\t## assinatura ver o estado final do quadro.\n"
    "\tfunc v16_redraw_if_dirty() -> void :\n"
    "\t\tif v16_needs_redraw():\n"
    "\t\t\tqueue_redraw()\n"
    "\n"
    "\t## Assinatura do que _draw le. Animacao (press, ready, ring, sweep, flash), safari e preparo de golpe\n"
    "\t## redesenham sempre; recarga entra como texto \"%.1f\" e largura exata da barra. Rede de seguranca:\n"
    "\t## redesenho forcado a cada 30 quadros.\n"
    "\tfunc v16_needs_redraw() -> bool:\n"
    "\t\t_v16_n += 1\n"
    "\t\tif _v16_n >= 30 or _press_t >= 0.0 or _ready_t >= 0.0 or _ring_t >= 0.0 or _sweep_t >= 0.0 or flash > 0.0 or Battle.safari != null:\n"
    "\t\t\t_v16_n = 0\n"
    "\t\t\t_v16_sig = []\n"
    "\t\t\treturn true\n"
    "\t\tvar t: = touch()\n"
    "\t\tvar s: Array = [size, visible, t, _touch_held() if t else false, showing_item, back, UiKit.version(), glyph()]\n"
    "\t\tif showing_item:\n"
    "\t\t\tvar iid: = item_id()\n"
    "\t\t\ts.append_array([iid, Game.item_count(iid) if iid != \"\" else 0])\n"
    "\t\telse:\n"
    "\t\t\tvar id: = move_id()\n"
    "\t\t\ts.append(id)\n"
    "\t\t\tvar p: Node = Battle.partner\n"
    "\t\t\tif id != \"\" and is_instance_valid(p):\n"
    "\t\t\t\tif p.combat.prepare_id == id and float(p.combat.prepare_t) > 0.0:\n"
    "\t\t\t\t\t_v16_sig = []\n"
    "\t\t\t\t\treturn true\n"
    "\t\t\t\tvar mv: = _move()\n"
    "\t\t\t\tvar cd: = float(cooldown_state()[0])\n"
    "\t\t\t\tvar cost: = pp_cost()\n"
    "\t\t\t\ts.append_array([p.get_instance_id(), p.pp_max >= cost, int(p.pp_max) <= 0, cost, p.stamina < Dex.fatigue(mv), \n"
    "\t\t\t\t\tp.selected_move == id, _cooling, _hold_locked(), _name(), is_mimic_slot(), String(mv.get(\"type\", \"normal\")), category(), \n"
    "\t\t\t\t\t\"%.1f\" % cd if cd > 0.0 else \"\", size.x * progress() if cd > 0.0 else -1.0])\n"
    "\t\tif s == _v16_sig:\n"
    "\t\t\treturn false\n"
    "\t\t_v16_sig = s\n"
    "\t\treturn true\n")

# ---------------------------------------------------------------- 3. player: cut_focus_lite
PY = "scripts/player.gd"
pt = read(PY)
head = "func _update_npc_focus() -> void :\n"
tail = "\telif hud and hud.has_method(\"hide_interact_prompt\"):\n\t\thud.hide_interact_prompt()\n"
assert pt.count(head) == 1
i0 = pt.index(head)
i1 = pt.index(tail, i0) + len(tail)
body = pt[i0 + len(head):i1]
assert body.count(" - global_position") == 7, body.count(" - global_position")
assert body.count("facing_vector()") == 6, body.count("facing_vector()")
lite = ("## cut_focus_lite: copia de _update_npc_focus com global_position e facing_vector() lidos uma vez.\n"
        "func _v16_focus_lite() -> void :\n"
        "\tvar me: = global_position\n"
        "\tvar fv: = facing_vector()\n"
        + body.replace(" - global_position", " - me").replace("facing_vector()", "fv"))
pt = (pt[:i0] + head
      + "\tif Settings.cut(\"cut_focus_lite\"):\n\t\t_v16_focus_lite()\n\t\treturn\n"
      + body + "\n\n" + lite + pt[i1:])
write(PY, pt)

# ---------------------------------------------------------------- 4. town_visitor: cut_companion_preload
TV = "scripts/world/town_visitor.gd"
sub(TV,
    "func _spawn_companion() -> void :\n"
    "\tif not is_inside_tree() or is_queued_for_deletion(): return\n",
    "const V16Async: = preload(\"res://scripts/async_assets.gd\")\n"
    "const V16_COMPANION: = \"res://scripts/world/npc_companion.gd\"\n"
    "\n"
    "func _spawn_companion() -> void :\n"
    "\tif not is_inside_tree() or is_queued_for_deletion(): return\n"
    "\t# cut_companion_preload: script sem cache vem por thread; o spawn espera quadros em vez de travar um.\n"
    "\t# _keep segura a referencia para o load() abaixo achar o script no cache.\n"
    "\tvar _keep: Resource = null\n"
    "\tif Settings.cut(\"cut_companion_preload\") and not ResourceLoader.has_cached(V16_COMPANION):\n"
    "\t\t_keep = await V16Async.resource(V16_COMPANION)\n"
    "\t\tif not is_inside_tree() or is_queued_for_deletion(): return\n")

# ---------------------------------------------------------------- 5. transitions: log de unload e cut_unload_reap
TR = "scripts/transitions.gd"
sub(TR,
    "\t\told.queue_free()\n"
    "\t\twhile is_instance_valid(old):\n"
    "\t\t\tawait get_tree().process_frame\n",
    "\t\tvar u_t0: = Time.get_ticks_msec()\n"
    "\t\tvar u_n0: = int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))\n"
    "\t\tvar u_o0: = int(Performance.get_monitor(Performance.OBJECT_COUNT))\n"
    "\t\tvar u_fr: = 0\n"
    "\t\tvar reap: = Settings.cut(\"cut_unload_reap\", false)\n"
    "\t\tif reap:\n"
    "\t\t\tawait _v16_reap(old)\n"
    "\t\tif is_instance_valid(old):\n"
    "\t\t\told.queue_free()\n"
    "\t\twhile is_instance_valid(old):\n"
    "\t\t\tawait get_tree().process_frame\n"
    "\t\t\tu_fr += 1\n"
    "\t\tprint(\"[DBG6] unload_free ms=%d quadros=%d nos=%d->%d objetos=%d->%d reap=%s\" % [Time.get_ticks_msec() - u_t0, u_fr, \n"
    "\t\t\tu_n0, int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)), u_o0, int(Performance.get_monitor(Performance.OBJECT_COUNT)), reap])\n")
sub(TR,
    "func _unload_current() -> void :\n",
    "## cut_unload_reap (opt-in): so roda com a tela preta (_unload_current). Tira a cena antiga da arvore (nada\n"
    "## mais a acha por grupo ou caminho) e libera folhas em lotes de ate 6 ms por quadro; o resto sai no queue_free.\n"
    "func _v16_reap(old: Node) -> void :\n"
    "\tvar par: = old.get_parent()\n"
    "\tif par != null:\n"
    "\t\tpar.remove_child(old)\n"
    "\tvar t0: = Time.get_ticks_msec()\n"
    "\tvar freed: = 0\n"
    "\tvar frames: = 0\n"
    "\tvar worst: = 0.0\n"
    "\twhile is_instance_valid(old) and old.get_child_count() > 0:\n"
    "\t\tvar a: = Time.get_ticks_usec()\n"
    "\t\twhile old.get_child_count() > 0 and Time.get_ticks_usec() - a < 6000:\n"
    "\t\t\tvar n: Node = old\n"
    "\t\t\twhile n.get_child_count() > 0:\n"
    "\t\t\t\tn = n.get_child(n.get_child_count() - 1)\n"
    "\t\t\tn.free()\n"
    "\t\t\tfreed += 1\n"
    "\t\tworst = maxf(worst, (Time.get_ticks_usec() - a) / 1000.0)\n"
    "\t\tframes += 1\n"
    "\t\tawait get_tree().process_frame\n"
    "\tprint(\"[DBG6] unload_reap nos=%d quadros=%d pior_ms=%.1f total_ms=%d\" % [freed, frames, worst, Time.get_ticks_msec() - t0])\n"
    "\n\n"
    "func _unload_current() -> void :\n")

# ---------------------------------------------------------------- 6. versao e _log_cuts
DV = "scripts/dbg_v6.gd"
sub(DV, "const VERSION: = \"v15b\"", "const VERSION: = \"v16\"")
ST = "scripts/settings.gd"
sub(ST,
    "\tfor k in [\"cut_loading_stage\", \"cut_party_orbs_dirty\", \"cut_grass_grid2\", \"cut_focus_prefilter\", \"cut_nameplate_lv\", \"cut_rim_normal_cache\"]:\n"
    "\t\tparts.append(\"%s=%s\" % [k, cut(k)])\n",
    "\tfor k in [\"cut_loading_stage\", \"cut_party_orbs_dirty\", \"cut_grass_grid2\", \"cut_focus_prefilter\", \"cut_nameplate_lv\", \"cut_rim_normal_cache\"]:\n"
    "\t\tparts.append(\"%s=%s\" % [k, cut(k)])\n"
    "\tfor k in [\"cut_fade_lite\", \"cut_move_btn_dirty\", \"cut_focus_lite\", \"cut_companion_preload\"]:\n"
    "\t\tparts.append(\"%s=%s\" % [k, cut(k)])\n"
    "\tparts.append(\"cut_unload_reap=%s\" % cut(\"cut_unload_reap\", false))\n")

print("apply_v16: ok")
