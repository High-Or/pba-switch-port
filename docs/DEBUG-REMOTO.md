# Debug remoto no Switch (profiler, monitores, árvore de cena e remote fs pelo Wi-Fi)

Marcação: [FATO] medido ou lido no código; [FONTE] documentação externa; [HIPÓTESE] ainda não confirmado no console.
Nada aqui foi executado no Switch. O que foi testado no Mac está na seção 7.

## 1. O que há de novo

`dist/debug-nro/PokemonBattleAdvanced.nro` é o **template debug** do bavvtm/godot-platform-switch (Godot 4.7.2, `target=template_debug`). Só o alvo mudou em relação ao release (mesmos Vulkan/NVK, Mesa release, sem Jolt, `use_lto=no`; ver `docs/BUILD.md`).

- [FATO] Com o alvo debug, o `main.cpp` compila `--remote-debug`, `--remote-fs` e `--remote-fs-password` (`DEBUG_ENABLED`). No binário novo a string "compiled without debug" não existe (0 ocorrências; o release tem 3).
- [FATO] Diferenças de compilação em `platform-overlay/detect.py`: debug usa `-O2 -g3` + `DEBUG_ENABLED` + `DEBUG_MEMORY_ENABLED`; release usa `-Os`. Os símbolos são removidos no fim (`strip --all`), como no release.
- [FATO] NACP, ícone e romfs do `.nro` debug são byte a byte iguais aos do `.nro` release atual (comparados nas três seções do bloco ASET).
- [FATO] `OS.is_debug_build()` passa a ser `true`. O único uso nos scripts do projeto está em `scripts/world/water.gd:127`.

## 2. Pré-requisitos

| Item | Valor |
| --- | --- |
| IP do Switch | 10.0.0.119 (DHCP; confirme) |
| IP do Mac | 10.0.0.158 em `en0` [FATO, medido nesta sessão]. Veja com `ipconfig getifaddr en0` |
| Editor | Godot 4.7.2 (`/Applications/Godot.app`, `godot` do Homebrew). A versão do editor tem de ser a do template |
| Rede | Mac e Switch na mesma sub-rede, sem isolamento de clientes no roteador |
| Switch | hbmenu em modo título (R ao abrir o jogo de takeover), depois **Y** (NetLoader), como no `run.sh` |

## 3. Passo a passo: profiler, monitores e árvore de cena ao vivo

### 3.1 No Mac (antes de enviar o .nro)

1. Abra o projeto no editor. Use a árvore do `.pck` que está na SD (por exemplo `work/port-v10-mobile`) para que os scripts do editor sejam os mesmos do jogo:
   `godot --editor --path ~/switch-ports/pokemon-battle-advanced/work/port-v10-mobile`
2. **Editor > Editor Settings > Network > Debug > Remote Host**: troque `127.0.0.1` por `10.0.0.158` (ou o IP atual). [FATO] O servidor do debugger escuta no endereço desse campo; com `127.0.0.1` o Switch não alcança. Testado: com o campo em `10.0.0.158` a porta 6007 aceita conexão pelo IP da LAN e recusa em `127.0.0.1`. A porta fica em `Remote Port` (6007).
3. Menu **Debug > Keep Debug Server Open**: ligado. [FATO] No código (`debugger_editor_plugin.cpp`) esse item mantém o servidor aberto para sessões iniciadas fora do editor. Sem ele o servidor só escuta enquanto o editor roda o jogo por conta própria.
4. Firewall do macOS (seção 6): permita conexões de entrada para o Godot.
5. Abra o painel **Debugger** (parte de baixo do editor). Ele mostra "Waiting for connection" até o Switch entrar.

### 3.2 Enviar o .nro e conectar

Modo mais simples (usa o `.pck` que já está na SD):

```
~/switch-ports/tools-nxlink/run-debug.sh debug 10.0.0.119
```

Linha equivalente (o script monta isto):

```
cd ~/switch-ports/tools-nxlink
./nxlink -a 10.0.0.119 -r 30 -s -p PokemonBattleAdvanced/PokemonBattleAdvanced.nro \
  --args "--remote-debug tcp://10.0.0.158:6007 --profiling" \
  ~/switch-ports/pokemon-battle-advanced/dist/debug-nro/PokemonBattleAdvanced.nro
```

