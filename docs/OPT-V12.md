# OPT-V12: simulação de criaturas, céu/GPU e loading

Base: v11. Gerado por `tools/apply_v12.py` (`tools/rebuild_v12_tree.sh`, `tools/build_v12_pck.sh`). Árvore: `work/port-v12-mobile`.
Saída: `dist/v12-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck` (594 638 288 bytes, sha256 `5e4fec36477326140f713e73529e3974a88593307f026879d85933cff38e02e1`). O `.nro` é o da v9/v10/v11, sem alteração.
Os cortes valem só no Switch (`Settings.cut`). Cada um se desliga com um arquivo vazio `data/no_<chave>` no SD; `data/cut_all_off` desliga todos. Cortes opt-in (aparência) ficam desligados e ligam com `data/<chave>`.

## Diagnóstico (profiler v11 no console: `work/profiler-20261208-222309`, comparado à v10 `work/profiler-20261208-174033`)

- **Criaturas.**
  - [FATO] O `creature_manager` roda a 30 Hz e, com quadros de ~90 ms, o motor executa 2 ticks de física por quadro (`max_physics_steps_per_frame=2`). Cada tick percorre `_all` e simula criaturas de tier ≥ 1 quando o `_next` vence.
  - [FATO] O custo por simulação é difuso (`Creature.sim`, `_physics_body` ~0,4–0,55 ms próprio, `_pmd_tick`, `_animate`, consultas de água); não há um único ponto caro.
  - [FATO] A v11 só *adia* passos (orçamento de 5 ms), não reduz taxa nem contagem. No catch-up (2 ticks/quadro) as criaturas de tier ≥ 1 podem simular nos dois ticks do mesmo quadro de render.
  - [HIPÓTESE] Reduzir a taxa dos tiers distantes e evitar o segundo tick do quadro corta o custo proporcionalmente. Não medido no console.
- **Céu / GPU.**
  - [FATO] No perfil, "Setup Sky" aparece com ~21 ms de GPU em rajadas de 8 quadros e contínuo por 110–165 s. "Render Opaque/Transparent" acompanha o custo de cena.
  - [FONTE] docs.godotengine.org, classe `Sky` (via context7): com `PROCESS_MODE_AUTOMATIC`, um shader de céu que usa `LIGHT_*` usa modo incremental, e o radiance é recomputado em `roughness_layers` quadros após uma mudança.
  - [FATO] `TimeOfDay._write` (`time_of_day.gd:338`) regravava `sky_top_color` e `sky_horizon_color` do `ProceduralSkyMaterial` a cada quadro durante as transições (`ZONE_BLEND_SECS` 5 s, `blend_secs` 25 s) e a cada `tod.refresh()` do clima (`weather.gd` `_apply_look`, inclusive o decaimento de `flash_level` quadro a quadro). Cada escrita invalida o radiance.
  - [HIPÓTESE] Esse é o gerador dominante do Setup Sky. O Mac deu números contraditórios e ruidosos (5,7–11,9 ms) e não serve de prova.
- **Loading.**
  - [FATO] `PkLoading._draw` (`pk_loading.gd`) custava ~8 ms/quadro: `_p8_process_240` chamava `queue_redraw()` todo quadro e o `_draw` refazia `UiDraw.glass` (um `StyleBoxFlat` novo por chamada), a bola `UiDraw.item_icon` (~12 chamadas de desenho), o texto e a barra.
  - [FONTE] Girar um nó reaproveita os comandos de desenho em cache (comportamento do canvas do Godot); redesenhar o pai invalida tudo.
  - [FATO] `party_orbs.gd:265 _draw` custa 4,2 ms/quadro. Fora do escopo desta versão (ver "Não feito").
- **Prewarm do boot.** [FATO] É custo real de compilação (`prewarm.gd` `_warm_shader_zoo`, `vfx.gd warm_all_moves`). Diluir mudaria o primeiro uso de golpes; sem corte nesta versão.
- **`cut_dbg_lite` contornado?** [FATO] Não. O log da v11 mostra `cut_dbg_lite=true` e o perfil não tem ErrLog. `dbg_v6.tload` é um carregador real (mede o carregamento), não a telemetria; `input_log.gd` ativa no Switch por conta própria, independente de `lite`, e é leve.

## O que muda

