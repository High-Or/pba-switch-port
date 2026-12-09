# v8: boot sem congelamento, telemetria de input, profiler seguro, patch por HTTP

Gerado por `tools/apply_v8.py` sobre `work/port-v7b-mobile` (itens 1 a 4). Mesmo .nro da v7b; só o .pck muda.
Entrega: `dist/v8-mobile/PokemonBattleAdvanced/`.

| Arquivo | Bytes | sha256 |
|---|---|---|
| `PokemonBattleAdvanced.nro` (igual ao da v7b) | 91 692 312 | `9c19c38fc68e25c5f3cbf7a226d81ce029ff615c21a7ba8e0a2293de5bb201d2` |
| `PokemonBattleAdvanced.pck` | 594 597 596 | `5ca4282c08bff0dbff52fcb4647df52f2f5ccc795a66e5f70e694a1d3295fe53` |

Diff: `work/v8.diff`. Reconstrução: `tools/build_v8_pck.sh` (reclona a v7b, aplica `apply_v8.py`, gera o cache, importa e exporta o .pck para `work/out-v8/mobile/`).
Nada foi escrito na SD, nada foi enviado ao console, sem commit.

## O que NÃO foi verificado no console
- Tudo abaixo foi medido no Mac (M4, Godot 4.7.2, Metal). Não rodei nada no Switch. A razão Mac/Switch observada nos logs é ≈ ×16, e qualquer número do console abaixo é [HIPÓTESE].
- O boot de 23 s no console: o congelamento sumiu no Mac (quadro máximo 827–1065 ms → 152–175 ms). Se no console sobra algum quadro acima de 500 ms, é o custo de instanciar o overworld e de compilar shaders (seção 1), que não consigo fatiar.
- `HTTPClient` no Switch, o argumento `--dev-patch-ip=` vindo do `nxlink --args`, e o caminho pela rede local (Mac → Switch). No Mac só testei por loopback (`127.0.0.1`); o shell onde trabalhei não alcança o IP da rede local do próprio Mac.
- O modo simulado dos glifos prova as tabelas e o código. Qual botão físico dispara qual índice no console continua sendo o que mostra o log `[DBG6] input` do console.

## 1. Congelamento do boot
**Causa** [FATO, medido no Mac]: `ground_holes.gd::_ready` lia e varria 58 arquivos de mapa em JSON (78 MB) de forma síncrona, durante a instanciação do overworld. Não era `warm_move` nem `zone_reap`: o `mark=warm_move:fury_cutter` do log do console era o último marcador gravado, não a causa.

**O que mudou**
- `data/ground_holes_cache.json` (22 KB, 592 buracos), gerado por `tools/make_ground_holes.gd` e conferido por uma assinatura dos arquivos de mapa (`maps_sig()`). Com o cache válido, `_ready` só lê 22 KB. O resultado dos buracos é o mesmo que o da varredura (592).
- Sem cache, ou com assinatura diferente, cai numa varredura fatiada em fatias de 6 ms (`SLICE_US`), um arquivo por vez, entre quadros. Mesmo resultado.
- `Transitions.go_to` espera `GroundHoles.wait_ready()` antes de liberar a tela, então o jogador não anda antes de os buracos existirem.
- `dbg_v6.gd`: o levantamento do cache de arquivos (`cache_sizes_sliced`) também é fatiado.
- `Analytics`: no Switch fica desligado, a menos que exista `data/analytics_on` (ou `data/no_cut_analytics`).

**Medidas no Mac** (`tools/mac_boot.gd`: `Transitions.go_to(overworld)` + 120 quadros, 3 rodadas cada)

| | v7b | v8 |
|---|---|---|
| Quadro máximo (ms) | 836, 1065, 827 | 156, 152, 175 |
| Quadros > 500 ms | 1 em cada rodada | 0 |
| `go_to` (ms) | 3658, 4805, 3618 | 2761, 2708, 3064 |

Fase `ground_holes` (`[DBG6] boot phase ground_holes …`, com `--dbg-tick`): cache `ms=32 origem=cache`; sem cache (fallback) `ms=1271 origem=varredura`, quadro máximo 165 ms. A varredura síncrona antiga custa ≈ 770 ms no gerador.

