# Testar o PBA no Switch por nxlink (2026-12-02)

Só verificação e roteiro. Nenhum build novo, nada escrito na SD, nada instalado, sem commit. Para compilar o `nxlink.c` usei só `/tmp/pba/nx/tools/out/nxlink` (fora do projeto e do PATH).

Marcas: [FATO] visto no código ou no arquivo, com a referência; [FONTE] afirmação de documentação externa; [HIPÓTESE] não verificado.

## Resposta curta

**Sim, o `.nro` atual já manda stdout/stderr por Wi-Fi sem recompilar.** Não precisa copiar o `.nro` no SD nem reiniciar o Switch para ver o log: basta enviar o `.nro` pelo netloader do hbmenu.

**O `.pck` não vai por nxlink.** Ele precisa estar na SD. Trocar o `.pck` continua exigindo cópia na SD (ou FTP, ver seção "Trocar o .pck").

## Q1. O template chama `socketInitializeDefault()` e `nxlinkStdio()`?

**Sim.** [FATO] `platform-overlay/godot_switch.cpp`, função `main()`, linhas 17–25 (repositório `bavvtm/godot-platform-switch`, branch padrão, lido pelo GitHub):

```cpp
int main(int argc, char *argv[]) {
	csrngInitialize();
	socketInitializeDefault();
	if (nxlinkStdio() < 0) {
		nx::init_file_logging_from_argv(arg0);   // fallback: <pasta do .nro>/logs.txt
	} else {
		setvbuf(stdout, nullptr, _IONBF, 0);
		setvbuf(stderr, nullptr, _IONBF, 0);
	}
```

- Sem nxlink, cai em `logs.txt` na pasta do `.nro` (`switch_wrap.cpp:120`, `init_file_logging_from_argv`). É o `logs.txt` que o projeto já lê.
- `socketExit()` está nas linhas 88 e 144.
- O commit que usamos é o `30230a14` (BUILD.md). Li o HEAD atual do GitHub, não esse commit exato. [HIPÓTESE] que `godot_switch.cpp` não mudou entre os dois; a Q3 confere o binário.
- Não há ponto de inserção a propor: já existe.

[FATO] Em `release`, os `TRACE(...)` (`[BOOT] ... ms`, `After Main::setup`) são removidos: `switch_wrap.h:19-23` só os ativa com `DEBUG_ENABLED` ou `ENABLE_NXLINK`. Nenhum dos dois é definido nos nossos builds de release (`detect.py` só define `DEBUG_ENABLED` para `template_debug`; `grep ENABLE_NXLINK` só aparece nos `#if`). Então o nxlink traz o que o jogo imprime (`print`, `push_error`, `[DBG] ...`) e as mensagens do Godot, mas não os `[BOOT]` do template.

## Q2. DemoxDev/godot-switch-template contra bavvtm

Fontes: `README.md`, `docs/porting-notes.md`, `platform/switch/nx_wrap.cpp`, `display_server_switch.cpp` (HEAD).

| Ponto | DemoxDev | bavvtm (nosso `.nro`) |
| --- | --- | --- |
| `socketInitializeDefault()` + `nxlinkStdio()` | Sim, `nx_wrap.cpp:116-125` | Sim, `godot_switch.cpp:19-20` |
| Fallback de log no SD | `<pasta>/log.txt`, cada linha com `[ssss.mmm]` desde o boot (`nx_wrap.cpp:31-34`) | `<pasta>/logs.txt`, sem carimbo de tempo |
| Frame lento | `PROFILE: slow frame N ms` para frame > 100 ms (`display_server_switch.cpp:119`) | Não tem |
| `mkdir` da pasta do app | Sim | Sim (`ensure_dir`) |
| Arquivo `gl_selftest` | Sim | Não |
| Renderer | **Só GLES3 (Compatibility); "The engine binary has no Vulkan"** | Vulkan NVK (Mobile e Forward+) |
| Pacote | `game.pck` fundido no romfs | `.pck` ao lado do `.nro`, ou fundido |
| Emulador | Cita Eden para iteração rápida | Não cita |

