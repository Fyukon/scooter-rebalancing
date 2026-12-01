---
name: planning
description: Use for transfer quantities, van assignment, tie-breaking, and partial baseline plans.
---

# Candidate transfers and baseline planning

| Owner and module | Input → output | Acceptance check |
|---|---|---|
| 2 · Candidate transfers | Working copy of stocks, van positions and availability, path finder → candidates with van, source, destination, quantity, and finish time | With surplus 14, deficit 12, and 10 free spaces, move at most 10. Skip unreachable candidates. |
| 2 · Baseline planner | Scenario, find_path → build_plan(...) → Plan | Choose the earliest-finishing transfer, breaking ties by ID. Update projected stocks and availability. Return a partial plan when no candidates remain. |

Trace `run_demo → build_plan → simulate` through [dispatch](../../backend/dispatch.py) and the [planner](../../backend/providers/planner.py). The provider implements the greedy baseline. `compute_balances` splits zones into surpluses and deficits. Each step prices every (van, surplus zone, deficit zone) candidate as one pickup followed immediately by one dropoff: drive to the source, load, drive to the destination, unload. It uses the shared `find_path` with the roads open at planning time and the scenario's service minutes per scooter at both ends, matching the simulator's timeline. The candidate with the earliest finish wins, with ties broken by van, source and destination ID. The quantity is the smallest of the remaining surplus, remaining deficit and free capacity. When service time would miss the deadline, the planner keeps the largest quantity that still fits and skips the candidate if none does. Pickups only draw on surplus and dropoffs only fill deficits, so the plan never asks the simulator for missing stock or an overloaded van. Pass the ordered [Plan](../references/data-contracts.md#plan-owner-2-to-owners-4-and-5) to the simulator or, for the improved method, to the [optimizer](../optimization/SKILL.md). If an assignment depends on a particular path, settle the [contract change](../contract-design/SKILL.md) with dispatch before relying on that choice.

The rule is myopic. In the evening city case, the van at East Plaza takes the quickest delivery to River Park, which leaves the Rail Terminal to be served from farther away. On open roads the greedy plan finishes in 24 minutes over 19 km, while the hand-written fixture in `city_examples.py` finishes in 19 minutes over 13.5 km. Use that gap to evaluate the optimizer.

Use a fixed path table to isolate assignment. For time-dependent costs and unreachable transfers, follow the [routing contract](../routing/SKILL.md). Replay the [two-van integration check](../references/integration.md) to verify projected stock against actual service order. Planner regressions are in `tests/test_planner.py`.
