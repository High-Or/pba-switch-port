# Diagnóstico: crash e falhas de textura no Switch (fase 5, 2026-12-01)

Fonte da evidência (somente leitura, copiada do SD do dono): `work/evidence-2026-12-01/logs.txt` (127 linhas, última em 768,749 s) e `crash.log` (relatório do Atmosphère). Nada foi testado por mim no console. Nenhum build novo foi gerado; `dist/` e o SD não foram alterados.

Legenda: **[FATO]** foi verificado em arquivo ou ferramenta nesta fase. **[HIPÓTESE]** é inferência com teste mínimo associado.

## 1. Resumo

| # | Achado | Estado |
|---|--------|--------|
| 1 | O crash é uma chamada a `PackedScene::instantiate()` com `this == nullptr`. | FATO (função e instrução); causa de nível de script: HIPÓTESE de alta confiança |
| 2 | 244 texturas têm `.import` só com `path.s3tc`. O `.pck` novo não contém o `.s3tc.ctex` de nenhuma delas. Sem variante, o caminho resolve vazio e dá "No loader found for resource: ". | FATO |
| 3 | Essas texturas derrubam os `.glb`/`.tres` que as usam, e a cascata faz o autoload `settings.gd` não compilar. | FATO (cadeia no log) |
| 4 | O crash vem de `Props._scene(path).instantiate()` quando `load()` devolve `null` por causa do item 2. | HIPÓTESE de alta confiança (ordem dos eventos no log; sem timestamp no relatório de crash) |
| 5 | O intervalo 0,98 → 35,85 s e o 0% de loading não têm causa provada. | HIPÓTESE (ver seção 5) |

## 2. Crash simbolizado

### 2.1 Identificação do binário [FATO]

- ELF: `/work/bav/build/godot/bin/godot.switch.template_release.arm64` (volume `pba-work`; a cópia `/work/bav/build/release` é o mesmo arquivo).
- Build-id do ELF: `1a52fb27f27764791a26c99d2955753def08ccfb` (`readelf -n`). O Module Id do `crash.log` é `1A52FB27F277…`. Os dois coincidem.
- ELF PIE ligado em vaddr 0. Os offsets `godot.switch.template_release + 0x…` do relatório valem direto como endereços do ELF, sem subtrair base.

### 2.2 Por que o `addr2line` não resolve [FATO]

O ELF do template é *stripped* (sem `.symtab`, sem `.debug_*`). `aarch64-none-elf-addr2line -f -C -e <elf> <addr>` devolveu `?? ??:0` para todos os 23 endereços da pilha. Os `.o` em `bin/obj/**/*.switch.template_release.arm64.o` têm símbolos. A simbolização foi feita assim:

1. Desmontei o ELF em volta do PC (`objdump -d --start-address=0x1e1e5b0 …`).
2. Busquei os bytes do prólogo da função em todos os 1971 `.o`. Houve um único acerto: `scene/resources/packed_scene.switch.template_release.arm64.o`.
3. Desmontei esse `.o` com `objdump -d -C` e localizei a função cujo `ldr x0, [x0, #352]` fica em +0x14 do início.

### 2.3 Frame 0: função, arquivo e linha [FATO]

| Campo | Valor |
|-------|-------|
| PC | `+0x1e1e634` |
| Início da função | `+0x1e1e620`; o PC está em +0x14 |
| Função | `PackedScene::instantiate(PackedScene::GenEditState) const` |
| Arquivo | `scene/resources/packed_scene.cpp:2507` (início da função) |
| Instrução | `ldr x0, [x0, #352]` com `x0 == 0` |
| Registradores | X0 = X1 = 0; endereço de falha 0x160 = 352 |

O prólogo é `stp x29,x30,[sp,#-64]!; mov x29,sp; stp x19,x20,[sp,#16]; cbnz w1 …; mov x20,x0; ldr x0,[x0,#352]`. O `cbnz w1` é o teste `p_edit_state != GEN_EDIT_STATE_DISABLED` (X1 = 0, então segue). O `ldr` lê o membro `state` (`Ref<SceneState>`, deslocamento 352) a partir de `this`:

