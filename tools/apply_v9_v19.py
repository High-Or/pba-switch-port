"""apply_v9.py sobre a arvore 0.9.0: so troca os numeros dos _p8_* (ver tools/adapt_v19.py).
Uso: python3 -I tools/apply_v9_v19.py <pasta do projeto>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adapt_v19  # noqa: E402

adapt_v19.run("v9", sid_paths={
    235: "scripts/ui/wild_nameplate.gd",
    280: "scripts/world/wind_streaks.gd",
    6: "scripts/creature_manager.gd",
})
