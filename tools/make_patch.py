#!/usr/bin/env python3
"""Monta um patch.pck pequeno (so os arquivos alterados) para o autoload DevPatch.

Uso:
  python3 -I tools/make_patch.py --project <pasta do projeto> -o patch.pck  caminho1 caminho2 ...
  python3 -I tools/make_patch.py --project <pasta> -o patch.pck --list lista.txt
  python3 -I tools/make_patch.py --project <pasta> -o patch.pck --against <pasta base>   (arquivos que diferem)
Os caminhos sao relativos a raiz do projeto (scripts/camera_rig.gd, scenes/world/overworld.tscn, data/x.json).

O que entra e como (o .pck de entrega usa script_export_mode=2: scripts viram .gdc com um .gd.remap, cenas
viram .scn com um .tscn.remap):
  .gd .tscn .tres   o texto vai como esta e ganha um <arquivo>.remap apontando para ele mesmo. O remap do patch
                    substitui o remap do .pck base, entao o motor passa a carregar o texto no lugar do .gdc/.scn.
  .json .gdshader .cfg .txt .csv   vao como estao (o .pck base guarda esses arquivos crus; replace_files troca).
Recusado: arquivos importados (png, glb, ogg, ...): o .pck base os guarda como .ctex/.scn gerados na importacao.
Saida em stdout: cada entrada do patch, o tamanho e o sha256 do patch.pck.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pck_ls  # noqa: E402

TEXT_REMAP = (".gd", ".tscn", ".tres")
RAW_OK = (".json", ".gdshader", ".gdshaderinc", ".cfg", ".txt", ".csv")
SKIP_DIRS = (".godot", ".git", "dist", "work", "__pycache__")

PACK_GD = '''extends SceneTree

func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var m: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
	var p := PCKPacker.new()
	var err := p.pck_start(m["out"])
	if err != OK:
		printerr("pck_start erro ", err)
		quit(2)
		return
	for e in m["files"]:
		err = p.add_file(e["dst"], e["src"])
		if err != OK:
			printerr("add_file erro ", err, " ", e["dst"])
			quit(3)
			return
	err = p.flush(false)
	quit(0 if err == OK else 4)
'''


def changed_files(project, base):
    out = []
    for dirpath, dirs, files in os.walk(project):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for fn in sorted(files):
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, project).replace(os.sep, "/")
            other = os.path.join(base, rel)
            if not os.path.isfile(other):
                out.append(rel)
                continue
            with open(full, "rb") as a, open(other, "rb") as b:
                if a.read() != b.read():
                    out.append(rel)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True, help="pasta do projeto (fonte dos arquivos)")
    ap.add_argument("-o", "--out", required=True, help="patch.pck de saida")
    ap.add_argument("--list", help="arquivo de texto com um caminho por linha")
    ap.add_argument("--against", help="pasta base: inclui os arquivos que diferem dela")
    ap.add_argument("--godot", default=os.environ.get("GODOT", "godot"), help="executavel do Godot (mesma versao do jogo)")
    ap.add_argument("files", nargs="*")
    a = ap.parse_args()

    project = os.path.abspath(a.project)
    files = list(a.files)
    if a.list:
        with open(a.list, encoding="utf-8") as f:
            files += [l.strip() for l in f if l.strip() and not l.startswith("#")]
    if a.against:
        files += changed_files(project, os.path.abspath(a.against))
    files = sorted(set(files))
    if not files:
        sys.exit("nenhum arquivo na lista")

    entries = []  # (destino no pck, arquivo de origem)
    tmp = tempfile.mkdtemp(prefix="mkpatch-")
    try:
        for rel in files:
            if rel.startswith("/") or ".." in rel.split("/") or rel.split("/")[0] in SKIP_DIRS:
                sys.exit("caminho recusado: %s" % rel)
            src = os.path.join(project, rel)
            if not os.path.isfile(src):
                sys.exit("nao existe: %s" % src)
            ext = os.path.splitext(rel)[1].lower()
            if ext in TEXT_REMAP:
                entries.append(("res://" + rel, src))
                rm = os.path.join(tmp, "remap_%d" % len(entries))
                with open(rm, "w", encoding="utf-8") as f:
                    f.write('[remap]\n\npath="res://%s"\n' % rel)
                entries.append(("res://" + rel + ".remap", rm))
            elif ext in RAW_OK:
                entries.append(("res://" + rel, src))
            else:
                sys.exit("tipo nao suportado em patch (%s): arquivos importados exigem o .pck completo" % rel)

        out = os.path.abspath(a.out)
        if os.path.exists(out):
            os.remove(out)
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        proj = os.path.join(tmp, "packproj")
        os.makedirs(proj)
        with open(os.path.join(proj, "project.godot"), "w") as f:
            f.write('config_version=5\n\n[application]\nconfig/name="mkpatch"\n')
        with open(os.path.join(proj, "pack.gd"), "w") as f:
            f.write(PACK_GD)
        man = os.path.join(tmp, "manifest.json")
        with open(man, "w") as f:
            json.dump({"out": out, "files": [{"dst": d, "src": s} for d, s in entries]}, f)
        r = subprocess.run([a.godot, "--headless", "--path", proj, "-s", "res://pack.gd", "--", man],
                           capture_output=True, text=True, timeout=120)
        if r.returncode != 0 or not os.path.isfile(out):
            sys.exit("falha ao empacotar (codigo %d):\n%s%s" % (r.returncode, r.stdout[-800:], r.stderr[-800:]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    got = pck_ls.entries(out)
    for p, (_o, size, _f) in sorted(got.items()):
        print("  %s (%d bytes)" % (p, size))
    with open(out, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    print("patch: %s  %d bytes  entradas=%d  sha256=%s" % (out, os.path.getsize(out), len(got), digest))


if __name__ == "__main__":
    main()
