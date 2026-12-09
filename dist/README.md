# Pokémon Battle Advanced no Switch (homebrew) — instalação no SD

Uso pessoal. Fan game com material da Nintendo: **não distribua** estes arquivos.
**Não testado em Switch real.** Os arquivos foram gerados e validados só por cabeçalho (ver `docs/BUILD.md`).

> **Existe a v2** (seção "v2" abaixo, pasta `v2/`), que corrige o travamento por texturas ausentes. Prefira a v2.

## Arquivos

Pasta `PokemonBattleAdvanced/` (aqui em `dist/`):

| Arquivo | Tamanho | sha256 |
| --- | --- | --- |
| `PokemonBattleAdvanced.nro` | 91 692 312 B | `9c19c38fc68e25c5f3cbf7a226d81ce029ff615c21a7ba8e0a2293de5bb201d2` |
| `PokemonBattleAdvanced.pck` | 352 431 288 B | `6453cd3ab0d7dd1a8cbe9eb0fda1a9cab7a5520e869a9979f092e86d5e858186` |

Os dois precisam ser da mesma geração: sempre substitua os dois juntos.

## Instalar

1. Console com Atmosphere/hbmenu. Cartão SD com ~1 GB livres.
2. Copie a pasta inteira para o SD, ficando:
   ```
   sdmc:/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.nro
   sdmc:/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.pck
   ```
   O `.pck` deve ter o **mesmo nome-base** do `.nro` e ficar na mesma pasta; é assim que a engine o encontra.
3. Abra o hbmenu em **modo título**: segure **R** ao iniciar um jogo. Pelo Álbum o homebrew recebe pouca RAM e o jogo não abre.
4. Escolha "Pokémon Battle Advanced". O primeiro boot pode ficar com a tela preta por cerca de 20 s ou mais, enquanto os shaders compilam (cache gravado no SD). Não feche.

Dados do jogo (saves, `key_bindings.cfg`, cache de shaders) ficam na própria pasta, em `sdmc:/switch/PokemonBattleAdvanced/` (subpastas `data`, `config`, `cache`).

## Controles padrão (rótulos do Switch)

| Ação | Botão |
| --- | --- |
| Confirmar / interagir | A |
| Voltar / inspecionar | B |
| Menu | + |
| Registrados | − |
| Correr (mundo) / Montaria | Y / X |
| Golpes (batalha) | A B X Y (losango, posicional) |
| Sprint / Pular (batalha) | L / R |
| Anel de party / Itens (batalha) | ZL / ZR |

## Diferenças em relação ao PC

- Cable Club (troca/batalha online): **desativado** (WebRTC não existe no Switch).
- Discord e links externos (Patreon): removidos.
- Física 3D: Godot Physics (o template não inclui Jolt).
- Resolução e modo portátil/dock são tratados pela plataforma (720p portátil, 1080p dock).

## Gerar e instalar o NSP no Switch (opcional)

O NSP é um atalho (forwarder) que põe o jogo na tela inicial do console. Ele **não contém o jogo**: só abre o `.nro`. O `.nro` e o `.pck` continuam obrigatórios no SD, em `sdmc:/switch/PokemonBattleAdvanced/`, com esses nomes. Se mover, renomear ou apagar o `.nro`, o forwarder deixa de abrir (o caminho fica gravado nele).

**Nada desta seção foi testado em Switch real.** Os passos vêm da leitura do código-fonte da ferramenta (tag 0.0.8), não de uma execução.

Ferramenta: `tools/nsp-forwarder.nro` (TooTallNate/switch-nsp-forwarder 0.0.8, licença MIT).

| Arquivo | Tamanho | sha256 |
| --- | --- | --- |
| `tools/nsp-forwarder.nro` | 11 585 582 B | `c668d6cf665ec8f38faf6288d7767df2ca3796bb0502ac25a5ae20eeecd4bdb5` |

Conferido no Mac: cabeçalho `NRO0`, tamanho e sha256 iguais aos da API de releases do GitHub. O arquivo não foi executado.

Passos:

1. Instale primeiro o jogo, como na seção "Instalar" acima (`.nro` e `.pck` em `sdmc:/switch/PokemonBattleAdvanced/`).
2. Copie `tools/nsp-forwarder.nro` para `sdmc:/switch/` (direto nessa pasta, não numa subpasta).
3. Abra o hbmenu em **modo título**: segure **R** ao iniciar um jogo. Pelo Álbum a ferramenta mostra "Applet Mode" e se recusa a rodar, porque exige memória completa.
4. Abra "NSP Forwarder Generator". Na primeira tela, escolha o tipo de forwarder para um NRO comum (não RetroArch).
5. Na lista de apps, selecione `Pokémon Battle Advanced`. A ferramenta lista os `.nro` em `sdmc:/switch/` e uma pasta abaixo. Se o jogo não aparecer, aperte **X** e navegue até `sdmc:/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.nro`. Confirme com **A**.
6. Na tela de edição, confira:
   - `NRO Path` deve ser exatamente `/switch/PokemonBattleAdvanced/PokemonBattleAdvanced.nro` (com o prefixo `sdmc:` que a ferramenta mostrar);
   - nome, autor e versão vêm do `.nro` (nome "Pokemon Battle Advanced", versão `0.6.2a`);
   - o `Title ID` é calculado a partir do caminho, então o mesmo caminho sempre gera o mesmo ID. Não mude sem motivo.
7. Escolha uma das opções:
   - **X, Install Forwarder**: gera o NSP e instala direto no cartão SD.
   - **Y, Save Forwarder**: grava `Pokemon Battle Advanced [<TitleID>].nsp` na raiz do SD, para você instalar depois com DBI, Tinfoil ou Goldleaf.
