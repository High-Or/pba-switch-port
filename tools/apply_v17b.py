"""v17b sobre a arvore v17 (work/port-v17-mobile clonada em work/port-v17b-mobile).

Correcao de cut_room_preload (interior_rooms._v17_preload_props):
  A v17 lia o valor padrao de `base` e `model` com Script.get_property_default_value. No Godot essa funcao so
  devolve valor em binario com editor (TOOLS_ENABLED); no template de release (Switch, app do Mac) devolve null.
  Os prop_model que nao gravam `base` na cena (8 dos 10 do Centro de Viridian) davam String(null): SCRIPT ERROR no
  Switch (o depurador remoto pausa o jogo) e, no release 4.7.1 do Mac, caminho vazio e modelo ignorado.
  A v17b le os padroes de uma instancia do script (pm.new(), fora da arvore, liberada em seguida), guardada por
  chamada, e converte os valores com str(), que aceita qualquer tipo.
Versao dbg_v6 = v17b.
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


IR = "scripts/interiors/interior_rooms.gd"
sub(IR,
    "\tvar paths: = {}\n"
    "\tfor i in st.get_node_count():\n",
    "\tvar paths: = {}\n"
    "\t## padroes de base e model por script, lidos de uma instancia (o padrao lido do Script so existe no binario com editor)\n"
    "\tvar defaults: = {}\n"
    "\tfor i in st.get_node_count():\n")
sub(IR,
    "\t\t\t\tprops[pn] = String(pv)\n",
    "\t\t\t\tprops[pn] = str(pv)\n")
sub(IR,
    "\t\tvar base: = String(props.get(\"base\", pm.get_property_default_value(\"base\")))\n"
    "\t\tvar model: = String(props.get(\"model\", pm.get_property_default_value(\"model\")))\n",
    "\t\tif not defaults.has(pm):\n"
    "\t\t\tvar probe: Object = pm.new()\n"
    "\t\t\tdefaults[pm] = [str(probe.get(\"base\")), str(probe.get(\"model\"))]\n"
    "\t\t\tif probe is Node:\n"
    "\t\t\t\t(probe as Node).free()\n"
    "\t\tvar base: = str(props.get(\"base\", defaults[pm][0]))\n"
    "\t\tvar model: = str(props.get(\"model\", defaults[pm][1]))\n")
assert "get_property_default_value" not in read(IR)

sub("scripts/dbg_v6.gd", "const VERSION: = \"v17\"", "const VERSION: = \"v17b\"")

print("apply_v17b: ok")
