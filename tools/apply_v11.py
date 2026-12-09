"""v11 sobre uma pasta que ja tem apply_v6 .. apply_v10 aplicados.
Uso: python3 -I tools/apply_v11.py <pasta do projeto>
Itens (ver docs/OPT-V11.md):
  1. telemetria: dbg_v6/DbgTick so ficam ativos com data/dbg (cut_dbg_lite); dedupe do ErrLog; P1Prof liga com data/p1.
  2. origem dos ~50 mil erros: limite de 256 timestamps de GPU; project.godot sobe para 1024.
  3. criaturas: orcamento do creature_manager tambem para tier 0 sem papel de jogo (cut_cm_budget_t0).
  4. spawn_zone: preenchimento inicial fatiado e no maximo um respawn por tick (cut_spawn_slice).
  5. streaming: especies de follower_species preparadas fora do quadro (cut_prep_followers).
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


# ---------------------------------------------------------------- 1. telemetria so com data/dbg
sub("scripts/dbg_tick.gd",
    """static func _active() -> bool:
	return OS.get_name() == "Switch" or "--dbg-tick" in OS.get_cmdline_user_args()
""",
    """static func _active() -> bool:
	if "--dbg-tick" in OS.get_cmdline_user_args():
		return true
	if OS.get_name() != "Switch":
		return false
	return not lite() or FileAccess.file_exists("user://dbg") or FileAccess.file_exists("user://dbg_v6")


## cut_dbg_lite: no Switch, a telemetria pesada (DbgV6, log em arquivo) so liga com data/dbg. data/no_cut_dbg_lite
## ou data/cut_all_off devolvem o comportamento da v10 (sempre ligada).
static func lite() -> bool:
	return not FileAccess.file_exists("user://no_cut_dbg_lite") and not FileAccess.file_exists("user://cut_all_off")
""")

sub("scripts/dbg_v6.gd",
    "\t_ls_next_ms = now + LAST_STATE_EVERY_MS\n",
    "\t_ls_next_ms = now + (LAST_STATE_EVERY_MS * 5 if (not _on and DbgTick.lite()) else LAST_STATE_EVERY_MS)\n")

# ErrLog: depois de 200 repeticoes do mesmo arquivo:linha so conta (a v10 gastou 3,2 s em 49669 chamadas).
sub("scripts/dbg_v6.gd",
    "\tvar mu: = Mutex.new()\n",
    "\tvar mu: = Mutex.new()\n\tvar _rep: = {}\n")
sub("scripts/dbg_v6.gd",
    """		var msg: = (rationale if rationale != "" else code)
""",
    """		var _rk: = "%s:%d" % [file, line]
		mu.lock()
		var _rn: int = int(_rep.get(_rk, 0)) + 1
		_rep[_rk] = _rn
		if _rn > 200:
			counts[kind] = int(counts[kind]) + 1
			mu.unlock()
			return
		mu.unlock()
		var msg: = (rationale if rationale != "" else code)
""")
sub("scripts/dbg_v6.gd", 'const VERSION: = "v10"', 'const VERSION: = "v11"')

sub("scripts/perf/p1_prof.gd",
    '\t\tif OS.get_environment("P1_PERF") == "1":\n',
    '\t\tif OS.get_environment("P1_PERF") == "1" or FileAccess.file_exists("user://p1"):\n')

# ---------------------------------------------------------------- 2. limite de timestamps de GPU
pg = read("project.godot")
assert "max_timestamp_query_elements" not in pg
if not pg.endswith("\n"):
    pg += "\n"
write("project.godot", pg + "\n[debug]\n\nsettings/profiler/max_timestamp_query_elements=1024\n")

# ---------------------------------------------------------------- 3. creature_manager: orcamento tambem no tier 0 livre
sub("scripts/creature_manager.gd",
    "var _cb_cut: bool = false\n",
    "var _cb_cut: bool = false\nvar _cb0_cut: bool = false\n")
sub("scripts/creature_manager.gd",
    '\t\t_cb_cut = Settings.cut("cut_cm_budget")\n',
    '\t\t_cb_cut = Settings.cut("cut_cm_budget")\n\t\t_cb0_cut = _cb_cut and Settings.cut("cut_cm_budget_t0")\n')
sub("scripts/creature_manager.gd",
    """		if _cb_cut and t >= 1 and Time.get_ticks_usec() - _cb_t0 > _cb_budget:
			var _dn: int = int(_cb_defer.get(id, 0))
			if _dn < 4:
""",
    """		if _cb_cut and Time.get_ticks_usec() - _cb_t0 > _cb_budget and (t >= 1 or (_cb0_cut and not (c.has_method("sim_tier_locked") and c.sim_tier_locked()))):
			var _dn: int = int(_cb_defer.get(id, 0))
			if _dn < (4 if t >= 1 else 2):
""")

# ---------------------------------------------------------------- 4. spawn_zone
sub("scripts/spawn_zone.gd",
    """		_fill_frame = Engine.get_physics_frames()
		_filled = true
		_pending.clear()
		var guard: = 0
""",
    """		_fill_frame = Engine.get_physics_frames()
		if Settings.cut("cut_spawn_slice"):
			if _fill_slice():
				_filled = true
			return
		_filled = true
		_pending.clear()
		var guard: = 0
""")
sub("scripts/spawn_zone.gd",
    """	for i in range(_pending.size() - 1, -1, -1):
		_pending[i] -= delta
		if _pending[i] > 0.0:
			continue
		if _live() >= max_alive:
			continue
		var n: = _spawn(true)
""",
    """	var _sp_done: = false
	for i in range(_pending.size() - 1, -1, -1):
		_pending[i] -= delta
		if _pending[i] > 0.0:
			continue
		if _live() >= max_alive:
			continue
		if _sp_done and Settings.cut("cut_spawn_slice"):
			continue
		var n: = _spawn(true)
		_sp_done = true
""")
sub("scripts/spawn_zone.gd",
    "func _near_player(pos: Vector3) -> bool:\n",
    """const FILL_SLICE_US: = 6000
var _fs_guard: = 0
var _fs_herds: = 0


## Preenchimento inicial em fatias de ~6 ms por tick (cut_spawn_slice). Mesma logica do preenchimento da v10:
## criaturas soltas ate max_alive, depois max_herds() manadas. Devolve true quando terminou.
func _fill_slice() -> bool:
	var t0: = Time.get_ticks_usec()
	_pending.clear()
	while _live() < max_alive and _fs_guard < max_alive + 2:
		_fs_guard += 1
		if _spawn(false) <= 0:
			_fs_guard = max_alive + 2
			break
		if Time.get_ticks_usec() - t0 > FILL_SLICE_US:
			return false
	var hn: = max_herds()
	while _fs_herds < hn:
		_fs_herds += 1
		_spawn_herd(false)
		if _fs_herds < hn and Time.get_ticks_usec() - t0 > FILL_SLICE_US:
			return false
	_pending.clear()
	_fs_guard = 0
	_fs_herds = 0
	return true


func _near_player(pos: Vector3) -> bool:
""")

# ---------------------------------------------------------------- 5. follower_species preparado fora do quadro
sub("scripts/encounters.gd",
    """			if key == "species" and value is String and value != "":
				species[value] = true
""",
    """			if key == "species" and value is String and value != "":
				species[value] = true
			elif key == "follower_species" and value is String and value != "" and Settings.cut("cut_prep_followers"):
				species[value] = true
""")

# ---------------------------------------------------------------- lista de cortes no log
sub("scripts/settings.gd",
    "\tfor k in [\"cut_reap_deep\", \"cut_postfx_off\"]:\n\t\tparts.append(\"%s=%s\" % [k, cut(k, false)])\n",
    "\tfor k in [\"cut_reap_deep\", \"cut_postfx_off\"]:\n\t\tparts.append(\"%s=%s\" % [k, cut(k, false)])\n"
    "\tfor k in [\"cut_cm_budget_t0\", \"cut_spawn_slice\", \"cut_prep_followers\"]:\n"
    "\t\tparts.append(\"%s=%s\" % [k, cut(k)])\n"
    "\tparts.append(\"cut_dbg_lite=%s\" % DbgTick.lite())\n")
print("apply_v11 ok")
