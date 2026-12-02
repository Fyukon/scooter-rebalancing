# Owner 4 optimizer results

The optimizer uses Hill Climbing from Lecture 5. It swaps complete pickup/drop-off trips in one van or moves a trip to another van. Each candidate goes through the shared simulator without future closures. The optimizer keeps the best strict improvement in each round and stops at a local optimum or after 256 evaluations, including the baseline. The search alternates between swaps and relocations across vans, skipping identical swaps and equivalent relocations involving adjacent identical trips. The dispatcher then replays the selected plan with the actual closures.

## Shared dispatch presets

Measured with the fixture planner in the feature branch at `877b230`, based on `main` at `09f12be`. Each comparison used the same initial scenario and events for both methods. On-time completion has zero deadline deficit. A dash in makespan means the full task did not finish.

| Preset | Offline baseline → improved (km / min) | Replay baseline → improved (km / min) | Replay deadline deficit, baseline → improved | Optimizer evaluations |
|---|---|---|---|---:|
| Normal | 2 / 4 → 2 / 4 | 2 / 4 → 2 / 4 | 0 → 0 | 1 |
| Detour | 2 / 4 → 2 / 4 | 4 / 7 → 4 / 7 | 0 → 0 | 1 |
| Unreachable | 2 / 4 → 2 / 4 | 1 / — → 1 / — | 8 → 8 | 1 |
| Morning | 9 / 21 → 9 / 21 | 14 / 31 → 14 / 31 | 0 → 0 | 20 |
| Evening | 13.5 / 19 → 13.5 / 18 | 16.5 / — → 12.5 / — | 16 → 16 | 69 |

The evening fixture improves the offline makespan at equal distance. In live replay, both plans remain partial. The smaller replay distance measures actual travel, including vans that could not reach their next stop.

The one-trip controls return an equivalent plan. The four-zone regression shows 7 km / 7 min becoming 3 km / 3 min with one van and 2 km / 1 min with a second van. A synthetic 20-trip case exercised the production limit of exactly 256 evaluations. At the measured revision it returned an on-time plan of 38 km from a 39 km baseline. A subsequent regression uses 24 identical trips and shows that skipping identical swaps leaves room to evaluate relocation, reducing the baseline from 47 to 46 km. A second 24-trip regression uses mixed quantities and a 45-minute deadline. Interleaving reaches an on-time 46 km plan before the 256-call limit, where swap-first search missed the deadline.

## Replay route sheets

`A+10` means pick up 10 at A, and `C-10` means drop off 10 at C. `@minute` gives the time from the common start. Road entries show actual arrivals, including detours. A planned stop absent from completed service was unfinished.

Morning closes BC at minute 4. Both methods have the same assignments and replay.

| Van | Planned stops | Arrival by road | Completed service |
|---|---|---|---|
| v1 | A+10 C-10 A+8 C-8 | AB@4.5 BE@6.5 EF@8.5 FC@11.5 CB@16 BA@18 AB@22 BE@24 EF@26 FC@29 | A+10@2.5 C-10@14 A+8@20 C-8@31 |
| v2 | G+10 I-10 | GH@4.5 HI@6.5 | G+10@2.5 I-10@9 |
| v3 | E+8 F-8 | EF@4 | E+8@2 F-8@6 |

Evening closes FI at minute 3 and HI at minute 9.

| Method | Van | Planned stops | Arrival by road | Completed service |
|---|---|---|---|---|
| Baseline | v1 | C+10 A-10 C+4 A-4 | CB@4.5 BA@6.5 AB@11 BC@13 CB@16 BA@18 | C+10@2.5 A-10@9 C+4@14 A-4@19 |
| Baseline | v2 | F+8 G-8 | FI@4 IH@8 HG@10 | F+8@2 G-8@12 |
| Baseline | v3 | E+10 I-10 | EF@4.5 FE@8.5 EH@14.5 | E+10@2.5 |
| Baseline | v4 | C+6 I-6 | CF@4.5 FE@8.5 EH@14.5 | C+6@1.5 |
| Improved | v1 | C+10 A-10 | CB@4.5 BA@6.5 | C+10@2.5 A-10@9 |
| Improved | v2 | F+8 G-8 | FI@4 IH@8 HG@10 | F+8@2 G-8@12 |
| Improved | v3 | E+10 I-10 | EF@4.5 FE@8.5 EH@14.5 | E+10@2.5 |
| Improved | v4 | C+4 A-4 C+6 I-6 | CB@3 BA@5 AB@8 BC@10 | C+4@1 A-4@6 C+6@11.5 |