```cpp
Node *PackedScene::instantiate(GenEditState p_edit_state) const {
    ...
    Node *s = state->instantiate((SceneState::GenEditState)p_edit_state);
```

Como `this` é nulo, a leitura do membro cai no endereço 0x160. O Atmosphère mostra isso como Data Abort em `Address: 0x160`.

Descartei as outras funções de `PackedScene` com `ldr x0,[x0,#352]` (`can_instantiate`, `get_state`, `pack`, `reset_state` e outras): só `instantiate` tem o prólogo e o deslocamento do PC.

### 2.4 Frame 1 (LR `+0x1e0796c`) [FATO parcial]

A instrução antes do LR é `blr x20` em `+0x1e07968`, uma chamada indireta por ponteiro de função. É o padrão de um `MethodBind` (`ptrcall`/`validated_call`) chamando um método nativo. O trecho ao redor do LR fica no código de chamada de método e não tem símbolo no ELF stripped. Os frames seguintes (`+0x5e67c0`, `+0x4d226c`, `+0x2dbb6b0`, …) não foram resolvidos individualmente. Não afirmo o nome deles.

### 2.5 O que se conclui e o que falta [FATO + HIPÓTESE]

- FATO: um método nativo foi chamado por `MethodBind` sobre um `PackedScene` nulo. O Godot não passou por nenhuma checagem de null antes do `instantiate`.
- HIPÓTESE (alta): o chamador é GDScript em `scripts/world/props.gd:385`, `_scene(model_path(...)).instantiate()`. `_scene()` (`props.gd:116-121`) faz `_scenes[path] = load(path)` e devolve `null` quando o `load` falha. Pela hipótese, no template *release* a chamada de método nativo sobre `null` segue direto para o `MethodBind` e o processo cai; em debug o GDScript costuma avisar "Cannot call method on a null value". Não li o código do VM nesta fase para confirmar essa diferença; o teste H-A cobre.
- Evidência de ordem: o último trecho do log (768,583 a 768,749 s) é o `load` falhando de `res://assets/models/pallet_kit/town_sign.glb`. O `town_sign` é colocado por `Props.place` (`scripts/world/sign_post.gd:52`) na `pallet_town.tscn`. O crash.log não tem timestamp, então a correlação é só por ordem. Isso não prova o alvo; o teste da seção 7 (H-A) prova.

## 3. Texturas sem loader

### 3.1 Mecanismo [FATO]

A mensagem é `No loader found for resource:  (expected type: CompressedTexture2D)` com o **caminho vazio** (`core/io/resource_loader.cpp:332`). O `ResourceFormatImporter` lê o `.import` e escolhe `path` ou `path.<variante>` entre as variantes que o dispositivo suporta (`s3tc`, `etc2`, `astc`). Sem chave aplicável, o caminho resolvido é vazio e nenhum loader aceita. As variantes vêm de `RenderingServer::has_os_feature`, que consulta `texture_is_format_supported_for_usage` do driver (`servers/rendering/renderer_rd/storage_rd/utilities.cpp:274-287`).

### 3.2 Os arquivos [FATO]

No projeto recuperado (`work/port`), contei os `.import` fora de `.godot/`:

- 10 496 `.import` no total.
- 245 sem a chave `path=`. Um é `data/patrons.csv.import` (importador CSV, sem textura). Os outros **244** têm somente `path.s3tc="res://.godot/imported/<nome>.s3tc.ctex"`, com `compress/mode=2` (VRAM). Nenhum `.import` do projeto tem `path.etc2` nem `path.astc`.
- Os 244 arquivos-fonte (`.png`/`.jpg`) existem em `work/port`, e os 244 `.s3tc.ctex` existem em `work/port/.godot/imported`.

Comparação entre os `.pck` (lista dos 244 contra o índice de cada um):

