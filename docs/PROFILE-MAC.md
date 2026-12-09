# Profile no Mac da cena Overworld (Pallet Town)

Objetivo: achar o que na cena `overworld.tscn` é caro ou suspeito de travar a GPU do Switch (NVK/GM20B), onde a v3-diag caiu com `VK_ERROR_DEVICE_LOST` cerca de 36 s depois de montar a cena (último tick: fps=1, nodes=2423, tex 140 MB, vram 217 MB, draws=39).

## 0. Aviso: o que estes números provam e não provam

Os números abaixo vêm de uma Apple M4 (tile-based, Metal/MoltenVK). Eles **não provam** nada sobre o hang do NVK no GM20B. Servem para duas coisas: ver onde a cena gasta GPU de forma relativa, e listar construções de shader/render que um driver imaturo pode tratar mal. Um item barato no Mac pode ser o que trava o Switch, e um item caro no Mac pode ser inofensivo lá.

## 1. Método

- Projeto: `work/port-prof` (clone de `work/port-v3` + autoload `MacProf`, script em `tools/mac_prof.gd`). `port-v3` não foi alterado. Nenhum `.pck` novo, nenhum build do template, sem SD, sem commit.
- Dados do usuário isolados: `HOME=/tmp/pba-prof-home`, `settings.cfg` com `quality=0` e `resolution=1` (os saves do dono não foram tocados).
- Cena: `Transitions.go_to("res://scenes/world/overworld.tscn", "start")`, 240 frames de espera, janela 1280×720, MSAA 0, scale3d 1.0.
- Medição: `RenderingServer.viewport_get_measured_render_time_cpu/gpu` somado no viewport raiz e no SubViewport do minimapa, média de 90 frames após 25 de aquecimento.
- Bisseção: para cada grupo, baseline antes, grupo desligado, baseline depois (ABA). Ganho = média dos dois baselines menos o grupo. 3 rodadas por grupo. Isso cancela a deriva de clock da GPU (o baseline sozinho variou de 6,3 a 4,4 ms na rodada sem pareamento, por isso essa rodada foi descartada).
- Configurações rodadas:
  - Mobile + Metal: `gpu=0.00` em tudo (o Metal não entrega timestamps por esse caminho). Só contagens de draws/prims serviram.
  - Forward+ + Vulkan (MoltenVK), o mesmo renderer do Switch: tempo de GPU válido. **Todos os tempos abaixo vêm daqui.**
- Logs: `/tmp/pba-scratch/prof-mobile.log`, `prof-fplus-vk.log` (não pareado, descartado), `prof-fplus-aba.log` (usado).

## 2. [FATO] Inventário da cena (quality 0)

| Item | Valor |
|---|---|
| Nós | 12 161 (12 171 com autoloads); MeshInstance3D 3 023, MultiMeshInstance3D 1 771, StaticBody3D 1 680, CollisionShape3D 2 679, Sprite3D 133, Label3D 120, CanvasLayer 113 |
| Triângulos de malha (estimado) | ~160 000 |
| MultiMesh | 1 771 nós, 52 096 instâncias |
| Luzes | 1 DirectionalLight3D (Sun, sombra desligada em quality 0), 23 OmniLight3D sem sombra (range 4,8) |
| ReflectionProbe / VoxelGI / LightmapGI | 0 |
| GPUParticles3D | 6 (Drops 300, Splashes 60, Fireflies 140 e três de 10; só os três de 10 estavam emitindo) |
| SubViewports | 1: minimapa 256×256, `update_mode=4` (sempre), mundo próprio. **Não existe SubViewport de espelho de água.** O "reflexo" é uma malha com `water_reflection.gdshader` (6 superfícies) lendo `hint_depth_texture` |
| Environment | sky procedural (bg=2, ambiente do sky), fog ligado, SSAO/SSIL/SSR/glow/volumetric fog desligados, tonemap 2 |
| SSR dinâmico | `water_reflections.gd:73` só liga SSR se `Settings.is_high()` e Forward+. Com quality 0 aplicado (provado no console), fica desligado |
| Draws/frame no Mac (Forward+) | ~315 a 340, ~38 000 a 44 000 primitivos, ~730 objetos. Na tela do Switch o último tick registrou draws=39 |