- [FATO] `--args` do nxlink é um argumento só; o nxlink o divide em tokens por espaço e aceita aspas simples ou duplas (`nxlink.c`, `addExtraArgs`). [FATO] `build_setup_args` entrega esses argumentos ao `Main::setup` antes dos do `args.txt`.
- [FATO] O `-p` é o caminho completo com o nome do arquivo, e o NetLoader **grava** o `.nro` em `sdmc:/switch/<caminho>` (ver `docs/NXLINK-TEST.md`, Q5). Com o `-p` acima, o `.nro` debug **substitui o `.nro` release naquela pasta da SD** (o `.pck` e os saves continuam). Para voltar ao release, envie o release com `run.sh`.
- `--profiling` **não serve em sessão remota**: [FATO, código 4.7.2] ele chama `profiler_enable("scripts")`, e o profiler "scripts" só existe no `LocalDebugger` (`--debug`/`local://`). Em `--remote-debug` o log mostra `Can't change profiler state, no profiler: 'scripts'` (inofensivo). Os dados de script vão pelo profiler `servers`; o addon da seção 3.5 o liga sozinho. Sem o addon, ligue em **Debugger > Profiler > Start**.
- Outros argumentos: `EXTRA_ARGS="--verbose" run-debug.sh` acrescenta ao final; `ARGS="..."` substitui tudo. `DRY_RUN=1` só imprime a linha.
- O stdout continua indo ao Mac pelo nxlink (o `.nro` já chama `nxlinkStdio`); o log fica em `work/nxlink-debug-HHMMSS.log`.

Quando conectar, o Debugger do editor mostra a sessão e a aba **Remote** da árvore de cena mostra a árvore do Switch.

### 3.3 Usar contra o overworld (11 fps de mediana; picos de 435 ms a 2,2 s)

1. Entre no overworld e deixe uns 30 s parado. Depois ande por um trecho que tenha mostrado picos.
2. **Debugger > Monitors**: marque FPS, Process, Physics Process, Navigation Process, Objects, Resources, Nodes, Orphan Nodes, Draw Calls, Primitives, Video Memory. [FONTE] são monitores padrão do `Performance`. Compare `Physics Process` (a v9 media `physics_ms` 28–38 no overworld, `docs/OPT-V10.md`) com `Process`, e veja se `Draw Calls` e `Primitives` batem com o log (288–366 draws, 48–60 mil primitivas).
3. **Debugger > Profiler**: Start, ande 20 s, Stop. Ordene por **Self** e por **Total**. Para os picos de centenas de ms, olhe a coluna **Frame** do gráfico: um quadro de 435 ms a 2,2 s aparece como barra isolada; selecione o quadro e leia as funções dele. Se o pico não tem função de script, ele vem do motor (carga de recurso, shader, física) e o profiler de scripts não o mostra; use o monitor `Process` e o log.
4. **Debugger > Visual Profiler** (CPU/GPU por região de render): [HIPÓTESE] depende de timestamps de GPU no Vulkan/NVK; pode não reportar GPU no Switch. Teste: se as regiões vierem com GPU zerada, o dado não vale.
5. **Debugger > Network Profiler** não interessa (jogo offline).
6. **Aba Remote da árvore de cena**: clique em um nó para ver as propriedades ao vivo; a contagem de nós (monitor `Nodes`, ~13 mil no overworld) aponta onde há excesso. Edições na árvore remota valem só até reiniciar.
7. Para exportar o que viu: **Profiler > Save CSV**, e o log completo do nxlink em `work/`.

### 3.4 Cuidado ao ler os números

- [FATO] O build debug é `-O2` com `DEBUG_ENABLED` e `DEBUG_MEMORY_ENABLED` (rastreia alocações). O motor roda mais lento que o release (`-Os`). Os milissegundos absolutos do debug **não** são os do release.
- Use os dados para **ordem e proporção** (quem domina o quadro). Para validar um ganho, meça de novo no release com a telemetria que já existe.
- [HIPÓTESE] O envio dos dados do debugger e a conexão ocupam a CPU e a rede; o profiler de scripts liga instrumentação por chamada. Compare com `run-debug.sh plain` (debug sem conexão) para separar o custo do debugger do custo do debug build.

### 3.5 Gravar o profiler em arquivo (addon `profiler_export`)

Fonte: `tools/addons/profiler_export/` (copiado em `work/port-v10-mobile/addons/` e ativado em `project.godot`; backup `project.godot.bak-profiler-*`).

Fluxo:
1. Abra o editor em `work/port-v10-mobile` com o plugin ativo (Project > Project Settings > Plugins: "Profiler Export"). Remote Host e Keep Debug Server Open como na 3.1.
2. `tools-nxlink/run-debug.sh debug 10.0.0.119`. Ao conectar, o addon liga sozinho `profiler:servers` (scripts + servidores) e `profiler:visual`, sem clique.
3. Os arquivos saem em `work/profiler-AAAAMMDD-HHMMSS/` e ficam completos ao fechar o jogo (aí saem `summary.txt`, `messages.csv`, `meta.json`):
   `performance.csv` (monitores, 1 linha/s: a engine só envia 1x/s), `servers.csv` (tempos por quadro), `servers_funcs.csv` (por servidor), `script_funcs.csv` (por função: calls, self, total, internal), `visual.csv` (áreas de render; `cpu_ms`/`gpu_ms` = duração, `*_ts_ms` = timestamp acumulado), `scene*.csv` (árvore remota, opcional).
