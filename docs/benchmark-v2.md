# Benchmark v2

The dashboard at `/` replays recorded evaluations. The [Innopolis demo](../frontend/innopolis.html) still runs interactively. Use the demo for manual closures, hill climbing and the limited permutation search. The default V2 run uses **greedy assignment followed by hill climbing**. The dashboard also replays the baseline and archived greedy stop plans.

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
3. [Dispatch](../backend/dispatch.py) runs [hill climbing](../backend/providers/optimizer.py) on the initial plan. It swaps whole trips or moves them between vans and selects improving candidates within 256 evaluations including the baseline. A completed starting plan sets an upper bound on finish time. Within that limit, feasible on-time plans rank by distance, then finish time. The budget may expire before a local optimum. The baseline skips this step.
4. Relay prices paths with [A*](../backend/providers/routing.py). The planner sees no future closures. At each newly reported closure, simulation can reassign unstarted pairs and reroute at junctions. The adapter collects the edges actually traversed since the last stop, including an empty list for a stop at the current node.
5. [The exporter](../scripts/export_benchmark_v2.py) validates path mode for every stop and runs the archive's unchanged evaluator. A rejected submission carries an error instead of a zero score. If Relay cannot export an explicit route, the evaluator still scores the original stops plan independently.
6. [Playback](../frontend/benchmark/app.js) derives stock and load from the evaluator's visits and interpolates positions between traversal timestamps. The [map](../frontend/benchmark/map.js) preserves both coordinate axes at one scale. The nine controls have fixed schematic positions. Screen distances never determine road costs.

## Online dispatch

A trip begins when the van leaves for pickup or starts loading. At each closure the simulator freezes those trips and completed work. It forecasts the unchanged continuation and candidate assignments from copies of the current clock, reservations, cargo, stocks, active services and entered roads. Only closures already reported are visible. A completed continuation sets a fresh finish-time ceiling. If it cannot finish, the usual completion and deficit priorities apply. Each search can evaluate up to 256 plans.

V2 stores no waiting time. After minute zero, a van that has already finished its last stop cannot receive a new trip in this format. The interactive simulator allows such a van to restart. The explicit export uses actual deliveries and roads. The separate stops-only export preserves the plan before any closures.

## Results

All 1,000 initial forecasts respected the baseline limits on finish time and distance. All 4,000 scored runs completed on time with zero shortage. Percentages compare means. Ties use an absolute tolerance of 1e-9.

### Actual routes using Relay A*

The previous release is `cde789e`, with distance-first hill climbing and junction detours. Its explicit metrics are preserved by case ID in `frontend/benchmarks/cde789e.json`. The fixed-plan comparison uses the new initial plan and the same router and incidents with online reassignment disabled. Use `solve(case, adaptive=False)` and score the explicit solution to reproduce that comparison.

| Metric | New mean | Comparison | Prior mean | Change | Lower / tied / higher |
|---|---:|---|---:|---:|---:|
| Distance | 75.51 km | Previous release | 77.07 km | -2.02% | 638 / 215 / 147 |
| Makespan | 52.12 min | Previous release | 55.57 min | -6.20% | 603 / 363 / 34 |
| Distance | 75.51 km | New fixed plan | 77.29 km | -2.29% | 657 / 343 / 0 |
| Makespan | 52.12 min | New fixed plan | 53.88 min | -3.27% | 445 / 555 / 0 |

Relay revised assignments or trip order 1014 times in 702 cases. Trips changed vans in 516 cases. Relay recorded 48 junction detours. The evaluator scores final routes and cannot independently verify when the team learned of incidents. The replay stores decisions and before/after assignment lists separately. In `easy_morning_s11`, v1 hands the seven-scooter s005 → s001 trip to v0 at minute 2.

### Pre-departure plans using evaluator routing

Here the evaluator chooses all roads and cannot reassign trips. These figures isolate initial stop planning. Our unoptimized and archived records matched the previous release exactly.

| Metric | New mean | Comparison | Prior mean | Change | Lower / tied / higher |
|---|---:|---|---:|---:|---:|
| Distance | 77.29 km | Relay baseline | 78.70 km | -1.80% | 749 / 207 / 44 |
| Makespan | 53.88 min | Relay baseline | 55.53 min | -2.97% | 411 / 536 / 53 |
| Distance | 77.29 km | Archive greedy | 101.24 km | -23.66% | 873 / 19 / 108 |
| Makespan | 53.88 min | Archive greedy | 65.71 min | -18.00% | 836 / 14 / 150 |

Forecast limits apply to the roads known at each decision. Later closures and different routing tie breaks can change the actual outcome. Makespan measures the simulated last arrival. Algorithm runtime is outside this comparison.

## Reproduce and inspect

Obtain the team's `benchmarks_v2.zip` or the distributed `benchmarks_v2 2.zip`. The exporter checks the canonical manifest and evaluator hashes, each case hash in the manifest, and a combined hash of the archived greedy solution files. A repacked ZIP can use a different directory name when it contains the same verified inputs. The exporter executes the pinned evaluator locally. The original ZIP, evaluator source and unused period weights are excluded from the website.

~~~sh
python3 scripts/export_benchmark_v2.py ~/Downloads/benchmarks_v2.zip
python3 -m unittest
python3 server.py
~~~

The original ZIP's SHA-256 is `7dd6c9f8ff074483a3a477e8caa593c422783af6204f1bae64c200c528e63d7d`. The evaluator SHA-256 is `20aafab6e95d3930856facebdc01c571ba0c60bfcc03573743e2cca2ec432e09`. The shipped records were generated with Python 3.9.6. Floating-point sums can differ in the last digits between Python versions.

The catalogue in `frontend/benchmarks/index.json` contains per-case scores and the name of a gzipped JSON shard. Each shard contains the selected-period graph, the four evaluator outputs, Relay's decisions and the downloadable explicit solution. The browser loads only the selected shard. Regenerate these assets after changes to planning, routing or simulation. The exporter publishes changed shards under names derived from their contents and replaces the catalogue once all its shards are available. For a clean release, keep the shards listed in `index.json` and the previous-release metrics in `cde789e.json`. When updating a live deployment, keep shards from the previous deployed catalogue available to readers who still have that catalogue open. The web build copies existing assets and does not rescore them.

Open `/?case=edge_closure_detour&run=team`. At minute 1 the X–D road closes. At minute 2 v0 reaches X and takes X–C–D. Both vans finish in 8 min with 4.9 km total and no deficit. Switch to `stops` to see the evaluator's own reroute. In `edge_closure_during_traversal` an entered road can be completed. In `edge_balanced` no trip is necessary. Use `hard_morning_s11` to inspect five vans, station histories and individual road entry times.
