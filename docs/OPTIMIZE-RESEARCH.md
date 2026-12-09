# OPTIMIZE-RESEARCH: o que dá para otimizar no Pokémon Battle Advanced (Switch)

Fase de pesquisa. Sem build, sem escrita no SD, sem commit. Nada aqui foi testado em um Switch real por mim: os números do console vêm da evidência v4 que o dono coletou; os números do Mac vêm de medições minhas.

Marcas usadas em cada afirmação:

- **[FATO medido]**: número que eu medi no Mac ou li no log do console.
- **[FONTE externa]**: dado de página pública, com link na seção 6.
- **[HIPÓTESE]**: inferência minha. Precisa de teste no console.

Aviso: o Mac (Apple M4, Vulkan sobre MoltenVK) não prova o comportamento do Switch (GM20B, NVK, 4 núcleos A57). Os números do Mac servem para repartir o custo entre CPU e GPU e para ordenar causas, não para prever fps.

## 1. Resumo

1. O jogo no Overworld está limitado pela CPU e provavelmente também pela GPU. O Mac gasta 4,7 ms de GPU, mas isso não explica 3-10 fps no console. [HIPÓTESE, ver seção 2]
2. Na CPU, o custo dominante é GDScript em `_physics_process`, não o servidor de física. Rodando a 60 Hz com até 8 passos por frame, cada frame lento gera mais passos, o que piora o frame seguinte (espiral). [FATO medido no Mac; efeito no console é HIPÓTESE]
3. A alavanca mais barata é fixar física em 30 Hz com teto de 2 passos, que o jogo já implementa para "mobile" mas não ativa no Switch porque `OS.has_feature("mobile")` é falso. Dá para ligar por `args.txt` sem `.pck` novo. [FATO medido: código lido; ganho é HIPÓTESE]
4. O boot de 488 s é majoritariamente pipeline cache frio do renderer novo (Mobile). Boots anteriores em Forward+ levaram 125-159 s. Um segundo boot em v4 deve ser bem mais rápido, se o cache persistir. [FATO medido nos logs; persistência é HIPÓTESE, falta o log do 2º boot]

## 2. Pergunta A: por que 3-10 fps se a GPU do Mac gasta 4,7 ms?

### 2.1 Medições no Mac (CPU isolada)

Método: clone isolado do projeto (`work/port-cpu`) com um autoload só de medição (`tools/mac_cpu.gd`), renderer headless/dummy, `OS.low_processor_usage_mode_sleep_usec = 0` (o padrão de 6900 µs soma 6,9 ms por frame e mascarava tudo), cena carregada pelo `Transitions`, 20 frames de aquecimento e 60 de medição. Os monitores `TIME_PROCESS`/`TIME_PHYSICS_PROCESS` do Godot não foram confiáveis em headless, então usei tempo de parede, passos por frame e varredura de Hz de física.

| Medida (Mac, headless, Overworld, 11 786 nós) | Valor |
|---|---|
| Custo fixo por frame | ≈ 2,6 ms [FATO medido] |
| Custo por passo de física | ≈ 1,0 ms [FATO medido] |
| Origem do custo de física | scripts GDScript em `_physics_process`; desligar o servidor de física mudou pouco [FATO medido] |
| Interior (PalletTownInteriors, 803 nós) | ≈ 0,23 ms por frame, plano de 30 a 240 Hz [FATO medido] |

Os scripts que dominam o Overworld foram obtidos por desligamento ABA (desliga os nós de um script, mede, restaura, mede de novo). A lista ordenada por ganho está nos logs `cpu-headless2.log` e `cpu-split.log` em `/tmp/pba-scratch/` (fora do repositório). O ponto relevante é a conclusão: o custo está em GDScript por frame e por passo, não em renderização nem em colisão.

### 2.2 Medições no Mac (GPU)

Perfil por pares ABA com `tools/mac_prof.gd` (agora aceita `--scene=` e `--spawn=`). O Mac reportou `method=forward_plus` neste clone, então a parte de GPU abaixo é do Forward+ no M4, não do Mobile; vale como ordem de grandeza.

| Cena | GPU base (Mac) | Maior parcela |
|---|---|---|
| Overworld | ≈ 4,7 ms [FATO medido] | ver `docs/PROFILE-MAC.md` |
| Interior (quarto) | 3,9 ms [FATO medido] | todo o 3D 1,7 ms; sombras 1,1 ms; HUD/PostFX 0,6 ms; escala 3D 0,5 economiza 1,75 ms |