4. Resumo: `python3 -I tools/profiler_summary.py [pasta]` (sem pasta usa a mais recente). Mostra top 15 por função, render CPU x GPU (média, p95), janelas com quadro > 100 ms (`--slow-ms`), servidores e nós por script.

Opções (variáveis de ambiente do editor): `PROFILER_EXPORT_DIR`, `PROFILER_EXPORT_MAX_FUNCS` (16..512, padrão 256), `PROFILER_EXPORT_NATIVE=1` (chamadas nativas), `PROFILER_EXPORT_SCENE_S=N` (pede a árvore remota a cada N s; com ~7 mil nós a mensagem é grande, use com cautela no Wi-Fi), `PROFILER_EXPORT_ENABLE=servers,visual|none`, `PROFILER_EXPORT_OFF=1`.

Como funciona [FATO, 4.7.2]: `_has_capture/_capture` do `EditorDebuggerPlugin` só recebem mensagens **sem** handler embutido; `performance:`, `servers:` e `visual:profile_frame` já têm handler, então nunca chegam lá. O addon acha o nó `ScriptEditorDebugger` na árvore do editor e conecta no sinal `debug_data(msg, data)`, emitido para toda mensagem. Formatos dos arrays estão no cabeçalho de `recorder.gd`.

Sobre scripts (.gdc): o `.pck` usa `script_export_mode=2` (tokens binários comprimidos). [HIPÓTESE, não testada com .pck] O profiler é do VM do GDScript (`DEBUG_ENABLED` do template debug) e não depende do texto-fonte; os nomes saem como `res://x.gd::linha::função`. Teste no console: se `script_funcs.csv` vier vazio com `servers.csv` cheio, o gargalo do profiler é o .pck; a alternativa é `servers` + `visual` + monitores + contagem por script da árvore remota (`PROFILER_EXPORT_SCENE_S`).

Medido no Mac (editor 4.7.2 oficial como jogo, `work/profiler-test-proj`, 1500 a 5000 Sprite2D com script): ~117 mensagens/s, ~1.440 linhas CSV/s (servers+funcs+visual), ~0,12 ms por mensagem no editor (≈1,4 % de um núcleo). Custo no jogo: dentro do ruído (±0,3 ms de CPU por quadro; `work/profiler-cost-matrix.txt`); o maior valor foi servers+visual, ≈ +0,5 ms/quadro. No Metal do Mac o `gpu_ms` vem 0 (sem timestamp de GPU); no NVK pode ser igual.

## 4. Remote filesystem (projeto no Mac, sem copiar o .pck de 594 MB)

[FATO] O `--remote-fs` do Godot **não lê arquivo por arquivo pela rede em tempo de execução**. O cliente (`remote_filesystem_client.cpp`) conecta ao file server do editor, recebe a lista, **baixa o que mudou para um cache local** e o jogo roda desse cache. Efeito prático:

- Primeira execução: o cliente baixa todos os arquivos do projeto (o projeto tem ~1,3 GB em `work/port-v10-mobile`, com as variantes de textura). Depois, só os arquivos com data de modificação diferente.
- O cache vai para o diretório do `--path` (padrão `.`, o diretório de trabalho). **Escreve na SD**, portanto o script passa `--path sdmc:/switch/PokemonBattleAdvanced-remotefs`.
- O ganho é parar de gerar e copiar o `.pck`: edita-se um script no Mac e o próximo envio baixa só ele. A carga do jogo não fica mais rápida; fica mais lenta na primeira vez.

Passos:

