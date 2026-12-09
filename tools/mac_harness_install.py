"""Instala um harness como autoload numa copia de MEDICAO do projeto (nunca na pasta de entrega).
Uso: python3 -I tools/mac_harness_install.py <pasta> <arquivo.gd> <NomeAutoload>
Copia o .gd para scripts/<arquivo> e acrescenta o autoload no fim da secao [autoload].
"""
import os
import re
import shutil
import sys

root, src, name = sys.argv[1:4]
dst = os.path.join(root, "scripts", os.path.basename(src))
shutil.copyfile(src, dst)
pg = os.path.join(root, "project.godot")
with open(pg, encoding="utf-8") as f:
    text = f.read()
line = '%s="*res://scripts/%s"\n' % (name, os.path.basename(src))
if line in text:
    sys.exit("autoload ja instalado")
m = re.search(r"\[autoload\]\n(?:.*\n)*?(?=\n\[|\Z)", text)
assert m, "secao [autoload] ausente"
block = m.group(0)
new = block.rstrip("\n") + "\n" + line
text = text.replace(block, new, 1)
with open(pg, "w", encoding="utf-8") as f:
    f.write(text)
print("harness %s instalado em %s" % (name, root))