## Integration preview with the greedy planner

The planner in [PR #8](https://github.com/Fyukon/scooter-rebalancing/pull/8) was tested from an isolated snapshot at `e0d2b0b` with this optimizer. These are preview results for that combination of revisions.

| Preset | Offline baseline → improved (km / min) | Replay baseline → improved (km / min) | Replay deadline deficit, baseline → improved |
|---|---|---|---|
| Morning | 10 / 20 → 9 / 21 | 15 / 25 → 14 / 31 | 0 → 0 |
| Evening | 19 / 24 → 19 / 19 | 22 / — → 20 / — | 8 → 16 |

Morning's shorter plan takes longer, consistent with the distance-first objective. Evening shows a limitation of planning before incidents are known. With closures, the optimized plan's deadline deficit grows from 8 to 16. Optimizing these planned trips offers no guarantee of better replay performance under future closures. Re-run the comparison after #8 merges.

## Distance and completion time

In [Bulat's review experiment](https://github.com/Fyukon/scooter-rebalancing/pull/9#discussion_r4765875377), he used exhaustive search as an optimum reference for 40 small instances (two vans, four zones). The table reports his review measurements.

| Metric | Greedy planner (#8) | Greedy planner + Hill Climbing |
|---|---:|---:|
| Fleet distance gap to optimum | 15% | 5.8% |
| Instances with optimal fleet distance | 8 / 40 | 27 / 40 |
| Makespan gap to optimum | 19% | 38% |

The optimizer deliberately favors fleet distance for on-time plans. It uses makespan to choose between equal-distance plans. For the defense, show the open-road improvement first and disclose both replay effects with the greedy planner: Morning takes 31 min instead of 25, and Evening's deadline deficit grows from 8 to 16. Report both distance and makespan.

Keep the fixture measurements while #8 is open. After the planner PR removes its identity-optimizer assertions and merges, combine it with this branch, rerun the full suite, and refresh the tables.

## Reproduce the preset comparison

Run the following from the repository root. Inspect each returned `plan` and the `arrive`, `pickup` and `dropoff` events in `result["frames"]` for the route sheets.

```python
from backend.dispatch import run_demo
from backend.providers.routing import find_path
from backend.simulator import evaluate_plan

keys = ("status", "distance_km", "makespan_min", "deficit_at_deadline")
for preset in ("normal", "detour", "unreachable", "morning", "evening"):
    baseline, improved = [
        run_demo({"preset": preset, "method": method})
        for method in ("baseline", "improved")
    ]
    assert baseline["scenario"] == improved["scenario"]
    assert baseline["events"] == improved["events"]
    for run in (baseline, improved):
        offline = evaluate_plan(run["scenario"], run["plan"], find_path)
        print(preset, run["method"], "offline", [offline[key] for key in keys],
              "replay", [run["result"][key] for key in keys])
```

These dispatch checks use the repository presets. The [external archive](../skills/references/benchmark.md) requires an agreed input version and an adapter for its depot, collection and scoring rules. This report has no external archive scores.

## Defense example

“Starting at A, doing C→D before A→B takes 7 km. Doing A→B first takes 3 km. Both plans make every delivery by minute 8, so the 3 km plan wins. If we give C→D to an idle van already at C, the fleet drives only 2 km and the last van finishes at minute 1. The simulator rejects a pickup that exceeds capacity or arrives before the stock is available. The search can stop at a local optimum because it accepts one improving move at a time.”
