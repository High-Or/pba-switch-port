# Registro do build (fase 2, 2026-11-30 / 2026-12-01)

## VM colima
Antes: 4 CPUs, 6 GiB, 40 GiB. Depois (`colima stop; colima start --cpu 8 --memory 12 --disk 60`): 8 CPUs, 11,65 GiB (`docker info`), `/var/lib/docker` 59 G. O container `openproject` (restart `unless-stopped`) voltou sozinho. Disco interno do host: 39 GiB livres no início, 20 GiB ao final.

## O que foi baixado
| Item | Tamanho |
| --- | --- |
| Imagem `devkitpro/devkita64:latest` (arm64) | 2,72 GB |
| Imagem `pba-switch-build` (Ubuntu 24.04 + apt + Rust nightly + bindgen/cbindgen + cópia de /opt/devkitpro) | 6,74 GB |
| Volume `pba-work`: clone bavvtm `30230a14` + mesa-switch `0ff52079` + Godot `4.7.2-stable` + builds | 2,96 GB (bav 2,8 GB) |
| GDRE tools v2.7.4 macOS | 71 MB |
| `docker system df` final: imagens 12,76 GB | |

## Passos e saídas
1. `build-env/Dockerfile` (replica `setup.sh` do bavvtm em Ubuntu 24.04 arm64; devkitPro copiado da imagem oficial, sem sudo nem dkp-pacman).
2. `./build.sh mesa` com `ALLOW_DIRTY=1`: a checagem de checkout sujo do `build-unified-linux.sh` recusa o build porque `clone_mesa` copia os arquivos de overlay para dentro do clone. Resultado: `EXIT=0`, SDK `mesa-26.2.4-switch-unified-horizon-sdk.zip`, sha256 `33601d5a248f0bf2855a152132660d6f01abc742f33e1a664047aedf3c846782`.
3. `./build.sh godot release`: `EXIT=0`, `build/release` (91 698 584 B, stripped) e `Godot_4.7.2-stable_switch.release.nro`. Só o template **release** foi compilado (o `debug` não).
4. Módulos: `module_jolt_physics_enabled: False` em `platform-overlay/detect.py:70` ("disabled for now"); nenhum arquivo de `modules/jolt_physics` foi compilado. `webrtc` foi compilado (classes existem sem implementação).
5. Projeto: `tools/apply_changes.py work/port` (remove addons beckett, duckpanel, discord-rpc-gd, webrtc_native e entradas de `project.godot`; stub de Discord; guarda `NetLink.available()` em `net_link.gd`/`net.gd`/`cable_club_panel.gd`; glifos Switch e troca A/B em `controls.gd`; remove links externos de `main_menu.gd`/`save_slots_menu.gd`; `3d/physics_engine="GodotPhysics3D"`). Todas as substituições exigem 1 ocorrência exata.
6. `godot --headless --path work/port --import` (4.7.2): 6 s, só avisos de UID duplicado (já existiam).
7. `godot --headless --path work/port --export-pack "Switch pack" out/PokemonBattleAdvanced.pck`: exit 0, 24 s, 0 erros; 352 MB, magic `GDPC`, formato 4, engine 4.7.2, 23 256 arquivos. Scripts compilados em `.gdc` (sem erro de parse); nenhuma entrada `res://addons/`. Preset em `work/port/export_presets.cfg` (plataforma Linux só para empacotar; ETC2/ASTC, sem S3TC/BPTC).
8. `.nro`: no container, `nacptool --create "Pokemon Battle Advanced" ... 0.6.2a` e `elf2nro build/release ... --icon --nacp --romfsdir` (romfs com `applet_splash.rgba.z`). Cabeçalho `HOMEBREW`/`NRO0`; 91 692 312 B. Modo separado `.nro` + `.pck` (não fused).

