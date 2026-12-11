"""apply_v16.py sobre a arvore 0.9.0 (ver tools/adapt_v19.py e docs/OPT-V19.md).
Uso: python3 -I tools/apply_v16_v19.py <pasta do projeto>

cut_fade_lite traz _fl_target, uma copia de CameraRig._fade_target com valores preparados uma vez por chamada.
A 0.9.0 mudou _fade_target em dois pontos, e a copia passa a seguir os dois:
  - predio escondido: alpha = lerpf(1 - building_alpha, tall_building_fade, clampf((altura - 6) / 4, 0, 1))
    em vez de 1 - building_alpha (predios altos ficam mais transparentes);
  - fora de batalha, com a clareira de batalha reservada (_holding_clearing()), todo no no vao da camera a
    partir de clearing_at fica totalmente transparente.
_holding_clearing() e lido uma vez por chamada em _fl_prep (_fl_clear), como _in_battle().
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adapt_v19  # noqa: E402

adapt_v19.run("v16", replacements=[
    ('    "var _fl_battle: = false\\n"\n',
     '    "var _fl_battle: = false\\n"\n    "var _fl_clear: = false\\n"\n'),
    ('    "\\t_fl_battle = _in_battle()\\n"\n',
     '    "\\t_fl_battle = _in_battle()\\n"\n    "\\t_fl_clear = _holding_clearing()\\n"\n'),
    ('    "\\t\\treturn 1.0 - building_alpha if hidden else 0.0\\n"\n'
     '    "\\tif _fl_battle:\\n"\n'
     '    "\\t\\treturn 1.0 if _fl_view(n, f) else 0.0\\n"\n',
     '    "\\t\\tif not hidden:\\n"\n'
     '    "\\t\\t\\treturn 0.0\\n"\n'
     '    "\\t\\treturn lerpf(1.0 - building_alpha, tall_building_fade, clampf((height - 6.0) / 4.0, 0.0, 1.0))\\n"\n'
     '    "\\tif _fl_battle:\\n"\n'
     '    "\\t\\treturn 1.0 if _fl_view(n, f) else 0.0\\n"\n'
     '    "\\tif _fl_clear and _fl_view(n, clearing_at):\\n"\n'
     '    "\\t\\treturn 1.0\\n"\n'),
])
