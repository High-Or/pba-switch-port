#!/usr/bin/env python3
"""Para cada .import dentro de um .pck (formato 4), confere se o arquivo indicado
em path= / path.<variante>= existe no proprio .pck (caminho completo).

Uso: python3 -I tools/check_pck_imports.py <arquivo.pck> [lista_244.txt]
A lista opcional tem um caminho de projeto por linha (com ou sem .import);
quando dada, o resumo dessas entradas sai separado.
So le o .pck. Nao executa nada de dentro dele.
"""
import re
import struct
import sys
from collections import Counter

pck = sys.argv[1]
subset = None
if len(sys.argv) > 2:
    subset = set()
    for line in open(sys.argv[2], encoding="utf-8"):
        line = line.strip()
        if line:
            line = line[2:] if line.startswith("./") else line
            subset.add(line[:-7] if line.endswith(".import") else line)

f = open(pck, "rb")
hdr = f.read(24)
magic, fmt, ma, mi, pa, flags = struct.unpack("<4sIIIII", hdr)
if magic != b"GDPC" or fmt != 4:
    sys.exit("pck inesperado: %r fmt %d" % (magic, fmt))
base, dir_ofs = struct.unpack("<QQ", f.read(16))
f.read(64)
f.seek(dir_ofs)
n = struct.unpack("<I", f.read(4))[0]
entries = {}
for _ in range(n):
    ln = struct.unpack("<I", f.read(4))[0]
    path = f.read(ln).rstrip(b"\0").decode("utf-8", "replace")
    ofs, size = struct.unpack("<QQ", f.read(16))
    f.read(16)
    fl = struct.unpack("<I", f.read(4))[0]
    if path.startswith("res://"):
        path = path[6:]
    entries[path] = (ofs + (base if flags & 2 else 0), size, fl)

KEY = re.compile(r'^path(?:\.([a-z0-9_]+))?="res://([^"]+)"', re.M)
IMPORTER = re.compile(r'^importer="([^"]+)"', re.M)

tot = Counter()
sub = Counter()
variants_all = Counter()
variants_sub = Counter()
bad = []
for p, (ofs, size, fl) in entries.items():
    if not p.endswith(".import"):
        continue
    f.seek(ofs)
    txt = f.read(size).decode("utf-8", "replace")
    imp = IMPORTER.search(txt)
    imp = imp.group(1) if imp else "?"
    keys = KEY.findall(txt)
    src = p[:-7]
    found = [(v or "plain") for v, t in keys if t in entries]
    declared = [(v or "plain") for v, t in keys]
    ok = bool(found)
    for bucket, vb in ((tot, variants_all),) + (((sub, variants_sub),) if subset is not None and src in subset else ()):
        bucket["imports"] += 1
        bucket["resolved" if ok else "UNRESOLVED"] += 1
        if imp == "texture":
            bucket["texture_imports"] += 1
            bucket["texture_resolved" if ok else "texture_UNRESOLVED"] += 1
        for v in found:
            vb[v] += 1
        for v in declared:
            if v not in found:
                vb["declared_but_missing_" + v] += 1
    if not ok:
        bad.append((src, imp, declared))

print("pck:", pck, "entradas:", n)
print("todos os .import:", dict(tot))
print("variantes presentes (todos):", dict(variants_all))
if subset is not None:
    print("subconjunto (%d na lista):" % len(subset), dict(sub))
    print("variantes presentes (subconjunto):", dict(variants_sub))
print("nao resolvidos:", len(bad))
for src, imp, declared in bad[:15]:
    print("  ", imp, src, declared)