**Sem fatiar** [FATO]: ~160 ms de instanciação do overworld (≈ 2,5 s no console pela razão ×16) e compilação de shader/pipeline. O alvo "nenhum quadro > 500 ms" foi atingido no Mac; no console o quadro único da instanciação pode passar disso.

**Os 5 `Connection to remote host failed!`** [FATO]: vêm do autoload `Analytics` (`HTTPRequest` com thread), uma falha por tentativa de envio. Não bloqueiam quadros (thread). Desligados no Switch (acima). A telemetria `[DBG6]` continua igual.

## 2. Telemetria de input (`scripts/input_log.gd`, autoload `InputLog`)
Liga no Switch, com `data/input_log` ou com `--input-log`. `data/no_input_log` desliga. Desligada: `set_process_input(false)`, custo zero.

Linha por evento:
```
[DBG6] input type=button idx=0 godot=JOY_BUTTON_A val=1.00 sw=B act=interact,move_1,confirm,pk_ok dev=pad ctl=pad scene=overworld.tscn
```
- `type`: `button`, `axis` ou `touch` (e `key` para teclado). `idx` e `godot` são o índice e o nome do Godot. `sw` é o botão físico do Switch (o Godot nomeia por posição: A do Godot = B físico). `act` são as ações do InputMap que casam com o evento. `dev` é o dispositivo do evento (pad/touch/kb) e `ctl` o que o jogo considera ativo.
- Limite: token bucket de 10 linhas/s + rajada de 5. Eventos descartados continuam contados. Eixo: histerese 0,5/0,25 para não repetir.
- Resumo por cena, uma linha ao trocar de cena (e a cada 1 s a cena atual é relida):
```
[DBG6] input_summary scene=overworld.tscn events=N seen=A(3),B(1),... not_seen=ZL,ZR,L Stick,touch extra=R Stick(2)
```
`seen`/`not_seen` cobrem A, B, X, Y, L, R, ZL, ZR, +, -, L3, R3, D-up, D-down, D-left, D-right, L Stick e touch. O que não está na lista e chega (R Stick, teclas) vai em `extra`. A seção também entra em `data/summary_v6.txt` (`-- input`).

**Testes no Mac** (`tools/test_input.gd`, `--testinput --input-log`): PASSOU, 0 falhas. Uma linha por evento espaçado; resumo sem botão ausente quando todos foram injetados; rajada de 300 eventos no mesmo quadro gera 5 linhas e os 321 eventos continuam contados; taxa sustentada 10,7 linhas/s em 5,6 s (10 + rajada 5); custo de `_input` por evento descartado 0,685 µs (n = 100 000); custo da linha emitida 18,2 µs.

**Glifos do Switch** [FATO]
- Tabelas `SWITCH_BUTTON_GLYPHS` / `SWITCH_AXIS_GLYPHS` em `controls.gd`; `Controls.is_switch()` ganhou `Controls.sim_switch` (falso por padrão) para simular no desktop.
- No .pck de entrega: `scripts/controls.gdc` contém os textos `D-pad`, `L Stick`, `ZL` (`tools/pck_grep.py`); o nome das constantes não aparece porque o .gdc guarda identificadores em tokens.
- `tools/test_glyphs.gd` (`--testglyphs`) com `sim_switch` ligado e desligado: 27 verificações OK, 0 falhas. Com o modo simulado, A/B de confirmar trocam (`pk_ok`), o eixo 4 vira `ZL`, o 5 `ZR`, o D-pad vira `D-pad ↑ ↓ ← →`, os sticks `L Stick`/`R Stick`. Desligado, os nomes são os do Xbox.

## 3. Profiler seguro (`scripts/prof_v8.gd`, autoload `ProfV8`)
O profiler antigo (`data/prof_scripts` ligava e desligava `set_process`/`set_physics_process` em listas de nós) é a causa do crash conhecido com a limpeza de zona. Foi removido: `_pf_enabled = false` no `dbg_v6.gd`. Nenhum nó tem `set_process` alterado.

