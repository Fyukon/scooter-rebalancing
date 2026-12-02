---
name: optimization
description: Use for generating neighbors, scoring feasible or partial plans, and preserving the baseline.
---

# Candidate plans and local improvement

| Owner and module | Input → output | Acceptance check |
|---|---|---|
| 4 · Candidate plans | Baseline Plan → neighboring plans | Move a pickup–delivery pair between vans or change the order of trips. Preserve the original plan. |
| 4 · Local improvement | improve_plan(scenario, base_plan, find_path, evaluate_plan) → Plan | Hill climbing compares candidates using one evaluator. For a feasible plan, preserve completion, deadline, capacity and the initial forecast finish-time ceiling, then reduce distance, using makespan to break ties. For partial plans, reduce the deficit first. |

Trace the default branch of [plan_dispatch](../../backend/dispatch.py) through [improve_plan](../../backend/providers/optimizer.py) to the final simulation. The optimizer starts from an independent copy. For routes composed of adjacent equal-quantity pickup and drop-off pairs, it swaps two trips or relocates one trip to a boundary in another paired route, including an idle van. Each round keeps the best strict improvement. Search stops when a round finds none or the budget of 256 evaluations, including the baseline, runs out. See the [evaluation and plan handoff](../references/data-contracts.md#evaluation-and-improved-plan-between-owners-4-and-5) and [measured dispatch results](../../docs/optimization-results.md).

After a new closure, `reassign_trips` freezes the completed and started pairs. The shared simulator forecasts each candidate from the current state with only the roads already closed. The unchanged continuation sets a new time ceiling when it can finish. Each search uses a fresh budget.

For an offline candidate, call the supplied [evaluate_plan](../../backend/simulator.py) with the scenario, projected plan and router. It returns a full `RunResult`, including `status` and `reason`, without revealing future events. Discard invalid candidates before comparing distances. Return the selected `Plan`, not the evaluation; dispatch runs it again with the actual closures. Check the [worked example](../references/integration.md#follow-one-dispatch-across-all-five-owners) for two different results from the same stop list.

Use the [independent-run comparison](../references/integration.md) for the unchanged-plan case. Check [Plan](../references/data-contracts.md) compatibility if the optimizer makes a routing choice that the dispatcher must retain.