[FATO] O que dá para aproveitar são duas ideias, não código (o Demox não roda o nosso renderer):
1. **Carimbo de tempo por linha** no log. Já temos `DbgTick` em GDScript; `Time.get_ticks_msec()` no `print` dá o mesmo sem recompilar.
2. **`PROFILE: slow frame`**: dá para reproduzir em GDScript com `_process(delta)` e `if delta > 0.1: print(...)`. Os builds de diagnóstico (v3-diag em diante) já medem isso (DEBUG-PERF.md); não confirmei se já imprimem o limiar de 100 ms.

Para o nxlink em si, a bavvtm faz o mesmo que o Demox. [FONTE] O próprio README da bavvtm credita o Demox pelas referências de shims POSIX.

## Q3. O `.nro` atual já tem nxlink?

**Sim.** [FATO] `dist/PokemonBattleAdvanced/PokemonBattleAdvanced.nro`, sha256 `9c19c38fc68e25c5f3cbf7a226d81ce029ff615c21a7ba8e0a2293de5bb201d2` (igual ao de v2…v7b; todos reutilizam este `.nro`).

- `strings -a … | grep -F _NXLINK_` acha **1** ocorrência, em sequência com `soc:`, `_NXLINK_`, `stdnull`, `sdmc` (offset de strings 305259–305263). É o texto de `nxlinkSetup`/`nxlinkStdio` e dos devoptabs da libnx.
- [FATO] Código da libnx (`nx/source/runtime/nxlink.c`, 23 linhas): `nxlinkSetup()` procura em `__system_argv[argc-1]` uma string de 16 caracteres com `_NXLINK_` na posição 8 (8 dígitos hex do IP do Mac + `_NXLINK_`), e guarda o IP em `__nxlink_host`.
- Strings do nosso código no binário: `logs.txt` (1), `args.txt` (2), `CPU-Boost (1785` (1), `romfs:/game.pck` (1). `[BOOT]` e `After Main::setup`: 0 (esperado em release, ver Q1). Isso bate com o `godot_switch.cpp` lido e indica que o `.nro` vem desse código.
- O binário é stripped: `nxlinkStdio` e `socketInitializeDefault` não aparecem como nome de símbolo. As strings de serviço (`bsd:u`, `nifm`) também não aparecem em `strings`; a libnx as guarda em campos de 8 bytes que `strings` não separa. [HIPÓTESE] que a ausência não prova nada. A prova é: o código-fonte chama as duas funções incondicionalmente e `_NXLINK_` está no binário.
- Não rodei o `.nro`. Só o teste no Switch confirma o stdout chegando.

## Q4. `nxlink` no Mac

- [FATO] devkitPro não está em `/opt/devkitpro`; `nxlink` não está no PATH; `brew search nxlink` e `brew search devkitpro` não acham pacote do nxlink (só nomes parecidos sem relação).
- [FATO] O `nxlink` vem de `switchbrew/switch-tools` (`src/nxlink.c`, 734 linhas). Dependência real: **zlib** (`#include <zlib.h>`) e os headers POSIX de socket. Ele usa `getopt_long` e `poll`. No macOS 27 com Command Line Tools, o zlib do SDK basta.
- [FATO] **Compilei sozinho, num diretório temporário, sem instalar nada:**

  ```
  mkdir -p /tmp/pba/nx/tools/out
  cc -O2 -o /tmp/pba/nx/tools/out/nxlink /tmp/pba/nx/tools/nxlink.c -lz
  ```

  Resultado: 1 aviso (`-Wpointer-sign` em `getsockopt`, linha 126), sem erro, binário Mach-O arm64 de 53 416 B; `nxlink --help` imprime a ajuda. O caminho `/tmp/pba/...` pode sumir; para repetir, baixe `https://raw.githubusercontent.com/switchbrew/switch-tools/master/src/nxlink.c` e rode o `cc` acima numa pasta nova.