**Como funciona** [FATO]: o `apply_v8.py` embrulha, no código-fonte, as funções `_process` e `_physics_process` de coluna 0 de 282 scripts (289 funções):
```gdscript
func _process(delta) -> void :
	if ProfV8.on:
		var _p8t: = Time.get_ticks_usec()
		_p8_process_281(delta)
		ProfV8.add(281, 0, Time.get_ticks_usec() - _p8t, self)
	else:
		_p8_process_281(delta)
```
Os tempos são inclusivos. `data/prof_v8_names.json` mapeia o número ao script. Fora do embrulho: `scripts/dbg_*`, `perf/`, o próprio profiler, `input_log`, `dev_patch`. Trocas de `super()`: 0 casos.

Liga só com `data/prof_scripts` (veto: `data/no_prof_v8`). A cada 30 s sai:
```
[DBG6] prof t=574s quadros=4178 janela_s=30.0 process_ms=13.72 fisica_ms=4.81 embrulhado_process_ms=2.24 embrulhado_fisica_ms=0.73 chamadas_por_quadro=237 sonda_us=0.19 sobrecusto_est_ms=0.05
[DBG6] prof top_total <script>=<ms/quadro> x<chamadas/quadro> <us/chamada> max=<us> | …    (15 itens)
[DBG6] prof top_por_chamada(>=20 chamadas) …                                                   (15 itens)
[DBG6] prof instancias com_callback=195 | wild_nameplate.gd x28 | …
[DBG6] prof fisica_por_tipo …
```
A seção `-- profiler v8` entra em `data/summary_v6.txt` com a última janela e o acumulado (o resumo `close` reaproveita as últimas linhas, porque nesse momento os autoloads já saíram).

**Compilação** [FATO]: `tools/check_scripts.gd` carrega os 487 scripts do projeto: v8 tem 4 falhas (`ball_lab`, `move_feel_lab`, `move_lab`, `ui/demo_end_card`), as mesmas 4 da v7b. `tools/sweep_resources.gd` no .pck de entrega: 19 989 recursos, as mesmas 4 falhas.

**Custo do próprio profiler no Mac** (`tools/mac_cost.gd`, overworld, 1 500 quadros, 3 rodadas, `tools/run_cost_matrix.sh`)

| Variante | quadro médio (ms) | process do motor (ms) |
|---|---|---|
| v7b | 8,33 / 8,33 / 8,35 | 9,47 / 9,54 / 9,86 |
| v8, profiler desligado | 8,33 / 8,39 / 8,37 | 9,60 / 10,73 / 9,93 |
| v8, profiler ligado | 8,34 / 8,33 / 8,33 | 9,83 / 9,60 / 9,62 |

[FATO] O quadro médio fica em ≈ 8,33 ms em todas (o jogo limita o FPS), então essa coluna não separa as variantes. O `process` do motor varia ±0,7 ms entre rodadas da mesma variante: **não consegui detectar diferença acima do ruído** com o profiler desligado ou ligado.
Estimativa direta com o profiler ligado: 266–315 chamadas embrulhadas por quadro × 0,16–0,19 µs de sonda por chamada = **0,05 ms por quadro** (`sobrecusto_est_ms`). [HIPÓTESE] No console, ×16: ≈ 0,8 ms por quadro (cerca de 1 % de um quadro de 66 ms). Desligado, o custo é o `if ProfV8.on` e uma chamada de função a mais por função embrulhada; não medi isso isolado.

**Teste de 10 min no Mac** (`tools/mac_soak.gd`, `--macsoak --minutes=10 --dbg-tick`, com `data/prof_scripts`): 609 s, saída 0, **sem queda**. 41 saltos de zona (39 destinos diferentes, de `pallet_town` a `cinnabar_island`) e 40 batalhas selvagens. 19 janelas `[DBG6] prof`. Memória estática 408–716 MB, sem tendência de alta (591 MB em `lavender_town` aos 30 s, 652 MB na mesma zona aos 600 s). Quadros longos: o pior foi 1 422 ms, durante um salto de zona (carga de zona; não comparei os saltos na v7b em 10 min, só 1 min: 319 ms no mesmo tipo de salto).
Os 601 `SCRIPT ERROR` de `party_orbs.gd:284` nesse teste vêm do harness (ele acrescenta um Pokémon à equipe depois de o HUD existir); ocorrem igual na v7b (1 803 em 69 s) e não têm relação com a v8.

