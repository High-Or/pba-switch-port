"""v4 sobre uma copia de work/port-v3: renderer Mobile como base.
Uso: python3 -I tools/apply_v4.py <pasta do projeto>
"""
import os
import sys

root = sys.argv[1]


def sub(rel, old, new):
    p = os.path.join(root, rel)
    with open(p, encoding="utf-8") as f:
        text = f.read()
    assert text.count(old) == 1, "trecho nao unico ou ausente em %s: %r (%d)" % (rel, old[:60], text.count(old))
    with open(p, "w", encoding="utf-8") as f:
        f.write(text.replace(old, new))


# 1) renderer base = mobile. O Switch nao tem a feature "mobile" (get_identifier() = "nintendo_switch"),
#    entao o override padrao do motor rendering_method.mobile nunca vale la.
sub("project.godot", "[rendering]\n\n", '[rendering]\n\nrenderer/rendering_method="mobile"\n')

# 2) padrao de qualidade (so quando nao existe settings.cfg): Switch conta como mobile.
sub("scripts/settings.gd",
    'func default_quality(is_mobile: = OS.has_feature("mobile")) -> int:',
    'func default_quality(is_mobile: = OS.has_feature("mobile") or OS.get_name() == "Switch") -> int:')
print("apply_v4 ok")