- Não precisa de devkitPro, autotools nem Docker. O `configure.ac` do switch-tools exige zlib e lz4, mas o lz4 serve a outras ferramentas do pacote (`nxlink.c` só inclui `zlib.h`).
- [HIPÓTESE] Alternativa sem compilar: o Docker (colima) com a imagem `devkitpro/devkita64` já tem `nxlink` em `/opt/devkitpro/tools/bin`, mas o container teria de estar na mesma rede do Mac para o `-s` (o Switch conecta de volta ao IP do Mac na porta 28771). Fica mais frágil que compilar; colima está parado neste momento (`docker ps` não conecta).
- [FATO] Opções do `nxlink`: `-a <ip>` (endereço do Switch; sem ele faz broadcast), `-r <n>` tentativas, `-p <caminho>`, `--args <texto>`, `-s` (depois do envio, abre servidor TCP na porta 28771 e imprime o stdout).
- Rede: o Mac e o Switch na mesma rede; porta TCP 28771 de entrada no Mac. [HIPÓTESE] o firewall do macOS pergunta na primeira execução; se estiver ligado, permitir o `nxlink`.

## Q5. Como o nxlink trata o `.pck`, `user://` e `args.txt`

**O `nxlink` envia um arquivo só, o `.nro`.** [FATO] `nxlink.c:551` usa `argv[optind++]` como único arquivo. No lado do Switch, `netloader.c:418-426` aceita `.nro`; qualquer outra extensão cai em "fileassoc" e dá `File-extension/filename not recognized` se não houver associação. Logo, o `.pck` (352 MB na v1, 594 MB na v2+) **tem de estar na SD**. O `.nro` comprime para cerca de 33 MB (zlib nível 6, medido em memória no Mac); o nxlink envia o fluxo comprimido. [HIPÓTESE] 20 a 60 s por envio em Wi-Fi comum.

**Onde o `.nro` cai.** [FATO] `netloader.c:408`: `"%s/%s", menuGetRootPath(), filepath`, e `menu.c:436` define `rootPath` como `<sdmc:>/switch`.
- Sem `-p`: o nxlink manda só o nome do arquivo, então cai em **`sdmc:/switch/PokemonBattleAdvanced.nro`**.
- Com `-p pasta/arquivo.nro`: cai em `sdmc:/switch/pasta/arquivo.nro`.
- [FATO] **Armadilha do `-p`:** em `nxlink.c:582-593` o teste `basepath[strlen(basepath)] == '/'` lê o terminador `\0`, nunca é verdadeiro. O valor de `-p` é usado **como caminho completo, com o nome do arquivo**. `-p PokemonBattleAdvanced/` com barra no fim não acrescenta o nome. Use `-p PokemonBattleAdvanced/PokemonBattleAdvanced.nro`.
- [FATO] O netloader **não cria pastas** (`netloader.c`: nenhum `mkdir`; `open(filepath, O_CREAT|O_WRONLY…)` falha com `ENOENT` se a pasta não existe). `sdmc:/switch/PokemonBattleAdvanced/` já existe na instalação atual.
- [FATO] O hbmenu passa o caminho do `.nro` como `argv[0]` (`netloader.c:420`, `launchAddArg(ad, me->path)`) e o IP do Mac como último argumento (`_NXLINK_`), que a libnx retira antes do `main`.

**Como o jogo acha o `.pck`.** [FATO] `OS_Switch::set_executable_path(argv[0])` (`godot_switch.cpp:104`); o Godot procura `<nome-base>.pck` ao lado do executável, e `get_app_dir_from_argv` (`switch_wrap.cpp:97-118`) tira o nome do arquivo de `argv[0]`. Com `-p PokemonBattleAdvanced/PokemonBattleAdvanced.nro`:

| Item | Caminho |
| --- | --- |
| `.nro` enviado | `sdmc:/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.nro` |
| `.pck` esperado (já na SD) | `sdmc:/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.pck` |
| `user://` | `sdmc:/switch/PokemonBattleAdvanced/data` (`os_switch.cpp:106-125`: `get_user_data_dir` = pasta do executável + `/data`) |
| `args.txt` | `sdmc:/switch/PokemonBattleAdvanced/args.txt` (`switch_wrap.cpp:167-184`: lê `<pasta>/args.txt` e, se vazio, `romfs:/args.txt`) |
| `logs.txt` (só sem nxlink) | `sdmc:/switch/PokemonBattleAdvanced/logs.txt` |

