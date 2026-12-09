#!/usr/bin/env python3
"""Lista (ou procura em) as entradas de um .pck formato 4. So le o arquivo.
Uso: python3 -I tools/pck_ls.py <arquivo.pck> [substring ...]
Sem substring: imprime so a contagem. Com substrings: imprime cada caminho que contenha alguma.
"""
import struct
import sys


def entries(path):
    f = open(path, "rb")
    magic, fmt, _ma, _mi, _pa, flags = struct.unpack("<4sIIIII", f.read(24))
    if magic != b"GDPC" or fmt != 4:
        sys.exit("pck inesperado: %r fmt %d" % (magic, fmt))
    base, dir_ofs = struct.unpack("<QQ", f.read(16))
    f.read(64)
    f.seek(dir_ofs)
    n = struct.unpack("<I", f.read(4))[0]
    out = {}
    for _ in range(n):
        ln = struct.unpack("<I", f.read(4))[0]
        p = f.read(ln).rstrip(b"\0").decode("utf-8", "replace")
        ofs, size = struct.unpack("<QQ", f.read(16))
        f.read(16)
        fl = struct.unpack("<I", f.read(4))[0]
        out[p] = (ofs + (base if flags & 2 else 0), size, fl)
    return out


if __name__ == "__main__":
    e = entries(sys.argv[1])
    subs = sys.argv[2:]
    print("entradas:", len(e))
    for p, (o, s, fl) in sorted(e.items()):
        if subs and any(x in p for x in subs):
            print("%s size=%d flags=%d" % (p, s, fl))
