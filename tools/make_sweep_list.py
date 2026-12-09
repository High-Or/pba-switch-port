#!/usr/bin/env python3
"""Gera a lista de recursos para tools/sweep_resources.gd a partir de um .pck (formato 4).

Uso: python3 -I tools/make_sweep_list.py <arquivo.pck> <saida.txt>
Linhas: "R<TAB>res://x.png"  recurso carregado pelo caminho de origem (passa pelo .import/.remap)
        "V<TAB>res://.godot/imported/x.etc2.ctex"  cada variante de textura declarada no .import
So le o .pck. Nao executa nada de dentro dele.
"""
import re
import struct
import sys

pck, out = sys.argv[1], sys.argv[2]
f = open(pck, "rb")
magic, fmt, ma, mi, pa, flags = struct.unpack("<4sIIIII", f.read(24))
if magic != b"GDPC" or fmt != 4:
    sys.exit("pck inesperado")
base, dir_ofs = struct.unpack("<QQ", f.read(16))
f.read(64)
f.seek(dir_ofs)
n = struct.unpack("<I", f.read(4))[0]
ent = {}
for _ in range(n):
    ln = struct.unpack("<I", f.read(4))[0]
    path = f.read(ln).rstrip(b"\0").decode("utf-8", "replace")
    ofs, size = struct.unpack("<QQ", f.read(16))
    f.read(16)
    f.read(4)
    ent[path[6:] if path.startswith("res://") else path] = (ofs + (base if flags & 2 else 0), size)

IMG = (".png", ".jpg", ".jpeg", ".webp")
MODEL = (".glb", ".gltf")
KEY = re.compile(r'^path(?:\.([a-z0-9_]+))?="res://([^"]+)"', re.M)
rows = []
for p in sorted(ent):
    if p.startswith(".godot/"):
        continue
    if p.endswith(".import"):
        src = p[:-7]
        if src.lower().endswith(IMG + MODEL):
            rows.append(("R", "res://" + src))
        if src.lower().endswith(IMG):
            f.seek(ent[p][0])
            txt = f.read(ent[p][1]).decode("utf-8", "replace")
            for v, t in KEY.findall(txt):
                rows.append(("V", "res://" + t))
    elif p.endswith(".remap"):
        src = p[:-6]
        if src.endswith((".tscn", ".tres", ".gd", ".res", ".scn")):
            rows.append(("R", "res://" + src))
    elif p.endswith((".tres", ".res", ".tscn", ".scn")):
        rows.append(("R", "res://" + p))
with open(out, "w", encoding="utf-8") as o:
    for k, path in rows:
        o.write("%s\t%s\n" % (k, path))
print("linhas:", len(rows), "R:", sum(1 for k, _ in rows if k == "R"), "V:", sum(1 for k, _ in rows if k == "V"))