| Item | Chave | Arquivo (linhas na v12) | Efeito | Risco |
|---|---|---|---|---|
| Um passo por quadro | `cut_cm_once` | `creature_manager.gd` 136, 139–141, 193 | No segundo tick de física do mesmo quadro de render (`Engine.get_process_frames()` igual), criaturas de tier ≥ 1 só acumulam delta no `_accum`. Tier 0 não muda. Sem efeito quando o quadro tem 1 tick. | Baixo. Movimento distante atrasa até 1 quadro; o delta é preservado (limitado por `MAX_STEP`). |
| LOD de simulação | `cut_cm_lod` | `creature_manager.gd` 137–138, 217 | Com FPS < 20, criaturas de tier ≥ 2 (≥ 34 m) usam o dobro do intervalo. Reavaliado a cada 120 ticks. | Baixo. Só longe do jogador. Captura, batalha e criaturas próximas não mudam. |
| Spawn por quadro | `cut_spawn_once` | `spawn_zone.gd` 106 | Depois do preenchimento inicial, no máximo um passo por quadro de render; o delta acumulado entra no passo seguinte. | Baixo. Respawn pode atrasar 1 quadro. |
| Céu lento | `cut_sky_slow` | `time_of_day.gd` 338, 456–495, 181 | Cor do céu só é gravada a cada 250 ms, nunca se mudou < 0,002, e na hora se o salto passar de 0,06 por canal. A última escrita pendente chega pelo `_process`. | Baixo. Transições de 25 s ficam em degraus de 250 ms; o final sempre chega. |
| Loading em cache | `cut_loading_cache` | `pk_loading.gd` 36–45, 112, 117–119 | A bola é um `Control` filho; o giro é `rotation` do nó. O pai só redesenha em `begin()`/`stage()`/mudança de tema. Visual igual. | Baixo. Se a bola aparecer fora de lugar, `data/no_cut_loading_cache`. |
| Radiance 64 (opt-in) | `cut_sky_rad` (desligado) | `time_of_day.gd` 206 | `radiance_size` do céu passa a 64. Reflexo/ambiente ficam um pouco mais grosseiros. | Muda aparência levemente. |
| Render menor (opt-in) | `cut_res540` (desligado) | `settings.gd` 196 | Escala 3D = mín(0,6; 540/altura). Menos pixels, imagem mais suave. | Muda aparência. |
| Versão e log | (interno) | `dbg_v6.gd` (`VERSION` = v12), `settings.gd` `_log_cuts` | O log `[DBG6] cuts` mostra as chaves novas. | Nenhum. |

Como desligar: `data/no_cut_cm_once`, `data/no_cut_cm_lod`, `data/no_cut_spawn_once`, `data/no_cut_sky_slow`, `data/no_cut_loading_cache`. Como ligar os opt-in: arquivo vazio `data/cut_sky_rad`, `data/cut_res540`.

## Não feito, e por quê

- Céu estático ou menos passes transparentes: muda a aparência e não há medição que justifique; só os opt-in acima.
- `PartyOrbs._draw` (4,2 ms/quadro): mesmo padrão do loading, mas é HUD de uso contínuo; fica para a v13 depois de medir `cut_loading_cache`.
- Diluir o prewarm do boot: troca o custo do boot por engasgo no primeiro golpe.
- Nenhum corte altera captura, batalha ou criaturas do tier 0.

## Validação no Mac (direção apenas)

- [FATO] `godot --headless --quit-after 300` na árvore v12: 0 `SCRIPT ERROR`/`Parse Error`; só os erros de vazamento ao sair. Log `[DBG6] cuts` lista as chaves novas.
- [FATO] `PkLoading` com `cut_loading_cache` ligado, dentro do motor: bola criada, visível após 0,25 s, `rotation` avança (9,11 rad em 40 quadros), posição (16, 13) = centro (27, 24) − 11, sem erro.
- [FATO] `tools/check_pck_imports.py` no `.pck`: 10 495 imports, 1 sem resolver (`data/patrons.csv`, igual à v11). Exportação sem `ERROR`.
- [FATO] Harness de criaturas (`mac_cm`, `--sim-switch`) a 130 FPS: a diferença ligado/desligado está no ruído (a 30 Hz não há 2 ticks por quadro). A 11 FPS (`--fps=11`): `loop_ms_tick` 1,70 (desligado), 1,23 (`once`), 1,62 (tudo); `sims_tick` 4,7 / 5,3 / 4,5. Esse resultado é ruidoso (os ticks por quadro no Mac não reproduzem o console) e NÃO prova ganho.
- Os 401 `SCRIPT ERROR` de `party_orbs.gd:284` nas execuções do harness também aparecem no log da v11 (party sintética do harness); não vêm da v12.

## O que NÃO foi verificado no console

- Nenhum dos ganhos de ms (criaturas, Setup Sky, loading). Perfil novo no Switch é o teste.
- Se `cut_sky_slow` reduz de fato o Setup Sky (hipótese de causa) e se os degraus de 250 ms são perceptíveis no pôr do sol.
- Se o `Control` filho gira alinhado no Switch (renderer Mobile/NVK).
- Efeito de `cut_cm_once` e `cut_cm_lod` na contagem de simulações por tick com quadros de ~90 ms.
- `cut_sky_rad` e `cut_res540` (opt-in): aparência e ganho.
