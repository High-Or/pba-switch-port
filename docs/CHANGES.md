# Mudanças planejadas no projeto recuperado (nada foi executado)

Escopo: aplicar sobre uma **cópia nova** de `work/recovered` (por exemplo `work/port/`), nunca sobre `work/src` nem sobre o app em `/Applications`.

Números de linha: referem-se a `work/recovered-scripts/` (saída do GDRE v2.7.4, 553 scripts). A formatação do descompilador difere do código-fonte original (linhas em branco, `: =`). Reconfira as linhas antes de editar. Caminhos são relativos a `res://`.

Regras desta lista: sem chave de ticket em descrições de código ou metadados; cada item diz o que o componente faz e por quê.

## Estado verificado que muda o plano

- `scripts/discord_presence.gd:37` já retorna sem ativar quando `DisplayServer.get_name() == "headless"`, **ou** `not OS.has_feature("pc")`, **ou** `not Engine.has_singleton("DiscordRPC")`. Sem o addon nativo, `available` fica `false` e `_process` desligado. O código não precisa de um stub para funcionar; o stub serve para tirar a dependência do addon e das chamadas `_rpc.*`.
- `scripts/net/net.gd:263` cria `NetLink.new()` só quando o usuário abre o Cable Club e escolhe TRADE/BATTLE; o uso de `WebRTC*` fica restrito a `scripts/net/net_link.gd`. O jogo não toca em rede WebRTC antes disso.
- `Duckpanel` (autoload, `project.godot:44`) e `beckett` são ferramentas de desenvolvimento. `addons/beckett/core/http_server.gd` e `runtime_bridge.gd` abrem servidor HTTP; o plugin `beckett` não consta em `[editor_plugins]` (só `duckpanel`, `project.godot:74`), mas o addon e a seção `[beckett]` (`project.godot:50-54`) viajam no pck.
- No Switch, a plataforma da base mapeia os botões por **posição** (verificado em `platform-overlay/joypad_switch.cpp` do bavvtm): `HidNpadButton_B` (embaixo) → `JoyButton::A`, `HidNpadButton_A` (direita) → `JoyButton::B`, `Y` (esquerda) → `X`, `X` (em cima) → `Y`; L/R → `LEFT_SHOULDER`/`RIGHT_SHOULDER`; `-` → `BACK`; `+` → `START`; ZL/ZR → eixos `TRIGGER_LEFT`/`TRIGGER_RIGHT` com valor 0 ou 1.

## (a) Discord: stub e remoção do addon

Arquivos e linhas afetados:

| Arquivo | Linhas | Mudança |
| --- | --- | --- |
| `addons/discord-rpc-gd/` (pasta inteira: `plugin.gd`, `nodes/discord_autoload.gd`, `nodes/debug.gd`, `discord-rpc-gd.gdextension`) | — | Remover do projeto do port |
| `project.godot` | 56-57 (`[discord_rpc_gd]` `auto_enabled_plugin=true`) | Remover a seção |
| `project.godot` | 48 (`DiscordPresence="*res://scripts/discord_presence.gd"`) | Manter o autoload (outros scripts leem `DiscordPresence.available`) |
| `scripts/discord_presence.gd` | 1-80+ | Substituir por um stub com a mesma API pública usada fora do arquivo. Verificado com `grep -rn "DiscordPresence\." scripts`: **só `DiscordPresence.available`** (`options_screen.gd:93`) é lido de fora. Stub: `extends Node`, `var available := false`, `static func asset_key(species: String) -> String` (corpo puro, linhas 27-35; só usado internamente, linha 92, mas mantido por compatibilidade), `_ready` sem chamadas, sem `_rpc`, sem `Settings.changed.connect` |
| `scripts/ui/options_screen.gd` | 26, 79-80, 93-94 | Já condicionado a `DiscordPresence.available`; nenhuma mudança com o stub. Opcional: remover a linha `_discord` |
| `scripts/settings.gd` | 48, 171-172, 231, 249, 265 | Manter o campo `discord` (compatibilidade com `user://` salvo); inócuo |
| `scripts/front/game_links.gd` | 7 (`DISCORD`), 15 (`OS.shell_open`) | `OS.shell_open` no Switch não abre navegador (a confirmar). Ver item abaixo |
| `scripts/front/main_menu.gd` | 11 (`COMMUNITY (DISCORD)`) | Esconder o item de links externos quando `OS.get_name() == "Switch"` |
| `scripts/front/save_slots_menu.gd` | 19-20 (`DISCORD`, `PATREON`) | Idem |
| `scripts/front/front_end.gd` | 216-217 | Sem mudança se os itens forem escondidos |

Teste de aceitação: iniciar com o stub, verificar no log que não há erro de `DiscordRPC`; abrir Options e conferir que a linha "DISCORD STATUS" não aparece; `grep -rn "DiscordRPC" scripts` sem ocorrências fora do stub.

## (b) WebRTC / `net_link`: desativar com segurança

Arquivos e linhas afetados:

| Arquivo | Linhas | Mudança |
| --- | --- | --- |
| `addons/webrtc_native/` (pasta inteira, inclusive `webrtc_native.gdextension`) | — | Remover do projeto do port |
| `scripts/net/net_link.gd` | 1-30 (`class_name NetLink`, `_pc: WebRTCPeerConnection`, `start()`) | Adicionar `static func available() -> bool` que retorna `false` se `OS.get_name() == "Switch"` ou `not ClassDB.can_instantiate("WebRTCPeerConnection")`. Em `start()`, retornar `ERR_UNAVAILABLE` antes de criar `WebRTCPeerConnection.new()` se `not available()`. Mantém o `class_name`, então `net.gd:55` continua compilando |
| `scripts/net/net.gd` | 86-125 (`host`, `join`) | No início de `host()` e `join()`: se `not NetLink.available()`, emitir `closed("unsupported")` e voltar, sem chamada HTTP ao matchmaker. Incluir `"unsupported"` em `REASONS` (linha 29) |
| `scripts/net/net.gd` | 262-269 (`_start_link`) | Já fecha com `ice_timeout` se `start()` falhar; manter como segunda barreira |
| `scripts/ui/cable_club/cable_club_panel.gd` | 160-170 (menu TRADE/BATTLE) | Marcar as duas entradas como `"disabled": true` quando `not NetLink.available()` e mostrar a razão (o painel já trata `disabled_chosen`, linha 121 e 692) |
| `scripts/hud.gd` | 725 (`open_cable_club`); `scripts/npc.gd:433-434`; `scripts/ui/pause_menu.gd:351` | Opção mais limpa: não mostrar a entrada do Cable Club no menu de pausa nem a interação do NPC quando indisponível. Decidir após ver as telas |
| `project.godot` | 46 (`Net="*res://scripts/net/net.gd"`) | Manter o autoload |

