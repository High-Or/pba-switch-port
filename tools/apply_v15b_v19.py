"""v15b para a arvore 0.9.0 (mesmo objetivo de tools/apply_v15b.py, ver docs/OPT-V15B.md e docs/OPT-V19.md).
Uso: python3 -I tools/apply_v15b_v19.py <pasta do projeto>

Diferenca da 0.9.0: o .pck 0.9.0 ja traz as mascaras de data/masks como PNG cru e sem .import, entao a arvore
recuperada nao tem .import nessa pasta. Sem .import, o editor 4.7.2 criaria um importer "texture" na
importacao e o export gravaria so o .ctex, e PathMask.decode (FileAccess + Image.load_png_from_buffer) nao
acharia o PNG. Aqui o .import "keep" e criado para cada PNG (35 na 0.9.0: 33 de caminho + 2 SDF de agua).
Se algum .import ja existir, tem de ser "texture" ou "keep"; o "texture" e trocado como na v15b original.
"""
import os
import re
import sys

root = sys.argv[1]
MASKS = "data/masks"
EXPECTED = 35  # .pck 0.9.0: 33 mascaras de caminho + 2 SDF de agua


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


KEEP = '[remap]\n\nimporter="keep"\n'
created = 0
changed = 0
removed = 0
for name in sorted(os.listdir(os.path.join(root, MASKS))):
    if not name.endswith(".png"):
        continue
    rel = "%s/%s.import" % (MASKS, name)
    if os.path.exists(os.path.join(root, rel)):
        txt = read(rel)
        if re.search(r'^importer="keep"$', txt, re.M):
            continue
        assert re.search(r'^importer="texture"$', txt, re.M), "importer inesperado em %s" % rel
        for dest in re.findall(r'"res://(\.godot/imported/[^"]+)"', txt):
            for victim in (dest, re.sub(r"\.ctex$", ".md5", dest)):
                fp = os.path.join(root, victim)
                if os.path.exists(fp):
                    os.remove(fp)
                    removed += 1
        changed += 1
    else:
        created += 1
    write(rel, KEEP)
print("mascaras keep: criados %d, trocados %d, importados antigos removidos %d" % (created, changed, removed))
if created + changed != EXPECTED:
    sys.exit("esperava %d PNG em %s sem importer keep, achei %d" % (EXPECTED, MASKS, created + changed))

DV = "scripts/dbg_v6.gd"
sub(DV, "const VERSION: = \"v15\"", "const VERSION: = \"v15b\"")
print("apply_v15b_v19 ok")
