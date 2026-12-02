# Integration fixture and checks

Use the implemented `normal`, `detour` and `unreachable` presets for the same small map. Its directed roads are A→B (1 km, 2 min), B→C (1 km, 2 min), B→D (1 km, 2 min), and D→C (2 km, 3 min). One empty capacity-10 van starts at A. Zone A has stock 8 and target 0; C has stock 0 and target 8. B and D are intersections. The deadline is minute 10, service time is zero, and this fixture requires no return to base. Field definitions and failure modes belong in the [shared contracts](data-contracts.md).

## Follow one dispatch across all five owners

Send `{"preset":"detour","method":"improved"}` to [run_demo](../../backend/dispatch.py). In order:

1. **Scenario (1):** `load_scenario` supplies the initial graph and stocks. `preset_events` supplies `BC` closing at minute 1. Dispatch passes the scenario, **without that event list**, to planning.
2. **Planning (2):** `build_plan` prices the only candidate transfer and returns the `v1` stops: pick up 8 at A, drop off 8 at C. Neither zone's actual stock has changed.
3. **Optimization and feedback (4 ↔ 5):** Dispatch passes the plan, router and evaluator into `improve_plan`, which returns an independent plan. This single trip and single van offer no swap or relocation. Call `evaluate_plan` separately to check its offline feedback: `completed`, 2 km, 4 min, deficit 0. If the stops are reversed, the empty van cannot drop off 8: the evaluator returns `invalid` with a reason. No live closure reaches either evaluation.
4. **Routing and execution (3 ↔ 5):** Final simulation receives the closure list. At minute 0 the van loads 8 and enters `AB`. At minute 1 `BC` closes while the van is still on `AB`. At minute 2 it reaches B; `find_path(graph, "B", "C", 2, {"BC"})` returns `BD, DC` in 5 minutes over 3 km. The `reroute` event replaces only the remaining `BC`; cargo stays at 8. The van reaches D at minute 4 and unloads once at C at minute 7.
5. **UI (5):** In the [dashboard](../../frontend/app.js), select **One closure** and the improved method. At minute 1 the frame marks `BC` closed; it does not teleport the van to B. At the end, the route sheet for Van 1 comes from the actual `AB, BD, DC` events; the outcome reads 4 km, 7 min and no deficit. Step back and forward: the final stocks remain A=0 and C=8. Both transports use the same request and result shape.

From the repository root, run the following in `python3` to check the offline feedback and the frames delivered to the UI. This does not start a browser.

```python
from copy import deepcopy
from backend.dispatch import run_demo
from backend.providers.routing import find_path
from backend.simulator import evaluate_plan

run = run_demo({"preset": "detour", "method": "improved"})
scenario, plan, live = run["scenario"], run["plan"], run["result"]
offline = evaluate_plan(scenario, plan, find_path)
assert (offline["status"], offline["distance_km"], offline["makespan_min"]) == ("completed", 2, 4)
bad_plan = deepcopy(plan)
bad_plan["routes"][0]["stops"].reverse()
invalid = evaluate_plan(scenario, bad_plan, find_path)
assert invalid["status"] == "invalid" and invalid["reason"]
frames = {frame["minute"]: frame for frame in live["frames"]}
assert frames[1]["blocked_edges"] == ["BC"] and frames[1]["vans"]["v1"]["edge_id"] == "AB"
reroute, = [e for e in frames[2]["events"] if e["kind"] == "reroute"]
assert (reroute["remaining_edges_before"], reroute["remaining_edges_after"]) == (["BC"], ["BD", "DC"])
assert frames[2]["vans"]["v1"]["load"] == 8
assert frames[7]["stocks"] == {"A": 0, "C": 8}
assert frames[7]["vans"]["v1"]["traveled_edges"] == ["AB", "BD", "DC"]
assert (live["distance_km"], live["makespan_min"], live["deficit_at_deadline"]) == (4, 7, 0)
```

## Controls and incremental integration

| Preset | Expected outcome |
|---|---|
| `normal` | `AB, BC`; deliver 8 once at minute 4; 2 km, deficit 0. |
| `detour` | One pickup and one drop-off despite the reroute; 4 km, makespan 7, deficit 0. |
| `unreachable` | Both exits from B close at minute 1. The van stays at B with 8 aboard; 1 km, deficit 8, `partial`, no full completion time. |

Run `python3 -m unittest -v tests.test_simulator tests.test_city_examples tests.test_planner tests.test_optimizer` for the simulator and fleet controls. The [simulator tests](../../tests/test_simulator.py) check same-minute service order, conserved stock, independent runs and equality of baseline and improved results for the one-trip control. The [city tests](../../tests/test_city_examples.py) replay the hand-written fixtures and exercise dispatch with multiple vans; a partial result for one van must not stop another van's deliveries. The planner and optimizer tests cover deadline-aware allocation and the bounded search.

When replacing a fixture provider, first isolate its contract with the fixed map and plan (or a known path table), then replay the three controls with the real router. For a new planner, test two vans competing for stock; route order in JSON and an idle van must not change deliveries or metrics. Compare independent baseline and improved runs on the same initial scenario and events. The [optimizer handoff](../../docs/optimization-results.md) records the current runs and route sheets. For the defense, run the [agreed benchmark](benchmark.md) separately, save route sheets and fleet metrics, and identify which owner supplied each part.