Isso é o **mesmo layout da instalação atual**: saves, `key_bindings.cfg` e cache continuam onde estão. O `args.txt` fica como está (tokens separados por espaço ou linha; `#` abre comentário).

Sem `-p`, o `.nro` cai em `sdmc:/switch/`, o jogo procura `sdmc:/switch/PokemonBattleAdvanced.pck` (não existe), e `user://` vira `sdmc:/switch/data`, com saves novos e vazios. **Use sempre o `-p`.**

[FATO] Os argumentos que o nxlink passa depois do nome do `.nro` (ou em `--args`) entram como argv do jogo e `build_setup_args` os repassa ao `Main::setup` antes dos do `args.txt` (`switch_wrap.cpp:240-243`). Dá para passar `--main-pack` ou uma cena sem editar o `args.txt`. [HIPÓTESE] não testado no console.

## Q6. Perfil de clock pelo netloader

- [FATO] Nos logs do projeto, o processo é `Program ID 0100152000022000`, `Process Name hbloader` (DEBUG-DEVICE-LOST.md §8.1). Esse é o title ID do Mario Kart 8 Deluxe; o dono já usa o perfil 918/230/1065 (CPU/GPU/MEM em MHz) para ele. [FONTE] o mapeamento do ID para o MK8D vem do conhecimento do dono e da lista da Switchbrew; não o conferi hoje.
- [FONTE] O sys-clk escolhe o perfil pelo title ID do aplicativo em primeiro plano, em `/config/sys-clk/config.ini`, seção `[<TitleID>]`, com chaves `docked_cpu/gpu/mem`, `handheld_cpu/gpu/mem` e variantes `handheld_charging_*` (README do sys-clk, `retronx-team/sys-clk`). Frequências em MHz, ajustadas ao valor suportado mais próximo.
- [HIPÓTESE, bem apoiada] O netloader **não muda o título**: o hbmenu roda dentro do processo `hbloader` do título "emprestado" (o do takeover) e o hbloader encadeia o próximo `.nro` no mesmo processo. Logo, `.nro` enviado por nxlink herda o title ID do hbmenu, e o perfil do sys-clk desse título continua valendo. Não vi isso documentado numa linha única; confirme no console (item 5 do roteiro).
- Para manter o perfil rápido: abrir o hbmenu **em modo título pelo mesmo jogo de sempre** (segurar R ao abrir esse jogo) e usar o netloader dali. Se o dono abrir o hbmenu pelo Álbum (applet), o processo é outro e o jogo não abre por falta de RAM (README do dist e da bavvtm).
- Config (exemplo; os valores são os que o dono já usa, a seção deve ser o ID do jogo que ele usa de takeover):

  ```
  [0100152000022000]
  docked_cpu=918
  docked_gpu=230
  docked_mem=1065
  handheld_cpu=918
  handheld_gpu=230
  handheld_mem=1065
  ```

  [FONTE] O README do sys-clk limita o clock de GPU em modo portátil a 460 MHz (614 MHz no Mariko) e mem/CPU não têm limite; 230 MHz de GPU está dentro do limite. Não edite o `config.ini` sem o dono pedir; é arquivo do console.
- [FATO] O jogo pede `appletSetCpuBoostMode(ApmCpuBoostMode_FastLoad)` no início (`godot_switch.cpp`, "CPU-Boost (1785 MHz)"), e o `.nro` contém essa string. Isso vale durante o carregamento, independente do sys-clk.

## Q7. Emuladores no Mac

