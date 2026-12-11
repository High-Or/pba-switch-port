# OPT-V17B: correção do `cut_room_preload` (travamento ao entrar no Centro de Viridian)

Base: v17. Gerado por `tools/apply_v17b.py` (`tools/rebuild_v17b_tree.sh`, `tools/build_v17b_pck.sh`). Árvore: `work/port-v17b-mobile`.
Saída: `dist/v17b-mobile/PokemonBattleAdvanced/PokemonBattleAdvanced.pck`, 594 690 460 bytes, sha256 `ddab27661a5ffda999ff6920d96ad82595549b75583b971a10c678cd30a46856`. O `.nro` é o da v9 e não muda.
Status: **pendente de teste no console.** A correção foi verificada no Mac com o binário de release.

Rodada usada (v17 no Switch): log `work/nxlink-debug-160305.log` (linhas 130–148) e profiler `work/profiler-20261210-160321`.

## 1. O erro no Switch

[FATO] Log 160305, depois de `transition go_to ... spawn=vc_center_in`:

```
SCRIPT ERROR: Invalid call 'String' constructor: model_scale
          at: _v17_preload_props (res://scripts/interiors/interior_rooms.gd:129)
```

O depurador remoto pausa o jogo no erro, e a sessão termina em seguida (`recv: Connection reset by peer`).

### Causa

- [FATO] A linha 129 da v17 é `String(props.get("base", pm.get_property_default_value("base")))`. O padrão de `base` só é consultado quando o nó não grava `base` na cena. No Centro de Viridian, só 2 dos 10 `prop_model` gravam `base` (ReceptionCounter e PCMachine).
- [FONTE] `modules/gdscript/gdscript.cpp` do Godot (4.4-stable e master): `GDScript::get_property_default_value` fica dentro de `#ifdef TOOLS_ENABLED`. Sem o editor compilado, a função não preenche o valor, e `Script.get_property_default_value` devolve `null`.
- [FATO] O template do Switch é de release, sem `TOOLS_ENABLED`. O padrão chega como `null`, e o `String(...)` da linha 129 falha.
- [HIPÓTESE] O texto `model_scale` depois dos dois-pontos não corresponde ao argumento da linha. Não foi investigado, porque a correção remove a chamada inteira.

### Por que o Mac não pegou

- [FATO] Não é dado de prop diferente nem caminho só do Switch. A cena e o caminho (`go_to` com `spawn=vc_center_in` vindo da overworld) são os mesmos.
- [FATO] Todos os testes da v17 no Mac, inclusive o `.pck` em modo headless, rodaram no binário do editor (`godot` 4.7.2). Esse binário tem `TOOLS_ENABLED` e devolve os padrões certos.
- [FATO] O binário de release do app original no Mac (4.7.1) não aceita `--main-pack` nem o nome de uma cena: ele carrega o `.pck` com o mesmo nome-base, na pasta do próprio binário. Para os testes, o binário foi copiado para `work/meas-v17/rel/` (v17) e `work/meas-v17/relb/` (v17b), cada um ao lado do `.pck` de medição. O harness ganhou `--boot-ow`, que vai do front end até a overworld com `go_to` e `spawn=vc_center_door`.
- [FATO] Na v17 com esse binário de release, não aparece `SCRIPT ERROR` no log, mas o resultado está errado: `room_preload cena=PokemonCenter.tscn modelos=2`, contra 5 no binário do editor. Os 8 `prop_model` sem `base` gravado viram caminhos inválidos e são ignorados.
- [FATO] Varredura `--mode=sweep` (`work/meas-v17/mac_v17.gd`). Para cada uma das 255 cenas de `res://scenes/interiors`, ela roda `_v17_preload_props` e confere se cada `.glb` usado pelos `prop_model` da cena instanciada entrou no cache de `Props`. Resultados:

  | Pacote | Binário | Cenas com `prop_model` | `.glb` esperados | Cenas com falta |
  | --- | --- | --- | --- | --- |
  | v17 | editor 4.7.2 | 208 | 1 796 | 0 |
  | v17 | release 4.7.1 | 208 | 1 796 | 93 |
  | v17b | release 4.7.1 | 208 | 1 796 | 0 |

  Em nenhuma dessas rodadas aparece `SCRIPT ERROR`.

### Correção (v17b)

`interior_rooms._v17_preload_props`:

- Os padrões de `base` e `model` são lidos de uma instância do script: `pm.new()`, fora da árvore, liberada logo em seguida. A instância é criada uma vez por chamada e guardada em `defaults`, e funciona igual com e sem editor.
- As conversões passam a usar `str()`, que aceita qualquer tipo, no lugar de `String()`.
- `DbgV6.VERSION` = v17b. Nada mais muda em relação à v17.

