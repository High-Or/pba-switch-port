# Plano do port: Pokémon Battle Advanced para Nintendo Switch (.nro)

Fase 1: preparar e documentar. Nada foi compilado. Uso pessoal; não distribuir o .pck nem binários do jogo.
Data: 2026-11-30. Fontes lidas em 2026-11-30 (README, scripts e docs dos repositórios, via curl/API do GitHub).

## 1. Decisão resumida

- Base: `bavvtm/godot-platform-switch` (MIT, Godot 4.7.2-stable, Vulkan Mobile via mesa-switch/NVK, testado em Switch Lite e OLED).
- O jogo usa o renderer **Mobile** (Vulkan). O template do `bavvtm` também inclui Compatibility (GLES3; README: funciona de saída), então o renderer não é limitado ao Vulkan. Só `bavvtm` e `calosguilherme` entregam Vulkan Mobile; o `calosguilherme` ainda cai para OpenGL (Compatibility) se o Vulkan falhar.
- A engine do pck é 4.7.1; a base exige 4.7.2. O Godot instalado na máquina já é 4.7.2 (`godot --version` = `4.7.2.stable.official.ed1daf0bf`). Carregar um pck 4.7.1 numa engine 4.7.2 é plausível (mesmo formato 4), mas **não foi testado**.
- Os scripts do pck (.gdc) rodam por bytecode. Se o pck original for reaproveitado, o bytecode 4.7.1 precisa ser aceito pela 4.7.2. Não verificado. Alternativa: reexportar o projeto recuperado com o editor 4.7.2 (ver seção 6).

## 2. Comparação dos três repositórios

| Item | bavvtm/godot-platform-switch | calosguilherme/godot-switch-nro | StevensND/mmxregenesis_nx |
| --- | --- | --- | --- |
| O que é | Plataforma `switch` para Godot 4.7.2 + exportador (GDExtension de editor) | Plataforma `switch` para Godot 4.7.2 + CLI `gsn.py` que gera a pasta do SD | Wrapper `libnx` que carrega o binário **Android** do Mega Man X Regenesis |
| Licença | MIT | NOASSERTION (sem licença clara) | NOASSERTION |
| Renderer | Vulkan (Mobile e Forward+) via NVK; OpenGL ES 3 (Compatibility) | Vulkan Mobile (padrão) + OpenGL ES 3.2 Mesa 20.1 (reserva automática) | Vulkan/NVK; GLES3 conforme o motor Android |
| Host de build | **Linux** (`setup.sh` usa `apt`, `build.sh` usa `nproc`); exportador só Linux/Windows. README: "macos is not supported" | Docker (imagem `devkitpro/devkita64` fixada por digest); scripts bash no Docker; Windows via WSL | Make + devkitA64; CI no GitHub Actions com a imagem `devkitpro/devkita64` |
| Saída | `.nro` + `.pck` lado a lado, ou **fused** (pck dentro do romfs do .nro) | `meu-jogo.nro` + `meu-jogo.vulkan` + `meu-jogo.pck` (opção `embutir_pck`) | `.nro` + libs `.so` do APK ao lado |
| GDExtension | Não: `dlopen` está stubado; só GDScript | Não: `compat/dlfcn.h` devolve nulo; só GDScript | Não se aplica (usa o motor Android pronto) |
| Teste em hardware | Sim (Lite, OLED) | Sim, um jogo (doc `docs/testes.md`) | Sim (README) |
| Serve para este jogo | **Sim** | Alternativa/plano B | Não (outro modelo, exige APK) |

Observação: o `calosguilherme` lista "sem rede", "sem teclado de software", "sem CSG/Theora/Jolt" e "no máximo dois controles". **Este jogo usa Jolt Physics** (`project.godot`: `3d/physics_engine="Jolt Physics"`); isso precisa ser conferido na base escolhida (ver seção 8).

## 3. Pré-requisitos (base bavvtm)

Todos executam em **Linux**. Na máquina (macOS, Apple Silicon) isso significa um container ou VM.

Lista de `setup.sh` do bavvtm (lida como dado, não executada):

