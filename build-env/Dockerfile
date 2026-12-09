# Ambiente de build do port (replica o setup.sh do bavvtm/godot-platform-switch em Ubuntu 24.04 arm64).
# devkitPro vem da imagem oficial devkitpro/devkita64 (devkitA64 r29.2, libnx 4.12.0, portlibs do Switch).
FROM devkitpro/devkita64:latest AS dkp

FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential cmake ninja-build pkg-config \
    flex bison curl zip unzip git ca-certificates xz-utils \
    python3 python3-pip python3-pil python3-setuptools python3-wheel python3-venv \
    clang clang-format libclang-dev llvm-dev \
    spirv-tools spirv-headers mingw-w64 \
    libx11-6 libxcursor1 libxi6 libxinerama1 libxrandr2 libgl1 libasound2t64 libfontconfig1 \
 && LLVM_VER="$(llvm-config --version | cut -d. -f1)" \
 && apt-get install -y --no-install-recommends \
    "libclc-${LLVM_VER}-dev" "libclc-${LLVM_VER}" "libllvmspirvlib-${LLVM_VER}-dev" \
 && rm -rf /var/lib/apt/lists/*
RUN pip3 install --break-system-packages meson mako scons pillow

COPY --from=dkp /opt/devkitpro /opt/devkitpro
COPY --from=dkp /usr/bin/dkp-pacman /usr/bin/dkp-pacman

ENV RUSTUP_HOME=/opt/rustup CARGO_HOME=/opt/cargo
ENV PATH=/opt/cargo/bin:/opt/devkitpro/devkitA64/bin:/opt/devkitpro/portlibs/switch/bin:/opt/devkitpro/tools/bin:$PATH
ENV DEVKITPRO=/opt/devkitpro DEVKITA64=/opt/devkitpro/devkitA64
RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --default-toolchain nightly --profile minimal \
 && rustup target add aarch64-unknown-linux-gnu \
 && rustup component add rust-src \
 && cargo install bindgen-cli cbindgen \
 && rm -rf /opt/cargo/registry /opt/cargo/git
WORKDIR /work
