"""Roda um tools/apply_<passo>.py original sobre a arvore 0.9.0 com ajustes de texto no proprio script.

Usado pelos tools/apply_<passo>_v19.py. Nao muda o script original no disco: le o fonte, troca os trechos
e executa o resultado com __file__ apontando para o original (para os copy_in de tools/ continuarem valendo).

- sid_paths: {sid_da_0.6.2: caminho do script}. A v8 numera os _process/_physics_process embrulhados pela
  ordem alfabetica dos scripts que os tem (data/prof_v8_names.json). A 0.9.0 tem scripts novos, entao o
  numero muda; o caminho nao. Cada _p8_<tipo>_<sid> do script e trocado pelo numero da arvore atual.
- replacements: lista de (antigo, novo), cada antigo tem de aparecer exatamente uma vez no fonte do script.
"""
import json
import os
import re
import sys


def run(step, sid_paths=None, replacements=()):
    here = os.path.dirname(os.path.abspath(__file__))
    orig = os.path.join(here, "apply_%s.py" % step)
    root = sys.argv[1]
    with open(orig, encoding="utf-8") as f:
        src = f.read()
    for old, new in replacements:
        n = src.count(old)
        if n != 1:
            sys.exit("adapt_v19 %s: trecho do script com %d ocorrencias (esperado 1): %r" % (step, n, old[:80]))
        src = src.replace(old, new)
    if sid_paths:
        with open(os.path.join(root, "data/prof_v8_names.json"), encoding="utf-8") as f:
            names = json.load(f)

        def rep(m):
            sid = int(m.group(2))
            if sid not in sid_paths:
                sys.exit("adapt_v19 %s: sid %d sem caminho conhecido" % (step, sid))
            return "_p8_%s_%d" % (m.group(1), names.index(sid_paths[sid]))

        src = re.sub(r"_p8_(process|physics)_(\d+)", rep, src)
    g = {"__name__": "__main__", "__file__": orig}
    exec(compile(src, orig + " (v19)", "exec"), g)
