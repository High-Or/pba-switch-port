"""Acrescenta o harness mac_battle.gd como autoload em uma copia de medicao (nunca em entrega).
Uso: python3 -I tools/apply_measure.py <pasta do projeto> <tools/mac_battle.gd>
"""
import shutil, sys, os
root, src = sys.argv[1], sys.argv[2]
shutil.copy(src, os.path.join(root, "scripts/mac_battle.gd"))
p = os.path.join(root, "project.godot")
t = open(p, encoding="utf-8").read()
old = 'DbgTick="*res://scripts/dbg_tick.gd"\n'
assert t.count(old) == 1
open(p, "w", encoding="utf-8").write(t.replace(old, old + 'MacBattle="*res://scripts/mac_battle.gd"\n'))
print("measure ok")
