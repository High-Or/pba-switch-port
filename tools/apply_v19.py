"""v19: ajustes proprios da 0.9.0 depois da cadeia v1..v18b (ver docs/OPT-V19.md).
Uso: python3 -I tools/apply_v19.py <pasta do projeto>

- IMPORT / EXPORT (scripts/front/save_transfer_flow.gd, novo na 0.9.0): o fluxo abre um FileDialog nativo em
  ACCESS_FILESYSTEM na pasta Downloads. O Switch nao tem dialogo nativo nem pasta Downloads, e o FileDialog
  interno pede nome de arquivo pelo teclado. No Switch o fluxo mostra uma mensagem e volta ao menu.
- dbg_v6: VERSION passa a v19.
"""
import os
import sys

root = sys.argv[1]


def read(rel):
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        return f.read()


def write(rel, text):
    with open(os.path.join(root, rel), "w", encoding="utf-8") as f:
        f.write(text)


def sub(rel, old, new, count=1):
    text = read(rel)
    assert text.count(old) == count, "trecho nao unico ou ausente em %s: %r (%d)" % (rel, old[:70], text.count(old))
    write(rel, text.replace(old, new))


assert 'config/version="0.9.0"' in read("project.godot"), "esperava a arvore 0.9.0"

TF = "scripts/front/save_transfer_flow.gd"
sub(TF,
    "func run() -> void :\n"
    "\tvar items: = [{\"id\": \"export\", \"label\": \"EXPORT A SAVE\"}]\n",
    "func run() -> void :\n"
    "\tif OS.get_name() == \"Switch\":\n"
    "\t\tawait dialog.say(\"\", [\"Import and export are not available on this console.\"])\n"
    "\t\treturn\n"
    "\tvar items: = [{\"id\": \"export\", \"label\": \"EXPORT A SAVE\"}]\n")

DV = "scripts/dbg_v6.gd"
sub(DV, "const VERSION: = \"v18b\"", "const VERSION: = \"v19\"")
print("apply_v19 ok")