- Pacotes apt: `build-essential cmake ninja-build pkg-config flex bison curl zip git ca-certificates python3 python3-pip python3-pil python3-setuptools python3-wheel clang clang-format libclang-dev llvm-dev spirv-tools spirv-headers mingw-w64` e `libclc-<LLVM>-dev`, `libclc-<LLVM>`, `libllvmspirvlib-<LLVM>-dev`.
- pip: `meson mako scons pillow`.
- Rust **nightly** com target `aarch64-unknown-linux-gnu`, componente `rust-src`, `bindgen-cli` e `cbindgen` (para compilar o NVK).
- devkitPro (`/opt/devkitpro`): `dkp-pacman -Syu switch-dev switch-pkg-config switch-zlib switch-libzstd switch-libexpat`.
- `config` fixa: Godot `4.7.2-stable`, godot-cpp `10.0.0-stable`, mesa-switch commit `0ff52079ca9e9e837ed27eb95a8d239f439a1864` (`MESA_BUILD_TYPE=release`).
- Exportador: `godot-cpp` + SCons; gera `libswitch_exporter.linux.template_release.x86_64.so` (e `.dll` com mingw).

O `calosguilherme` empacota o mesmo ambiente num Dockerfile de duas linhas (`FROM devkitpro/devkita64@sha256:1fc388c3…` + `apt install scons`), com devkitA64 r29.2 (GCC 15.2), libnx 4.12.0, switch-mesa 20.1.0. Isso é a melhor referência para montar o container. A imagem `devkitpro/devkita64` tem manifesto **linux/arm64** (verificado com `docker manifest inspect`), então roda nativo na colima aarch64, sem emulação.

### Docker?
Sim, recomendado. A máquina tem Docker 29 via **colima** (aarch64, 4 CPUs, 6 GiB, disco 40 GiB, runtime docker, virtiofs). Não há `/opt/devkitpro` nem devkitPro para macOS instalado.

## 4. Tempo e espaço esperados (estimativas das fontes; não medidas aqui)

| Etapa | Tempo (fontes) | Disco |
| --- | --- | --- |
| Imagem devkita64 + scons | minutos de download | imagem Docker, alguns GB |
| mesa-switch/NVK (release, Rust+LLVM+Meson) | 30 a 60 min (calosguilherme, máquina deles); nesta máquina com 4 CPUs pode ser mais | ~7 GB de imagem/artefatos |
| Godot 4.7.2 para Switch (um backend) | ~9 min do zero (calosguilherme); `build.sh` do bavvtm faz `debug` e `release` (2 builds) | árvore do Godot + objetos |
| Exportador (godot-cpp) | poucos minutos | pequeno |
| Reimport do projeto no editor 4.7.2 (se reexportar o pck) | **desconhecido**: 11 363 recursos importados; texturas ETC2/ASTC | `.godot/imported` próximo de 1 GB |
| Total de disco (calosguilherme): ~25 GB livres | | |

Espaço atual: internal (`/System/Volumes/Data`) com **39 GiB livres** (79% usado); volume `/Volumes/SSD` com ~800 GiB livres. A colima guarda a VM em `~/.colima` (disco interno, 40 GiB alocados). Espaço usado até agora por esta fase: `work/src` 450 MB, `work/recovered-scripts` 13 MB, `work/recovered` 1,2 GB, `/tmp/pba-scratch` ~170 MB.

Conclusão: 25 GB + a imagem de 7 GB cabem no interno, mas ficam apertados (39 GiB livres e a VM limitada a 40 GiB). Recomendo aumentar a VM (por exemplo 8 CPUs, 12 GiB RAM, 80 GiB, com disco no SSD) ou usar o `/Volumes/SSD` para o build. **Decisão do dono** (ver seção 9).

## 5. Como o `.pck` é carregado (SD) e como o exportador gera o `.nro`

Base bavvtm:

- `OS_Switch::get_app_data_dir()` (`platform-overlay/os_switch.cpp`): usa a pasta do executável (`argv[0]`); se vazia, `sdmc:/switch`. `user://`, cache e config ficam dentro dessa pasta (`data`, `config`, `cache`), logo `user://key_bindings.cfg` vai para `sdmc:/switch/<jogo>/data/...`.
- Modo **separado**: `jogo.nro` + `jogo.pck` em `sdmc:/switch/jogo/`. O Godot procura `<nome do executável>.pck` ao lado do binário (comportamento padrão da engine; o repositório não tem código próprio para isso, **inferido**).
- Modo **fused** (`binary_format/embed_pck`): o exportador monta `romfs/game.pck` e `applet_splash.rgba.z` dentro do `.nro` (`_prepare_romfs`). Um único arquivo, mas o `.nro` passa a ter ~470 MB e o hbmenu carrega tudo na RAM? **Não verificado**; preferir o modo separado para 470 MB.
- `args.txt` na pasta do jogo (ou no romfs) passa argumentos extras à engine.
- O exportador (`exporter/src/editor_export_platform_switch.cpp`, GDExtension só de editor): registra a plataforma "Nintendo Switch", opções `application/icon`, `application/app_title`, `binary_format/embed_pck`; empacota o pck com `PCKPacker` via `export_project_files`; gera `control.nacp` com `nacptool`; converte o ícone para JPG 256x256; chama `elf2nro <template> <saída.nro> --icon --nacp --romfsdir`. Requer `nacptool` e `elf2nro` (binários x86_64 para Linux/Windows em `addons/switch_exporter/bin/` ou os do devkitPro via `DEVKITPRO`).
- Limitação para macOS: o `.gdextension` do exportador só lista `linux.*.x86_64` e `windows.*.x86_64`. No container arm64 isso exige entrada `linux.release.arm64` e uso do `elf2nro` do devkitPro arm64 (o `find_dkp_tool` aceita `DEVKITPRO`).
- Limitações listadas no README: sem GDExtension, sem C#, primeiro boot com ~20 s de tela preta (cache de shaders no SD), **não abrir pelo Álbum** (modo applet com pouca RAM; abrir segurando R sobre um jogo). Esse último ponto é crítico para um pck de 470 MB.

Caminhos de execução possíveis aqui:

- **A. Exportador no container**: editor Godot 4.7.2 linux-arm64 + addon compilado em arm64. Fiel ao fluxo do autor.
- **B. pck no macOS + `.nro` no container**: o Godot 4.7.2 do macOS exporta o pck (`--export-pack`), e `elf2nro`/`nacptool` rodam no container com o template. Menos peças; o formato do pck é o mesmo.
- **C. Patch do pck original**: não reexportar; alterar só os scripts via `gdre_tools --compile` + `--pck-patch` (ver seção 6). O mais rápido; depende de o bytecode ser aceito pela 4.7.2.

## 6. Recuperar e editar o conteúdo do pck (gdsdecomp)

Ferramenta: `GDRE_tools-v2.7.4-macos.zip` (release estável de 2026-10-11, 71 MB, sha256 `a148b9509c2826fcc238e81c21005bf3128bdcee1a87c3f79ad943a205aa2170`), de `GDRETools/gdsdecomp`, baixado para `/tmp/pba-scratch/gdre-dl` e extraído para `/tmp/pba-scratch/gdre-bin` (nada instalado globalmente; o app não tem assinatura verificada, atributo `com.apple.provenance`). Existe também a `v2.8.0-beta.2` (pré-lançamento); não usada.

Execução (somente leitura sobre uma **cópia** do pck em `work/src/`; o app em `/Applications` não foi tocado):

```
Godot RE Tools --headless --recover=work/src/PokemonBattleAdvanced.pck --output=work/recovered-scripts --scripts-only   # 3 s
Godot RE Tools --headless --recover=work/src/PokemonBattleAdvanced.pck --output=work/recovered                         # 23 s
```

Resultado (de `work/recovered/gdre_export.log`):