- [FONTE] **Eden** (`eden-emu.dev`): "available for Linux, Windows, macOS, Android"; o repositório (`git.eden-emu.dev/eden-emu/eden`) tem commit de 2026-11-30 "Add a macOS cross toolchain (#4835)". Compila para macOS; não confirmei o desempenho nem a GPU usada.
- [FONTE] **Ryubing/Ryujinx** (`ryujinx.app`): "macOS: Only Apple Silicon Macs are properly supported". O README do repositório cita Vulkan/Metal via MoltenVK, "macOS Big Sur (Apple Silicon)" como requisito mínimo.
- [FONTE] O Demox diz ter testado o template "in the Eden emulator" e usa o Eden para iteração rápida, mas só com **GLES3**. Nas notas: "Runs the real guest Mesa, so GL behavior matches the console; GPU and CPU speed do not". O Eden registra erros de tradução de shader que o console não tem.
- **Não achei nenhum relato de um `.nro` com Vulkan/NVK (o nosso caso) rodando em Eden ou Ryubing.** O NVK da libnx/mesa-switch fala com o `nvdrv` do Horizon (nvmap, nvgpu: GPFIFO, canais, compute). [HIPÓTESE] os emuladores implementam o subconjunto de ioctls que os jogos comerciais usam, e o NVK pode usar outros; o resultado só se sabe testando. Se o Vulkan falhar no emulador, isso não prova nada sobre o console.
- [HIPÓTESE] Mesmo se rodasse, o valor seria de lógica (menus, scripts, fluxo de cenas), não de desempenho: o próprio Demox avisa que "its timings are not representative". Já existe PROFILE-MAC.md para o custo relativo CPU/GPU no Mac, e o Godot nativo no Mac cobre a lógica sem emulador.
- Não pesquisei fóruns nem issues (a busca web do ambiente estava indisponível e a API de issues do GitHub não cobre os repositórios hospedados fora do GitHub). Lacuna declarada.

## Roteiro para o dono (comandos exatos)

Antes, uma vez:

1. **Compilar o nxlink no Mac** (um arquivo, sem instalar nada; pasta nova):
   ```
   mkdir -p ~/switch-ports/tools-nxlink && cd ~/switch-ports/tools-nxlink
   curl -sL -o nxlink.c https://raw.githubusercontent.com/switchbrew/switch-tools/master/src/nxlink.c
   cc -O2 -o nxlink nxlink.c -lz
   ./nxlink --help
   ```
   O aviso `-Wpointer-sign` é esperado. (Eu já compilei uma cópia em `/tmp/pba/nx/tools/out/nxlink`, mas `/tmp` pode ser limpo.)
2. **Garantir o `.pck` na SD** em `sdmc:/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, da versão que quer testar (como hoje). O `.nro` que já está lá pode ficar; o netloader o substitui.
3. Descobrir o IP do Switch: Configurações > Internet > Status da conexão. Mac e Switch na mesma rede.

A cada teste (sem reiniciar o Switch):

4. **No Switch:** abra o jogo de takeover **segurando R** até aparecer o hbmenu (modo título; mesmo caminho de sempre, para manter o perfil do sys-clk). Pressione **Y** (rótulo "NetLoader" no canto da tela). A tela mostra "NetLoader active" com o IP do Switch e a porta 28280.
5. **No Mac**, na pasta do `nxlink`:
   ```
   cd ~/switch-ports/tools-nxlink
   ./nxlink -a <IP-do-Switch> -s -p PokemonBattleAdvanced/PokemonBattleAdvanced.nro ~/switch-ports/pokemon-battle-advanced/dist/PokemonBattleAdvanced/PokemonBattleAdvanced.nro 2>&1 | tee ~/switch-ports/pokemon-battle-advanced/work/nxlink-$(date +%H%M%S).log
   ```
   - `-a` dispensa o broadcast. `-p …` mantém o layout atual (ver Q5). `-s` abre o servidor e mostra o stdout. O `tee` guarda o log.
   - Se o macOS perguntar sobre conexões de entrada, permita.
   - O envio leva de dezenas de segundos (≈33 MB comprimidos). O Switch inicia o jogo sozinho ao terminar.
6. O boot continua demorando uns 20 s de tela preta (shaders). O stdout aparece no Mac durante o boot.
7. **Para encerrar:** feche o jogo no Switch (HOME) ou `Ctrl+C` no Mac. Para nova rodada, volte ao passo 4 (R no jogo de takeover, Y). Não precisa reiniciar o console nem tirar a SD.

Conferências no primeiro teste (cada uma é uma hipótese até acontecer):
- (a) as linhas `CPU-Boost (1785 MHz) at main start: success` e os `[DBG] ...` aparecem no Mac;
- (b) saves e config continuam os de antes (`user://` em `…/PokemonBattleAdvanced/data`); se vierem vazios, o `-p` ficou errado;
- (c) o desempenho bate com o das rodadas em que o `.nro` foi aberto direto pelo hbmenu (perfil do sys-clk herdado);
- (d) se não aparecer nada no Mac, o `logs.txt` na SD ainda terá o log (o fallback do código).