## Desvios do plano
- O exportador do bavvtm (GDExtension Linux x86_64) **não foi compilado nem usado**; o `.pck` saiu do Godot 4.7.2 do macOS e o `.nro` foi montado com `elf2nro`/`nacptool` do devkitPro (caminho B do PLAN.md). É o mesmo que o exportador faz, passo a passo, mas não é o fluxo oficial da base.
- Uma recuperação do GDRE terminou incompleta sem erro na primeira tentativa (causa não diagnosticada, possivelmente pressão de memória durante o `docker build`); repeti e saiu completa (553/553 scripts).

## Não testado
Nada rodou em Switch real nem em emulador. Não verificados: boot, renderização Vulkan/NVK, texturas ETC2/ASTC, `OS.get_name() == "Switch"`, mapeamento A/B, carregamento do `.pck` pelo nome-base, tamanho de RAM, desempenho sem Jolt.

# Fase 3: forwarder NSP (2026-12-01) — bloqueada

Resultado: **nenhum `.nsp` foi gerado**. Nenhum venv foi criado e nada foi instalado.

## O que o README do NTON (rlaphoenix/NTON, GPL-3.0, último push 2026-10-24) exige
- `prod.keys` do próprio console (extraídas com Lockpick_RCM). Procuradas em `~/.switch/prod.keys`, no diretório atual ou no diretório de instalação do NTON. Esta máquina não tem esse arquivo registrado no projeto, e a busca por chaves está fora do escopo da tarefa.
- Binários empacotados só para Windows: `hacbrewpack.exe`, `hptnacp.exe`, `nstool.exe`. Esta máquina é macOS arm64; o NTON não roda aqui sem Wine ou Windows.
- Firmware 12.0.0 ou mais novo no console.
- O caminho do NRO é gravado no forwarder no momento da geração (`--sdmc "/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.nro"`). Mover o `.nro` depois quebra o forwarder.
- Título, publisher, versão e ícone saem do NRO ou de `--name`, `--publisher`, `--version`, `--icon`. O Title ID é sorteado e checado contra `game_title_ids.json`; `--id` fixa um valor.
- O NSP gerado tem assinatura inválida. Para instalar e abrir no console é preciso sigpatches/sys-patch no Atmosphere. O README do NTON avisa de risco de banimento para qualquer forwarder NRO→NSP.

## Alternativas (só descritas, não executadas)
1. `TooTallNate/switch-nsp-forwarder`: gera o forwarder no próprio Switch, a partir do `.nro` no SD, sem chaves no PC.
2. `nsp-forwarder.n8.io`: versão web; exigiria navegador e envio de dados a um serviço externo.
3. NTON no Windows ou sob Wine, com `prod.keys` fornecidas pelo dono.
4. Não gerar NSP: abrir o `.nro` pelo hbmenu em modo título (segurar R), como já descrito em `dist/README.md`.

## Não testado
Nada desta fase foi executado: sem geração, sem validação de PFS0, sem instalação em console.

# Fase 3b: forwarder gerado no próprio Switch (2026-12-01)

Decisão do dono: sem `prod.keys` no Mac, o NSP é gerado no console com `TooTallNate/switch-nsp-forwarder` (substitui o NTON da fase 3).

## Baixado
`dist/tools/nsp-forwarder.nro`, release 0.0.8, por `curl` (sem navegador). Pasta nova e vazia. O `.nsp` da mesma release **não** foi baixado. O arquivo não foi executado no Mac.

| Item | Valor |
| --- | --- |
| Tamanho | 11 585 582 B (igual ao da API de releases) |
| sha256 | `c668d6cf665ec8f38faf6288d7767df2ca3796bb0502ac25a5ae20eeecd4bdb5` (igual ao `digest` da API) |
| Cabeçalho | bytes 0x10–0x13 = `NRO0`, `HOMEBREW` em 0x08 |