Shaders por número de superfícies: `hgss_foliage` 1 941, `prop_stylize` 575, `rock_foam` 180, `tree_card_transparent` 114, `pallet_lamp` 23, `cliff_earth` 10, `ground` 9, `paving` 9, `water_reflection` 6, `path_organic` 3, `water` 3, `garden_water` 2, `cloud_shadow` 1. Nenhum shader usa compute; os custom são spatial/canvas.

Construções de shader a destacar (leitura de código, não medição):
- `water.gdshader`: laços `for` de 128 e de 32 iterações por fragmento sobre arrays uniform, mais `discard`.
- `water_reflection.gdshader`: `hint_depth_texture`, `depth_test_disabled`, vários `discard`, laço `bridge_count` (dinâmico).
- `path_organic.gdshader`: três laços de 8, `discard`.
- `ground.gdshader`: laço 3×3 de vizinhança por fragmento (plano de 1600×1600).
- `post_fx`: shader de canvas em tela cheia lendo a screen texture.

## 3. [FATO] Bisseção de GPU no Mac (Forward+, M4, quality 0, 1280×720)

GPU total no baseline: ~4,3 a 4,9 ms por frame. "Ganho" = ms de GPU a menos quando o grupo é desligado (positivo = o grupo custa isso). Faixa = mínimo e máximo das 3 rodadas.

| Grupo desligado | Ganho GPU (ms) | Faixa | Draws a menos |
|---|---|---|---|
| Toda a geometria 3D | +1,70 | +1,67 a +1,72 | ~248 |
| scale3d 0,5 (um quarto dos pixels) | +1,31 | +1,21 a +1,42 | 0 |
| MultiMesh (todos) | +0,48 | +0,44 a +0,52 | ~116 |
| path_organic | +0,38 | +0,08 a +0,84 | ~0 |
| ground (plano 1600²) | +0,34 | +0,28 a +0,43 | 0 |
| Camadas de canvas (HUD + PostFX) | +0,31 | +0,28 a +0,36 | ~52 |
| sky sem radiance (sky vira cor) | +0,25 | +0,20 a +0,31 | 0 |
| cloud_shadow | +0,20 | +0,19 a +0,23 | 0 |
| Partículas | +0,05 | -0,07 a +0,22 | 0 |
| water.gdshader (3 superfícies) | -0,02 | -0,08 a +0,04 | 0 |
| water_reflection (6 superfícies) | -0,04 | -0,05 a -0,03 | 0 |
| Sombras (Sun) | +0,06 | -0,01 a +0,13 | 0 |
| Efeitos do Environment | +0,04 | -0,08 a +0,11 | 0 |

Leitura:
- [FATO] A cena é barata na Apple M4: ~4,7 ms de GPU a 720p. Nenhum grupo isolado domina; a geometria 3D como um todo é ~36 %.
- [FATO] Reduzir os pixels em 4× tira só ~1,3 ms. Boa parte do custo é por vértice/draw, não por pixel.
- [FATO] Água (`water`, `water_reflection`) mede ~0 ms **nesta câmera**. O ponto de partida ("start") pode não ter água em quadro, então isso não mede o custo da água quando visível. Limitação: não bisseccionei com a câmera diante da água.
- [FATO] Sombras e efeitos do Environment medem ~0 porque o quality 0 já os desligou antes da medição. Não há ganho a tirar deles na configuração testada no console.
- O custo do canvas (+0,31 ms) inclui PostFX em tela cheia; o do sky (+0,25 ms) é pequeno no Mac.

## 4. Suspeitos para o hang do NVK (ordenados por chance de travar um driver imaturo)

Esta tabela mistura custo medido (Mac) e hipótese (Switch). A coluna "chance" é **HIPÓTESE** baseada em leitura de código e no padrão do log (poucos draws, frames extremamente lentos, depois device lost); nada aqui foi testado no console.