### Trocar o `.pck`

O nxlink não envia `.pck`. Opções, da menos para a mais trabalhosa:
- Copiar para a SD, como hoje (leitor de cartão ou USB-MTP do DBI/hbmenu). Sem reiniciar o Switch não é possível trocar a SD com o jogo aberto; feche o jogo antes.
- [HIPÓTESE] Um servidor FTP no Switch (por exemplo sys-ftpd-light, ou o ftpd como homebrew) permitiria enviar o `.pck` por Wi-Fi sem tirar a SD. Não pesquisado nem testado; 594 MB por Wi-Fi leva minutos.
- Evitar trocar o `.pck`: se a mudança for só de GDScript pequeno, [HIPÓTESE] dá para carregar um pacote adicional pequeno por `--main-pack`/`args.txt`, mas isso muda o fluxo de build e **exige decisão do dono**; não proponho agora.

## O que exigiria recompilar o `.nro`

Nada é obrigatório para o roteiro acima. Melhorias opcionais, todas no mesmo `template`, com esforço estimado [HIPÓTESE]:

| Mudança | Onde | Esforço |
| --- | --- | --- |
| Carimbo de tempo por linha no stdout/log (como o Demox) | `switch_wrap.cpp`, `_log_write_cb` e o ramo `else` de `main()` (hoje só `setvbuf` unbuffered) | Pequeno: poucas linhas; rebuild de 1 arquivo + link. No clone/volume `pba-work` e no ambiente Docker de `build-env` |
| `PROFILE: slow frame` (>100 ms) em C++ | `OS_Switch::run()` (`os_switch.cpp`), no laço `Main::iteration()` | Pequeno, mas o equivalente em GDScript já resolve |
| Ligar `ENABLE_NXLINK` para ter os `[BOOT] ... ms` em release | `detect.py` (`CPPDEFINES`) | Pequeno; recompila tudo que inclui `switch_wrap.h`: o link final de 91 MB |
| Template `debug` | `./build.sh godot debug` | Médio a grande: só o `release` foi compilado (BUILD.md fase 2), o debug não; Docker/colima precisa subir (8 CPU, 12 GiB) e o build do Godot leva muito mais tempo que o link |

Qualquer rebuild exige causa provada antes. Nenhum deles é necessário para ver o stdout.

## Recomendação

1. **Faça o teste do roteiro agora, sem recompilar.** O `.nro` já chama `nxlinkStdio()`; o custo é compilar um arquivo C no Mac e um envio de ~33 MB por rodada.
2. **Sempre com `-p PokemonBattleAdvanced/PokemonBattleAdvanced.nro`**, senão os saves e o `.pck` não são encontrados.
3. Faça o hbmenu em **modo título (R) pelo mesmo jogo de takeover** para manter o perfil do sys-clk. Confirme no primeiro teste pelo desempenho e pelo log (item (c) acima).
4. Para mudanças só no `.pck`, o ganho do nxlink é o log ao vivo, não a troca do arquivo: o `.pck` ainda vai por SD. Se isso continuar sendo o gargalo, avalie FTP no Switch (não testado).
5. **Não gaste tempo com emulador para o renderer.** O NVK/Vulkan não tem relato de funcionamento nesses emuladores, e o Demox (GLES3) já diz que o desempenho deles não representa o console.

## O que não foi verificado

- Nenhuma execução no Switch: o stdout chegando, o `-p`, o perfil do sys-clk herdado e o botão Y do netloader (lido no código do hbmenu, rótulo `StrId_NetLoader` na tecla Y; não visto na tela).
- O commit exato `30230a14` da bavvtm (li o HEAD) e o conteúdo de `sdmc:/config/sys-clk/config.ini` do dono.
- Desempenho do Wi-Fi no envio; compatibilidade de Vulkan/NVK com Eden e Ryubing; macOS firewall; FTP no Switch.
- Fóruns e issues dos emuladores (busca web indisponível).