Não é WebRTC e **continua funcionando**: `LeagueNet` (`scripts/league/league_net.gd`: ranking, hall da fama, copa) usa `HTTPRequest` por HTTPS; a base declara HTTPS/TLS testados (mbedtls + csrng). `Analytics` também usa HTTP; depende do aceite do jogador e do modo `no_analytics`.

Riscos: se o módulo `webrtc` estiver no template, `WebRTCPeerConnection.new()` existe mas sem implementação; a barreira `available()` evita depender disso. Verificar `ClassDB.can_instantiate` no hardware.

Teste de aceitação: abrir o Cable Club no Switch e ver TRADE/BATTLE desabilitados, sem exceção no log e sem chamada de rede.

## (c) Glifos do Switch em `scripts/controls.gd`

Estado atual (linhas 697-712): `BUTTON_GLYPHS` usa nomes Xbox (`A B X Y LB RB Start Select`, `D-pad ↑↓←→`), `AXIS_GLYPHS` usa `L-stick R-stick LT RT`. `scripts/ui/controls_screen.gd:275` devolve `"L-stick"` fixo; `scripts/ui/controls_screen.gd:30` rotula `"Start menu"`; `scripts/ui/key_bindings_screen.gd:43` e `:198` falam em "controller button".

**Problema do layout.** `JOY_BUTTON_A` é o botão de **baixo** no Godot. Na plataforma Switch o botão de baixo é o **B** do console. Então o glifo de `JOY_BUTTON_A` deve mostrar "B", e o de `JOY_BUTTON_B` deve mostrar "A".

Tabela proposta (índice do Godot → rótulo físico do Switch):

| Godot | Posição | Rótulo Switch |
| --- | --- | --- |
| `JOY_BUTTON_A` | baixo | **B** |
| `JOY_BUTTON_B` | direita | **A** |
| `JOY_BUTTON_X` | esquerda | **Y** |
| `JOY_BUTTON_Y` | cima | **X** |
| `JOY_BUTTON_START` | — | **+** |
| `JOY_BUTTON_BACK` | — | **−** |
| `JOY_BUTTON_LEFT_SHOULDER` / `RIGHT_SHOULDER` | — | **L** / **R** |
| `JOY_AXIS_TRIGGER_LEFT` / `RIGHT` | — | **ZL** / **ZR** |
| `JOY_BUTTON_LEFT_STICK` / `RIGHT_STICK` | — | **L3** (clique do analógico esquerdo) / **R3** |
| `JOY_AXIS_LEFT_X/Y`, `RIGHT_X/Y` | — | **Analógico E** / **Analógico D** (ou "L-stick"/"R-stick") |
| `JOY_BUTTON_DPAD_*` | — | **↑ ↓ ← →** com o prefixo "D-pad" mantido |

Mudanças:

| Arquivo | Linhas | Mudança |
| --- | --- | --- |
| `scripts/controls.gd` | 697-708 | Criar `const SWITCH_BUTTON_GLYPHS` e `const SWITCH_AXIS_GLYPHS` com a tabela acima, ao lado das atuais |
| `scripts/controls.gd` | ~710 | Adicionar `static func is_switch() -> bool: return OS.get_name() == "Switch"` (o `os_switch.cpp` do bavvtm retorna `"Switch"` em `get_name`, linha 39; confirmar no template compilado) |
| `scripts/controls.gd` | 727-730 (`event_label`) | Escolher a tabela por `is_switch()`; mantém as atuais no PC |
| `scripts/controls.gd` | 735-743 (`_pad_label`) | Condição `begins_with("D-pad")` deve continuar valendo com o texto novo |
| `scripts/ui/controls_screen.gd` | 275 | Trocar `"L-stick"` por `Controls.axis_label(...)` ou pela constante do Switch |
| `scripts/ui/controls_screen.gd` | 30 | `"Start menu"` → `"+ menu"` no Switch |
| `scripts/ui/key_bindings_screen.gd` | 198 | Texto "Press a controller button" serve; sem mudança |

Os glifos são texto, não texturas (não há ícones de botão no pck). Se quiser ícones, serão assets novos.

Os demais usos (`pad_glyph`/`key_label`/`event_label`) em ~25 arquivos de UI (`battle_hud.gd` 10 usos, `bag_panel.gd` 10, `pc_panel.gd` 8, `pk_popover.gd` 5, `cable_club_panel.gd` 5, entre outros) passam por `controls.gd`; não precisam de edição individual.

**Opção de engine (E1).** Em vez de trocar valores nos scripts, mapear no `joypad_switch.cpp` por **rótulo** (Switch A → `JoyButton::A`, B → `B`, X → `X`, Y → `Y`). Então "A confirma" funciona sem mexer em `ACTIONS`, e os glifos A/B/X/Y ficam corretos sem tabela. Contra: perde a correspondência espacial do losango de golpes (`diamond_1..4`) e do toque, e exige manter um patch da plataforma. **Recomendo E2** (scripts, abaixo) por manter a plataforma da base intacta.

## (d) Preset padrão de entrada (A confirma, B volta, + menu, ZL/ZR/botões para golpes)