1. **Na SD (uma vez, feito pelo dono)**: crie `sdmc:/switch/PokemonBattleAdvanced-remotefs/`. O NetLoader não cria pastas (`docs/NXLINK-TEST.md`). Não ponha `.pck` nessa pasta [HIPÓTESE: um `.pck` ao lado do `.nro` teria prioridade sobre o remote fs].
2. No Mac, clone a árvore para não sujar a original: `cp -cR work/port-v10-mobile work/port-remotefs` (clone APFS, sem custo de disco no início). Abra: `godot --editor --path ~/switch-ports/pokemon-battle-advanced/work/port-remotefs`.
3. Deixe o import completo. [FATO] O servidor só envia as variantes que o cliente declara: o Switch declara `etc2` e `astc` (`remote_filesystem_client.cpp`), e o projeto tem `import_etc2_astc=true`, então as `.etc2.ctex` e `.astc.ctex` têm de existir em `.godot/imported/`. Confira que o editor terminou de importar antes de enviar.
4. Menu **Debug > Small Deploy with Network Filesystem**: ligado. [FATO] Isso inicia o file server na porta de `Editor Settings > Filesystem > File Server > Port` (6010). Senha opcional no mesmo lugar (`Password`).
5. Ligue também **Keep Debug Server Open** e ajuste o Remote Host (seção 3.1).
6. Envie:
   ```
   ~/switch-ports/tools-nxlink/run-debug.sh remotefs 10.0.0.119
   ```
   Equivale a `--args "--path sdmc:/switch/PokemonBattleAdvanced-remotefs --remote-fs 10.0.0.158:6010 --remote-debug tcp://10.0.0.158:6007 --profiling"`, com `-p PokemonBattleAdvanced-remotefs/PokemonBattleAdvanced.nro`. Com senha: `FS_PASSWORD=xxx run-debug.sh remotefs`, e a mesma senha no editor.
7. Leia o log do nxlink: devem aparecer `Remote Filesystem: Connecting...` (só com `--verbose`; use `EXTRA_ARGS="--verbose"`) e depois o jogo subindo. Erros possíveis: `Could not connect to remotefs: <ip>:6010.` (rede, firewall, file server desligado) e `Unable to open file for writing to remote filesystem cache` (pasta inexistente ou SD cheia).

[FATO] `user://` é `<pasta do .nro>/data`; com essa pasta separada os saves ficam vazios e separados dos do jogo normal.

## 5. Como a conexão de saída funciona na libnx (item verificado no código)

- [FATO] `godot_switch.cpp:19` chama `socketInitializeDefault()` antes de tudo e `socketExit()` na saída. A mesma pilha já faz `nxlinkStdio()` (conexão TCP de saída para o Mac, porta 28771), e os logs do projeto em `work/nxlink-*.log` mostram o stdout chegando. O mesmo vale para o `connect` do debugger.
- [FATO] O Godot usa `NetSocketUnix` (`drivers/unix/net_socket_unix.cpp`) porque `OS_Switch` herda de `OS_Unix`, com `UNIX_ENABLED`. O objeto compilado referencia `connect`, `poll`, `fcntl`, `ioctl`, `recv`, `send`, `setsockopt`; a libnx exporta `poll` e `getaddrinfo` (`nm libnx.a`). O link do `.nro` debug fechou sem símbolo faltando.
- [FATO] Nada no código da plataforma (`godot_switch.cpp`, `os_switch.cpp`, `detect.py`) desliga rede, bloqueia `connect` ou filtra portas.
- Resolução de nome: use **IP numérico** nos dois endereços. `getaddrinfo` da libnx depende do serviço DNS do console [HIPÓTESE sobre nomes]; o script já usa IP.
- [HIPÓTESE] Risco que só o console mostra: `ioctl(FIONREAD)` (usado em `get_available_bytes`) pode não ser suportado pelo serviço `bsd` do Horizon. `SO_NOSIGPIPE` existe nos cabeçalhos da libnx (`sys/socket.h`), então não bloqueia. Se a sessão conectar e cair em seguida, olhe primeiro `Remote Debugger: Unable to connect. State: ...` no log.
- `socketInitializeDefault` usa a configuração padrão da libnx (buffers TCP e sessões `bsd` padrão; não medi os valores). O tráfego do debugger é pequeno; a primeira sincronização do `--remote-fs` é limitada pelo Wi-Fi e por esses buffers [HIPÓTESE].

## 6. Limites e avisos

