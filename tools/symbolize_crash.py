"""Simboliza offsets de um crash report em um ELF stripped usando os .o do build (que mantem simbolos).
Uso (no container do build): python3 symbolize_crash.py <elf> <dir dos .o> <hex> [<hex> ...]
Para cada offset acha a FDE (.eh_frame) que o contem, pega (tamanho, primeiros 8 bytes) da funcao
e procura o mesmo par entre as funcoes dos .o. Mostra o nome (c++filt) e o .o. Ambiguidades saem listadas.
"""
import os
import re
import struct
import subprocess
import sys

elf_path, objdir = sys.argv[1], sys.argv[2]
addrs = [int(a, 16) for a in sys.argv[3:]]


def sections(data):
    shoff, = struct.unpack_from("<Q", data, 0x28)
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", data, 0x3A)
    out = []
    for i in range(shnum):
        name, typ, flags, addr, off, size, link, info, align, entsize = struct.unpack_from("<IIQQQQIIQQ", data, shoff + i * shentsize)
        out.append(dict(name=name, type=typ, addr=addr, off=off, size=size, link=link, entsize=entsize))
    return out


def cstr(data, off):
    end = data.index(b"\0", off)
    return data[off:end].decode("utf-8", "replace")


# 1) FDEs do ELF final
fdes = []
out = subprocess.run(["readelf", "-wf", elf_path], capture_output=True, text=True).stdout
for m in re.finditer(r"FDE .*? pc=([0-9a-f]+)\.\.([0-9a-f]+)", out):
    fdes.append((int(m.group(1), 16), int(m.group(2), 16)))
fdes.sort()
print("FDEs:", len(fdes))

elf = open(elf_path, "rb").read()
secs = sections(elf)
# vaddr -> file offset (ELF ligado em vaddr 0, mas usa a tabela de secoes)


def _loads():
    phoff, = struct.unpack_from("<Q", elf, 0x20)
    phentsize, phnum = struct.unpack_from("<HH", elf, 0x36)
    out = []
    for i in range(phnum):
        t, fl, off, va, pa, fsz, msz, al = struct.unpack_from("<IIQQQQQQ", elf, phoff + i * phentsize)
        if t == 1:
            out.append((va, off, fsz))
    return out


LOADS = _loads()


def read_vaddr(va, n):
    for (v, o, fsz) in LOADS:
        if v <= va < v + fsz:
            return elf[o + va - v:o + va - v + n]
    return b""


def find_fde(a):
    lo, hi = 0, len(fdes) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        s, e = fdes[mid]
        if a < s:
            hi = mid - 1
        elif a >= e:
            lo = mid + 1
        else:
            return s, e
    return None


need = {}
for a in addrs:
    f = find_fde(a)
    need[a] = f
    if f:
        need[a] = (f[0], f[1], f[1] - f[0], read_vaddr(f[0], 8))

# 2) funcoes dos .o
index = {}
n_obj = 0
for dp, _, fn in os.walk(objdir):
    for f in fn:
        if not f.endswith(".o"):
            continue
        n_obj += 1
        d = open(os.path.join(dp, f), "rb").read()
        if d[:4] != b"\x7fELF":
            continue
        ss = sections(d)
        symtab = next((s for s in ss if s["type"] == 2), None)
        if symtab is None:
            continue
        strtab = ss[symtab["link"]]
        for i in range(symtab["size"] // 24):
            nm, info, other, shndx, val, size = struct.unpack_from("<IBBHQQ", d, symtab["off"] + i * 24)
            if (info & 0xF) != 2 or size == 0 or shndx >= len(ss) or shndx == 0:
                continue
            sec = ss[shndx]
            b = d[sec["off"] + val:sec["off"] + val + 8]
            index.setdefault((size, b), []).append((cstr(d, strtab["off"] + nm), os.path.relpath(os.path.join(dp, f), objdir)))
print("objetos:", n_obj, "funcoes indexadas:", len(index))

for a in addrs:
    f = need[a]
    if not f:
        print("0x%x: sem FDE" % a)
        continue
    s, e, size, b = f
    hits = index.get((size, b), [])
    if not hits:
        hits = [h for (sz, bb), v in index.items() if bb == b and abs(sz - size) <= 16 for h in v]
        if hits:
            print("     (casado so por prologo, tamanho diferente)")
    names = subprocess.run(["c++filt"], input="\n".join(h[0] for h in hits), capture_output=True, text=True).stdout.splitlines() if hits else []
    print("0x%x  funcao=[0x%x..0x%x] +0x%x tam=%d bytes=%s" % (a, s, e, a - s, size, b.hex()))
    for (raw, obj), nice in zip(hits[:4], names[:4]):
        print("     %s   [%s]" % (nice[:150], obj))
    if not hits:
        print("     (sem acerto por tamanho+prologo)")