No interior, ocultar água, chão, MultiMesh e partículas não mexe na GPU (variação dentro do ruído de ±0,2 ms). Sombras de duas OmniLight3D custam 1,1 ms mesmo com qualidade 0 e valem mais que qualquer item de geometria nessa cena. [FATO medido]

### 2.3 Razão Switch/Mac

Estimativa de razão de CPU R ≈ 12 (A57 a 1,0-1,78 GHz contra M4). [HIPÓTESE; o intervalo de 10-15× é compatível com a diferença de IPC e clock, mas não achei fonte pública citável para esse número]

Modelo de tempo de frame no console: `frame ≈ R × (P + passos × S)`, com P ≈ 2,6 ms, S ≈ 1,0 ms.

- 60 Hz, até 8 passos: o modelo dá cerca de 9 fps; o log do console mostra 3-10 fps no Overworld. [HIPÓTESE, consistente com o observado]
- 30 Hz, teto 2: o modelo dá cerca de 20 fps. [HIPÓTESE]

A GPU do Switch, extrapolada dos 4,7 ms do Mac, ficaria em 25-50 ms por frame a 720p. [HIPÓTESE fraca: M4 e GM20B diferem em arquitetura, driver e largura de banda]. Conclusão: CPU e GPU provavelmente estão perto do limite ao mesmo tempo, e só experimento no console separa as duas.

### 2.4 Interior lento no console, barato no Mac

PalletTownInteriors custa 0,23 ms de CPU no Mac mas roda a 12-18 fps no console, com 806-838 nós e cerca de 80 draws. [FATO medido nos dois lados] Pela razão R, a CPU explicaria uns 3 ms; sobra um resíduo grande. Candidatos: preenchimento de fragmentos a 720p com luzes e sombras, custo do minimapa (SubViewport 256x256 sempre atualizado), PostFX em tela cheia, ou trabalho do driver NVK. [HIPÓTESE; o experimento 2 abaixo separa isso]

## 3. Pergunta B: boot, shader zoo e cache

### 3.1 O que os logs mostram

| Execução | Renderer | Zoo | Fim do prewarm |
|---|---|---|---|
| v2, v3 (várias) | Forward+ | 30-52 s | 125-159 s [FATO medido] |
| v4 | Mobile | 360 s (início 49 s, fim 409 s) | 488 s [FATO medido] |

O init antes do primeiro script levou 46,9 s no boot frio e 25,9 s no morno. [FATO medido] Isso indica que existe cache persistente (`data/vulkan`, 35 MB) e que ele funciona entre boots de um mesmo renderer. [HIPÓTESE: inferência dessa diferença; não vi um 2º boot em v4]

O zoo compila variantes com sombra mesmo em qualidade 0, porque o prewarm usa uma DirectionalLight3D com sombra ligada. [FATO medido: `scripts/front/prewarm.gd`]

### 3.2 Opções

| Opção | Ganho | Esforço | Risco | Precisa de `.pck`? |
|---|---|---|---|---|
| Fazer um 2º boot em v4 e medir | Mostra se 488 s é só cache frio | Muito baixo | Nenhum | Não |
| Manter `data/vulkan` entre versões do `.pck` e `.nro` | Evita o boot frio a cada build | Baixo | Cache pode ser invalidado por mudança de engine/driver (ficaria só frio de novo) | Não |
| Pular prewarm (`data/no_prewarm`) | Corta até 488 s no primeiro boot | Baixo | Engasgos de compilação durante o jogo | Não |
| Reduzir o zoo (sem variantes de sombra em qualidade 0) | Corta boa parte dos 360 s | Médio | Menos cobertura de shader, stutter pontual | Sim |
| Pré-gerar cache e distribuir | Boot frio some para quem baixa | Médio | Cache depende do driver exato; não distribuir arquivos do jogo, só o dono usa o próprio | Não |

Pergunta aberta para o dono: log de um segundo boot v4 (mesmo SD, sem apagar `data/vulkan`).

## 4. Pergunta C: o que outros ports fazem

