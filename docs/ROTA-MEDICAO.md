# Measurement route on the Switch

Goal: two profiler rounds (version A and version B) that cover the same stretch of the game, so that `tools/compare_rounds.py` can compare window by window. Without the fixed route, v12 measured a route and v13 a city, and the numbers are not A/B.

## Preparation

1. Same SD card, same save (same slot, same starting position). Copy the save before the first round and restore it before each round.
2. Same files in `data/` (`no_*` and opt-in cuts) in both versions, except the cut under test.
3. Console docked or undocked, the same in both rounds. No other apps open.
4. Profiler on as in earlier rounds (`profiler_export` addon, output in `profiler-<time>/`), with the nxlink log recording.

## Route (about 4 minutes)

| Step | Action | Duration |
|---|---|---|
| 1 | Open the game, choose **Continue** on the same slot. Do not touch the controls during loading. | until control appears |
| 2 | Stand still, without moving the camera. | 30 s |
| 3 | Walk the fixed path to the neighboring zone (for example Pallet → Route 1 → Viridian entrance), always on the same path. | until entering the zone |
| 4 | Stand still at the city entrance. | 30 s |
| 5 | Enter the nearest tall grass until a wild battle. Always use the first move until the battle ends. Do not catch. | until back on the map |
| 6 | Stand still. | 20 s |
| 7 | Quit the game without saving. Stop the profiler. | — |

Write down the start time, the version and the log file of each round.

## Compare

```
python3 -I tools/compare_rounds.py work/profiler-<A> work/profiler-<B> --labels vX,vY
python3 -I tools/compare_rounds.py work/profiler-<A> work/profiler-<B> --labels vX,vY --align "player.gd _process"
```

- The first line shows the duration of each round. With `--align`, t=0 is the first frame with the player on the map, and the header shows how long each round took to get there (boot and loading).
- Per-window table: recorded frames per second, average and p95 `frame_ms`, `script_ms`, `physics_ms`, nodes and draw calls.
- Top functions: calls, total and ms per call, without the line number (the number changes between versions).
- Tracked: `--track` with "script function" substrings. The default includes `Creature._physics_body`, `PkLoading._draw_ball`, `dbg_v6.gd tload`, `zone_streamer.gd _add_zone` and `world_builder.gd build`.
- Output is cut at 160 lines (`--max-lines`).

## Limits

- The profiler records only the costliest functions of each frame (`max_funcs` in `meta.json`); the count of cheap functions is a floor.
- With `native_calls: false`, native time (resource load, `move_and_slide`, `instantiate`) shows up as self time of the calling GDScript function.
- A single round gives no direction. To claim a gain, run each version twice and check that the difference is larger than the variation between rounds of the same version.