Princípio: usar as actions existentes (`ACTIONS`, `controls.gd:29-106`); alterar só os **botões padrão** quando `is_switch()`. Com mapeamento posicional, "A confirma" significa ligar as actions de confirmar a `JOY_BUTTON_B` e as de voltar a `JOY_BUTTON_A`.

Implementação proposta:

| Arquivo | Linhas | Mudança |
| --- | --- | --- |
| `scripts/controls.gd` | após 106 | `const SWITCH_BTN_SWAP := {JOY_BUTTON_A: JOY_BUTTON_B, JOY_BUTTON_B: JOY_BUTTON_A}` e `const SWITCH_SWAP_ACTIONS := ["pk_ok", "pk_back", "evo_cancel", "interact", "inspect", "confirm"]` |
| `scripts/controls.gd` | 146-148 (`_add_action`, ramo `btn`) | Se `is_switch()` e `action in SWITCH_SWAP_ACTIONS`, usar `SWITCH_BTN_SWAP.get(d.btn, d.btn)` |
| `scripts/controls.gd` | 461 (`_context_defaults`, `data.append({"button": pad.btn})`) | Mesma troca, para que "reset to defaults" e a tela de bindings mostrem o mesmo padrão |

Resultado esperado (rótulos do Switch):

| Contexto | Ação | Botão padrão |
| --- | --- | --- |
| Menus | confirmar (`pk_ok`) | **A** (`JOY_BUTTON_B`) |
| Menus | voltar (`pk_back`, `evo_cancel`) | **B** (`JOY_BUTTON_A`) |
| Menus | menu/início (`pk_pause`, `pk_start`) | **+** (`START`) — já é assim |
| Menus | abas anterior/próxima (`pk_prev`/`pk_next`) | **L** / **R** — já é assim |
| Menus | alternativa (`pk_alt`) | **X** (`JOY_BUTTON_Y`) — já é assim |
| Mundo | interagir (`interact`) | **A** |
| Mundo | inspecionar (`inspect`) | **B** |
| Mundo | correr (`run`) | **Y** (`JOY_BUTTON_X`) — já é assim |
| Mundo | montaria (`ride`) / pilotar (`pilot`) | **X** / **R** — já é assim |
| Mundo | registrados (`registered`) | **−** (`BACK`) — já é assim |
| Batalha | golpes `move_1..4` | losango posicional: baixo **B**, direita **A**, esquerda **Y**, cima **X** (sem troca, para casar com `diamond_1..4` do toque) |
| Batalha | correr/sprint | **L** (`LEFT_SHOULDER`) — já é assim |
| Batalha | pular (`jump`) | **R** — já é assim |
| Batalha | anel de party (`party_ring`) | **ZL** (eixo, valor 1.0, zona morta 0.5) — já é assim |
| Batalha | página de itens (`items_page`) | **ZR** (eixo, valor 1.0, zona morta 0.5) — já é assim |
| Batalha | pausa (`pause`) | **+** — já é assim |
| Batalha | trocar alvo (`target_next`), controlar outro (`control_other`) | **L3** / **D-pad ↓** — já é assim |
| Batalha | `loadout_prev`/`loadout_next` | **D-pad ←/→** — já é assim |

Pontos a decidir:

1. **`confirm`** (batalha, linha 76) usa o mesmo botão que `move_1` (linha 61) hoje (`JOY_BUTTON_A`). Com a troca em `confirm`, ele passa a dividir o botão com `move_2`. O conflito já existe na tabela original (em outro botão). Verificar em `controls.gd:831-862` (`handle_input`) como os dois são tratados no mesmo frame.
2. **Golpes em ZL/ZR**: o pedido cita "ZL/ZR/botões para golpes". Hoje ZL/ZR são anel de party e itens, não golpes. Se quiser golpes em ZL/ZR, é preciso mover essas duas actions. Por padrão **mantive** os golpes nos 4 botões e ZL/ZR nas funções atuais. **Decisão do dono.**
3. **Salvos**: `user://key_bindings.cfg` guarda `button_index`; os binds salvos já são lidos como índices do Godot, então a troca só vale para padrões. Jogadores sem arquivo (o Switch começa limpo) usam o preset novo.
4. **Dispositivo**: `controls.gd:571` inicia `_device` como `"touch"` se `OS.has_feature("mobile")` e `"kb"` caso contrário. No Switch o primeiro `InputEventJoypadButton` já troca para `"pad"` (`note_device`, 675-690). Se a tag `mobile` não existir no Switch, a UI mostra dicas de teclado até o primeiro botão; mitigar iniciando `_device` em `"pad"` quando `is_switch()`.
5. **Toque (modo portátil)**: o Switch tem touchscreen; `touch_controls.gd` (autoload `Touch`) continua útil no portátil. O pck mantém `emulate_touch`; verificar se o gesto toque→`InputEventScreenTouch` chega pela base (o README da base lista "Touchscreen" como funcionando).
6. **Tags de feature**: `settings.gd:71, 94, 127, 199` (física a 30 Hz, resolução, qualidade padrão) dependem de `OS.has_feature("mobile")`. Definir o padrão do Switch explicitamente (por exemplo, `--mobile-physics-cap` em `args.txt`, que o `settings.gd:71` já lê) e confirmar em hardware.

## Ordem de aplicação sugerida

1. Cópia nova do projeto recuperado; remover `addons/beckett`, `addons/duckpanel` (e as linhas `project.godot:44`, 50-54, 74), `addons/discord-rpc-gd`, `addons/webrtc_native`, `[discord_rpc_gd]` (56-57).
2. Stub de Discord (a).
3. Guarda de WebRTC (b).
4. Glifos e preset (c, d).
5. Abrir no editor 4.7.2 em sandbox, conferir erros de parse; só então decidir entre reexportar e patch de pck (PLAN.md, seção 6).

## Não testado

Nenhuma destas mudanças foi aplicada nem executada. Valores de `OS.get_name()`/`has_feature` no Switch, comportamento de `OS.shell_open`, e os conflitos de botão em `handle_input` ficam como hipóteses até o teste em hardware.