| Item | Resultado |
| --- | --- |
| Scripts GDScript | **553 de 553** descompilados para `.gd` legível; 0 falhas (`Decompiled scripts: 553`, `Scripts not decompiled: 0`). `controls.gd` tem 862 linhas legíveis. Formatação difere do original (linhas em branco e `: =` do descompilador) |
| Recursos importados | 11 363; 11 360 convertidos; 3 falhas |
| Falhas | 3 conversões falharam (`Failed conversions: 3`); o log detalha só uma: `res://assets/models/kenney/arcade/prize-wheel.glb` (`glTF: Cannot get node for animated track using path: prize-wheel/rotate-z`). As outras 2 não foram identificadas |
| Bytecode | O GDRE detectou `Bytecode Revision: 4.5.0-stable (ebc36a7)`, a revisão mais nova que ele conhece; vale para os .gdc do 4.7.1. Serve de valor para `--bytecode` no caminho de patch |
| Erros esperados | `Failed to find gdextension libraries` para `discord-rpc-gd` e `webrtc_native` (as bibliotecas nativas não estão no pck) |
| "Lossy" | 559 (o log não diz quais; **não investigado**; ver risco das texturas) |
| Cenas | 302 `.tscn` em `scenes/` (303 no total); recuperadas como texto |
| Shaders | 48 `.gdshader` + 4 `.gdshaderinc` recuperados (ex.: `shaders/water.gdshader`) |
| Texturas | 8 579 `.png` recuperados + 8 733 `.ctex` originais mantidos. PNGs vêm de texturas comprimidas em VRAM (ETC2/ASTC), então são **cópias com perda**, não os originais |
| Áudio | 250 `.ogg` + 106 `.wav` |
| Modelos | 1 369 `.glb` |
| `project.godot` | recuperado, `config/features = 4.7, Mobile`, 21 autoloads, plugin `duckpanel` |
| GDExtensions | `.gdextension` de `discord-rpc-gd` e `webrtc_native` recuperados (as bibliotecas nativas não estão no pck) |
| Total | 45 117 arquivos, 1,2 GB (inclui 10 465 `.import` e 10 464 `.md5`) |

Avisos do log: "Duplicate IDs found in cache" (UIDs repetidos entre `assets/ui/cooking/...` e `assets/sprites/picnic/...`; o GDRE escolheu um); e "Scene Export in headless mode is limited" (recomenda repetir sem `--headless` se alguma cena falhar; nenhuma cena falhou neste log).

Não foi feito: abrir o projeto no editor 4.7.2 (`--import` carrega plugins de editor; só em sandbox, depois de remover `beckett`/`duckpanel`), reexportar, comparar byte a byte com o original, validar os 559 itens "lossy".

Como editar (opções):
1. **Reexportar** o projeto recuperado com o editor 4.7.2: caminho mais limpo, mas reimporta 11 k recursos e usa texturas PNG com perda, a menos que se mantenha a pasta `.godot/imported` do pck.
2. **Patch** do pck: `--compile=<GD> --bytecode=4.5.0` (revisão detectada) e `--pck-patch=<pck>` mantêm texturas e cenas originais. Só scripts mudam. Ainda não testado: compilar um `.gd` e conferir se o motor 4.7.2 carrega o `.gdc`.

## 7. GDExtension e `dlopen` nas bases

- bavvtm: `dlopen` stubado; README diz "only pure GDScript projects are supported". O exportador é GDExtension, mas só de editor (`editor_only = true`).
- calosguilherme: `platform/switch/compat/dlfcn.h` devolve nulo; `docs/pendencias.md` item 5: "o Switch homebrew não carrega bibliotecas avulsas". Saída citada: compilar a extensão estaticamente num runtime próprio.
- Consequência: `addons/discord-rpc-gd` e `addons/webrtc_native` não carregam. A engine registra erro no log ao ler o `.gdextension` sem entrada para a plataforma, mas segue. Mesmo assim removemos os dois (ver CHANGES.md).

## 8. Riscos e pontos em aberto