- **Firewall do macOS.** [FATO] O firewall está ligado (`socketfilterfw --getglobalstate`: State = 1). Conexões de entrada do Switch para o Godot (6007, 6010) podem ser bloqueadas até permitir o app. Na primeira escuta fora de loopback o macOS pergunta "Aceitar conexões de entrada?" no Mac: aceite. Pela linha de comando (precisa de sudo, não executado aqui): `sudo /usr/libexec/ApplicationFirewall/socketfilterfw --add /Applications/Godot.app` e `--unblockapp /Applications/Godot.app`. Para testar a porta com o editor aberto, use outro aparelho da rede: `nc -z 10.0.0.158 6007`. No Switch não há ferramenta; o teste é o log do nxlink.
- **Carga mais lenta pela rede.** Com `remotefs`, a primeira sincronização move o projeto inteiro pelo Wi-Fi (centenas de MB a ~1,3 GB). Com `debug`, o `.pck` vem da SD e a carga é a de sempre.
- **Build debug mais lento.** Ver 3.4. Não use os tempos do debug como meta.
- **RAM.** [HIPÓTESE] `DEBUG_MEMORY_ENABLED` e o debugger usam memória extra num console sem folga (ver `docs/BUILD.md`, seção "Não testado"). Se o jogo morrer por memória só no debug, não conclua que o release tem o problema.
- **Sem criptografia.** O debugger e o file server trafegam em texto na LAN. Use só em rede de casa; defina senha no file server.
- **Editor e template na mesma versão (4.7.2).** Outra versão recusa o protocolo.
- **O editor é o servidor.** Fechar o editor derruba a sessão; o jogo no Switch continua rodando sem debugger.
- **`.nro` debug na SD.** Depois dos testes, reenvie o release com `run.sh` para não deixar o debug como padrão da pasta.

## 7. O que foi verificado no Mac (sem o console)

Ambiente isolado em `work/dbgtest/` (HOME temporário, projeto mínimo; não toca nos ajustes do editor do dono). Godot 4.7.2 oficial (`/Applications/Godot.app`), nada instalado.

- [FATO] Editor headless com `server_keep_open=true`: escuta em `127.0.0.1:6007` (padrão); `nc -z 127.0.0.1 6007` aceita.
- [FATO] Jogo iniciado com `godot --headless --path <proj> --remote-debug tcp://127.0.0.1:6007`: conexão TCP `ESTABLISHED` entre os dois processos (lsof). Usei o próprio binário do editor, que aceita `--remote-debug`; **não existe template debug para o Mac nesta máquina**, então o teste exercita o protocolo e o lado do editor, não o código do Switch.
- [FATO] Com `network/debug/remote_host = "10.0.0.158"` em `editor_settings-4.7.tres`, a porta 6007 escuta em `10.0.0.158` e `nc -z 10.0.0.158 6007` aceita; `127.0.0.1` passa a recusar.
- Não testado: o file server (6010) no Mac, a interface gráfica do editor (menus citados vêm do código-fonte do 4.7.2 e do nome dos itens, não de captura de tela).

## 8. O que só o console confirma

1. A sessão do Switch com o editor (conectar, mostrar a árvore Remote, monitores e profiler com dados).
2. Que `Visual Profiler` devolve tempos de GPU no NVK.
3. O `--remote-fs` ponta a ponta: sincronização, tempo da primeira carga, escrita do cache na SD, e a prioridade de um `.pck` vizinho.
4. O comportamento de `ioctl(FIONREAD)` e de nome DNS na libnx.
5. Memória disponível com o debug build.
6. Que o firewall do Mac deixa a conexão do Switch entrar sem ajuste manual.

Roteiro mínimo para o dono: (a) seção 3.1; (b) `run-debug.sh debug`; (c) conferir o Debugger conectado; (d) só então `run-debug.sh remotefs`.

## 9. Queda "Connection lost while reading packet payload" (rodada 2): causa, correção e teste

> **Correção da rodada 3 (seção 10):** a análise abaixo acerta o mecanismo do motor, mas errou o lado. A mensagem aparece no log do **editor (Mac)**, que é quem lê o fluxo enviado pelo Switch. O `NetSocketSwitch::recv` do debug-nro2 age no recebimento do Switch e não participa dessa queda. Por isso não houve `[SWNET]`.

### 9.1 Causa
- [FATO] `core/debugger/remote_debugger_peer.cpp` (4.7.2), `_read_in`, linhas 133-159: depois de ler o cabeçalho de 4 bytes (`get_partial_data(&size, 4)`), o código pede o payload **na mesma iteração**, sem novo `wait(POLL_TYPE_IN)`. `StreamPeerSocket::read` (`core/io/stream_peer_socket.cpp`, ~130-190) com `p_block=false` devolve `OK` com 0 bytes quando o `recv` dá `EWOULDBLOCK`, e a linha 156 (`err != OK || read == 0`) trata isso como "Connection lost while reading packet payload" e chama `_disconnect_with_error`.
- [FATO] Logo, basta o payload chegar num segmento TCP depois do cabeçalho, e o motor derruba a conexão. Nada na camada de socket do Switch causava isso por erro próprio: `NetSocketUnix::recv` mapeia `EAGAIN/EWOULDBLOCK` para `ERR_BUSY` corretamente. O motor assume que cabeçalho e payload chegam juntos.
- [FATO] Reproduzido no Mac com o motor real (Godot 4.7.2 oficial como receptor, `work/debug-conn/mac_split_test.py`): pacote inteiro OK; cabeçalho, pausa de 300 ms, payload: **mesma mensagem de queda**; cabeçalho + 4 bytes e resto em pedaços: OK (a leitura parcial no meio do payload não é o problema). Saída em `work/debug-conn/mac-tests.log`.
- [HIPÓTESE] No Switch o plugin liga os profilers `servers` e `visual`, que mandam pacotes grandes logo no boot, e o Wi-Fi/`bsd` do Horizon separa cabeçalho e payload com mais frequência que o loopback. Não medi o fragmento real no console. Também não confirmei se `ioctl(FIONREAD)` funciona (a correção cobre as duas hipóteses; ver 9.2).