Li READMEs públicos de `bavvtm/godot-platform-switch`, `calosguilherme/godot-switch-nro`, `mesa-switch` e do repositório do DemoxDev. Não consegui abrir `mmxregenesis_nx` nem issues individuais nesta passada, então eles ficam fora das conclusões. A busca web automática ficou indisponível; só raspei URLs conhecidas.

| Tema | O que achei | Marca |
|---|---|---|
| Renderer | O template usa Vulkan via mesa-switch (NVK) em GM20B | [FONTE: README do bavvtm e mesa-switch, seção 6] |
| Mobile vs Compatibility | Não encontrei medição pública comparando os dois no Switch | CORREÇÃO: Compatibility (GLES3) existe neste template [FATO: símbolos GLES3 no `.nro`; FONTE: README do bavvtm/godot-platform-switch diz que funciona de saída]. Rodar no console é [HIPÓTESE]; ver `docs/OPT-V6.md` (variante `v6-compat`) |
| `OS.has_feature("mobile")` | O template devolve `OS.get_name()=="Switch"`, então esse flag é falso | [FATO medido] |
| Resolução interna | Prática comum em portas de baixa potência: 540p no portátil, 720p no dock | [HIPÓTESE; sem fonte citável] |
| Overclock | CPU-Boost 1785 MHz é padrão de homebrew; confirmar se está ativo no seu launcher | [HIPÓTESE; verificar no console] |
| Threads | 3 núcleos disponíveis para apps; o 4º é do sistema | [FONTE: documentação libnx/homebrew, seção 6; confirmar valor exato] |
| ASTC vs BPTC | GM20B suporta BPTC e S3TC, não ASTC por hardware; ASTC seria descomprimido | [HIPÓTESE; confirmar no mesa-switch] |
| LOD, occlusion culling, MultiMesh | Godot 4 tem `visibility_range`, occlusion culling por occluders e escala 3D/FSR no Vulkan | [FONTE: documentação do Godot, seção 6] |

Resumo honesto: não encontrei no que li um projeto Switch com tabela de desempenho por renderer. A maior parte da ligação entre as práticas e este jogo é minha hipótese.

## 5. Pergunta D: alavancas e plano

### 5.1 Alavancas dentro do jogo

| Alavanca | Custo estimado | Risco visual | Por settings/args (sem `.pck`)? | Por `.pck` novo? |
|---|---|---|---|---|
| Física 30 Hz, teto 2 passos (`--physics-30 --mobile-physics-cap` em `args.txt`) | Maior ganho de CPU esperado (seção 2.3) | Colisão/movimento mais grosseiros; ver se o jogo interpola | Sim, se o `args.txt` repassar argumentos de usuário (não confirmado) | Sim: ligar por `OS.get_name()=="Switch"` |
| `resolution=0` com qualidade 0 (escala 0,75 ≈ 540p) | GPU: o Mac economizou 1,75 ms ao cortar a escala 3D a 0,5 | Imagem mais mole | Sim, `settings.cfg` | n/a |
| Pular prewarm (`data/no_prewarm`) | Boot | Stutter no jogo | Sim | n/a |
| Sombras das OmniLight3D em qualidade 0 | 1,1 ms no interior (Mac) | Perde sombra de lâmpadas | Não | Sim |
| Minimapa `update_mode` (hoje 20 Hz e atualização contínua) | Pode explicar parte do resíduo do interior | Mapa menos fluido ou parado | Não | Sim |
| Distância de renderização (`visibility_range_end` em props, mundo e vaga-lumes) | Menos draws e nós visíveis | Pop-in | Não | Sim |
| Densidade de foliage/props | Menos 3 023 MeshInstance3D e 1 771 MultiMesh | Visual mais vazio | Não | Sim |
| `water_reflections._process` | Custo por frame no Overworld | Sem reflexo | Não | Sim |
| Label3D (120) e Sprite3D (133) | Custo baixo por unidade, soma não medida | Perde rótulos | Não | Sim |
| Controles de toque no Switch, analytics, retries de gravação | Ruído no log ("rename failed", erros de conexão) | Nenhum | Não | Sim |
| Menos nós ativos (11 786 hoje; 2 423 era o antigo) | Reduz CPU e memória | Depende do corte | Não | Sim |

### 5.2 Tabela priorizada (ganho × esforço × risco)

