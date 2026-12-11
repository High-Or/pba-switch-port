"""v15 sobre uma pasta que ja tem apply_v6 .. apply_v14 aplicados.
Uso: python3 -I tools/apply_v15.py <pasta do projeto>
Itens (ver docs/OPT-V15.md):
  1. Settings.cut le argumentos de linha de comando: --cut=<chave>[,<chave>] liga, --no-cut=<chave> desliga,
     --no-cut=all equivale a data/cut_all_off. Argumento vence arquivo. Log [DBG6] cut_src com a origem.
  2. loading: cut_loading_stage. PkLoading.stage() so redesenha quando muda o que aparece (percentual ou
     barra em 1 px). transitions._change_scene chama stage() todo quadro.
  3. PartyOrbs: cut_party_orbs_dirty. _process deixa de chamar queue_redraw() todo quadro; redesenha quando
     muda a assinatura do que _draw usa, ou todo quadro enquanto ha animacao.
  4. cidade: cut_grass_grid2 (grade de candidatos do tall_grass refeita a cada 2 quadros; jogador e
     companheiros sempre com posicao do quadro), cut_focus_prefilter (player._update_npc_focus descarta por
     distancia antes das chamadas de metodo), cut_nameplate_lv (nivel de criador lido uma vez por quadro).
  5. troca de zona: cut_rim_normal_cache (round_rim.build calcula a normal de cada vertice uma vez).
  6. versao dbg_v6 = v15 e _log_cuts com as chaves novas.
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


# ---------------------------------------------------------------- 1. Settings.cut por argumento
ST = "scripts/settings.gd"
sub(ST,
    "var _cut_fast_on: Dictionary = {}\nvar _cut_fast_off: Dictionary = {}\n",
    "var _cut_fast_on: Dictionary = {}\nvar _cut_fast_off: Dictionary = {}\n"
    "## Argumentos --cut=<chave> e --no-cut=<chave> (antes ou depois de \"--\"); vencem os arquivos em data/.\n"
    "var _cut_args: Dictionary = {}\n"
    "var _cut_args_all_off: = false\n"
    "var _cut_args_read: = false\n"
    "var _cut_args_raw: PackedStringArray = []\n"
    "var _cut_src: Dictionary = {}\n"
    "\n\n"
    "func _read_cut_args() -> void :\n"
    "\t_cut_args_read = true\n"
    "\tvar all: PackedStringArray = OS.get_cmdline_args()\n"
    "\tall.append_array(OS.get_cmdline_user_args())\n"
    "\tfor a in all:\n"
    "\t\tvar on: bool = String(a).begins_with(\"--cut=\")\n"
    "\t\tif not on and not String(a).begins_with(\"--no-cut=\"):\n"
    "\t\t\tcontinue\n"
    "\t\t_cut_args_raw.append(a)\n"
    "\t\tfor k in a.substr(a.find(\"=\") + 1).split(\",\", false):\n"
    "\t\t\tvar key: String = String(k).strip_edges()\n"
    "\t\t\tif key == \"all\":\n"
    "\t\t\t\tif not on:\n"
    "\t\t\t\t\t_cut_args_all_off = true\n"
    "\t\t\telif key != \"\":\n"
    "\t\t\t\t_cut_args[key] = on\n")
sub(ST,
    "\tvar v: = false\n"
    "\tif FileAccess.file_exists(\"user://cut_all_off\") or FileAccess.file_exists(\"user://no_\" + key):\n"
    "\t\tv = false\n"
    "\telif FileAccess.file_exists(\"user://\" + key):\n"
    "\t\tv = true\n"
    "\telse:\n"
    "\t\tv = default_on and switch_like()\n"
    "\tfast[key] = v\n",
    "\tvar v: = false\n"
    "\tif not _cut_args_read:\n"
    "\t\t_read_cut_args()\n"
    "\tvar src: = \"padrao\"\n"
    "\tif _cut_args.has(key):\n"
    "\t\tv = bool(_cut_args[key])\n"
    "\t\tsrc = \"arg\"\n"
    "\telif _cut_args_all_off:\n"
    "\t\tv = false\n"
    "\t\tsrc = \"arg:all\"\n"
    "\telif FileAccess.file_exists(\"user://cut_all_off\") or FileAccess.file_exists(\"user://no_\" + key):\n"
    "\t\tv = false\n"
    "\t\tsrc = \"arquivo\"\n"
    "\telif FileAccess.file_exists(\"user://\" + key):\n"
    "\t\tv = true\n"
    "\t\tsrc = \"arquivo\"\n"
    "\telse:\n"
    "\t\tv = default_on and switch_like()\n"
    "\tfast[key] = v\n"
    "\t_cut_src[key] = src\n")

# ---------------------------------------------------------------- 2. PkLoading.stage sem redesenho repetido
PL = "scripts/ui/kit/pk_loading.gd"
sub(PL,
    "var _n2d: = false\n",
    "var _n2d: = false\n"
    "var _stage_cut: = false\n"
    "var _drawn_key: Array = []\n")
sub(PL,
    "\t_n2d = _cache and Settings.cut(\"cut_loading_n2d\")\n",
    "\t_n2d = _cache and Settings.cut(\"cut_loading_n2d\")\n"
    "\t_stage_cut = Settings.cut(\"cut_loading_stage\")\n")
sub(PL,
    "func stage(f: float) -> void :\n"
    "\tprogress = clampf(f, 0.0, 1.0) if f < 1.0 else -1.0\n"
    "\t_redraw()\n",
    "func stage(f: float) -> void :\n"
    "\tprogress = clampf(f, 0.0, 1.0) if f < 1.0 else -1.0\n"
    "\tif _stage_cut and _stage_key() == _drawn_key:\n"
    "\t\treturn\n"
    "\t_redraw()\n"
    "\n\n"
    "## cut_loading_stage: o que _draw mostra do progresso (modo, percentual inteiro, barra em 1 px).\n"
    "func _stage_key() -> Array:\n"
    "\tif progress < 0.0:\n"
    "\t\treturn [false]\n"
    "\treturn [true, int(round(progress * 100.0)), int(round(progress * (size.x - 66.0))), size]\n")
sub(PL,
    "func _draw() -> void :\n"
    "\tUiDraw.glass(self, Rect2(Vector2.ZERO, size), 0.72, 14)\n",
    "func _draw() -> void :\n"
    "\t_drawn_key = _stage_key()\n"
    "\tUiDraw.glass(self, Rect2(Vector2.ZERO, size), 0.72, 14)\n")

# ---------------------------------------------------------------- 3. PartyOrbs: redesenho por assinatura
PO = "scripts/ui/party_orbs.gd"
sub(PO,
    "\t\t_name_t.erase(i)\n"
    "\tqueue_redraw()\n",
    "\t\t_name_t.erase(i)\n"
    "\tif not Settings.cut(\"cut_party_orbs_dirty\"):\n"
    "\t\tqueue_redraw()\n"
    "\t\treturn\n"
    "\tvar sig: = _dirty_sig()\n"
    "\tif bool(sig[sig.size() - 1]) or sig != _last_sig:\n"
    "\t\t_last_sig = sig\n"
    "\t\tqueue_redraw()\n"
    "\n\n"
    "var _last_sig: Array = []\n"
    "var _costs_key: Dictionary = {}\n"
    "var _costs_val: Dictionary = {}\n"
    "\n\n"
    "## cut_party_orbs_dirty: tudo o que _draw le; barras de HP e PP em 1 px. Ultimo item: ha animacao\n"
    "## (barra de HP andando, flash, nome, evolucao, luta, pulso de PP em REST) e o quadro redesenha sempre.\n"
    "func _dirty_sig() -> Array:\n"
    "\tvar k: = scale_factor()\n"
    "\tvar touch: = ControlsScript.is_touch()\n"
    "\tvar pad: = ControlsScript.is_pad()\n"
    "\tvar anim: = not _name_t.is_empty()\n"
    "\tvar q: = TILE * k\n"
    "\tvar s: Array = [visible, k, touch, pad, UiKit.version(), _hover, _orbs.size(), Game.party.size()]\n"
    "\tfor i in _orbs.size():\n"
    "\t\tvar mon = Game.party[i]\n"
    "\t\tvar o: Dictionary = _orbs[i]\n"
    "\t\tvar st: = orb_state(i)\n"
    "\t\tif float(o.flash) > 0.0 or float(o.hp_shown) != float(o.hp) or st == \"evolving\" or st == \"fighting\":\n"
    "\t\t\tanim = true\n"
    "\t\tvar pool: = _pp_pool(i, mon)\n"
    "\t\tvar mk: = hash(mon.moves)\n"
    "\t\tif not _costs_key.has(i) or int(_costs_key[i]) != mk:\n"
    "\t\t\t_costs_key[i] = mk\n"
    "\t\t\t_costs_val[i] = _pp_costs(mon)\n"
    "\t\tvar pst: = PpWarning.state(pool.x, pool.y, _costs_val[i])\n"
    "\t\tif pst == PpWarning.REST and st != \"fainted\":\n"
    "\t\t\tanim = true\n"
    "\t\ts.append_array([st, int(round(float(o.hp_shown) * q)), UiKit.hp_color(float(o.hp)), \n"
    "\t\t\tint(round(PpWarning.pp_ratio(pool.x, pool.y) * q)), pst, mon.level, mon.display_name, mon.art_species, \n"
    "\t\t\tmon.species, mon.shiny, mon.default_wild, mon.default_assist, is_controlled(i)])\n"
    "\t\tif not pad and not touch:\n"
    "\t\t\ts.append(ControlsScript.key_label(\"party_%d\" % (i + 1)))\n"
    "\ts.append(anim)\n"
    "\treturn s\n")

# ---------------------------------------------------------------- 4a. tall_grass: grade a cada 2 quadros
TG = "scripts/tall_grass.gd"
sub(TG,
    "static var _grid: = {}\n",
    "static var _grid: = {}\n"
    "## cut_grass_grid2: quantos candidatos do inicio de _cand (jogador e companheiros) sao testados direto.\n"
    "static var _fresh_n: = 0\n"
    "static var _grid2: = -1\nstatic var _built: = -1\n")
sub(TG,
    "\tvar hits: Array = []\n"
    "\tfor k in _keys:\n"
    "\t\tvar bucket = _grid.get(k)\n"
    "\t\tif bucket == null:\n"
    "\t\t\tcontinue\n"
    "\t\tfor i in bucket:\n",
    "\tvar hits: Array = []\n"
    "\tvar fresh: = _fresh_n\n"
    "\tfor i in fresh:\n"
    "\t\tvar w0 = cand[i]\n"
    "\t\tif is_instance_valid(w0) and _near(w0.global_position, here, reach):\n"
    "\t\t\thits.append(i)\n"
    "\tfor k in _keys:\n"
    "\t\tvar bucket = _grid.get(k)\n"
    "\t\tif bucket == null:\n"
    "\t\t\tcontinue\n"
    "\t\tfor i in bucket:\n"
    "\t\t\tif i < fresh:\n"
    "\t\t\t\tcontinue\n")
sub(TG,
    "\tif f == _cand_frame:\n"
    "\t\treturn _cand\n"
    "\t_cand_frame = f\n",
    "\tif f == _cand_frame:\n"
    "\t\treturn _cand\n"
    "\tif _grid2 < 0:\n"
    "\t\t_grid2 = 1 if Settings.cut(\"cut_grass_grid2\") else 0\n"
    "\tif _grid2 == 1 and f == _built + 1 and not _cand.is_empty():\n"
    "\t\t# Quadro impar: reaproveita lista e grade do quadro anterior (celula de 16 m); jogador e\n"
    "\t\t# companheiros ficam fora da grade e sao testados com a posicao do quadro em _walkers_near.\n"
    "\t\t_cand_frame = f\n"
    "\t\treturn _cand\n"
    "\t_cand_frame = f\n"
    "\t_built = f\n"
    "\t_fresh_n = 0\n")
sub(TG,
    "\t\t\tif is_instance_valid(c) and c is Node3D:\n"
    "\t\t\t\t_cand.append(c)\n",
    "\t\t\tif is_instance_valid(c) and c is Node3D:\n"
    "\t\t\t\t_cand.append(c)\n"
    "\tif _grid2 == 1:\n"
    "\t\t_fresh_n = _cand.size()\n")

# ---------------------------------------------------------------- 4b. player._update_npc_focus: filtro por distancia
PY = "scripts/player.gd"
sub(PY,
    "\tvar best: Node3D = null\n"
    "\tvar best_d: = INF\n"
    "\tfor n in get_tree().get_nodes_in_group(\"npc\"):\n"
    "\t\tvar to: Vector3 = n.global_position - global_position\n"
    "\t\tto.y = 0.0\n",
    "\tvar best: Node3D = null\n"
    "\tvar best_d: = INF\n"
    "\tvar pre: = Settings.cut(\"cut_focus_prefilter\")\n"
    "\tfor n in get_tree().get_nodes_in_group(\"npc\"):\n"
    "\t\tvar to: Vector3 = n.global_position - global_position\n"
    "\t\tto.y = 0.0\n"
    "\t\t# focus_reach: 2,0 (padrao), 2,2 (bench_seat) ou 3,4 (static_mon); acima de FOCUS_MAX nunca foca.\n"
    "\t\tif pre and to.length_squared() >= FOCUS_MAX * FOCUS_MAX:\n"
    "\t\t\tcontinue\n")
sub(PY,
    "\t\tfor w in get_tree().get_nodes_in_group(\"wild\"):\n"
    "\t\t\tif not w.visible or not w.alive() or w.peace_timer > 0.0:\n"
    "\t\t\t\tcontinue\n",
    "\t\tfor w in get_tree().get_nodes_in_group(\"wild\"):\n"
    "\t\t\tif pre:\n"
    "\t\t\t\tvar tq: Vector3 = w.global_position - global_position\n"
    "\t\t\t\tif tq.x * tq.x + tq.z * tq.z >= ENGAGE_RANGE_WATER * ENGAGE_RANGE_WATER:\n"
    "\t\t\t\t\tcontinue\n"
    "\t\t\tif not w.visible or not w.alive() or w.peace_timer > 0.0:\n"
    "\t\t\t\tcontinue\n")
sub(PY,
    "const ENGAGE_RANGE_WATER: = 4.5\n",
    "const ENGAGE_RANGE_WATER: = 4.5\n"
    "const FOCUS_MAX: = 3.5\n")

# ---------------------------------------------------------------- 4c. wild_nameplate: nivel de criador por quadro
WN = "scripts/ui/wild_nameplate.gd"
sub(WN,
    "\tvar lv: int = Game.state.breeder_level()\n"
    "\tif lv != _breeder_lv and body.mon != null:\n",
    "\tvar lv: int = _lv_now()\n"
    "\tif lv != _breeder_lv and body.mon != null:\n")
sub(WN,
    "static var _np_k: int = -1\n",
    "static var _lv_f: int = -1\n"
    "static var _lv_v: int = 0\n"
    "\n\n"
    "## cut_nameplate_lv: GameState.breeder_level() recalcula pela experiencia; uma leitura por quadro basta.\n"
    "static func _lv_now() -> int:\n"
    "\tif not Settings.cut(\"cut_nameplate_lv\"):\n"
    "\t\treturn Game.state.breeder_level()\n"
    "\tvar f: = Engine.get_process_frames()\n"
    "\tif f != _lv_f:\n"
    "\t\t_lv_f = f\n"
    "\t\t_lv_v = Game.state.breeder_level()\n"
    "\treturn _lv_v\n"
    "\n\n"
    "static var _np_k: int = -1\n")

# ---------------------------------------------------------------- 5. round_rim: normal por vertice uma vez
RR = "scripts/world/terrain/round_rim.gd"
sub(RR,
    "static func _normal(p: Dictionary, at: Vector3) -> Vector3:\n",
    "static var _nmemo: Dictionary = {}\n"
    "static var _nmemo_on: = false\n"
    "\n"
    "## cut_rim_normal_cache: o mesmo vertice aparece em ate 6 triangulos; a normal depende so da posicao.\n"
    "static func _normal_c(p: Dictionary, at: Vector3) -> Vector3:\n"
    "\tif not _nmemo_on:\n"
    "\t\treturn _normal(p, at)\n"
    "\tvar hit = _nmemo.get(at)\n"
    "\tif hit != null:\n"
    "\t\treturn hit\n"
    "\tvar n: = _normal(p, at)\n"
    "\t_nmemo[at] = n\n"
    "\treturn n\n"
    "\n"
    "static func _normal(p: Dictionary, at: Vector3) -> Vector3:\n")
sub(RR,
    "\t\tst.set_normal(_normal(p, verts[i]))\n",
    "\t\tst.set_normal(_normal_c(p, verts[i]))\n")
sub(RR,
    "\tif p.round_rim.get(\"fractured\", false): return ROCK.build(p)\n"
    "\tvar turf: = SurfaceTool.new()\n",
    "\tif p.round_rim.get(\"fractured\", false): return ROCK.build(p)\n"
    "\t_nmemo.clear()\n"
    "\t_nmemo_on = Settings.cut(\"cut_rim_normal_cache\")\n"
    "\tvar out: = _build_round(p)\n"
    "\t_nmemo.clear()\n"
    "\t_nmemo_on = false\n"
    "\treturn out\n"
    "\n"
    "static func _build_round(p: Dictionary) -> Dictionary:\n"
    "\tvar turf: = SurfaceTool.new()\n")

# ---------------------------------------------------------------- 6. versao e _log_cuts
DV = "scripts/dbg_v6.gd"
sub(DV, "const VERSION: = \"v14\"", "const VERSION: = \"v15\"")
sub(ST,
    "\"cut_loading_n2d\", \"cut_npc_buddy_lod\"]:\n\t\tparts.append(\"%s=%s\" % [k, cut(k)])\n",
    "\"cut_loading_n2d\", \"cut_npc_buddy_lod\"]:\n\t\tparts.append(\"%s=%s\" % [k, cut(k)])\n"
    "\tfor k in [\"cut_loading_stage\", \"cut_party_orbs_dirty\", \"cut_grass_grid2\", \"cut_focus_prefilter\", \"cut_nameplate_lv\", \"cut_rim_normal_cache\"]:\n"
    "\t\tparts.append(\"%s=%s\" % [k, cut(k)])\n")
sub(ST,
    "\tprint(\"[DBG6] cuts switch_like=%s os=%s %s\" % [switch_like(), OS.get_name(), \" \".join(parts)])\n",
    "\tprint(\"[DBG6] cuts switch_like=%s os=%s %s\" % [switch_like(), OS.get_name(), \" \".join(parts)])\n"
    "\tvar src: PackedStringArray = []\n"
    "\tfor k in _cut_src.keys():\n"
    "\t\tif _cut_src[k] != \"padrao\":\n"
    "\t\t\tsrc.append(\"%s=%s:%s\" % [k, _cut_fast_on.get(k, _cut_fast_off.get(k)), _cut_src[k]])\n"
    "\tprint(\"[DBG6] cut_src args=[%s] (demais: padrao) %s\" % [\" \".join(_cut_args_raw), \" \".join(src)])\n")

print("apply_v15: ok")
