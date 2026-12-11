"""v15b sobre uma pasta que ja tem apply_v6 .. apply_v15 aplicados.
Uso: python3 -I tools/apply_v15b.py <pasta do projeto>
Itens (ver docs/OPT-V15B.md):
  1. Mascaras de terreno (data/masks/*.png: caminho de terra e SDF de agua) passam a ser exportadas como
     arquivo cru (importer "keep", "Keep File (exported as is)"), como no .pck original. PathMask.decode le
     esses arquivos com FileAccess.get_file_as_bytes + Image.load_png_from_buffer; com o importer "texture"
     (como o projeto recuperado veio) o export grava so o .ctex e o PNG cru some do .pck.
     Nao e um corte de execucao: muda o conteudo do pacote, nao o comportamento do jogo.
  2. versao dbg_v6 = v15b.
Cada troca exige trecho unico ou contagem exata; o script falha alto se o alvo mudou.
"""
import os
import re
import sys

root = sys.argv[1]
MASKS = "data/masks"
EXPECTED = 36  # 34 mascaras de caminho + 2 SDF de agua no .pck original 0.6.2a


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


# ---------------------------------------------------------------- 1. mascaras exportadas cruas
KEEP = '[remap]\n\nimporter="keep"\n'
changed = 0
removed = 0
for name in sorted(os.listdir(os.path.join(root, MASKS))):
    if not name.endswith(".png.import"):
        continue
    rel = "%s/%s" % (MASKS, name)
    txt = read(rel)
    assert re.search(r'^importer="texture"$', txt, re.M), "importer inesperado em %s" % rel
    assert ('source_file="res://%s/%s"' % (MASKS, name[:-len(".import")])) in txt, "source_file inesperado em %s" % rel
    for dest in re.findall(r'"res://(\.godot/imported/[^"]+)"', txt):
        for victim in (dest, re.sub(r"\.ctex$", ".md5", dest)):
            fp = os.path.join(root, victim)
            if os.path.exists(fp):
                os.remove(fp)
                removed += 1
    write(rel, KEEP)
    changed += 1
print("mascaras com importer keep:", changed, "| arquivos importados antigos removidos:", removed)
if changed != EXPECTED:
    sys.exit("esperava %d .import em %s, achei %d" % (EXPECTED, MASKS, changed))

# ---------------------------------------------------------------- 2. versao
DV = "scripts/dbg_v6.gd"
sub(DV, "const VERSION: = \"v15\"", "const VERSION: = \"v15b\"")
print("apply_v15b ok")
