#!/usr/bin/env python3
"""Aplica as mudancas de docs/CHANGES.md numa copia do projeto recuperado.

Uso: python3 -I tools/apply_changes.py <pasta_do_projeto_copia>
Cada substituicao exige exatamente 1 ocorrencia; senao aborta (sem escrita parcial por arquivo).
"""
import os
import re
import shutil
import sys

root = sys.argv[1]


def p(rel):
    return os.path.join(root, rel)


def sub(rel, old, new, count=1):
    s = open(p(rel), encoding="utf-8").read()
    n = s.count(old)
    if n != count:
        sys.exit("FALHA %s: esperado %d ocorrencia(s), achei %d de:\n%s" % (rel, count, n, old))
    open(p(rel), "w", encoding="utf-8").write(s.replace(old, new))
    print("ok", rel)


# ---- remover addons de dev e extensoes nativas ----
for d in ("addons/beckett", "addons/duckpanel", "addons/discord-rpc-gd", "addons/webrtc_native"):
    shutil.rmtree(p(d), ignore_errors=False)
    print("removido", d)
if os.path.isdir(p("addons")) and not os.listdir(p("addons")):
    os.rmdir(p("addons"))
for f in (".godot/extension_list.cfg", ".godot/global_script_class_cache.cfg"):
    if os.path.exists(p(f)):
        os.remove(p(f))

# ---- project.godot ----
sub("project.godot", 'Duckpanel="*uid://b34qbf3vt2wch"\n', "")
sub("project.godot", "[beckett]\n\neffort_schema=2\ndock_revealed=true\nauto_reload_scenes=true\n\n", "")
sub("project.godot", "[discord_rpc_gd]\n\nauto_enabled_plugin=true\n\n", "")
sub("project.godot", '[editor_plugins]\n\nenabled=PackedStringArray("res://addons/duckpanel/plugin.cfg")\n\n', "")

# ---- (a) stub de Discord ----
open(p("scripts/discord_presence.gd"), "w", encoding="utf-8").write('''extends Node

# Presenca do Discord indisponivel neste build: nao ha extensao nativa. Mantem a API publica
# (available, asset_key) usada por outros scripts.

var available: = false

static func asset_key(species: String) -> String:
	var out: = ""
	for c in species.to_lower().replace("'", "").replace(".", ""):
		out += c if (c >= "a" and c <= "z") or (c >= "0" and c <= "9") else "_"
	while out.contains("__"):
		out = out.replace("__", "_")
	return out.trim_prefix("_").trim_suffix("_")

func _ready() -> void :
	set_process(false)
''')
print("ok scripts/discord_presence.gd")

# links externos: OS.shell_open nao abre navegador no Switch
sub("scripts/front/main_menu.gd",
    'const LINK_ITEMS: = [{"id": "devlog", "label": "DEVLOG (PATREON)"}, \n\t{"id": "community", "label": "COMMUNITY (DISCORD)"}, {"id": "credits", "label": "CREDITS"}]',
    'const LINK_ITEMS: = [{"id": "credits", "label": "CREDITS"}]')
sub("scripts/front/save_slots_menu.gd",
    '\t{"id": "discord", "label": "DISCORD"}, \n\t{"id": "patreon", "label": "PATREON"}, \n', "")

# ---- (b) WebRTC / net_link ----
sub("scripts/net/net_link.gd",
    "func start(ice_servers: Array, offerer: bool) -> int:\n\t_pc = WebRTCPeerConnection.new()",
    "static func available() -> bool:\n\treturn OS.get_name() != \"Switch\" and ClassDB.can_instantiate(\"WebRTCPeerConnection\")\n\n\n"
    "func start(ice_servers: Array, offerer: bool) -> int:\n\tif not NetLink.available():\n\t\treturn ERR_UNAVAILABLE\n\t_pc = WebRTCPeerConnection.new()")
sub("scripts/net/net.gd", '"full", "kind", "version", "http", "cancelled"]', '"full", "kind", "version", "http", "cancelled", "unsupported"]')
sub("scripts/net/net.gd",
    "func host(kind_: String, pin_: String) -> void :\n\tif busy() or not NetCodec.valid_pin(pin_):\n\t\treturn\n",
    "func host(kind_: String, pin_: String) -> void :\n\tif not NetLink.available():\n\t\tclosed.emit(\"unsupported\")\n\t\treturn\n\tif busy() or not NetCodec.valid_pin(pin_):\n\t\treturn\n")
sub("scripts/net/net.gd",
    "func join(kind_: String, id: String, pin_: String) -> void :\n\tif busy() or not NetCodec.valid_pin(pin_):\n\t\treturn\n",
    "func join(kind_: String, id: String, pin_: String) -> void :\n\tif not NetLink.available():\n\t\tclosed.emit(\"unsupported\")\n\t\treturn\n\tif busy() or not NetCodec.valid_pin(pin_):\n\t\treturn\n")
