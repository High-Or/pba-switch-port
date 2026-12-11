# Rota de medição no Switch

Objetivo: duas rodadas do profiler (versão A e versão B) que cubram o mesmo trecho do jogo, para que `tools/compare_rounds.py` compare janela com janela. Sem a rota fixa, a v12 mediu uma rota e a v13 uma cidade, e os números não são A/B.

## Preparação

1. Mesmo cartão SD, mesmo save (mesmo slot, mesma posição de partida). Faça uma cópia do save antes da primeira rodada e restaure-a antes de cada rodada.
2. Mesmos arquivos em `data/` (cortes `no_*` e opt-in) nas duas versões, salvo o corte que está sendo testado.
3. Console no dock ou fora dele, igual nas duas rodadas. Sem outros apps abertos.
4. Profiler ligado como nas rodadas anteriores (addon `profiler_export`, saída em `profiler-<hora>/`), com o log do nxlink gravando.

## Rota (cerca de 4 minutos)

| Passo | Ação | Duração |
|---|---|---|
| 1 | Abrir o jogo, escolher **Continuar** no mesmo slot. Não tocar nos controles durante o loading. | até o controle aparecer |
| 2 | Parado, sem mexer na câmera. | 30 s |
| 3 | Andar pelo caminho fixo até a zona vizinha (por exemplo Pallet → Rota 1 → entrada de Viridian), sempre pelo mesmo trajeto. | até entrar na zona |
| 4 | Parado na entrada da cidade. | 30 s |
| 5 | Entrar no capim alto mais próximo até uma batalha selvagem. Usar sempre o primeiro golpe até a batalha acabar. Não capturar. | até voltar ao mapa |
| 6 | Parado. | 20 s |
| 7 | Sair do jogo sem salvar. Parar o profiler. | — |

Anote a hora de início, a versão e o arquivo do log de cada rodada.

## Comparar

```
python3 -I tools/compare_rounds.py work/profiler-<A> work/profiler-<B> --labels vX,vY
python3 -I tools/compare_rounds.py work/profiler-<A> work/profiler-<B> --labels vX,vY --align "player.gd _process"
```

- A primeira linha mostra a duração de cada rodada. Com `--align`, t=0 é o primeiro quadro com o jogador no mapa, e o cabeçalho mostra quanto cada rodada levou até ali (boot e loading).
- Tabela por janela: quadros gravados por segundo, `frame_ms` médio e p95, `script_ms`, `physics_ms`, nós e draw calls.
- Top de funções: chamadas, total e ms por chamada, sem o número da linha (o número muda entre versões).
- Acompanhadas: `--track` com substrings de "script função". O padrão inclui `Creature._physics_body`, `PkLoading._draw_ball`, `dbg_v6.gd tload`, `zone_streamer.gd _add_zone` e `world_builder.gd build`.
- A saída é cortada em 160 linhas (`--max-lines`).

## Limites

- O profiler grava só as funções mais caras de cada quadro (`max_funcs` em `meta.json`); a contagem de funções baratas é um piso.
- Com `native_calls: false`, o tempo nativo (carregar recurso, `move_and_slide`, `instantiate`) aparece como self da função GDScript que chamou.
- Uma rodada só não dá direção. Para afirmar ganho, rode duas vezes cada versão e confira se a diferença é maior que a variação entre as rodadas da mesma versão.