### 9.2 Correção (só na plataforma, sem tocar no motor)
`platform-overlay/net_socket_switch.{h,cpp}` e `switch_net_policy.h`, registrado em `OS_Switch::initialize` (`NetSocketSwitch::make_default()`), mais uma linha no `SCsub`. Diff completo: `work/debug-conn.diff`.
- `recv`: se acabou de ler exatamente 4 bytes pedidos (o cabeçalho) e o próximo `recv` dá `EWOULDBLOCK`, espera com `poll(POLLIN)` até 500 ms pelo payload e tenta de novo, em vez de devolver "0 bytes".
- `get_available_bytes`: se `FIONREAD` falha (-1) ou dá 0, consulta `recv(MSG_PEEK)`. 0 de peek continua 0 (o `StreamPeerSocket::poll` usa 0 para detectar FIN).
- Logs em stderr (nxlink), prefixo `[SWNET #n]`, limitados (64 primeiros, depois 1 a cada 256): leitura parcial (pedido/lido), EOF, erro do `recv` (errno), espera pelo payload (ms, errno), falha do `FIONREAD` (errno).
- Limite: se o payload demorar mais de 500 ms após o cabeçalho, a queda volta, mas agora com o log `payload ausente ... poll=... apos ... ms`.

### 9.3 Teste no Mac
- [FATO] `work/debug-conn/readin_harness.cpp` espelha `_read_in` e a semântica de `StreamPeerSocket::read`/`NetSocketUnix::recv` sobre socket não bloqueante, usando o mesmo `switch_net_policy.h` da correção. Servidor `readin_test.py` manda 4 pacotes de ~8 KiB: inteiro; cabeçalho, 300 ms, payload; cabeçalho, 20 ms, 1000 B, 200 ms, resto; cabeçalho, 10 ms, payload.
  - `orig`: reconstrói o pacote 0 e cai no pacote 1 ("Connection lost while reading packet payload").
  - `fixed`: reconstrói os 4, checksums iguais aos enviados, 3 esperas pelo payload.
- Limite: o harness é uma **cópia reescrita** da lógica, não o binário do Switch; a rede local do Mac não fragmenta sozinha, por isso a fragmentação foi forçada pelo servidor.

### 9.4 Build
`dist/debug-nro2/PokemonBattleAdvanced.nro` (`./build.sh godot debug`, mesmo alvo e flags; NACP, ícone e romfs do release, comparados por sha256 das três seções). O `dist/debug-nro/` não foi alterado. A primeira compilação foi interrompida por um reinício do ambiente; os 8 objetos truncados em `scene/` foram removidos e recompilados (logs `work/build-debug-conn*.log`).

### 9.5 O que só o console confirma
1. Que a queda da rodada 2 era mesmo esse caso (procure `[SWNET]` no log do nxlink; sem linha `payload ausente`, a causa é outra).
2. Se `FIONREAD` funciona na libnx (linha `FIONREAD falhou` ou `MSG_PEEK achou`).
3. Se 500 ms bastam no Wi-Fi real e se o profiler passa a gerar a pasta `profiler-<hora>`.
4. Custo dos logs e do peek extra no jogo (o peek só roda quando `FIONREAD` dá 0 ou -1).
Rodar: `NRO=~/switch-ports/pokemon-battle-advanced/dist/debug-nro2/PokemonBattleAdvanced.nro ~/switch-ports/tools-nxlink/run-debug.sh debug` (o script não foi alterado; ele grava o `.nro` na SD pelo NetLoader, como antes).

## 10. Queda persistente no debug-nro2 (rodada 3): lado errado, relay e envio completo

