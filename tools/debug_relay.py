#!/usr/bin/env python3
"""Relay do debugger remoto do Godot entre o Switch e o editor (rode no Mac).

Por que existe: o RemoteDebuggerPeerTCP do Godot 4.7.2 (core/debugger/remote_debugger_peer.cpp, _read_in) le o
cabecalho de 4 bytes e pede o payload na mesma iteracao, com recv nao bloqueante. Se o buffer de recepcao
termina logo depois do cabecalho, o motor derruba a conexao ("Connection lost while reading packet payload").
O relay le cada mensagem inteira (cabecalho + payload) e a reenvia com UM sendall, em loopback com TCP_NODELAY,
de modo que o editor nunca ve um cabecalho sozinho no fim do buffer.

Uso:
  python3 -I tools/debug_relay.py [--listen 6008] [--upstream 127.0.0.1:6007]
  No editor: Debug > Keep Debug Server Open (porta 6007). No Switch: --remote-debug tcp://<IP_DO_MAC>:6008
  (run-debug.sh: DEBUG_PORT=6008 ./run-debug.sh debug).
Sem dependencias externas. Ctrl+C encerra.
"""
import argparse
import socket
import struct
import sys
import threading
import time

MAX_MSG = 8 << 20  # o motor usa 8 MiB de buffer


def recv_exact(sock, n):
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            return None
        buf += chunk
    return bytes(buf)


def pump(src, dst, name, stats):
    try:
        while True:
            hdr = recv_exact(src, 4)
            if hdr is None:
                break
            (size,) = struct.unpack("<I", hdr)
            if size > MAX_MSG:
                print(f"[relay] {name}: tamanho invalido {size}; encerrando", file=sys.stderr)
                break
            payload = recv_exact(src, size) if size else b""
            if payload is None:
                break
            dst.sendall(hdr + payload)
            stats["msgs"] += 1
            stats["bytes"] += 4 + size
    except OSError as e:
        print(f"[relay] {name}: {e}", file=sys.stderr)
    finally:
        for s in (src, dst):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


def serve_one(client, addr, up_host, up_port):
    t0 = time.time()
    try:
        up = socket.create_connection((up_host, up_port), timeout=5)
    except OSError as e:
        print(f"[relay] nao consegui conectar no editor {up_host}:{up_port}: {e}", file=sys.stderr)
        client.close()
        return
    up.settimeout(None)
    for s in (client, up):
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    print(f"[relay] {addr[0]}:{addr[1]} <-> {up_host}:{up_port} conectado", file=sys.stderr)
    s_up = {"msgs": 0, "bytes": 0}
    s_dn = {"msgs": 0, "bytes": 0}
    a = threading.Thread(target=pump, args=(client, up, "switch->editor", s_up), daemon=True)
    b = threading.Thread(target=pump, args=(up, client, "editor->switch", s_dn), daemon=True)
    a.start()
    b.start()
    a.join()
    b.join()
    client.close()
    up.close()
    print(f"[relay] encerrado apos {time.time() - t0:.1f}s: switch->editor {s_up['msgs']} msgs/{s_up['bytes']} B; "
          f"editor->switch {s_dn['msgs']} msgs/{s_dn['bytes']} B", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--listen", type=int, default=6008)
    ap.add_argument("--upstream", default="127.0.0.1:6007")
    args = ap.parse_args()
    up_host, up_port = args.upstream.rsplit(":", 1)
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", args.listen))
    srv.listen(4)
    print(f"[relay] ouvindo em 0.0.0.0:{args.listen}, editor em {up_host}:{up_port}", file=sys.stderr)
    while True:
        c, a = srv.accept()
        threading.Thread(target=serve_one, args=(c, a, up_host, int(up_port)), daemon=True).start()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
