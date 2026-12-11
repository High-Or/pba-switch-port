#!/usr/bin/env python3
"""Prepara uma copia de work/recovered-090 (arvore recuperada do .pck 0.9.0) para receber a cadeia v1..v18b.

Uso: python3 -I tools/apply_v19_base.py <pasta da copia>
- Remove as pastas auxiliares do recuperador (.autoconverted com os .gdc originais e .assets), que nao
  fazem parte do projeto e duplicariam os scripts no export.
- Grava o export_presets.cfg da v1 (preset "Switch pack": plataforma Linux so para empacotar, ETC2/ASTC).
  O .pck 0.9.0 nao traz o arquivo; a v2 liga S3TC/BPTC sobre este preset.
"""
import os
import shutil
import sys

root = sys.argv[1]
if os.path.basename(os.path.normpath(root)) == "recovered-090":
    sys.exit("recuso rodar sobre a arvore recuperada; use uma copia")
if not os.path.isfile(os.path.join(root, "project.godot")):
    sys.exit("sem project.godot em %s" % root)
with open(os.path.join(root, "project.godot"), encoding="utf-8") as f:
    if 'config/version="0.9.0"' not in f.read():
        sys.exit("project.godot nao e da 0.9.0")

for d in (".autoconverted", ".assets"):
    p = os.path.join(root, d)
    if os.path.isdir(p):
        shutil.rmtree(p)
        print("removido", d)
for f in ("gdre_export.log",):
    p = os.path.join(root, f)
    if os.path.isfile(p):
        os.remove(p)

PRESET = """[preset.0]

name="Switch pack"
platform="Linux"
runnable=true
advanced_options=false
dedicated_server=false
custom_features=""
export_filter="all_resources"
include_filter=""
exclude_filter=""
export_path=""
patches=PackedStringArray()
encryption_include_filters=""
encryption_exclude_filters=""
seed=0
encrypt_pck=false
encrypt_directory=false
script_export_mode=2

[preset.0.options]

custom_template/debug=""
custom_template/release=""
binary_format/embed_pck=false
texture_format/s3tc_bptc=false
texture_format/etc2_astc=true
"""
ep = os.path.join(root, "export_presets.cfg")
if os.path.exists(ep):
    sys.exit("export_presets.cfg ja existe; a copia nao e nova")
with open(ep, "w", encoding="utf-8") as f:
    f.write(PRESET)
print("base v19 ok")