### 10.1 Por que não houve `[SWNET]`
- [FATO] O erro está em `/tmp/pba/godot-editor3.log` (cabeçalho "Metal 4.0 ... Apple M4"; linha 78, `remote_debugger_peer.cpp:269`). Quem falhou foi o `_read_in` do **editor no Mac**, lendo o que o Switch enviou. O log do jogo (`work/nxlink-debug-172331.log`) não tem nenhuma linha "Remote debugger", só uma de `profiler_enable` no boot.
- [FATO] O `NetSocketSwitch::recv` do debug-nro2 roda no Switch e só trata o que o Switch **recebe** (mensagens pequenas do editor). Nesse sentido não houve anomalia, e o código só loga anomalia. O sentido que caiu (Switch→editor) não passava por ele.
- [FATO] O código novo está no binário: `dist/debug-nro2` tem as strings `[SWNET #%u] %s` e `payload ausente apos cabecalho de 4 bytes` (`strings`); `debug-nro` (primeiro) tem 0. Reproduzi o `dist/debug-nro2` byte a byte (sha256 `3b84960d0ecd343bead412f25cb197038c5f568fed303d6c0f46408b335d1f39`) com `elf2nro` sobre o ELF `build/debug` do volume + `work/nro/{control.nacp,icon.jpg,romfs}`.
- [FATO] Não dá para provar, só pelo log, qual `.nro` o nxlink enviou: `debug-nro` e `debug-nro2` têm o mesmo tamanho (87 702 808 B), o log só diz o tamanho, e o `run-debug.sh` usa `dist/debug-nro` se `NRO=` não for passado. Confira com `shasum -a 256` do arquivo enviado. O debug-nro3 imprime `[SWNET] NetSocketSwitch instalado ...` no boot, então a próxima rodada elimina a dúvida.
- [FATO] Mecanismo no motor (4.7.2): `RemoteDebuggerPeerTCP::_read_in` (editor) lê o cabeçalho de 4 bytes e pede o payload na mesma iteração; sem payload no buffer, `StreamPeerSocket::read(p_block=false)` devolve `OK` com 0 bytes e a linha 156 desconecta. Reproduzido com o Godot 4.7.2 real como receptor (seção 9.1 e `work/debug-conn2/relay-tests.log`).
- [HIPÓTESE] O que faz o buffer do Mac terminar exatamente depois do cabeçalho: (a) `send` parcial do Switch cortando a mensagem logo depois dos 4 bytes (o `_write_out` usa `put_partial_data`); (b) fronteira de segmento TCP com Nagle ligado (`StreamPeerTCP` não liga `TCP_NODELAY` por padrão; `grep set_no_delay` só acha o método exposto). Há dezenas de milhares de mensagens: o log do jogo tem 48 667 linhas `Tried capturing more timestamps than the configured maximum (256)`, cada uma deve virar também uma mensagem de erro para o editor (não verifiquei no código). Chance pequena por mensagem, queda quase certa com volume. Não medi o fragmento real no console.

### 10.2 Correção
1. **Relay no Mac (garantido contra esta queda): `tools/debug_relay.py`.** Lê cada mensagem inteira do Switch (4 + payload) e a reenvia ao editor com um único `sendall` em loopback, `TCP_NODELAY`. O editor nunca vê cabeçalho sozinho. Teste com o Godot 4.7.2 real (`work/debug-conn2/relay_test.py`, `relay-tests.log`): direto, `split` (cabeçalho, 300 ms, payload) **derruba** ("Connection lost while reading packet payload"); via relay, `split` e `chunks`: conexão viva, nenhuma linha de queda.
   - Uso: editor com *Keep Debug Server Open* (6007). `python3 -I ~/switch-ports/pokemon-battle-advanced/tools/debug_relay.py` (escuta 6008, fala com 127.0.0.1:6007). Switch: `DEBUG_PORT=6008 ~/switch-ports/tools-nxlink/run-debug.sh debug` (o IP continua o do Mac).
2. **Envio do Switch (reduz a chance, não garante): `NetSocketSwitch::send`.** Liga `TCP_NODELAY` no primeiro envio e completa o `send` parcial (poll `POLLOUT`, até 500 ms) antes de devolver, para a mensagem não ser cortada no meio. Diff: `work/debug-conn2.diff`.
3. **Logs que aparecem sempre**: no boot `[SWNET] NetSocketSwitch instalado como NetSocket padrao (build <data hora>)`; no primeiro `send` e a cada 2000 envios `[SWNET] primeiro send|send periodico: send_calls= send_bytes= send_parciais= recv_calls=`. Anomalias (parcial, falha, EOF) seguem com `[SWNET #n]`, limitadas.