sub("scripts/ui/cable_club/cable_club_panel.gd",
    '{"id": "trade", "label": "TRADE", "disabled": Game.party.size() < 2}, \n\t\t\t{"id": "battle", "label": "BATTLE", "disabled": Game.party.size() < 2}, ',
    '{"id": "trade", "label": "TRADE", "disabled": Game.party.size() < 2 or not NetLink.available()}, \n\t\t\t{"id": "battle", "label": "BATTLE", "disabled": Game.party.size() < 2 or not NetLink.available()}, ')

# ---- (c)(d) controls.gd ----
C = "scripts/controls.gd"
sub(C, 'const ESSENTIAL: = ["pk_pause"',
    '''# Switch: a plataforma mapeia os botoes por posicao (JOY_BUTTON_A = botao de baixo = B do console).
# Confirmar/voltar seguem a convencao Nintendo: A (direita) confirma, B (baixo) volta.
const SWITCH_BTN_SWAP: = {JOY_BUTTON_A: JOY_BUTTON_B, JOY_BUTTON_B: JOY_BUTTON_A}
const SWITCH_SWAP_ACTIONS: = ["pk_ok", "pk_back", "evo_cancel", "interact", "inspect", "confirm"]

static func is_switch() -> bool:
	return OS.get_name() == "Switch"

static func default_btn(action: String, btn: int) -> int:
	if is_switch() and SWITCH_SWAP_ACTIONS.has(action):
		return int(SWITCH_BTN_SWAP.get(btn, btn))
	return btn

const ESSENTIAL: = ["pk_pause"''')
sub(C, "\t\t\tb.button_index = d.btn\n", "\t\t\tb.button_index = default_btn(String(action), d.btn)\n")
sub(C, '\t\t\tdata.append({"button": pad.btn})', '\t\t\tdata.append({"button": default_btn(action, pad.btn)})')
sub(C, 'static var _device: = "touch" if OS.has_feature("mobile") else "kb"',
    'static var _device: = "pad" if OS.get_name() == "Switch" else ("touch" if OS.has_feature("mobile") else "kb")')
sub(C, "const KEY_GLYPHS: =",
    '''# Rotulos fisicos do Switch (indice do Godot -> botao do console, mapeamento posicional).
const SWITCH_BUTTON_GLYPHS: = {
	JOY_BUTTON_A: "B", JOY_BUTTON_B: "A", JOY_BUTTON_X: "Y", JOY_BUTTON_Y: "X",
	JOY_BUTTON_LEFT_SHOULDER: "L", JOY_BUTTON_RIGHT_SHOULDER: "R",
	JOY_BUTTON_START: "+", JOY_BUTTON_BACK: "-",
	JOY_BUTTON_LEFT_STICK: "L3", JOY_BUTTON_RIGHT_STICK: "R3",
	JOY_BUTTON_DPAD_UP: "D-pad ↑", JOY_BUTTON_DPAD_DOWN: "D-pad ↓",
	JOY_BUTTON_DPAD_LEFT: "D-pad ←", JOY_BUTTON_DPAD_RIGHT: "D-pad →",
}
const SWITCH_AXIS_GLYPHS: = {
	JOY_AXIS_LEFT_X: "L Stick", JOY_AXIS_LEFT_Y: "L Stick",
	JOY_AXIS_RIGHT_X: "R Stick", JOY_AXIS_RIGHT_Y: "R Stick",
	JOY_AXIS_TRIGGER_LEFT: "ZL", JOY_AXIS_TRIGGER_RIGHT: "ZR",
}

static func button_glyphs() -> Dictionary:
	return SWITCH_BUTTON_GLYPHS if is_switch() else BUTTON_GLYPHS

static func axis_glyphs() -> Dictionary:
	return SWITCH_AXIS_GLYPHS if is_switch() else AXIS_GLYPHS

static func stick_label() -> String:
	return "L Stick" if is_switch() else "L-stick"

const KEY_GLYPHS: =''')
sub(C, "\t\treturn String(BUTTON_GLYPHS.get(ev.button_index, ev.as_text()))", "\t\treturn String(button_glyphs().get(ev.button_index, ev.as_text()))")
sub(C, "\t\treturn String(AXIS_GLYPHS.get(ev.axis, ev.as_text()))", "\t\treturn String(axis_glyphs().get(ev.axis, ev.as_text()))")
sub(C, 'if ev is InputEventJoypadButton and BUTTON_GLYPHS.get(ev.button_index, "").begins_with("D-pad"):',
    'if ev is InputEventJoypadButton and button_glyphs().get(ev.button_index, "").begins_with("D-pad"):')
sub(C, 'if e is InputEventJoypadButton and BUTTON_GLYPHS.get(e.button_index, "").begins_with("D-pad"):',
    'if e is InputEventJoypadButton and button_glyphs().get(e.button_index, "").begins_with("D-pad"):')

sub("scripts/ui/controls_screen.gd", '\t\treturn PackedStringArray(["L-stick"])', "\t\treturn PackedStringArray([Controls.stick_label()])")
# fisica: o template Switch nao inclui Jolt (modulo desligado na base); usar o motor padrao
sub("project.godot", '3d/physics_engine="Jolt Physics"', '3d/physics_engine="GodotPhysics3D"')
print("TUDO OK")