| Pacote | Entradas | Com `.import` | Com `.s3tc.ctex` | Com `.remap` |
|--------|----------|---------------|------------------|--------------|
| Original (`work/src/PokemonBattleAdvanced.pck`) | 23 572 | 244 | 244 | 0 |
| Novo (`dist/…/PokemonBattleAdvanced.pck`) | 23 256 | 244 | **0** | 0 |

A diferença de 316 entradas entre os pacotes inclui esses 244 `.s3tc.ctex`. Nota: uma contagem auxiliar de `.ctex` "não s3tc" deu 52 nos dois pacotes; vem de nomes-base repetidos em pastas diferentes e não foi usada como evidência.

Causa [FATO]: `export_presets.cfg` tem `texture_format/s3tc_bptc=false` e `etc2_astc=true`. O exportador só copia as variantes habilitadas. Para esses 244 a variante etc2/astc nunca foi gerada, porque o `.import` herdado do jogo original só conhecia `s3tc` (o original foi exportado para desktop). O resultado é um `.import` sem `.ctex` utilizável no pck novo.

### 3.3 Por que "~10" e não 244 [FATO + HIPÓTESE]

- FATO: o log lista 11 texturas distintas com falha (`pc_idr_pc01/02`, `pc_h_kage`, `server1_machin0_12`, `server1_machin01a`, `rock_face_03_{diff,rough,nor_gl,ao}_1k`, `town_sign_town_sign_0_optimized`). As 11 estão entre os 244.
- HIPÓTESE: as outras 233 ainda não foram carregadas até 768 s (carga sob demanda). As ~8,7 mil texturas que carregam têm `path=` simples.

### 3.4 Não é perda no GDRE [FATO]

Os 244 `.import` e os 244 `.s3tc.ctex` estão no projeto recuperado e no pck original. O pck novo perdeu só os `.ctex`, por causa da seleção de variantes do exportador. As três falhas do GDRE (3 recursos) não incluem esses arquivos; não verifiquei quais são as três além disso.

### 3.5 O que o Switch reporta [HIPÓTESE]

O `logs.txt` não imprime `OS.has_feature("s3tc"/"etc2"/"astc")`. A falha acontece **independente** do resultado: no pck novo não há `.ctex` nem para `s3tc`, nem para `etc2/astc`. O que falta saber é se o NVK/GM20B aceita BC (`s3tc`) ou ETC2/ASTC, para escolher o conserto (seção 6). Maxwell tem BC por hardware, o que torna `s3tc` provável. É um palpite e não substitui o teste H-B.

## 4. O que a cascata de scripts mostra [FATO]

Entre 57,7 e 69,4 s o log mostra:

1. Textura sem loader → o `.glb`/`.tres` que a referencia falha ("Can't load dependency", "Failed loading resource").
2. O `preload` desses recursos falha em `scripts/story/mewtwo_escape.gd:9-10` (`pc.glb`, `server1.glb`) e `scripts/interiors/prop_model.gd:14` (`cave_rock.tres`, que usa `rock_face_03_*`).
3. "Failed to compile depended scripts" se propaga por `story.gd`, `spike_route.gd`, `debug.gd`, `game_state.gd`, `game.gd`, `safari_game.gd`, `safari_fight.gd`, `battle.gd`, `vfx_beam.gd`, `vfx.gd`, `herd.gd`, `wild_nameplate.gd`, `creature.gd`, `combatant.gd` e chega a `settings.gd` (69,394 s).
4. `ERROR: Failed to load script "res://scripts/settings.gd" with error "Compilation failed"` (69,441 s).

`settings.gd` não tem `preload` próprio. Ele falha por depender de outros scripts, e o autoload `Settings` é o primeiro da lista em `project.godot`. Logo, o conserto das texturas deve consertar a compilação dele. Isso é inferência da cadeia do log; o teste H-C confirma.

## 5. Loading em 0% e o intervalo 0,98 → 35,85 s

### 5.1 Fato

