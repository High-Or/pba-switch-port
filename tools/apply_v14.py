"""v14 sobre uma pasta que ja tem apply_v6 .. apply_v13 aplicados.
Uso: python3 -I tools/apply_v14.py <pasta do projeto>
Itens (ver docs/OPT-V14.md):
  1. loading: cut_loading_n2d (a bola do PkLoading vira Node2D; girar um Node2D so troca a transformada,
     girar um Control chama queue_redraw() e redesenha a bola todo quadro).
  2. musica do boot: cut_music_async passa a opt-in (data/cut_music_async). Sem o arquivo, volta o
     carregamento sincrono da v12 (~0,5 s por faixa) em vez de esperar a fila de threads (~48 s na v13).
  3. companheiros de NPC (town_visitor, route_trainer): cut_npc_buddy_lod. Em modo FOLLOW, fora de
     batalha e sem conversa, entram nos tiers de distancia como criatura selvagem (perto do jogador
     continua tier 0, taxa cheia).
  4. versao dbg_v6 = v14 e _log_cuts com as chaves novas.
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


# ---------------------------------------------------------------- 1. PkLoading: bola em Node2D
PL = "scripts/ui/kit/pk_loading.gd"
sub(PL,
    "var _ball_node: Control\nvar _cache: = false\n",
    "var _ball_node: CanvasItem\nvar _cache: = false\nvar _n2d: = false\n")
sub(PL,
    "\tif _cache:\n"
    "\t\t_ball_node = Control.new()\n",
    "\t_n2d = _cache and Settings.cut(\"cut_loading_n2d\")\n"
    "\tif _n2d:\n"
    "\t\t# Node2D: set_rotation so atualiza a transformada; os comandos de desenho ficam em cache.\n"
    "\t\tvar n2: = Node2D.new()\n"
    "\t\tn2.draw.connect(_draw_ball_n2d)\n"
    "\t\t_ball_node = n2\n"
    "\t\tadd_child(n2)\n"
    "\t\tUiKit.connect_version(n2.queue_redraw)\n"
    "\telif _cache:\n"
    "\t\t_ball_node = Control.new()\n")
sub(PL,
    "func _draw_ball() -> void :\n",
    "func _draw_ball_n2d() -> void :\n"
    "\tUiDraw.item_icon(_ball_node, \"poke_ball\", Rect2(-11.0, -11.0, 22.0, 22.0))\n"
    "\n\n"
    "func _draw_ball() -> void :\n")
sub(PL,
    "\tif _cache:\n\t\t_ball_node.position = ball - Vector2(11.0, 11.0)\n",
    "\tif _n2d:\n\t\t_ball_node.position = ball\n"
    "\telif _cache:\n\t\t_ball_node.position = ball - Vector2(11.0, 11.0)\n")

# ---------------------------------------------------------------- 2. musica: cut_music_async opt-in
PW = "scripts/front/prewarm.gd"
sub(PW,
    "\t\t\tif Settings.cut(\"cut_music_async\"):\n",
    "\t\t\tif Settings.cut(\"cut_music_async\", false):\n")

# ---------------------------------------------------------------- 3. companheiros de NPC nos tiers
NC = "scripts/world/npc_companion.gd"
sub(NC,
    "func _follow_logic(_delta: float) -> Vector3:\n",
    "## cut_npc_buddy_lod: fora de batalha, sem conversa e seguindo o NPC, pode ter taxa reduzida longe do jogador.\n"
    "func buddy_lod_ok() -> bool:\n"
    "\treturn mode == Mode.FOLLOW and not _talking and not Battle.in_battle and not Game.cutscene and not Story.running\\\n"
    "\tand is_instance_valid(trainer) and not trainer.talking\n"
    "\n\n"
    "func _follow_logic(_delta: float) -> Vector3:\n")
CM = "scripts/creature_manager.gd"
sub(CM,
    "var _anim_cut: bool = false\n",
    "var _anim_cut: bool = false\n"
    "var _buddy_cut: bool = false\n")
sub(CM,
    "\t\t_anim_cut = Settings.cut(\"cut_cm_anim_lod\")\n",
    "\t\t_anim_cut = Settings.cut(\"cut_cm_anim_lod\")\n"
    "\t\t_buddy_cut = Settings.cut(\"cut_npc_buddy_lod\")\n")
sub(CM,
    "\t\t\tc.anim_lod = _anim_cut and t >= 3 and not c.sim_tier_locked()\n",
    "\t\t\tc.anim_lod = _anim_cut and t >= 3 and (not c.sim_tier_locked() or _buddy_free(c))\n")
sub(CM,
    "\tif c.has_method(\"sim_tier_locked\") and c.sim_tier_locked():\n\t\treturn 0\n",
    "\tif c.has_method(\"sim_tier_locked\") and c.sim_tier_locked() and not _buddy_free(c):\n\t\treturn 0\n")
sub(CM,
    "func _camera() -> Camera3D:\n",
    "## Companheiro de NPC liberado dos tiers (cut_npc_buddy_lod). Jogador perto continua tier 0 em _tier_for.\n"
    "func _buddy_free(c: Node) -> bool:\n"
    "\treturn _buddy_cut and c.has_method(\"buddy_lod_ok\") and c.buddy_lod_ok()\n"
    "\n\n"
    "func _camera() -> Camera3D:\n")

# ---------------------------------------------------------------- 4. versao e _log_cuts
DV = "scripts/dbg_v6.gd"
sub(DV, "const VERSION: = \"v13\"", "const VERSION: = \"v14\"")
ST = "scripts/settings.gd"
sub(ST,
    "\"cut_party_orbs_cache\", \"cut_dbg_tload_lite\", \"cut_music_async\"]:\n\t\tparts.append(\"%s=%s\" % [k, cut(k)])\n",
    "\"cut_party_orbs_cache\", \"cut_dbg_tload_lite\", \"cut_loading_n2d\", \"cut_npc_buddy_lod\"]:\n\t\tparts.append(\"%s=%s\" % [k, cut(k)])\n"
    "\tparts.append(\"cut_music_async=%s\" % cut(\"cut_music_async\", false))\n")

print("apply_v14: ok")
