---
name: scenario
description: Use for scenario validation, zone balances, and hand-worked or fleet-scale cases.
---

# Scenario loading and balances

| Owner and module | Input → output | Acceptance check |
|---|---|---|
| 1 · Scenario loader | File → Scenario or an error identifying the ID and field | Flag a road with an unknown endpoint. Reject a negative travel time. |
| 1 · Zone balances | Stocks → surpluses and deficits by zone ID | Stock 24, target 10 → pick up at most 14. Stock 4, target 12 → deliver 8. |
| 1 · Scenario set | City description → small hand-worked case and a case at V2 fleet scale | The small case has a known feasible plan, known final stocks, and an alternative path. |

Trace `run_demo → load_scenario` from [dispatch](../../backend/dispatch.py) into the [scenario provider](../../backend/providers/scenario.py). This path returns a fresh preset snapshot. Check the [Scenario handoff](../references/data-contracts.md#scenario-from-owner-1-for-owners-2-through-5) before changing fields consumed by planning, routing, optimization, simulation or the UI. Keep preset closure commands separate from the planner's initial snapshot.

Use the [worked fixture](../references/integration.md) for a known answer and the [V2 specification](../../docs/benchmark-v2.md) for fleet scale. For archive imports or exports, coordinate the [benchmark adapter](../references/benchmark.md) with owner 5.

## Compute initial zone balances

[compute_balances(scenario)](../../backend/providers/scenario.py) accepts a loaded file or a preset. Each call returns two fresh dictionaries with positive counts keyed by zone ID. Zones at their target appear in neither dictionary. The same function supplies the planner's initial projected stocks. The dashboard shows the difference for the selected replay frame.

```python
from backend.providers.scenario import compute_balances
from backend.scenario_io import load_scenario_file

scenario = load_scenario_file("scenario.json")
surplus, deficit = compute_balances(scenario)
```

## Run a custom file

[Load the UTF-8 JSON file](../../backend/scenario_io.py) and pass an explicit plan whose van and zone IDs appear in the file to [simulate](../../backend/simulator.py). The demo dispatch API accepts preset names. The example below supplies the plan directly.

For example, save the reference scenario as `scenario.json`, rename zone IDs `A` and `C` to `campus` and `tech-park`, and keep the graph node and road IDs. This plan delivers eight scooters with the usual detour.

```python
from backend.providers.routing import find_path
from backend.scenario_io import load_scenario_file
from backend.simulator import simulate

scenario = load_scenario_file("scenario.json")
plan = {
    "routes": [{
        "van_id": "v1",
        "stops": [
            {"zone_id": "campus", "action": "pickup", "quantity": 8},
            {"zone_id": "tech-park", "action": "dropoff", "quantity": 8},
        ],
    }],
}
events = [{"id": "roadworks", "minute": 1, "edges": ["BC"]}]
result = simulate(scenario, plan, find_path, events)
assert (result["status"], result["distance_km"], result["makespan_min"]) == ("completed", 4, 7)
```