# v2 (fase 6): texturas, recurso ausente e instrumentação

Aplicado por `tools/apply_v2.py` sobre uma cópia nova (`work/port-v2`, clone de `work/port`). `work/port` (v1) não foi alterado. Cada substituição exige exatamente uma ocorrência. Causa de base: `docs/DEBUG-CRASH.md`.

## C1: preset de export com as duas famílias de VRAM

- `export_presets.cfg`: `texture_format/s3tc_bptc` de `false` para `true`; `texture_format/etc2_astc` continua `true`.
- Por quê: o importador usa o primeiro `path.<feature>` do `.import` cuja feature o dispositivo reporta (`core/io/resource_importer.cpp:91-93`). Não se sabe quais o NVK reporta, então o pacote leva as duas.

## C2: reimportar as 244 texturas que só tinham `path.s3tc`

- `project.godot`: `textures/vram_compression/import_s3tc_bptc=true`, ao lado do `import_etc2_astc=true` que já existia.
- Os 244 `.import` (todos com `compress/mode=2`, sem `path=`): removidos `path.s3tc`, `dest_files` e o bloco `metadata` (que declarava `imported_formats` com as duas famílias, embora só existisse a s3tc, e por isso o Godot não reimportaria sozinho). Apagados os `.s3tc.ctex` e `.md5` antigos em `.godot/imported`.
- `godot --headless --path work/port-v2 --import`: 14 s, saída 0, 0 erros. Resultado: 244 `.s3tc.ctex` e 244 `.etc2.ctex` (116 MB cada família). Não saiu `.astc.ctex` porque `compress/high_quality=false` escolhe ETC2.
- Os outros 8 626 `.import` (`compress/mode=0`, `path=` único) não mudaram.

## C3: recurso ausente não derruba o processo

- `scripts/world/props.gd` `_scene()`: se `load()` não devolver `PackedScene`, registra `push_error` e `print("[props] MISSING model <caminho>")`, devolve `null` e **não grava `null` no cache** `_scenes`.
- `scripts/world/props.gd` `place()`: se `_scene()` devolver `null`, usa um `Node3D` vazio no lugar do modelo, em vez de chamar `instantiate()` em `null` (a chamada que derrubou o template release).
- `scripts/world/world_builder.gd` `_canopy_mesh()` e `_scatter_mesh()` (carregam `.glb` para copas e dispersão de objetos no cenário): se o `load()` falhar, registram `push_error` com o caminho e retornam.
- `scripts/world/zone_streamer.gd` `_add_zone()`: se a cena for `null`, registra `push_error` e retorna.
- Não alterados (têm o mesmo padrão `load(...).instantiate()`, mas fora do caminho do boot e da Pallet Town): `buoy.gd:293`, `plant_puzzle.gd:145`, `strength_puzzle.gd` (já trata `null`), `gym_fixture.gd:56`, `ring_conduit.gd:53`, `healing_machine.gd:22`, `gym_platform.gd:9`, `gym_pillar.gd:16`, `prop_model.gd:263`, `interior_rooms.gd:219`, `mewtwo_escape.gd:508`. `transitions.gd` e `props.adopt` já checavam `null`.

## Instrumentação `[DBG]` (remover depois; não muda comportamento)

Tudo com prefixo `[DBG]`. Para remover: apagar os dois arquivos novos, as 21 linhas de autoload e as três linhas de `prewarm.gd`.

| Onde | O que imprime |
| --- | --- |
| `scripts/dbg_boot.gd` (autoload `DbgBoot`, o primeiro) | `[DBG] boot t_ms=… os=… s3tc=… etc2=… astc=… bptc=… threads=… processors=…` em `_init`, antes de carregar qualquer outro autoload |
| `scripts/dbg_mark.gd` (autoloads `DbgAfter_<Nome>`, um depois de cada autoload real, 20 no total) | `[DBG] autoload loaded: <Nome> t_ms=…` em `_init`: o autoload anterior terminou de carregar e compilar. `[DBG] autoload ready: <Nome> t_ms=…` em `_ready` |
| `scripts/front/prewarm.gd` `start()` | `[DBG] prewarm start`, `[DBG] prewarm shader zoo done`, `[DBG] prewarm end`, cada um com `t_ms` |

Como ler: o Godot carrega e instancia todos os autoloads em ordem (cada `_init` roda logo após o carregamento) e só depois chama os `_ready`. Por isso `loaded` mede o carregamento e `ready` mede o `_ready` de cada um. `t_ms` conta desde o início da engine; o log do template também põe `[seg.ms]` desde o processo.

## Ferramentas novas (em `tools/`)

`apply_v2.py` (aplica tudo acima), `check_pck_imports.py` (para cada `.import` do `.pck`, o arquivo indicado existe, comparando o caminho completo), `make_sweep_list.py` e `sweep_resources.gd` (varredura que carrega cada recurso do `.pck`), `test_missing_model.gd` (modelo ausente em `Props.place`).

## Falhas que continuam e não são de textura

Quatro scripts não compilam, na v1 e na v2: `scripts/ball_lab.gd`, `scripts/move_lab.gd`, `scripts/move_feel_lab.gd` (laboratórios; preload de `res://scripts/tests/test_kit.gd`, que não existe no projeto recuperado) e `scripts/ui/demo_end_card.gd` (`BadgeSlot` não encontrado em `TrainerCard`). Não foram tocados. O `demo_end_card.gd` pode ser alcançável no jogo; precisa de outra fase.

## v11 (CPU de scripts no overworld, telemetria e erros)

Base v10. `tools/apply_v11.py`, `tools/rebuild_v11_tree.sh`, `tools/build_v11_pck.sh`; detalhes, linhas e riscos em `docs/OPT-V11.md`. Só o `.pck` muda (`dist/v11-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`); o `.nro` é o da v9.

