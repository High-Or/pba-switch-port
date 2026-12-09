extends Node
## Prova do patch por HTTP no desktop (copia de medicao; autoload ativo com --testpatch).
## Espera o DevPatch montar o patch e confere, depois do boot completo, que:
##  - um script comum (scripts/spawn_point.gd) vem do patch (fonte presente e a constante PATCHED existe);
##  - um script de autoload (scripts/clock.gd) NAO e trocado (limite documentado: ja estava em cache).
## Com --testpatch-expect=off confere o inverso (sem patch montado: tudo do .pck base).

func _ready() -> void :
	if not "--testpatch" in OS.get_cmdline_user_args():
		set_process(false)
		return
	_run.call_deferred()


func _run() -> void :
	for i in 5:
		await get_tree().process_frame
	var expect_on: = not "--testpatch-expect=off" in OS.get_cmdline_user_args()
	var dp: Node = get_node_or_null("/root/DevPatch")
	print("[TPATCH] devpatch status=%s mounted=%s" % [dp.status if dp else "ausente", dp.mounted if dp else "-"])
	var sp: Variant = ResourceLoader.load("res://scripts/spawn_point.gd")
	var sp_patched: bool = sp is GDScript and (sp as GDScript).has_source_code() and (sp as GDScript).get_script_constant_map().has("PATCHED")
	var ck: Variant = ResourceLoader.load("res://scripts/clock.gd")
	var ck_base: bool = ck is GDScript and not (ck as GDScript).has_source_code()
	var user_pck: bool = FileAccess.file_exists("user://patch.pck")
	print("[TPATCH] spawn_point do patch=%s (esperado %s)" % [sp_patched, expect_on])
	print("[TPATCH] clock (autoload) segue do .pck base=%s (esperado true)" % ck_base)
	print("[TPATCH] user://patch.pck presente=%s (esperado %s)" % [user_pck, expect_on])
	var url_set: bool = dp != null and dp.url != ""
	var ok: bool = sp_patched == expect_on and ck_base and (not url_set or user_pck == expect_on)
	print("[TPATCH] %s" % ("PASSOU" if ok else "FALHOU"))
	get_tree().quit(0 if ok else 1)
