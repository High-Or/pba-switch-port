# OPT-V15B: caminho de terra e SDF de água de volta (máscaras exportadas cruas)

Base: v15. Gerado por `tools/apply_v15b.py` (`tools/rebuild_v15b_tree.sh`, `tools/build_v15b_pck.sh`). Árvore: `work/port-v15b-mobile`.
Saída: `dist/v15b-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 676 924 bytes, sha256 `e8651fdb8af57a39cd9ff1ac5eb00850edb43a066c3de1b42dbfe9880076b8dc`. O `.nro` é o da v9 a v15, sem alteração.
Status: corrigido e verificado no Mac. **Não verificado no console.**

## Sintoma

Nas rotas e cidades, o caminho de terra não aparece: só a grama. Os logs do console trazem `WARNING: world_builder: missing path mask res://data/masks/<zona>_path_0.png`, com backtrace em `world_builder.gd:1116 _paths` ← `:299 build` (`work/nxlink-debug-090720.log` na v14, `work/nxlink-debug-104650.log` na v15).

## Causa

- [FATO] `PathMask.decode` (`scripts/world/terrain/path_mask.gd:179-186`) lê a máscara como arquivo cru: `FileAccess.get_file_as_bytes(path)` e depois `Image.load_png_from_buffer`. Se não houver bytes, devolve `null`, e `world_builder._paths` emite o aviso e não cria o overlay do caminho. O SDF de água usa o mesmo carregador (`world_builder.gd:1492`, `PathMask.load_mask(data.water_sdf.path)`) e cai no mesmo defeito.
- [FATO] No `.pck` original (macOS, 0.6.2a), as 36 entradas de `data/masks/` (34 máscaras `*_path_N.png` e 2 `*_water_sdf.png`) estão como PNG cru, sem `.import` nem `.ctex`.
- [FATO] No projeto recuperado (`work/port`, a base de todas as versões), as 36 `.import` de `data/masks/` têm `importer="texture"`. No export, o Godot grava só o `.ctex` em `.godot/imported/` e o `.import`, e o PNG cru fica fora do pacote. O `.pck` v15 tem 0 PNGs crus em `data/masks/` (só `.import` e `.ctex`).
- [FONTE] Documentação do Godot, classe `FileAccess`: "some files are converted to engine-specific formats and their original source files might not be present in the exported PCK package. If using FileAccess, make sure the file is included in the export by changing its import mode to Keep File (exported as is)". Página `tutorials/assets_pipeline/import_process`: arquivos com o tipo Keep File "will be preserved as is during project export". Fontes: <https://docs.godotengine.org/en/stable/classes/class_fileaccess.html> e <https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/import_process.html>, consultadas em 2026-12-10.
- [FATO] Nenhum corte (`cut_*`) dos `apply_v*.py` toca nisso. O único ponto relacionado é `tools/apply_v6.py:222`, que rebaixou a mensagem de `push_error(... — run tools/gen_masks.gd)` para `push_warning`. Isso não causou o defeito, mas o deixou menos visível no log.
- [FATO] O problema existe desde o primeiro build do port: o primeiro log do console, `work/evidence-2026-12-01/logs.txt:116`, já traz `ERROR: world_builder: missing path mask res://data/masks/pallet_town_path_0.png — run tools/gen_masks.gd`. As árvores `work/port`, `work/port-v8-mobile` e `work/port-v15-mobile` têm o mesmo `importer="texture"` nas 36 máscaras.

## Correção

`tools/apply_v15b.py`:

1. Troca as 36 `data/masks/*.png.import` por `[remap]` / `importer="keep"` ("Keep File (exported as is)") e apaga os `.ctex`/`.md5` antigos dessas máscaras. O script falha se não houver exatamente 36, se algum importer não for `texture` ou se o `source_file` não bater.
2. `DbgV6.VERSION` = `v15b`.

Nenhum script de jogo muda. Não é um corte de execução: o que muda é o conteúdo do pacote, e um `--no-cut=` só poderia reproduzir o defeito. Por isso não há chave. Para voltar ao estado anterior, use o `.pck` da v15.

Outras diferenças entre o original e a v15 que apareceram na mesma comparação, fora do escopo daqui: `assets/audio/.slots.json` não entra no `.pck` do port ([HIPÓTESE] por começar com ponto; não investigado), e os dois `.gdextension` (Discord e WebRTC) ficam de fora de propósito (`docs/CHANGES.md`, itens a e b).

## Verificação (Mac, Godot 4.7.2, `HOME` temporário, só leitura dos `.pck`)

Evidência em `work/meas-v15b-paths/`.

| Verificação | Original | v15 | v15b |
|---|---|---|---|
| PNGs crus em `data/masks/` no `.pck` | 36 | 0 | 36, idênticos byte a byte ao original (sha256 por entrada) |
| Decode igual ao de `PathMask.decode` (`decode_probe.gd`, 36 arquivos) | 36 ok | 0 ok, 36 falhas | 36 ok |
| `--headless --main-pack <pck> res://scenes/world/overworld.tscn --quit-after 1800`: avisos `missing path mask` | 0 | 3 (pallet_town, pallet_woods, route_1) | 0 |
| Mesma execução: `SCRIPT ERROR` / `Parse Error` | 0 | 0 | 0 |
| Quadro 359 com `--write-movie` (960×540, 30 fps fixos), Pallet Town | caminho de terra | só grama | caminho de terra, igual ao original |

- [FATO] Nas três execuções, as zonas carregadas são as mesmas (`[zones] active: pallet_town (loaded: pallet_town, route_1, pallet_woods, route_21)`).
- [FATO] No `.pck` original, o laço de `_paths` (níveis → `load_mask` → `PathMask.overlay`) aplicado a todos os mapas gera 34 overlays com `ShaderMaterial` em 33 zonas com terra. Na v15 o mesmo teste não roda por `-s`, porque `path_mask.gd` do port usa o autoload `Settings` (mesmo limite de `docs/OPT-V11.md`). A prova da v15b é a execução real e a captura de quadro acima.
- Export: `work/out-v15b/export.log`, 0 linhas `ERROR`.

## Não verificado

- No console: que o caminho aparece nas rotas, que o aviso some do log do nxlink e que a água de `route_2` e `viridian_city` mostra a borda do SDF.
- Custo: o caminho volta a existir, então há 1 overlay a mais por nível de caminho em cada zona carregada (mais draw calls e um shader a mais). O efeito em ms no Switch não foi medido. As rodadas de v10 a v15 foram medidas **sem** o caminho, então não são diretamente comparáveis com a v15b nas zonas com terra.
- Zonas além de Pallet Town / Route 1 / Pallet Woods não foram percorridas no jogo. A carga das outras 31 máscaras foi verificada só pela sonda de decode.
