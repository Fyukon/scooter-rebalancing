---
name: planning
description: Use for transfer quantities, van assignment, tie-breaking, and partial baseline plans.
---

# Candidate transfers and baseline planning

| Owner and module | Input → output | Acceptance check |
|---|---|---|
| 2 · Candidate transfers | Working copy of stocks, van positions and availability, path finder → candidates with van, source, destination, quantity, and finish time | With surplus 14, deficit 12, and 10 free spaces, move at most 10. Skip unreachable legs. Price loading and unloading separately. Under fixed travel times, reduce the quantity if a smaller positive load fits the deadline. |
| 2 · Baseline planner | Scenario, find_path → build_plan(...) → Plan | Choose the earliest-finishing transfer, breaking ties by ID. Update projected stocks and availability. Return a partial plan when no candidates remain. |

Trace `run_demo → build_plan → simulate` through [dispatch](../../backend/dispatch.py) and the [planner](../../backend/providers/planner.py). The current provider returns hand-written transfers and does not price candidates; the selection rules above apply to its replacement. Work on projected state and pass an ordered [Plan](../references/data-contracts.md#plan-owner-2-to-owners-4-and-5) to the simulator or, for the improved method, to the [optimizer](../optimization/SKILL.md). If an assignment depends on a particular path, settle the [contract change](../contract-design/SKILL.md) with dispatch before relying on that choice.

Use a fixed path table to isolate assignment. For time-dependent costs and unreachable transfers, follow the [routing contract](../routing/SKILL.md). Replay the [two-van integration check](../references/integration.md) to verify projected stock against actual service order.
