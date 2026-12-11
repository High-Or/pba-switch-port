"""apply_v12.py sobre a arvore 0.9.0: so troca os numeros dos _p8_* (ver tools/adapt_v19.py).
Uso: python3 -I tools/apply_v12_v19.py <pasta do projeto>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adapt_v19  # noqa: E402

adapt_v19.run("v12", sid_paths={24: "scripts/spawn_zone.gd"})