- `cut_dbg_lite`: no Switch a telemetria (DbgV6, DbgTick, ErrLog) só liga com `data/dbg`. Na v10 ficava sempre ligada.
- ErrLog para de gravar um mesmo `arquivo:linha` depois de 200 repetições.
- `project.godot`: `max_timestamp_query_elements=1024`. A origem dos ~50 mil erros é o limite de 256 timestamps de GPU do motor.
- `data/p1` liga o P1Prof.
- `cut_cm_budget_t0`: o orçamento de 5 ms do creature_manager também vale para criaturas tier 0 sem papel de jogo.
- `cut_spawn_slice`: preenchimento inicial do `spawn_zone` em fatias de ~6 ms e um respawn por tick.
- `cut_prep_followers`: `follower_species` entra na preparação assíncrona de espécies.
- Sem corte para o `add_child` da zona (ver OPT-V11).
- Nada disso foi medido no console. No Mac, sem diferença além do ruído.

## v12 (criaturas, céu/GPU e loading)

Base v11. `tools/apply_v12.py`, `tools/rebuild_v12_tree.sh`, `tools/build_v12_pck.sh`; detalhes, linhas e riscos em `docs/OPT-V12.md`. Só o `.pck` muda (`dist/v12-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`); o `.nro` é o da v9.

- `cut_cm_once`: criaturas tier ≥ 1 não simulam no segundo tick de física do mesmo quadro de render.
- `cut_cm_lod`: com FPS < 20, tier ≥ 2 usa o dobro do intervalo.
- `cut_spawn_once`: um passo de `spawn_zone` por quadro de render, delta acumulado.
- `cut_sky_slow`: cor do céu gravada no máximo a cada 250 ms (escritas repetidas refazem o radiance); a última chega sempre.
- `cut_loading_cache`: bola do `PkLoading` como `Control` filho girado; o pai não redesenha por quadro.
- Opt-in (desligados): `cut_sky_rad` (radiance 64), `cut_res540` (render 3D menor).
- `DbgV6.VERSION` = v12; `_log_cuts` lista as chaves novas.
- Nada disso foi medido no console. No Mac só parse, boot, teste do `PkLoading` e direção ruidosa.

## v13 (custo por criatura, UI cacheada, boot sem bloqueio)

Base v12. `tools/apply_v13.py`, `tools/rebuild_v13_tree.sh`, `tools/build_v13_pck.sh`; detalhes, linhas e riscos em `docs/OPT-V13.md`. Só o `.pck` muda (`dist/v13-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`); o `.nro` é o da v9.

- `cut_cm_fastgate`: criatura em espera no gate de tier sai do laço antes de `can_process`, `has_method` e `advances_per_frame`.
- `cut_cm_anim_lod`: tier ≥ 3 (fora do frustum) anima a cada 3 chamadas, com o delta acumulado.
- `cut_water_cache`: o grupo `water_platform` é lido uma vez por quadro de física.
- `cut_ui_style_cache`: `UiDraw.rounded` reaproveita `StyleBoxFlat`.
- `cut_party_orbs_cache`: `PartyOrbs` reaproveita `StyleBoxFlat` privados; o desenho não muda.
- `cut_dbg_tload_lite`: `dbg_v6.tload` sem contadores quando o diagnóstico está desligado.
- `cut_music_async`: o preload de música espera a leitura em thread sem bloquear o quadro.
- Sem corte padrão novo para GPU, prewarm e os quadros lentos de 240–300 s (streaming de zona + batalha); ver "Não feito" em `docs/OPT-V13.md`.
- `DbgV6.VERSION` = v13; `_log_cuts` lista as chaves novas.
- Nada disso foi medido no console. No Mac: parse headless limpo, `.pck` exportado sem erro e `physics_ms` dentro do ruído (sem direção mensurável).

## v14 (loading sem redesenho, música do boot, companheiros de NPC)

Base v13. `tools/apply_v14.py`, `tools/rebuild_v14_tree.sh`, `tools/build_v14_pck.sh`; diagnóstico, linhas e riscos em `docs/OPT-V14.md`. Só o `.pck` muda (`dist/v14-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, sha256 `ed4fd1f0878e60f3b2ee3ccccc5eaf13ac9b4adbac2f7f609747b732cd31f8c8`); o `.nro` é o da v9.

- `cut_loading_n2d`: a bola do `PkLoading` vira `Node2D`. Girar um `Control` chama `queue_redraw()`, então o cache da v12 redesenhava a bola todo quadro; girar um `Node2D` só troca a transformada. Desenho igual.
- `cut_music_async` passa a opt-in (`data/cut_music_async`). Na v13 a espera da música ficava atrás das cargas de cena em thread e o boot levou ~44 s a mais; sem o arquivo volta a carga síncrona da v12.
- `cut_npc_buddy_lod`: companheiros de NPC em `FOLLOW` (fora de batalha, conversa e cutscene) entram nos tiers de distância; perto do jogador continuam com taxa cheia.
- `dbg_v6.tload` não muda: com `cut_dbg_tload_lite` o tempo restante é a leitura do arquivo (`ResourceLoader.load`), contado como self porque o profiler grava sem chamadas nativas.
- Troca de zona: nada aplicado; falta a etapa culpada dentro de `world_builder.build` (ver OPT-V14).
- `tools/compare_rounds.py` compara duas rodadas do profiler; `docs/ROTA-MEDICAO.md` define a rota fixa no console.
- `DbgV6.VERSION` = v14; `_log_cuts` lista as chaves novas.
- Nada disso foi medido no console. No Mac: parse e boot sem erro, bola do loading 292 → 1 redesenho em 300 quadros, companheiro a 30 m 600 → 50 simulações em 600 ticks; `physics_ms` dentro do ruído.

## v15 (cortes por argumento, loading e PartyOrbs por mudança, custo na cidade, rim da zona)

Base v14. `tools/apply_v15.py`, `tools/rebuild_v15_tree.sh`, `tools/build_v15_pck.sh`; diagnóstico, linhas e riscos em `docs/OPT-V15.md`. Só o `.pck` muda (`dist/v15-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 645 856 bytes, sha256 `3b12d6dab954c43534a6bea1215058239992a63cdeaa3c0f38370e3afd5f8a8a`); o `.nro` é o da v9.