- Linha de 0,976 s: Vulkan inicializado (`Forward+`, NVK GM20B). A próxima linha é `[35.851]` vazia. Não há log entre elas. O primeiro erro de textura é só em 57,739 s.
- Os autoloads rodam antes da cena principal. O primeiro erro de compilação aparece em 58 s; o autoload `Settings` falha em 69 s. Depois dele há linhas de analytics (78 s), `[save]` (633 s), `[transitions]` (678 s) e o erro do `town_sign` (768 s).
- `PkLoading` e `Prewarm` são usados pela cena de título (`front_end.gd`). Autoloads do Godot rodam antes da cena principal, então eles não podem aparecer antes do fim dos autoloads. Quando exatamente o `PkLoading` aparece não foi verificado nos logs (não há linha de Prewarm no `logs.txt`).

### 5.2 Hipóteses ranqueadas

- **H-1 (alta): o tempo de 0,98 s até ~70 s é a fase de autoloads, que carrega `.glb`/`.tres` e compila a cadeia de scripts.** Nessa fase não existe `PkLoading` na tela, então o "0%" é o logo/boot estático. As falhas de textura (item 2) acrescentam o custo de procurar e falhar em ~21 scripts. Teste: ver H-C e o cronômetro por autoload na seção 7.
- **H-2 (média): parte dos 35 s é compilação de pipelines Vulkan/shaders no primeiro uso.** O `[35.851]` vazio pode ser o fim dessa fase. Já estava no `docs/DEBUG-LOADING.md` (H1 e H2 daquele documento). Teste: cache de pipelines no segundo boot (rodar duas vezes e comparar `[sec.ms]` do mesmo ponto).
- **H-3 (baixa): leitura lenta do `.pck` (~350 MB de dados; o diretório do índice começa no offset 350 108 032) no SD.** Teste: medir tempo de leitura sequencial do SD com a mesma partição.

Não há prova de que o `settings.gd` "explica" o 0% sozinho. O que está provado é que ele falha durante uma fase longa do boot, e que essa falha é consequência das texturas.

## 6. Correção mínima proposta (não executada)

Uma das duas, em ordem de custo:

**C1 (menor, sem reimportar): habilitar as duas variantes no preset.** Em `work/port/export_presets.cfg`, mudar `texture_format/s3tc_bptc=false` para `true` e manter `etc2_astc=true`. O exportador passa a incluir os 244 `.s3tc.ctex` que já existem em `work/port/.godot/imported`. Só funciona se o NVK reportar `s3tc` (hipótese 3.5). Custo: o pck cresce pelo tamanho dos 244 `.ctex`. Reexportar o `.pck`.

**C2 (robusto, independente do driver): gerar variantes etc2/astc para os 244.** Apagar os 244 `.import` (ou só as chaves `path.s3tc`/`dest_files`) para forçar a reimportação com `textures/vram_compression/import_etc2_astc=true` (já ligado em `project.godot:75`) e rodar `godot --headless --import` no projeto. Depois reexportar. Depende de o NVK reportar `etc2` ou `astc` (PLAN.md, risco 1).

**C3 (defesa em profundidade, opcional):** em `props.gd`, checar `null` depois de `_scene(...)` e não guardar `null` no cache `_scenes`, para uma textura ausente deixar de derrubar o processo. Este é um remendo do sintoma e não substitui C1 ou C2.

## 7. Validação sem o console

Todos os testes abaixo usam o Godot do macOS (`/opt/homebrew/bin/godot`) sobre uma **cópia nova** do projeto; nenhum toca `dist/` nem o SD.

**H-A (crash por `instantiate` em `null`):** num projeto mínimo, `var s: PackedScene = load("res://nao_existe.glb"); s.instantiate()`. Esperado: erro "Cannot call method on a null value" no debug do macOS; no template release do Switch, o crash do item 2. Para provar o alvo certo no console sem build novo: reiniciar após aplicar C1 ou C2 e ver se o crash some e se `town_sign` carrega.

