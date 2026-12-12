#!/bin/bash
# Builds the Switch export templates (template_debug and template_release) with the port's platform
# overlay patch, then strips them and packs each one into an .nro.
#
# It runs inside the pba-switch-build image (build-env/Dockerfile), with the pba-work volume on /work
# and this repository on /port. The volume holds the bavvtm/godot-platform-switch clone at 30230a1,
# the Godot 4.7.2-stable and mesa-switch trees from its build.sh, and the .nro inputs in nro-assets/
# (icon, NACP, romfs), which are game material and stay out of the repository.
#
# Example, from the repository root on the host:
#   docker run --rm -v pba-work:/work -v "$PWD":/port:ro pba-switch-build \
#     bash /port/tools/template/build_templates.sh release debug
#
# Outputs: <bav>/build/pba-template-<target>.nro (and the stripped .elf); release also keeps
# pba-template-release.unstripped.elf for crash symbolization.
set -euo pipefail

BAV=${BAV:-/work/bav}
PORT=${PORT:-/port}
ASSETS=${ASSETS:-/work/nro-assets}
PATCH="$PORT/patches/bavvtm-30230a1-platform-overlay.patch"
BASE_COMMIT=30230a1
TARGETS=("$@")
[ ${#TARGETS[@]} -eq 0 ] && TARGETS=(debug release)

cd "$BAV"
head=$(git -c safe.directory='*' rev-parse --short=7 HEAD)
[ "$head" = "$BASE_COMMIT" ] || { echo "bavvtm clone is at $head, expected $BASE_COMMIT"; exit 1; }

# Apply the overlay patch once. A clean reverse check means it is already in place.
if git -c safe.directory='*' apply --reverse --check "$PATCH" 2>/dev/null; then
  echo "PATCH already applied"
else
  git -c safe.directory='*' apply --check "$PATCH"
  git -c safe.directory='*' apply "$PATCH"
  echo "PATCH applied"
fi

# shellcheck disable=SC1091
source "$BAV/config"
find "$BAV/platform-overlay" "$ASSETS" -name '._*' -delete
GODOT_SOURCE="$BAV/build/godot"
mesa_sdk="$BAV/build/mesa/mesa-unified-install/opt/devkitpro/portlibs/switch"
rm -rf "$GODOT_SOURCE/platform/switch"
ln -sfn "$BAV/platform-overlay" "$GODOT_SOURCE/platform/switch"

for target in "${TARGETS[@]}"; do
  case "$target" in
    debug) dbg=yes ;;
    release) dbg=no ;;
    *) echo "unknown target: $target"; exit 1 ;;
  esac
  t0=$(date +%s)
  # Same SCons arguments as build_godot in bavvtm's build.sh.
  python3 -m SCons -C "$GODOT_SOURCE" platform=switch target="template_$target" arch=arm64 \
    vulkan=yes opengl3=yes audren=yes use_lto=no debug_symbols="$dbg" mesa_sdk="$mesa_sdk" \
    object_dir="$GODOT_SOURCE/build/obj_$target" -j"$(nproc)"
  echo "SCONS_OK $target $(( $(date +%s) - t0 ))s"
  elf="$GODOT_SOURCE/bin/godot.switch.template_$target.arm64"
  out="$BAV/build/pba-template-$target"
  [ "$target" = release ] && cp -f "$elf" "$out.unstripped.elf"
  aarch64-none-elf-strip --strip-all "$elf"
  cp -f "$elf" "$out.elf"
  elf2nro "$out.elf" "$out.nro" --icon="$ASSETS/icon.jpg" --nacp="$ASSETS/control.nacp" \
    --romfsdir="$ASSETS/romfs"
  sha256sum "$out.elf" "$out.nro"
  ls -la "$out.nro"
done
echo EXIT=0