- Cortes por argumento: `--cut=<chave>[,<chave>]` liga, `--no-cut=<chave>` desliga, `--no-cut=all` desliga todos. O argumento vence os arquivos de `data/`. Pelo nxlink: `env EXTRA_ARGS='-- --cut=cut_res540' tools-nxlink/run-debug.sh`. O log `[DBG6] cut_src` mostra a origem de cada valor (`arg`, `arg:all`, `arquivo`).
- `cut_loading_stage`: `transitions._change_scene` chama `PkLoading.stage()` a cada quadro durante a carga em thread, e `stage()` sempre redesenhava. Agora só redesenha quando o percentual ou a largura da barra em px muda.
- `cut_party_orbs_dirty`: `PartyOrbs._process` chamava `queue_redraw()` todo quadro. Agora compara uma assinatura do que `_draw` lê e redesenha todo quadro só durante animações.
- `cut_grass_grid2`: a grade de selvagens e NPCs do capim é refeita a cada 2 quadros; jogador e companheiros continuam testados no quadro.
- `cut_focus_prefilter`: `player._update_npc_focus` descarta NPC a ≥ 3,5 m e selvagem a ≥ 4,5 m antes das chamadas de método; resultado igual.
- `cut_nameplate_lv`: `breeder_level()` lido uma vez por quadro para todas as placas.
- `cut_rim_normal_cache`: `round_rim.build` reaproveita a normal de cada vértice dentro da construção (no pior quadro de troca de zona da v14, o rim custou 1,7 s dos ~7,5 s). Malha idêntica.
- Não feito: fatiar `_add_zone` (3,8 s de instanciação nativa) e `world_builder.build`; fica para quando houver medição por etapa no console.
- `DbgV6.VERSION` = v15; `_log_cuts` lista as chaves novas.
- Nada disso foi medido no console. No Mac (direção apenas): `.pck` exportado roda headless com argumentos sem `SCRIPT ERROR`; loading parado 284 → 1 redesenho em 300 quadros; PartyOrbs 600 → 2 em 600 quadros; capim 161–174 → 115–118 µs por quadro; foco 105–139 → 48–51 µs por chamada; `round_rim.build` 76–79 → 29–31 ms.

## v15b (caminho de terra e SDF de água: máscaras exportadas cruas)