## 4. Atualização sem SD (`scripts/dev_patch.gd`, autoload `DevPatch`)
Primeiro autoload da lista. Sem `data/dev_patch` e sem argumento, sai no primeiro `if`, sem custo.

**Ligar** (qualquer um):
- `data/dev_patch` com uma linha `http://<ip-do-mac>:8000/patch.pck`.
- Argumento `--dev-patch=<url>` ou `--dev-patch-ip=<ip>` (usa a porta 8000 e `/patch.pck`), vindo do `nxlink --args`. O argumento vence o arquivo.

**O que faz**: baixa para `user://patch.pck.part`, confere o tamanho (`Content-Length`) e o magic `GDPC`, renomeia para `user://patch.pck` e chama `ProjectSettings.load_resource_pack(path, true)`, tudo no `_init`, antes de a cena principal existir. Registra em `[DEVPATCH]`, em `[DBG6] devpatch …` e em `user://dev_patch.log`; a seção `-- patch http (dev)` entra em `summary_v6.txt`.

**Tempo máximo de bloqueio do boot**: 3 s sem rota/servidor; 4 s se o servidor conecta e não responde ou o download para; até 23 s só se o download estiver andando e lento. Medido no Mac com um servidor que não responde (4 033 ms), um que corta o corpo (4 058 ms, rejeitado) e um servidor bom (54–65 ms para 488 bytes a 14 KB).

**Ferramentas**
- `tools/make_patch.py --project <pasta> -o <saída.pck> <arquivo> …` (ou `--list lista.txt`, ou `--against <pasta base>` para incluir só os arquivos que diferem). Caminhos relativos à raiz do projeto. Para `.gd`, `.tscn`, `.tres` o texto vai como está e ganha um `.remap` apontando para ele mesmo (o .pck de entrega guarda `.gdc`/`.scn` com `.remap`; o `.remap` do patch substitui o dele). `.json`, `.gdshader`, `.cfg`, `.txt`, `.csv` vão crus. Arquivos importados (`.png`, `.glb`, `.ogg`) são recusados. Imprime as entradas, o tamanho e o sha256. Precisa do mesmo Godot (4.7.2); use `--godot` ou `GODOT=`.
- `tools/serve_patch.sh [pasta] [porta]`: `python3 -I -m http.server` só na pasta `work/patch-serve` (padrão), porta 8000, e imprime a linha para `data/dev_patch` com o IP do Mac.

**Comandos exatos**
```
# 1) no Mac: editar uma cópia do projeto, depois gerar o patch só com o que mudou
python3 -I tools/make_patch.py --project work/port-v8-mobile -o work/patch-serve/patch.pck scripts/world/spawn_point.gd
#    (ou: --against work/port-v8-mobile.orig  para pegar tudo que difere)
# 2) servir
tools/serve_patch.sh
# 3a) no Switch, sem nxlink: gravar a linha impressa em data/dev_patch (uma vez; arquivo de texto)
# 3b) ou por nxlink, sem tocar na SD (o .nro vai por nxlink; o .pck da v8 já precisa estar na SD):
nxlink -a <ip-do-switch> -s -p PokemonBattleAdvanced/PokemonBattleAdvanced.nro \
  dist/v8-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.nro --args "--dev-patch-ip=<ip-do-mac>"
```
O `-p` com o nome do arquivo é obrigatório (veja `docs/NXLINK-TEST.md`). O formato `--args "--dev-patch-ip=…"` não foi testado no console [HIPÓTESE].

**Provado no Mac** (.pck de entrega e `tools/test_patch.gd`)
- Um `scripts/spawn_point.gd` alterado (com a constante `PATCHED`) vindo do patch substitui o do .pck base: `has_source_code()` verdadeiro e a constante presente. Sem patch, o do .pck base (sem fonte).
- O `.remap` mostra a troca: `res://scripts/clock.gdc` antes do patch, `res://scripts/clock.gd` depois.
- Servidor fora do ar: `falha: sem resposta (boot normal, sem patch)`, `user://patch.pck` removido, boot normal (37 ms). Servidor devolvendo um arquivo que não é .pck, ou truncado: rejeitado. Nenhum patch antigo é montado: só monta o arquivo que acabou de baixar.
- Sem argumento e sem arquivo: `status=desligado`, nada montado.
- `load_resource_pack` aceita um caminho `user://`.

