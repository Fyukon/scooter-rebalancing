# Benchmark v2

The dashboard at `/` replays recorded evaluations. The [Innopolis demo](../frontend/innopolis.html) still runs interactively. Use the demo for manual closures, hill climbing and the limited permutation search. The V2 scores below use Relay's **baseline planner**.

## What is measured

The archive contains 991 synthetic weekday cases and nine controls. Each case has 150–200 scooters, empty vans of capacity 10, directed roads and a deadline. Morning, daytime, evening and night choose a fixed set of road costs for a run. The deadline is taken from the case. A van can finish crossing a road that closes after entry. At a tie the closure prevents a new entry. Transfers take zero minutes. Returning to a depot is unnecessary.

| Group | Cases | Nodes | Stations | Directed roads | Vans |
|---|---:|---:|---:|---:|---:|
| Controls | 9 | 5 | 3 | 10 | 2 |
| Easy | 331 | 8 | 7 | 20 | 2 |
| Medium | 330 | 24 | 20 | 76 | 3 |
| Hard | 330 | 64 | 52 | 224 | 5 |

The evaluator rejects disconnected or closed submitted paths, late arrivals and illegal transfers. A valid result is complete when shortage is zero, all submitted stops are served and all vans finish empty. An incomplete run still has a duration. Distance sums road weights across vans. Makespan is the elapsed time of the last van to finish. There is no combined score.

## How Relay handles the cases

1. [The adapter](../backend/benchmark_v2.py) maps stations to zones and trucks to vans. It retains the original IDs and uses each edge's selected-period travel time and distance.
2. [Our planner](../backend/providers/planner.py) considers every available source, destination and van for the next pickup–delivery pair. It chooses the earliest feasible finish, with deterministic ID tie breaks. The archived greedy method orders destinations by their initial shortage before choosing a source and van. Neither strategy guarantees minimum total distance.
3. Relay prices paths with [A*](../backend/providers/routing.py). The planner sees no future closures. Simulation applies incidents and records reroutes at junctions. The adapter collects the edges actually traversed since the last stop, including an empty list for a stop at the current node.
4. [The exporter](../scripts/export_benchmark_v2.py) validates path mode for every stop and runs the archive's unchanged evaluator. A rejected submission carries an error instead of a zero score. If Relay cannot export an explicit route, the evaluator still scores the original stops plan independently.
5. [Playback](../frontend/benchmark/app.js) derives stock and load from the evaluator's visits and interpolates positions between traversal timestamps. The [map](../frontend/benchmark/map.js) preserves both coordinate axes at one scale. The nine controls have fixed schematic positions. Screen distances never determine road costs.

## Results

These records use the shared planner and replay clock and decimal A* costs from #18. Re-scoring changed 20 explicit submissions and 19 cases’ metrics relative to the earlier export.

**Full route check.** All 1,000 Relay submissions with explicit roads were accepted and complete, with zero shortage. Total distance was 78,699.71 km. Mean makespan was 55.53 min. The team simulator recorded 41 reroutes in 41 cases. The evaluator's reroute counter is zero for explicit routes because it only validates those roads. The separate decision log supplies the original and replacement paths for playback. The archive has no live callback to independently certify when a team learned of a closure.

**Stop plans only.** Both methods omit all road IDs, so the same evaluator routes them. Both completed all 1,000 cases. The differences below compare means across those paired cases. Ties use an absolute tolerance of 1e-9 before display rounding.

| Metric | Relay mean | Archive greedy mean | Relative change | Lower / tied / higher |
|---|---:|---:|---:|---:|
| Distance | 78.70 km | 101.24 km | −22.3% | 820 / 26 / 154 |
| Makespan | 55.53 min | 65.71 min | −15.5% | 765 / 20 / 215 |

These figures measure simulated travel, not algorithm runtime. The archived greedy solutions contain no explicit paths. They cannot serve as full-route competitors. The dashboard keeps the two modes separate.

## Reproduce and inspect

Obtain the team's `benchmarks_v2.zip` or the distributed `benchmarks_v2 2.zip`. The exporter checks the canonical manifest and evaluator hashes, each case hash in the manifest, and a combined hash of the archived greedy solution files. A repacked ZIP can use a different directory name when it contains the same verified inputs. The exporter executes the pinned evaluator locally. The original ZIP, evaluator source and unused period weights are excluded from the website.

~~~sh
python3 scripts/export_benchmark_v2.py ~/Downloads/benchmarks_v2.zip
python3 -m unittest
python3 server.py
~~~

The original ZIP's SHA-256 is `7dd6c9f8ff074483a3a477e8caa593c422783af6204f1bae64c200c528e63d7d`. The evaluator SHA-256 is `20aafab6e95d3930856facebdc01c571ba0c60bfcc03573743e2cca2ec432e09`. The shipped records were generated with Python 3.9.6. Floating-point sums can differ in the last digits between Python versions.

The catalogue in `frontend/benchmarks/index.json` contains per-case scores and the name of a gzipped JSON shard. Each shard contains the selected-period graph, the three evaluator outputs, Relay's decisions and the downloadable explicit solution. The browser loads only the selected shard. Regenerate these assets after changes to planning, routing or simulation. The exporter publishes changed shards under names derived from their contents and replaces the catalogue once all its shards are available. Earlier shards stay available to readers holding the previous catalogue. The web build copies existing assets and does not rescore them.

Open `/?case=edge_closure_detour&run=team`. At minute 1 the X–D road closes. At minute 2 v0 reaches X and takes X–C–D. Both vans finish in 8 min with 4.9 km total and no deficit. Switch to `stops` to see the evaluator's own reroute. In `edge_closure_during_traversal` an entered road can be completed. In `edge_balanced` no trip is necessary. Use `hard_morning_s11` to inspect five vans, station histories and individual road entry times.