| # | Item | Ganho esperado | Esforço | Risco | Marca |
|---|---|---|---|---|---|
| 1 | Física 30 Hz com teto 2 passos | Alto (CPU, ≈ 9 → 20 fps no modelo) | Baixo (`args.txt`) | Baixo-médio | Ganho [HIPÓTESE]; código [FATO] |
| 2 | 2º boot em v4, medir zoo e `data/vulkan` | Esclarece 488 s | Muito baixo | Nenhum | [HIPÓTESE] |
| 3 | `resolution=0`, qualidade 0 (540p) | Médio na GPU | Muito baixo (`settings.cfg`) | Baixo | [FATO: 1,75 ms no Mac a 0,5; Switch é HIPÓTESE] |
| 4 | Sombras e minimapa em Switch | Médio no interior | Médio (`.pck`) | Baixo | [FATO: 1,1 ms no Mac; resto HIPÓTESE] |
| 5 | Reduzir zoo e variantes de sombra | Alto no 1º boot | Médio (`.pck`) | Baixo | [FATO: zoo lê sombra] |
| 6 | Cortar custo GDScript por passo (scripts do topo) | Alto, contínuo | Alto (`.pck`) | Médio | [FATO: custo medido no Mac] |
| 7 | Visibility range, foliage, MultiMesh | Médio | Médio-alto | Médio | [HIPÓTESE] |

### 5.3 Três experimentos pequenos no console

Todos usam os campos que o `DbgTick` já registra (fps, draws, prims, nós, tex, vram) e pedem ao dono 2 minutos por rodada no Overworld e 2 no interior, sempre no mesmo ponto da cena.

**Experimento 1: física (sem `.pck` novo, se o `args.txt` aceitar).**

- Mudança: `args.txt` com `--physics-30 --mobile-physics-cap`, nada mais. Confirmar antes se os argumentos de usuário (depois de `--`) são repassados; o log deve mostrar "physics 30 Hz" na linha do `Settings`.
- Registrar: fps médio e mínimo, passos de física por frame, `Engine.physics_ticks_per_second`, `Engine.max_physics_steps_per_frame`.
- Leitura: se o fps subir de 3-10 para algo perto de 20, a espiral de física era o gargalo. Se não mudar, a CPU não é o limite principal.

**Experimento 2: resolução e cache (só `settings.cfg`, sem `.pck`).**

- Mudança: `resolution=0` com `quality=0` (escala 0,75). Fazer dois boots seguidos sem apagar `data/vulkan`.
- Registrar: tempo do zoo e do prewarm no 2º boot, tamanho de `data/vulkan`, fps e `vram` no Overworld e no interior.
- Leitura: fps do interior subindo com a escala indica gargalo de fragmento; zoo curto no 2º boot confirma cache persistente.

**Experimento 3: diagnóstico por `.pck` (precisa da autorização do dono, não gerado aqui).**

- Mudança: um `.pck` de diagnóstico com chaves em `settings.cfg` para desligar, uma por vez, `water_reflections`, atualização do minimapa, sombras das OmniLight3D e Label3D.
- Registrar: por chave, fps e `draws` no mesmo ponto; manter um boot de controle sem chave nenhuma.
- Leitura: ordena as alavancas 4 e 7 por ganho real, no hardware real.

## 6. Fontes

- bavvtm, godot-platform-switch (template Switch, devkitA64/libnx, Vulkan via mesa-switch): https://github.com/bavvtm/godot-platform-switch
- calosguilherme, godot-switch-nro: https://github.com/calosguilherme/godot-switch-nro
- mesa-switch (NVK em GM20B/Tegra X1): repositório citado pelo README do template acima; conferir o link exato lá
- DemoxDev (projeto Godot para Switch): README público do autor no GitHub
- Documentação do Godot (Mobile vs Forward+, `visibility_range`, occlusion culling, escala 3D/FSR): https://docs.godotengine.org/en/stable/

Os links de mesa-switch e DemoxDev e os dados de threads/ASTC ficam marcados como "conferir" porque eu não os revalidei nesta passada.

## 7. Arquivos e limites desta fase

- Escrito: este documento; `tools/mac_cpu.gd` (harness de CPU, só em cópia de trabalho); `tools/mac_prof.gd` (agora aceita `--scene=`/`--spawn=`).
- Não gerei `.pck` nem `.nro`, não escrevi no SD, não fiz commit nem push.
- Nenhum arquivo do jogo é distribuído; os logs ficam no projeto local.