**H-B (que variantes o NVK reporta):** exigiria log no console (`OS.has_feature` para `s3tc`, `etc2`, `astc`). Não existe sem build novo. Alternativa sem console: aplicar C1 e C2 juntos (preset com as duas variantes habilitadas e `.import` com ambas as chaves) e ver o resultado, já que o engine escolhe a variante que o driver aceita.

**H-C (nenhum recurso falha ao carregar):** script de varredura para rodar `godot --headless --path <cópia> --script <varredura.gd>`. O script lista `ResourceLoader.list_directory` (ou percorre `DirAccess`) por todos os `.png`, `.jpg`, `.glb`, `.tres`, `.tscn`, `.res`, chama `ResourceLoader.load(path)` e imprime os caminhos com resultado `null`. Resultado esperado hoje: pelo menos os 11 do log (no macOS o `.import` com `path.s3tc` carrega normalmente, então a varredura precisa de `--import` com `import_etc2_astc` forçado ou de um `OS.has_feature` simulado via `--feature`/override). Critério de aceite: lista vazia após C1 ou C2.

**Teste mais barato e determinístico (sem Godot):** verificar no pck exportado que cada `.import` de textura tem ao menos um `.ctex` do mesmo nome-base:

```sh
python3 -I /tmp/pba-scratch/pckq.py <novo.pck> <lista_dos_244.txt>
```

Critério: `ctex_s3 + ctex_other >= 244` para C1 e `ctex_other >= 244` para C2. Hoje dá 0 e 52 (os 52 são colisão de nome, como explicado em 3.2). Para a verificação ser precisa, a próxima versão do script deve comparar o caminho completo do `.ctex` indicado em cada `.import`.

## 8. O que ficou verificado e o que não

| Verificado | Não verificado |
|-----------|----------------|
| ELF e build-id | Frames 2 em diante da pilha (sem símbolos) |
| Função do crash: `PackedScene::instantiate`, `this == nullptr` | Que o chamador seja `props.gd:385` (inferência por ordem no log) |
| 244 `.import` só com `path.s3tc`; 244 `.s3tc.ctex` no pck original e 0 no novo | Quais variantes de VRAM o NVK reporta |
| Cascata de falhas até `settings.gd` | O que consome os 35 s iniciais e se o 0% é só a fase de autoloads |
| As 11 texturas do log estão entre as 244 | As 233 restantes (ainda não carregadas no log) |
| | Qualquer teste em Switch real (nenhum foi feito) |

## 9. Atualização da fase 6 (correção aplicada na v2)

- **FATO (macOS):** a varredura de recursos sobre o `.pck` da v1 reproduz a cascata do console: 590 falhas em 19 494 carregamentos (244 texturas, 338 `.glb`, 1 `.tres`, 7 scripts), incluindo as 11 texturas do log, `town_sign.glb` e `cave_rock.tres`. No `.pck` da v1, 244 `.import` de textura não têm nenhum `path.*` (o exportador removeu a chave da variante ausente), o que explica o caminho vazio.
- **FATO (macOS):** `Props.place(..., "pallet_kit/town_sign", ...)` no `.pck` da v1 dá `Cannot call method 'instantiate' on a null value`. Isso confirma o caminho da hipótese 4 na camada de script (`props.gd`, `_scene()` devolve `null` e `place()` chama `instantiate()`). O Godot do macOS trata isso como erro de script; a queda do processo (Data Abort) continua só observada no template release do console.
- **Aplicado em `dist/v2`:** C1 e C2 juntos (preset com `s3tc_bptc` e `etc2_astc`, e as 244 texturas reimportadas com variantes `s3tc` e `etc2`) e C3 (modelo ausente vira objeto vazio com log do caminho). Resultado no macOS: 4 falhas na varredura, todas em scripts de laboratório que já falhavam. Detalhes em `docs/BUILD.md` (fase 6) e `docs/CHANGES.md` (v2).
- **Ainda hipótese, só o console confirma:** quais variantes o NVK reporta (o log da v2 imprime `[DBG] boot … s3tc=… etc2=… astc=… bptc=…`), o que consome o tempo de boot (linhas `[DBG] autoload loaded …`) e se o crash some.