## O que o código mostra (tag 0.0.8: `src/`, `package.json`, `CHANGELOG.md`)
- App JS (nx.js, React) com licença MIT; ele roda no console como NRO e gera o NSP com `hacbrewpack` compilado para WASM (`romfs/hacbrewpack.wasm`).
- Só abre em modo título: se `Switch.appletType()` não é `Application`, mostra "Applet Mode" e pede relançar com R.
- Lista os `.nro` de `sdmc:/switch/` e de uma subpasta abaixo (`nroIterator`, `recursive` só um nível). A tecla X abre um seletor de arquivos a partir de `sdmc:/`.
- Nome, autor e versão vêm do NACP do NRO (`Switch.Application`); o ícone é redimensionado para 256x256 JPEG abaixo de 0x20000 B.
- Title ID: SHA-256 de `caminho + argumentos`, `0x0100000000000000 | (hash64 & 0x00FFFFFFFFFFF000)` (mesma regra do sphaira). Não consulta lista de colisões, ao contrário do NTON.
- O caminho do NRO é um campo editável gravado no forwarder.
- Chaves: lê `sdmc:/switch/prod.keys`; se não existe, deriva `header_key` pelo serviço `spl:mig` do console (`src/prod-keys.ts`) e usa um `key_area_key_application_00` fixo. Só mostra o erro `"prod.keys" File Not Found` se as duas vias falharem.
- Saída: **X** instala o NSP via `installNsp(..., NcmStorageId.SdCard)`; **Y** grava `<nome> [<TitleID>].nsp` na raiz do SD. A tela "Success" sai com **+**.
- Não há código de desinstalação. Não há código que instale ou verifique sigpatches. Não há firmware mínimo declarado.

## Suposições (não confirmadas pelo código)
- A derivação por `spl:mig` funciona em Atmosphere/firmware do dono.
- A instalação e a abertura do NSP não assinado exigem sigpatches ou sys-patch (afirmado pelo README do NTON para NSPs desse tipo).
- Firmware 12.0.0+ como referência (vem do README do NTON, não desta ferramenta).
- Caminhos de menu do HOME para apagar o título.

## Alterações
- `dist/README.md`: seção "Gerar e instalar o NSP no Switch (opcional)", com passos, tabela de hash, requisitos e desinstalação.
- `dist/tools/nsp-forwarder.nro`: ignorado pelo git (`*.nro` no `.gitignore`).

## Não testado
Nada rodou em Switch real: não foi testado abrir a ferramenta, a derivação de chaves, a geração, a instalação, o ícone, nem o jogo pelo forwarder. Validado só: tamanho, sha256 e cabeçalho do `.nro` baixado, e a leitura do código-fonte.


# Fase 6: v2 com a correção das texturas (2026-12-01)

Entrega em `dist/v2/PokemonBattleAdvanced/`. `dist/PokemonBattleAdvanced/` (v1) não foi alterado (sha256 do `.pck` v1 conferido igual ao do README).

## Passos e saídas
1. `cp -cR work/port work/port-v2` (clone APFS). `python3 -I tools/apply_v2.py work/port-v2`: C1, C2, C3 e `[DBG]` (ver `docs/CHANGES.md`, seção v2). `work/port` ficou com o mesmo md5 em `props.gd`.
2. `godot --headless --path work/port-v2 --import` (4.7.2): 14 s, saída 0, 0 erros (avisos de UID duplicado que já existiam). 244 `.s3tc.ctex` e 244 `.etc2.ctex` gerados.
3. `godot --headless --path work/port-v2 --export-pack "Switch pack" work/out-v2/PokemonBattleAdvanced.pck`: 24 s, saída 0, 0 erros, 23 748 entradas, magic `GDPC`.
4. `.nro`: **reutilizado da v1**, sem refazer. O template (`build/release`) não mudou, e a instrumentação e as correções são só GDScript e dados dentro do `.pck`. sha256 `9c19c38f…01d2`, 91 692 312 B.
5. `cp` dos dois arquivos para `dist/v2/PokemonBattleAdvanced/`. `.pck`: 594 435 560 B, sha256 `74271495b6d080fad8197498ebc0a029616cc5b62feabfbdd4fe930bf547b21e`.