1. **Texturas ETC2/ASTC no NVK/Maxwell**: o projeto importa só ETC2/ASTC (`textures/vram_compression/import_etc2_astc=true`). Se o NVK do Switch não anunciar essas features, as texturas falham. Mitigação: ligar `import_s3tc_bptc` e reimportar (aumenta o pck). Verificar em hardware.
2. **Jolt Physics** (`3d/physics_engine="Jolt Physics"`): o `calosguilherme` desliga Jolt; o bavvtm não diz. Conferir `modules/jolt_physics` no build do bavvtm. Alternativa: Godot Physics.
3. **RAM**: pck de 470 MB, texturas 307 MB de ctex, mundo 3D HD-2D. Não abrir pelo Álbum.
4. **Primeiro boot** com tela preta por compilação de shaders (48 shaders customizados).
5. **WebRTC**: `WebRTCPeerConnection` continua no core se o módulo `webrtc` estiver no build; sem `webrtc_native` a instância fica não configurada. Ver CHANGES.md (b).
6. **Feature tags**: `OS.has_feature("mobile")` e `"pc"` no Switch **não verificados** (o `os_switch.cpp` do bavvtm não implementa `has_feature`). `controls.gd:571` e `settings.gd` dependem de `mobile` (toque x teclado, qualidade, física a 30 Hz).
7. **Sem teste de bytecode** entre 4.7.1 e 4.7.2.
8. **Fan game com material da Nintendo**: uso pessoal; não distribuir pck nem `.nro` contendo o jogo.
9. Colima: 6 GiB RAM é pouco para compilar o NVK (LLVM/Rust).

## 9. O que existe na máquina e o que falta

Verificado:

| Item | Estado |
| --- | --- |
| `/opt/devkitpro` | **ausente** |
| devkitPro para macOS | ausente (o instalador `.pkg` precisa de `sudo`; não usar) |
| Docker | presente: `/opt/homebrew/bin/docker`, Docker 29.x via colima, aarch64, 4 CPUs, 6 GiB, 40 GiB; imagem local só `openproject/openproject` |
| Godot | `/opt/homebrew/bin/godot` = 4.7.2.stable.official.ed1daf0bf (+ `/Applications/Godot.app`) |
| Python | `/opt/homebrew/bin/python3` 3.15.2; `pip3` presente |
| scons, cmake, ninja, meson | **ausentes** no macOS (não necessários se tudo rodar no container) |
| rustc/cargo | **ausentes** no macOS (necessários só dentro do container) |
| zstd, git | presentes |
| sudo | não usado |

Instalado nesta fase (fora do projeto, por que): apenas o `GDRE_tools-v2.7.4-macos.zip` em `/tmp/pba-scratch/gdre-bin`, para recuperar o pck. Nada global. `/tmp` é volátil; o binário baixa de novo do release.

Falta para o build: imagem `devkitpro/devkita64` (arm64) + pacotes apt/pip/Rust/`dkp-pacman` dentro do container, clones do Godot 4.7.2, godot-cpp 10.0.0, mesa-switch (commit fixo). Nenhum desses downloads foi feito: o total (imagem + Rust nightly + clones + paths do mesa) pode passar de 2 GB, o limite que você fixou para parar. **Parei antes do build.**

### Decisões para o dono

1. Autorizar o download (provavelmente >2 GB: imagem devkita64, Rust nightly, clones) e o build dentro do Docker/colima?
2. Aumentar a VM colima (CPU/RAM/disco) ou mover o disco da VM para o `/Volumes/SSD`? Isso altera a configuração global da colima.
3. Caminho de edição: reexportar (seção 6.1) ou patch do pck (6.2)? Recomendo testar o patch primeiro; reexportar se o bytecode 4.7.1 não rodar na 4.7.2.
4. Aceitar `bavvtm` (MIT, Vulkan Mobile, sem fallback OpenGL) ou preferir `calosguilherme` (fallback OpenGL automático, licença indefinida, Jolt desligado)?

## 10. Próximos passos (após aprovação)

1. Montar o container (Dockerfile a partir da referência do `calosguilherme` + pacotes do `setup.sh`), compilar mesa-switch e os templates `debug`/`release`.
2. Aplicar as mudanças de `docs/CHANGES.md` no projeto recuperado (cópia nova, longe de `work/src`).
3. Abrir o projeto recuperado em sandbox com o editor 4.7.2 (sem os plugins de dev), conferir erros de parse.
4. Gerar `.nro` + `.pck`, testar no hardware (segurando R), coletar o log em `sdmc:/switch/<jogo>/`.