8. Ao fim aparece "Success". Saia com **+** e volte ao menu HOME: o ícone deve estar lá. Ao abri-lo, o jogo inicia como pelo hbmenu (primeiro boot com tela preta por ~20 s ou mais).

Requisitos e riscos:

- **Chaves:** a ferramenta procura `sdmc:/switch/prod.keys`. Sem esse arquivo, o código tenta derivar a chave de cabeçalho pelo serviço `spl` do próprio console, então o `prod.keys` não deveria ser necessário. Se aparecer a tela `"prod.keys" File Not Found`, a derivação não funcionou nessa versão de sistema ou de Atmosphere; nesse caso é preciso gerar o `prod.keys` do seu console (Lockpick_RCM) e colocar em `sdmc:/switch/prod.keys`. Não procure chaves de terceiros.
- **Sigpatches / sys-patch:** o NSP sai sem assinatura da Nintendo. Instalar e abrir exige sigpatches ou sys-patch ativos no Atmosphere, compatíveis com o seu firmware. Isso é suposição baseada em como forwarders NSP funcionam em geral; o código da ferramenta não verifica nem instala patches. Sem eles, esperam-se erro na instalação ou "O software foi fechado porque ocorreu um erro".
- **Banimento:** instalar NSP não assinado é a prática que a documentação do NTON associa a risco de banimento online. Como o console fica offline, o risco é menor, mas não é zero se algum dia ele se conectar.
- **Firmware:** o README e o código da ferramenta não declaram firmware mínimo. O projeto irmão NTON cita firmware 12.0.0 ou mais novo para o mesmo tipo de forwarder; trate isso como referência, não como garantia.
- **Armazenamento:** o NSP instalado fica no SD e ocupa poucos MB. Dados do jogo continuam na pasta do `.nro`, não em save do sistema.

Desinstalar o forwarder (o código da ferramenta não tem função de desinstalar; use o gerenciador do console):

1. No menu HOME, escolha o ícone, aperte **+** ou **−** e vá em Opções, Gerenciar software, Apagar software.
2. Ou apague o título por DBI, Tinfoil ou Goldleaf (gerenciador de títulos instalados).
3. Apagar o forwarder não apaga `sdmc:/switch/PokemonBattleAdvanced/`; saves e cache continuam lá. Remova a pasta à mão se quiser tudo fora.
4. Se gerou com **Y**, apague também o `.nsp` da raiz do SD.

Se o forwarder abrir e fechar na hora: o `.nro` não está no caminho gravado ou o SD não está inserido. Abra o jogo pelo hbmenu (R) para confirmar que o problema é do forwarder.

## v2: correção das texturas que não carregavam (fase 6)

**Use a v2 no lugar da v1.** A v1 trava ao carregar 244 texturas (`No loader found for resource:` e depois crash em `PackedScene::instantiate`; análise em `docs/DEBUG-CRASH.md`). **Não testado em Switch real.**

Pasta: `dist/v2/PokemonBattleAdvanced/` (a v1 em `dist/PokemonBattleAdvanced/` ficou como estava).

| Arquivo | Tamanho | sha256 |
| --- | --- | --- |
| `PokemonBattleAdvanced.nro` | 91 692 312 B | `9c19c38fc68e25c5f3cbf7a226d81ce029ff615c21a7ba8e0a2293de5bb201d2` |
| `PokemonBattleAdvanced.pck` | 594 435 560 B | `74271495b6d080fad8197498ebc0a029616cc5b62feabfbdd4fe930bf547b21e` |

- O `.nro` é **o mesmo da v1** (mesmo sha256): o template não mudou, só o `.pck` e os scripts dentro dele.
- O `.pck` cresceu 242 004 272 B (v1: 352 431 288 B). O limite de arquivo do FAT32 é 4 294 967 295 B; sobram 3 700 531 735 B. Se o SD for exFAT, não há esse limite.
- Instale como na seção "Instalar": copie a pasta `v2/PokemonBattleAdvanced/` para `sdmc:/switch/PokemonBattleAdvanced/`, **substituindo o `.nro` e o `.pck` juntos**. Os saves em `data/` ficam como estão.

O que mudou (detalhes em `docs/CHANGES.md`, seção v2):

- As 244 texturas VRAM agora vão no `.pck` nas variantes `s3tc` e `etc2`. A engine usa a primeira variante que o driver diz suportar. Se o NVK reportar só `astc`, essas 244 voltam a falhar (improvável no Maxwell; o log da v2 mostra o que ele reporta).
- Se um modelo `.glb` ou cena faltar, o jogo registra o caminho no log (`[props] MISSING model <caminho>`) e segue com um objeto vazio, em vez de cair.
- O log (`logs.txt`) ganhou linhas com prefixo `[DBG]`: features do dispositivo (`s3tc`, `etc2`, `astc`, `bptc`, `threads`, número de CPUs), o tempo em que cada autoload termina de carregar e o início e o fim do Prewarm. Não mudam o comportamento.

Verificado no Mac (sem o console): nos pacotes, todas as 8 764 texturas têm arquivo `.ctex` presente (a v1 tinha 8 520); numa varredura que carrega 19 984 recursos do `.pck`, a v2 tem 4 falhas (scripts de laboratório que já falhavam na v1) contra 590 da v1. Só o console confirma: que a textura aparece, quais variantes o NVK aceita, quanto tempo o boot leva e se o crash sumiu.

## Se algo falhar

- Tela de erro do console: relatório em `sdmc:/atmosphere/crash_reports/`.
- Texturas pretas ou quebradas: pode ser falta de suporte ETC2/ASTC no driver; avise para tentar o pck com S3TC/BPTC.
- Para passar argumentos à engine, crie `args.txt` na pasta do jogo.