## Tamanho
v1 352 431 288 B → v2 594 435 560 B (+242 004 272 B). Limite de arquivo no FAT32: 4 294 967 295 B; folga de 3 700 531 735 B (o `.pck` usa 13,8 % do limite).

## Validação sem o console (tudo no macOS, com `HOME` apontando para pasta temporária para não tocar nos saves do app original; só leitura dos `.pck`)

**(a) `.import` de textura com arquivo de variante no pacote** (`tools/check_pck_imports.py`, caminho completo):

| | texturas com `.ctex` indicado e presente | sem nenhum | variantes das 244 |
| --- | --- | --- | --- |
| v1 | 8 520 de 8 764 | 244 | nenhuma |
| v2 | **8 764 de 8 764** | 0 | 244 `s3tc` + 244 `etc2` |

O único `.import` sem `path` em ambas é `data/patrons.csv` (importador CSV; não é textura).

**(b) varredura H-C** (`tools/make_sweep_list.py` + `tools/sweep_resources.gd`, via `--main-pack`; carrega por caminho de origem cada `.png`, `.jpg`, `.glb`, `.tres`, `.tscn`, `.res`, `.gd`, mais cada arquivo de variante `.ctex` declarado; conta `null`, script que não compila e cena não instanciável):

| | carregamentos | falhas | detalhe |
| --- | --- | --- | --- |
| v1 | 19 494 | **590** | 338 `.glb`, 126 `.jpg`, 118 `.png`, 1 `.tres` (`cave_rock`), 7 `.gd` |
| v2 | 19 984 | **4** | 4 `.gd` pré-existentes (labs e `demo_end_card`) |

As 11 texturas do log do console, os 3 `.glb` (`pc`, `server1`, `town_sign`) e `cave_rock.tres` falham na v1 e carregam na v2. Os scripts `mewtwo_escape.gd`, `prop_model.gd` e `museum_fossil.gd` e a mensagem "Failed to compile depended scripts" deixam de falhar. O macOS reproduz a cascata do console na v1.

**(c) recurso ausente** (`tools/test_missing_model.gd`, chama `Props.place`):
- v1: `Cannot call method 'instantiate' on a null value` para o modelo inexistente e para o `town_sign` real; `place` devolve `null`.
- v2: modelo inexistente devolve um `Node3D` vazio, com `ERROR: props: model failed to load, using empty placeholder: <caminho>` e `[props] MISSING model <caminho>`; segunda chamada repete o log (o `null` não ficou no cache); `town_sign` carrega (1 malha, 3 filhos no pai); o processo termina normalmente.
- Limite do teste: o Godot do macOS é um build de editor e trata a chamada em `null` como erro de script. A queda do processo (Data Abort em `PackedScene::instantiate`) é do template release do Switch e só o console reproduz.

## Não testado (só o console confirma)
Que o jogo passa da tela de título e que as 244 texturas aparecem; quais variantes o NVK reporta (`[DBG] boot …` mostra); o tempo do boot e dos autoloads no console (`[DBG] autoload loaded …`); que o crash em `PackedScene::instantiate` não volta por outro caminho com `load()` nulo (os pontos de `instantiate` listados como não alterados em `docs/CHANGES.md`); RAM com os 242 MB a mais no pacote.


# Fase 8: v3-diag (2026-12-01)

Só o `.pck` muda (instrumentação `DbgTick`, flag `no_prewarm`, logs de cena); `.nro` reutilizado (sha256 `9c19c38f…01d2`). `.pck` 594 440 136 B, sha256 `0b484fa03a85d4de262b2cdec255fe849b58689240c8ed2378d1e2651f62113f`, em `dist/v3-diag/PokemonBattleAdvanced/`. Geração: `tools/apply_v3.py` sobre cópia de `work/port-v2`. Detalhes, verificação e roteiro de teste: `docs/DEBUG-DEVICE-LOST.md`, seção 9.
