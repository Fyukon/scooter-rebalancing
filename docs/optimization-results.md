# Owner 4 optimizer results

The optimizer uses Hill Climbing from Lecture 5. It swaps complete pickup/drop-off trips in one van or moves a trip to another van. Each candidate goes through the shared simulator without future closures. The optimizer keeps the best strict improvement in each round and stops at a local optimum or after 256 evaluations, including the baseline. The search alternates between swaps and relocations across vans, skipping identical swaps and equivalent relocations involving adjacent identical trips. The dispatcher then replays the selected plan with the actual closures.

## Shared dispatch presets

Measured with the merged greedy planner ([PR #8](https://github.com/Fyukon/scooter-rebalancing/pull/8)) and the hill-climbing optimizer. Each comparison uses the same scenario and events. A dash in makespan means the full task did not finish.

| Preset | Offline baseline → improved (km / min) | Replay baseline → improved (km / min) | Replay deadline deficit, baseline → improved | Optimizer evaluations |
|---|---|---|---|---:|
| Normal | 2 / 4 → 2 / 4 | 2 / 4 → 2 / 4 | 0 → 0 | 1 |
| Detour | 2 / 4 → 2 / 4 | 4 / 7 → 4 / 7 | 0 → 0 | 1 |
| Unreachable | 2 / 4 → 2 / 4 | 1 / — → 1 / — | 8 → 8 | 1 |
| Morning | 10 / 20 → 9 / 21 | 15 / 25 → 14 / 31 | 0 → 0 | 39 |
| Evening | 19 / 24 → 19 / 19 | 22 / — → 20 / — | 8 → 16 | 139 |

The one-trip controls return equivalent plans. The optimizer regressions cover the 256-evaluation limit, identical trips, and fair sampling across move types and recipient vans. With three vans, the search finds an on-time 93 km plan at minute 45 by giving the idle van a relocation.

## Replay route sheets

`A+10` means pick up 10 at A, and `C-10` means drop off 10 at C. `@minute` gives the time from the common start. Road entries record actual arrivals, including detours. A planned stop absent from completed service was unfinished. Morning closes BC at minute 4. Evening closes FI at minute 3 and HI at minute 9.

### Morning

| Method | Van | Planned stops | Arrival by road | Completed service |
|---|---|---|---|---|
| Baseline | v1 | A+10 C-10 | AB@4.5 BE@6.5 EF@8.5 FC@11.5 | A+10@2.5 C-10@14 |
| Baseline | v2 | G+10 I-10 | GH@4.5 HI@6.5 | G+10@2.5 I-10@9 |
| Baseline | v3 | E+8 F-8 A+8 C-8 | EF@4 FE@8 EB@10 BA@12 AB@16 BE@18 EF@20 FC@23 | E+8@2 F-8@6 A+8@14 C-8@25 |
| Improved | v1 | A+8 C-8 A+10 C-10 | AB@4 BE@6 EF@8 FC@11 CB@15 BA@17 AB@21.5 BE@23.5 EF@25.5 FC@28.5 | A+8@2 C-8@13 A+10@19.5 C-10@31 |
| Improved | v2 | G+10 I-10 | GH@4.5 HI@6.5 | G+10@2.5 I-10@9 |
| Improved | v3 | E+8 F-8 | EF@4 | E+8@2 F-8@6 |

### Evening

| Method | Van | Planned stops | Arrival by road | Completed service |
|---|---|---|---|---|
| Baseline | v1 | C+10 A-10 | CB@4.5 BA@6.5 | C+10@2.5 A-10@9 |
| Baseline | v2 | F+8 I-8 E+2 G-2 | FI@4 IF@8 FE@12 ED@15.5 DG@19.5 | F+8@2 I-8@6 E+2@12.5 G-2@20 |
| Baseline | v3 | E+8 I-8 | EF@4 FE@8 EH@14 | E+8@2 |
| Baseline | v4 | C+4 A-4 C+6 G-6 | CB@3 BA@5 AB@8 BC@10 CB@13.5 BA@15.5 AD@19.5 DG@23.5 | C+4@1 A-4@6 C+6@11.5 G-6@25 |
| Improved | v1 | C+4 A-4 C+10 A-10 | CB@3 BA@5 AB@8 BC@10 CB@14.5 BA@16.5 | C+4@1 A-4@6 C+10@12.5 A-10@19 |
| Improved | v2 | E+2 G-2 | FE@4 ED@7.5 DG@11.5 | E+2@4.5 G-2@12 |
| Improved | v3 | E+8 I-8 F+8 I-8 | EF@4 FE@8 EH@14 | E+8@2 |
| Improved | v4 | C+6 G-6 | CF@4.5 FE@8.5 ED@11.5 DG@15.5 | C+6@1.5 G-6@17 |

## Distance and completion time

In [Bulat's review experiment](https://github.com/Fyukon/scooter-rebalancing/pull/9#discussion_r4765875377), he used exhaustive search as an optimum reference for 40 small instances (two vans, four zones). The table reports his review measurements.

| Metric | Greedy planner (#8) | Greedy planner + Hill Climbing |
|---|---:|---:|
| Fleet distance gap to optimum | 15% | 5.8% |
| Instances with optimal fleet distance | 8 / 40 | 27 / 40 |
| Makespan gap to optimum | 19% | 38% |

The optimizer deliberately favors fleet distance for on-time plans. It uses makespan to choose between equal-distance plans. For the defense, show the open-road improvement first and disclose both replay effects with the greedy planner: Morning takes 31 min instead of 25, and Evening's deadline deficit grows from 8 to 16. Report both distance and makespan.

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