### Teste no Mac pelo mesmo caminho

Os testes abaixo partem do front end, vão até a overworld, fazem `go_to` com `spawn=vc_center_in` e depois voltam ao mapa. Os cortes ligados são `cut_room_props`, `cut_room_preload`, `cut_unload_split` e `cut_dirt_cache`, os mesmos que o Switch liga por padrão.

| Pacote | Binário | `room_preload modelos` | Entrada (ms) | Pior quadro da entrada (ms) | Volta (ms) | `SCRIPT ERROR` |
| --- | --- | --- | --- | --- | --- | --- |
| v17 | release 4.7.1 | 2 | 700 | 46,3 | 1 190 | 0 |
| v17b | release 4.7.1 | 5 | 750 | 83,5 | 1 259 | 0 |
| v17b | editor 4.7.2 | 5 | 765 | 64,8 | 1 291 | 0 |

- [FATO] Nas duas versões, o jogador termina em `(0.0, 0.0, 2.7)` dentro do Centro e em `(5.8, 0.12, -130.75)` de volta ao mapa.
- [FATO] Os vazamentos e o `Parameter "t" is null` no fim do log também aparecem sem cortes e na v17. São do renderizador dummy do modo headless.
- [FATO] `check_scripts` na v17b: 488 scripts, com as mesmas 4 falhas antigas (scripts de laboratório e `demo_end_card.gd`).
- A v17b carrega 3 modelos a mais por thread, o que explica a entrada cerca de 50 ms mais lenta no Mac. O pior quadro é uma rodada só e serve apenas como direção.

## 2. Por que `free_ms` continua em 7,3 s e por que `quadros=0`

[FATO] Log 160305, linhas 136–137:

```
[DBG7] unload_split remove_ms=125.7 free_ms=7339.3
[DBG6] unload_free ms=7466 quadros=0 nos=11435->86 objetos=25206->4871 reap=false
```

- [FATO] A cena passou 125,7 ms saindo da árvore e 7 339,3 ms em `free()`. O custo está na destruição, não nas notificações de saída da árvore.
- [FATO] Nada foi fatiado. `cut_unload_split` não fatia: ele troca `queue_free` mais a espera de um quadro por `remove_child` e `free()`, e mede cada parte. Como `free()` é síncrono, o laço que conta quadros nunca roda, daí `quadros=0`. O corte que fatia é `cut_unload_reap`, que é opt-in e estava desligado (`reap=false`).
- [FATO] Profiler 160321, quadro 3232: `frame_ms` 7 555, `process` 7 511 e script 181.
- [FATO] Monitores antes e depois da liberação:

  | Monitor | Antes | Depois |
  | --- | --- | --- |
  | `memory_static` | 462,5 MB | 278,0 MB (−184 MB) |
  | `object_count` | 25 195 | 4 869 (cerca de 20 300 objetos) |
  | `object_resource_count` | 1 150 | 1 108 (só 42 recursos) |
  | `object_node_count` | 11 432 | 86 |

- [FATO] A memória de vídeo não muda nesse quadro. Ela cai para 263,9 MB e depois para 243,6 MB nos quadros seguintes, porque as liberações de GPU são adiadas e não fazem parte das 7,3 s.
- [FATO] A conta dá cerca de 0,36 ms por objeto liberado. No Mac, a mesma liberação leva 30–50 ms.
- [FATO] Na v16, a mesma descarga levou 8 502 ms com `queue_free`. Na v17 levou 7 466 ms no total, e a parte de saída da árvore ficou em 126 ms.
- [HIPÓTESE] O tempo está na destruição de cerca de 20 mil objetos e de 184 MB de alocações de CPU, que no Switch é bem mais lenta que no Mac. Faltam amostras nativas para confirmar onde, dentro do `free()`, o tempo é gasto.
- Fatiar com `cut_unload_reap` só espalharia o mesmo trabalho por mais quadros com a tela preta, sem reduzir o total. Continua opt-in, e a v17b não muda a descarga.

## Não verificado

- O console com a v17b: a ausência do `SCRIPT ERROR`, `room_preload modelos=5` e o tempo da entrada no Centro.
- Como a v17 se comporta no Switch sem o depurador remoto. [HIPÓTESE] O erro acontece antes de qualquer `await`, a função volta sem o preload e a transição continua.
- Onde ficam as 7,3 s dentro do `free()` no Switch.