**Limitações** [FATO nos testes do Mac]
- **Scripts de autoload e tudo que um autoload `preload`a não são trocados.** O motor compila os scripts dos autoloads antes de rodar o `_init` do primeiro. Diagnóstico: `has_cached("res://scripts/clock.gd")` já era verdadeiro dentro do `_init` do DevPatch; recarregar com `CACHE_MODE_REPLACE` e `reload()` não faz o código novo rodar. Também não troca `scripts/front/front_end.gd` (a cena de boot o usa, e `story.gd` o `preload`a). Troca o que só é carregado depois: scripts de cenas e de objetos do mundo, cenas, `.json`, `.gdshader`. Para mexer num autoload, só com o .pck completo.
- Só arquivos que o .pck base guarda crus ou que têm `.remap`. Nada importado (imagens, modelos, áudio): são recusados pelo `make_patch.py`.
- O patch roda como `.gd` em texto: compila na primeira carga (o .pck base usa `.gdc` já compilado). Um patch grande custa tempo de compilação no console. Um script do patch que dependa de outro `class_name` não foi testado.
- O arquivo `patch.pck` fica em `user://` = `sdmc:/switch/PokemonBattleAdvanced/data/`: é a única escrita na SD (poucos KB), feita pelo jogo. Não vai a lugar nenhum se `data/dev_patch` não existir.
- HTTP puro, sem assinatura nem autenticação, rede local. Quem responder na URL injeta código no jogo. É ferramenta de desenvolvimento: remova `data/dev_patch` (e não use `--dev-patch*` no `args.txt`) na versão que for para outras pessoas.
- O patch vale por sessão: cada boot baixa de novo. Sem o servidor, o boot é o da v8 sem patch.

## Chaves em `data/` (arquivo vazio, exceto `dev_patch`)
| Chave | Efeito |
|---|---|
| `no_<corte>` | Desliga um corte (`Settings.cut`), ex.: `no_cut_analytics` liga o Analytics de volta no Switch |
| `analytics_on` | Liga o Analytics no Switch |
| `input_log` / `no_input_log` | Liga / desliga `[DBG6] input` (no Switch já vem ligado) |
| `prof_scripts` / `no_prof_v8` | Liga / veta o profiler por embrulho |
| `dev_patch` | Texto: `http://<ip>:8000/patch.pck` |

## Como ler o log
- Boot: `[DBG6] boot phase ground_holes ms=… origem=cache|varredura holes=592` e as linhas `mark=` dos picos.
- Input: filtre `[DBG6] input` e `[DBG6] input_summary`; um botão que não aparece em `seen` na cena em que você o apertou não chegou ao Godot.
- Profiler: `[DBG6] prof` a cada 30 s; a seção `-- profiler v8` do `data/summary_v6.txt` traz a última janela e o acumulado.
- Patch: `[DEVPATCH] baixar <url> -> montado N bytes | falha: <motivo>` e `user://dev_patch.log`.

## Ferramentas de medição (só em cópias de medição, fora do .pck de entrega)
`tools/mac_boot.gd`, `test_input.gd`, `test_glyphs.gd`, `check_scripts.gd`, `mac_cost.gd`, `run_cost_matrix.sh`, `mac_soak.gd`, `test_patch.gd`, instalados por `tools/refresh_meas_v8.sh` em `work/meas-v8/{before,after}`.

## Verificação do .pck de entrega
- Export: saída 0, 0 `ERROR` no log, 23 760 entradas, magic `GDPC`. `check_pck_imports.py`: 10 495 imports, 1 não resolvido (`data/patrons.csv`, o mesmo da v7b).
- Presentes: `data/ground_holes_cache.json`, `data/prof_v8_names.json`, `scripts/dev_patch.gdc`, `scripts/input_log.gdc`, `scripts/prof_v8.gdc`.