### 10.3 Medir sem rede: `--perf-log`
- [FATO] `platform-overlay/perf_log_switch.{h,cpp}`, chamado em `OS_Switch::run` (um teste de bool por quadro se desligado). Sem `if` no código do jogo.
- Liga com `--perf-log` ou `--perf-log=N` (N quadros por linha, padrão 1). Aceito nos argumentos da linha de comando, depois do `--` (user args) ou no `args.txt` ao lado do `.nro` (um token por linha ou separado por espaço). Exemplo pelo nxlink: `EXTRA_ARGS="--perf-log" ./run-debug.sh debug`. Funciona sem `--remote-debug`.
- Grava `user://perf-NNN.csv`, ou seja `sdmc:/switch/PokemonBattleAdvanced/data/perf-001.csv` (NNN é o primeiro livre; uma rodada por arquivo). Flush a cada ~1 s; o gravar roda na thread principal (um `write` pequeno por segundo).
- Colunas (todas por linha = janela de N quadros): `frame` (quadro do motor), `t_ms` (desde o início do registro), `frames`, `dt_ms` (parede desde a linha anterior), `fps_engine`, `iter_avg_ms`/`iter_max_ms` (duração de `Main::iteration()`, inclui física, processo, render e swap), `events_max_ms` (`process_events`), `mon_process_max_ms`/`mon_physics_max_ms`/`mon_nav_max_ms`, `rs_setup_cpu_ms`, `draw_calls`, `primitives`, `objects_in_frame`, `objects`, `nodes`, `orphan_nodes`, `resources`, `mem_static_b`, `mem_static_max_b`, `vram_b`, `tex_mem_b`, `buf_mem_b`, `p3d_active`, `p3d_pairs`, `p3d_islands`, `p2d_active`, `p2d_pairs`, `p2d_islands`, `audio_latency_ms`, `scene` (arquivo da cena atual; distingue overworld e batalha).
- [FATO, leitura do motor] Os monitores `TIME_PROCESS`, `TIME_PHYSICS_PROCESS` e `TIME_NAVIGATION_PROCESS` só atualizam a cada ~1 s e valem o **máximo** do último segundo (`main.cpp`, bloco `frame > 1000000`). Para tempo por quadro use `dt_ms` e `iter_*_ms`.
- **Limite:** o profiler de servidores (`servers:profile_frame`, tempo por função) só existe com o debugger conectado (`ServersDebugger::initialize` exige `EngineDebugger::is_active()`), então não vai no CSV. O CSV traz os totais por quadro (process/physics/iteração), contadores de render e de física e a memória. GPU: o NVK devolve zero (visual profiler), e `rs_setup_cpu_ms` é só o preparo de quadro do renderer. Se o tempo por função for indispensável sem rede, a alternativa é um autoload só do template debug em `tools/` chamando `Performance.get_monitor` e `Time.get_ticks_usec` por fase; não foi feito.
- Copiar a SD: desligue o Switch (ou feche o jogo e use o modo de montagem da SD no Mac) e copie `switch/PokemonBattleAdvanced/data/perf-*.csv`. O jogo precisa ter fechado (a última janela de 1 s só é gravada no flush). Abra com `python3 -c "import pandas as pd; d=pd.read_csv('perf-001.csv'); print(d.groupby('scene')[['dt_ms','iter_avg_ms','draw_calls']].describe())"` ou numa planilha.

### 10.4 Build e arquivos
- `dist/debug-nro3/PokemonBattleAdvanced.nro`: 87 715 096 B, sha256 `c9bfbea9aee68f9784e72b725c98ec44273ce135654d2ea0168523ab46cde926`. Compilação incremental no volume `pba-work` (só 3 `.o` mudaram): 52,8 s de SCons, 61 s de ponta a ponta (log `work/build-debug-conn2.log`, `work/build-debug-conn2.progress`, script `work/build-debug-conn2.sh`). NACP, ícone e romfs: sha256 iguais aos do debug-nro2 e do release.
- Alterados no clone (`/work/bav/platform-overlay`): `net_socket_switch.{h,cpp}`, `switch_net_policy.h`, `os_switch.cpp`, `SCsub`, novo `perf_log_switch.{h,cpp}`. Diff desta rodada: `work/debug-conn2.diff` (soma com `work/debug-conn.diff`).

### 10.5 O que só o console confirma
1. Se a queda desaparece com o relay (e se o `NetSocketSwitch::send` sozinho já reduz). Sem o relay, procure `send_parciais=` nos logs `[SWNET]`: se for 0, a hipótese (a) cai.
2. Que `--perf-log` grava na SD, o custo do flush e o formato real das colunas (o `snprintf` compilou, mas nunca rodou).
3. Que o editor aguenta 48 mil mensagens de erro do Visual Profiler (o limite de 256 timestamps do `RenderingDevice` estoura; é ruído do profiler visual no NVK, desligue-o se não for necessário).