| # | Suspeito | Custo no Mac | Chance de travar NVK [HIPÓTESE] | Por quê |
|---|---|---|---|---|
| 1 | `water.gdshader`: laços de 128 e 32 iterações por fragmento sobre arrays uniform + `discard` | ~0 ms (fora de quadro) | Alta | Laço longo e dinâmico por pixel numa GM20B com driver novo pode estourar o tempo do job e gerar timeout/device lost. O desenho da água acontece tarde na montagem do mundo, perto do momento do crash |
| 2 | `water_reflection.gdshader`: depth texture + `depth_test_disabled` + laço dinâmico `bridge_count` + discards, 6 superfícies | ~0 ms | Alta | Lê a depth do mesmo passe em que desenha; combinação de leitura de depth com teste desligado é um caminho pouco exercitado |
| 3 | Sky procedural: radiance/ambient do sky (compute em Forward+; no Mac o custo é +0,25 ms) | +0,25 ms | Média a alta | No Switch o renderer é Forward+. O sky radiance roda como passe de compute na primeira vez e a cada mudança. Compute em NVK/GM20B é o caminho menos maduro; coincide com um frame travado logo após o mundo montar |
| 4 | `post_fx` (canvas em tela cheia lendo screen texture) | +0,31 ms (com HUD) | Média | Cópia da tela e leitura no mesmo frame; já exercitado por muitos jogos, mas junto com os itens 1 a 3 aumenta a pressão |
| 5 | 52 096 instâncias MultiMesh em 1 771 nós + `hgss_foliage` em 1 941 superfícies (`cull_disabled`, overdraw) | +0,48 ms | Média | Muitos buffers e muitos descritores; no Switch a contagem de draws foi baixa (39), então o problema não parece ser quantidade de draws |
| 6 | Plano de chão 1600×1600 com laço 3×3 por fragmento (`ground.gdshader`) | +0,34 ms | Baixa a média | Preenche a tela inteira; laço fixo e pequeno |
| 7 | `path_organic.gdshader` (3 laços de 8, discard) | +0,38 ms (varia 0,08 a 0,84) | Baixa a média | Laços fixos e curtos |
| 8 | Minimapa: SubViewport 256×256 com mundo próprio, `update_mode=4` | não isolado | Baixa a média | Segundo render de mundo no mesmo frame; custo pequeno, mas dobra a pressão por render |
| 9 | Sombras do Sun | ~0 (já desligada) | Baixa | Desligada em quality 0 |
| 10 | Memória (140 MB tex, 217 MB vram) | n/a | Baixa | Pequena; não sustenta esgotamento de memória |

Já excluído pela evidência anterior (não repetir): quality não aplicado (o cfg foi lido e aplicado no console), SSR/SSAO/glow (desligados em quality 0), esgotamento de memória.

## 5. Experimento mínimo recomendado para o console

Um único teste de bisseção de um grau de liberdade por vez, com a v3-diag existente (que já registra tick a cada 5 s com flush). Duas opções, da mais barata para a mais cara:

1. **Sem gerar `.pck` novo, usando só o que a v3-diag já tem:**
   - Rodar o teste B já documentado em `docs/DEBUG-DEVICE-LOST.md` (arquivo `no_prewarm` na pasta `data/`). Isso separa "o prewarm segura shaders e cenas na memória" de "a cena em si trava".
   - Se não houver mudança, passar `--rendering-method mobile` via `args.txt` (o Switch usa Forward+; no mobile o sky radiance é raster, não compute). Se o hang some no mobile, o suspeito 3 (compute do sky/radiance) sobe para quase certo. Esta é a mudança de maior valor e não exige `.pck` novo, só um arquivo `args.txt` no SD pelo dono. [HIPÓTESE a confirmar] Não verifiquei que o template Switch aceita `--rendering-method mobile` via `args.txt` nem que o sky radiance é raster no mobile; se o template recusar, o log do `logs.txt` mostrará o erro.
2. **Se for preciso um `.pck` v4-diag (precisa de autorização do dono, não gerado agora):** adicionar uma flag em arquivo (`data/no_water`, `data/no_sky_radiance`, `data/no_postfx`) lida por um autoload, que esconde as superfícies de `water.gdshader`/`water_reflection.gdshader`, troca o sky por cor sólida, ou desliga a camada `PostFX`. Rodar um teste por flag, em ordem 1 → 2 → 3 → 4 da tabela acima, cada um com o log `dbg_v3.log` ligado. O primeiro que elimina o device lost identifica o culpado; se nenhum eliminar, o hang está em outro lugar (por exemplo, no minimapa ou no volume de MultiMesh).

Critério de leitura em qualquer teste: um device lost antes de ~60 s depois do `scene enter name=Overworld` continua sendo o mesmo bug; um tick com fps maior que 1 após 60 s indica que o item desligado era o gatilho.

## 6. O que ficou de fora

- Medida de GPU com a câmera diante da água, do minimapa isolado e de cada cascata/shader individual de `hgss_foliage`.
- Qualquer número do NVK. Os tempos do Mac não se transferem.
- Mobile + Metal não entrega tempo de GPU; usar Forward+ via Vulkan para comparar.
