---
name: scenario
description: Use for scenario validation, zone balances, and hand-worked or fleet-scale cases.
---

# Scenario loading and balances

| Owner and module | Input → output | Acceptance check |
|---|---|---|
| 1 · Scenario loader | File → Scenario or an error identifying the ID and field | Flag a road with an unknown endpoint. Reject a negative travel time. |
| 1 · Zone balances | Stocks → surpluses and deficits by zone ID | Stock 24, target 10 → pick up at most 14. Stock 4, target 12 → deliver 8. |
| 1 · Scenario set | City description → small hand-worked case and a case at the scale of the brief | The small case has a known feasible plan, known final stocks, and an alternative path. |

Trace `run_demo → load_scenario` from [dispatch](../../backend/dispatch.py) into the [scenario provider](../../backend/providers/scenario.py). This path returns a fresh preset snapshot. For a local UTF-8 JSON file, call [load_scenario_file(path)](../../backend/scenario_io.py) before passing the scenario to the other providers. Check the [Scenario handoff](../references/data-contracts.md#scenario-from-owner-1-for-owners-2-through-5) before changing fields consumed by planning, routing, optimization, simulation or the UI. Keep preset closure commands separate from the planner's initial snapshot.

Use the [worked fixture](../references/integration.md) for a known answer and the [brief](../references/brief.md) for fleet scale. For archive imports or exports, coordinate the [benchmark adapter](../references/benchmark.md) with owner 5.