Base v15. `tools/apply_v15b.py`, `tools/rebuild_v15b_tree.sh`, `tools/build_v15b_pck.sh`; causa, evidência e limites em `docs/OPT-V15B.md`. Só o `.pck` muda (`dist/v15b-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 676 924 bytes, sha256 `e8651fdb8af57a39cd9ff1ac5eb00850edb43a066c3de1b42dbfe9880076b8dc`); o `.nro` é o da v9.

- Causa: `PathMask.decode` lê `data/masks/*.png` com `FileAccess.get_file_as_bytes`. No projeto recuperado as 36 máscaras tinham `importer="texture"`, então o export levava só o `.ctex` e o PNG cru faltava no `.pck`. O caminho de terra não era criado (`missing path mask`) e o SDF de água de `route_2`/`viridian_city` também não carregava. Isso acontece desde o primeiro build do port. O `.pck` original traz os 36 PNGs crus.
- Correção: as 36 `.import` passam a `importer="keep"` ("Keep File (exported as is)"). O `.pck` traz as máscaras idênticas byte a byte às do original. Nenhum script de jogo muda, e não há chave `--no-cut=`, porque a mudança é de conteúdo do pacote.
- `DbgV6.VERSION` = v15b.
- Mac: os avisos `missing path mask` na overworld passaram de 3 para 0 (o original também dá 0); decode de 36/36; captura de quadro em Pallet Town com o caminho igual ao do original. Nada foi verificado no console, e o custo do overlay de caminho que voltou não foi medido.

## v16 (fade de prédios, botões de golpe por mudança, foco, companheiro em thread, log da descarga)

Base v15b. `tools/apply_v16.py`, `tools/rebuild_v16_tree.sh`, `tools/build_v16_pck.sh`; diagnóstico, linhas, riscos e como desligar em `docs/OPT-V16.md`. Só o `.pck` muda (`dist/v16-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 685 244 bytes, sha256 `40e70bd8852e75a1f83c4cb4e86430daa6f9d28d248c11ee0a44195fb2904681`); o `.nro` é o da v9.

- `cut_fade_lite`: `camera_rig._fade_buildings` calcula eixos, viewport, fov e estado de batalha uma vez por chamada, sem alocar por nó. Mesmo resultado de `_fade_target` (0 divergências no Mac).
- `cut_move_btn_dirty`: os botões de golpe do HUD de batalha só redesenham quando a assinatura do que `_draw` lê muda, com animação em curso, ou a cada 30 quadros.
- `cut_focus_lite`: `player._update_npc_focus` lê posição e direção uma vez por chamada.
- `cut_companion_preload`: o script do companheiro sem cache é carregado por thread (`AsyncAssets`) antes do spawn.
- `cut_unload_reap` (opt-in, desligado): libera a cena antiga em lotes de 6 ms por quadro com a tela preta. O log `[DBG6] unload_free` (sempre ligado) mede a descarga da overworld para investigar a travada de 13,7 s depois da derrota.
- Desligar: `--no-cut=<chave>` ou `data/no_<chave>`; ligar o opt-in: `--cut=cut_unload_reap`.
- `DbgV6.VERSION` = v16.
- Mac: `_fade_buildings` cerca de −37 % a −40 %; redesenhos de MoveButton 960 → 64 em 240 quadros, sem diferença visual acima do ruído; `.pck` headless sem `SCRIPT ERROR` e sem `missing path mask`; caminho de terra visível. Nada foi medido no console.

## v17 (entrada em interiores sem carga dupla de modelos, modelos do cômodo por thread, descarga medida em duas partes)

Base v16. `tools/apply_v17.py`, `tools/rebuild_v17_tree.sh`, `tools/build_v17_pck.sh`; diagnóstico, linhas, riscos e como desligar em `docs/OPT-V17.md`. Só o `.pck` muda (`dist/v17-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 690 220 bytes, sha256 `b8952f2c2487718cb825da69e16da30bb2f8d0309da47a878fea489231e21a64`); o `.nro` é o da v9.

- `cut_room_props`: `prop_model._footprint_offset` não carrega mais o `.glb` duas vezes nem instancia uma sonda; a caixa sai das transformações das malhas guardadas por caminho. Resultado idêntico bit a bit (208 cenas no Mac).
- `cut_room_preload`: os `.glb` dos `prop_model` do cômodo são carregados por thread na preparação (tela de carregamento) e entregues ao cache de `Props`.
- `cut_unload_split`: a cena antiga sai da árvore e é liberada em dois passos medidos (`[DBG7] unload_split`), para localizar no console as 8,5 s da descarga.
- `cut_dirt_cache`: `PathMask.dirt_paths` guardado por zona e reaproveitado quando as entradas são iguais.
- `cut_early_load` (opt-in, desligado): pede a carga da próxima cena antes de liberar a antiga. No Mac deixa a liberação mais lenta.
- Logs sempre ligados: `[DBG7] go_to` (tempo e contadores de compilação de pipeline por etapa), `[DBG7] ensure_room`, `[DBG7] room_preload`.
- Desligar: `--no-cut=<chave>` ou `data/no_<chave>`; ligar o opt-in: `--cut=cut_early_load`.
- `DbgV6.VERSION` = v17.
- Mac, entrada no Centro de Viridian com janela e cache de pipeline frio: total 1 165–1 219 → 1 100–1 110 ms, pior quadro 196–244 → 98–133 ms, `ensure_room` 180–206 → 79–92 ms, pipelines de mesh 12 → 6. Volta ao mapa 2 063–2 210 → 1 936–2 016 ms. Nada foi medido no console.

## v17b (correção do `cut_room_preload`: travamento ao entrar no Centro de Viridian)

Base v17. `tools/apply_v17b.py`, `tools/rebuild_v17b_tree.sh`, `tools/build_v17b_pck.sh`; causa, teste e a análise da descarga em `docs/OPT-V17B.md`. Só o `.pck` muda (`dist/v17b-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 690 460 bytes, sha256 `ddab27661a5ffda999ff6920d96ad82595549b75583b971a10c678cd30a46856`); o `.nro` é o da v9.

- Causa: a v17 lia o padrão de `base` e `model` com `Script.get_property_default_value`, que só devolve valor em binário com editor. No template de release (Switch), o padrão chegava como `null` e `String(null)` gerava `SCRIPT ERROR` em `_v17_preload_props`, e o depurador remoto pausava o jogo.
- Correção: os padrões vêm de uma instância do script, criada uma vez por chamada e liberada em seguida, e as conversões usam `str()`.
- `DbgV6.VERSION` = v17b.
- Mac, binário de release 4.7.1, entrada no Centro de Viridian pelo mesmo caminho do console: `room_preload modelos` 2 → 5, sem `SCRIPT ERROR`. Na varredura das 208 cenas de interior com `prop_model`, as cenas com modelo faltando no preload caem de 93 para 0. Nada foi medido no console.

## v18 (overworld mantido vivo e oculto dentro de interiores)

Base v17b. `tools/apply_v18.py`, `tools/rebuild_v18_tree.sh`, `tools/build_v18_pck.sh`; desenho, medidas e casos em `docs/OPT-V18.md`. Só o `.pck` muda (`dist/v18-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 694 668 bytes, sha256 `6206c14f5212087ac99699f3bf106dbcbc338bca518ca1be01a924eaf0da96c9`); o `.nro` é o da v9.

- `cut_keep_overworld` (ligado por padrão no Switch): ao entrar num interior, o overworld sai da árvore pausado e oculto, sem ser liberado, e volta inteiro ao sair para a overworld. Desligar com `--no-cut=cut_keep_overworld` ou `data/no_cut_keep_overworld`.
- O overworld guardado é liberado ao ir para outra cena que não seja interior, em `go_to_at` para a overworld e quando as flags do jogo mudaram no interior.
- Ajustes para a saída da árvore: sinais dos autoloads desconectados e reconectados, coberturas de gramado e pet preso preservados, `Props.faders_near` só com nós na árvore.
- `DbgV6.VERSION` = v18; linhas `[DBG8] keep_overworld`.
- Mac, binário de release: saída do Centro de Viridian 1 804–3 593 → 1 201–1 217 ms e entrada 1 187–1 284 → 743–759 ms nas voltas aquecidas. Memória no Centro (editor): estática 288,8 → 470,6 MB. Nada foi medido no console.

## v18b (quadro de 14,8 s na primeira saída de um interior)

Base v18. `tools/apply_v18b.py`, `tools/rebuild_v18b_tree.sh`, `tools/build_v18b_pck.sh`; causa, medidas e o que falta verificar em `docs/OPT-V18B.md`. Só o `.pck` muda (`dist/v18b-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 700 556 bytes, sha256 `f30d175243970705d9a1a18d657f8997b8cddf4b1fce1af17cc59d138e9c30f1`); o `.nro` é o da v9.

- Causa provável: na saída do interior, os shaders usados só por ele morrem no `free()`. No Godot, liberar um shader espera as compilações de pipeline dele que ainda estão na fila (`PipelineHashMapRD::clear_pipelines`). No console, a 1ª visita ao Centro de Viridian teve 10 compilações pedidas depois da cena aparecer, e a 1ª saída levou `free_ms=13540.7`; a 2ª, `67.2`. A espera em si não foi medida no console.
- `cut_keep_room_mats` (ligado por padrão no Switch): antes de liberar um interior, guarda os materiais dele (superfícies, overrides, partículas, `CanvasItem.material` e `next_pass`), no máximo 4 interiores. Os shaders não morrem, a saída não espera compilação e a volta não recompila. Desligar com `--no-cut=cut_keep_room_mats` ou `data/no_cut_keep_room_mats`.
- Logs: `[DBG8] free_pipelines desde_chegada` em toda descarga de interior; `dbg8_free` (opt-in, `--cut=dbg8_free` ou `data/dbg8_free`) liga a descarga instrumentada, com recursos mortos por tipo e partes lentas.
- `DbgV6.VERSION` = v18b.
- Mac, binário de release com os cortes do Switch: a 2ª visita ao Centro passa de `surface+2 draw+1 spec+2` para 0 compilações, e a casa de Pallet de `surface+2 draw+1 spec+1` em toda visita para 0 a partir da 2ª. Voltas, interior para interior, derrota e salvar/continuar sem `SCRIPT ERROR`. Memória extra (editor): cerca de 1 a 2,4 MB de estática, vídeo sem aumento. Nada foi medido no console.

## v19 (port e otimizações levados para o jogo 0.9.0)

Base: `.pck` do jogo 0.9.0 recuperado com o GDRE v2.7.4, mais a cadeia v1..v18b. `tools/rebuild_v19_tree.sh`, `tools/build_v19_pck.sh`, `tools/apply_v19_base.py`, `tools/adapt_v19.py`, `tools/apply_<passo>_v19.py` e `tools/apply_v19.py`. Comparação 0.6.2/0.9.0, tabela de patches, medidas e o que falta verificar em `docs/OPT-V19.md`. Só o `.pck` muda (`dist/v19-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 766 185 536 bytes, sha256 `ff69409ccc05cc8ceb818f47385bf947f4f7132d82162350ec60ff1d9e28a350`). O `.nro` é o da v9; o de `dist/debug-nro3` também lê esse formato (motor 4.7.2).

- Cadeia: 18 passos aplicados sem mudança, 5 adaptados (v61: 18 cargas envolvidas em vez de 17; v9 e v12: números `_p8_*` renumerados; v15b: `.import` `keep` criado para as 35 máscaras que a 0.9.0 traz sem `.import`; v16: `_fl_target` segue o novo `_fade_target`), 0 descartados. Cortes, padrões, controles, glifos e stubs iguais aos da v18b.
- `save_transfer_flow` (IMPORT / EXPORT, novo na 0.9.0): no Switch mostra uma mensagem e volta ao menu, porque depende de diálogo nativo de arquivos e da pasta Downloads.
- `DbgV6.VERSION` = v19.
- Mac, binário de release 4.7.1 da 0.9.0 com os cortes do Switch: voltas ao Centro de Viridian e à casa de Pallet, derrota, salvar/continuar, três áreas novas, batalha selvagem e o save da rota 0.6.2a continuado, sem `SCRIPT ERROR`. Tempos dentro de cerca de 10 % da v18b. Nada foi medido no console.

## v20 (FPS do mapa e quadros longos da abertura no jogo 0.9.0)

Base: árvore v19 mais `tools/apply_v20.py`. `tools/rebuild_v20_tree.sh` e `tools/build_v20_pck.sh`. Diagnóstico da rodada v19 no console, medidas e o que falta verificar em `docs/OPT-V20.md`. Só o `.pck` muda (`dist/v20-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 766 190 648 bytes, sha256 `113947c9c44580b8282feeda09ea2d534e4c6777d7cc3083f28fff6bb19790b9`). O `.nro` é o da v9.

- Os dois quadros de cerca de 10 s da primeira partida da v19 são compilação de shader no zoo do prewarm (`rock_top`, novo, e `prop_stylize`, alterado), com o cache de shaders ainda da 0.6.2. A segunda partida deve voltar ao tempo de antes; a v20 não muda shaders.
- O custo por criatura é o mesmo da v18. A média maior da v19 vem de mais tempo no mapa na rodada.
- `gdscript/always_track_call_stacks=true` da 0.9.0 está gravado com a chave errada e o motor lê `false`. Nada a mudar.
- `cut_cm_once0`: o segundo tick de física do mesmo quadro de render também pula as criaturas de tier 0.
- `cut_log_lazy`: as linhas de entrada de controle vão para o log do SD sem `flush` próprio.
- `cut_wild_mark_tex`: a textura do balão das criaturas selvagens é lida do `.pck` uma vez por efeito.
- `[DBG9]` (chave `dbg9`): quadros de mais de 400 ms com pipelines compilados, resumo a cada 30 s, shaders lentos do zoo e estado do cache.
- Todos desligam com `--no-cut=<chave>` ou `data/no_<chave>`. `DbgV6.VERSION` = v20.

## `.nro` de release e linha `[SWCLK]`

Base: a mesma árvore do `debug-nro3` (bavvtm, Godot 4.7.2-stable, mesmo overlay com rede, `--perf-log` e `args.txt`). Detalhes em `docs/RELEASE-NRO.md`.

- `template_release` (`-O3`, sem `DEBUG_ENABLED`, sem remote debug nem profiler) em `dist/release-nro/`, e `debug-nro4` (o `debug-nro3` com a linha nova) para comparação.
- `[SWCLK]`, nos dois templates: clocks de CPU, GPU e memória, modo dock ou portátil e `perf_mode`, no boot, a cada 10 s e na saída.
- No console, jogo 0.9.0 com o `.pck` v20: mapa cerca de 21 fps (46 ms) no release contra cerca de 13 fps (76 ms) no debug; boot da segunda partida 30,8 s contra 37,8 s; interior no release com entrada de 1,6 a 2,7 s e saída de 1,75 a 2,0 s. Os quadros de 10 s da v19 no prewarm não se repetem na segunda partida.
- Pendente: CPU a 1785 MHz pelo sys-clk (o clock ainda não foi aplicado), quadros da entrada em batalha, NSP independente, glifos dos botões do Switch e licença.

