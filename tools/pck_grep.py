#!/usr/bin/env python3
"""Procura textos dentro de UMA entrada de um .pck (so leitura). Cobre UTF-8, UTF-16LE e UTF-32LE
(o GDScript compilado guarda constantes de texto em uma dessas formas).
Uso: python3 -I tools/pck_grep.py <arquivo.pck> <entrada exata, ex. scripts/controls.gdc> <texto> [texto ...]
Sai com codigo 1 se algum texto faltar.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pck_ls  # noqa: E402

path, entry, needles = sys.argv[1], sys.argv[2], sys.argv[3:]
ents = pck_ls.entries(path)
if entry not in ents:
    sys.exit("entrada ausente: %s" % entry)
ofs, size, _fl = ents[entry]
with open(path, "rb") as f:
    f.seek(ofs)
    blob = f.read(size)
if blob[:4] == b"GDSC":
    # script_export_mode=2: GDSC + versao(4) + tamanho descompactado(4) + fluxo zstd (precisa do CLI zstd)
    import struct
    import subprocess
    raw = struct.unpack("<I", blob[8:12])[0]
    if raw:
        blob = subprocess.run(["zstd", "-d", "-c", "-q"], input=blob[12:], capture_output=True, check=True).stdout
        print("gdc descompactado: %d bytes (cabecalho dizia %d)" % (len(blob), raw))
bad = 0
for n in needles:
    forms = {"utf8": n.encode("utf-8"), "utf16": n.encode("utf-16-le"), "utf32": n.encode("utf-32-le"),
             # identificadores no GDScript compilado: UTF-8 com cada byte XOR 0xb6
             "ident_xor": bytes(b ^ 0xB6 for b in n.encode("utf-8"))}
    hit = [k for k, v in forms.items() if v in blob]
    print("%-24s %s" % (n, ",".join(hit) if hit else "AUSENTE"))
    if not hit:
        bad += 1
print("entrada %s: %d bytes, %d ausentes" % (entry, size, bad))
sys.exit(1 if bad else 0)
