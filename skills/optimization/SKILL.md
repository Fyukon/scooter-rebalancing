---
name: optimization
description: Use for generating neighbors, scoring feasible or partial plans, and preserving the baseline.
---

# Candidate plans and local improvement

| Owner and module | Input → output | Acceptance check |
|---|---|---|
| 4 · Candidate plans | Baseline Plan → neighboring plans | Move a pickup–delivery pair between vans or change the order of trips. Preserve the original plan. |
| 4 · Local improvement | improve_plan(scenario, base_plan, find_path, evaluate_plan) → Plan | Hill climbing compares candidates using one evaluator. For a feasible plan, preserve completion, deadline, and capacity, then reduce distance, using makespan to break ties. For partial plans, reduce the deficit first. |

Trace the improved branch of [run_demo](../../backend/dispatch.py) through [improve_plan](../../backend/providers/optimizer.py) to the final simulation. The current optimizer returns a deep copy. For a candidate, call the supplied [evaluate_plan](../../backend/simulator.py) on the projected plan.

For owner 4, evaluate_plan(scenario, plan, find_path) returns metrics from the same engine, without requiring the UI or revealing future hidden events. Return a reason for an invalid plan and discard candidates that violate physical constraints. The final simulation can include closures. Label partial runs so the reported elapsed time cannot be mistaken for the completion time of all deliveries.

Use the [independent-run comparison](../references/integration.md) for the unchanged-plan case. Check [Plan](../references/data-contracts.md) compatibility if the optimizer makes a routing choice that the dispatcher must retain.
