---
name: simulation
description: Use for stock and load mutations, event ordering, evaluation metrics, and dispatch integration.
---

# Stop execution, chronological events and evaluation

| Owner and module | Input → output | Acceptance check |
|---|---|---|
| 5 · Stop execution | State, action → updated state or failure reason | Pickup updates zone stock and van load atomically. Respect capacity, keep stocks valid, and conserve the fleet total. A rejected operation leaves state intact. |
| 5 · Event simulation | simulate(scenario, plan, find_path, events) → RunResult | Process all vans' events chronologically. A pickup at minute 5 cannot use a delivery made at minute 40. Reordering routes in JSON preserves the result. |
| 5 · Evaluation and metrics | `evaluate_plan(scenario, plan, find_path)` → offline `RunResult` for owner 4; final `simulate` → live-event `RunResult` for dispatch and the UI | Van durations of 35 and 50 give makespan 50. Keep fleet km, deficit at deadline, completion status and deadline flag distinct. |

Trace [run_demo](../../backend/dispatch.py) into [simulate](../../backend/simulator.py). Follow a stop through service, log, frame, and final metrics. For owner 4, `evaluate_plan` uses the same engine with an empty event list; the final run uses the accepted closures. Both return the same [result and frame shape](../references/data-contracts.md#runresult-and-replay-owner-5-to-the-ui-and-evaluator).

- Owners 2 and 4 work with projections. Only the simulator changes actual city state. Execute stops in order for each van. A zero-length path is valid. Loading and unloading remain separate actions.
- Use a deterministic order within a simulation minute. Process closures and completion of travel already in progress, then eligible drop-offs and pickups, then departures onto new edges. When vans compete for the same stock, process them in ID order. Preserve action order within each route. The evaluator and simulator must use identical service start and end times.

For closures, apply the [joint rerouting contract](../routing/SKILL.md). For scoring candidates, follow the [optimizer evaluation rules](../optimization/SKILL.md). Check [RunResult](../references/data-contracts.md) and its [UI consumers](../ui/SKILL.md) when changing log events or frames.

Use the [integration scenarios](../references/integration.md) and [simulator regressions](../../tests/test_simulator.py) to verify event order, conservation, and deadline metrics. If a frame disagrees with the fixture, [locate the first incorrect event](../debugging/SKILL.md) and [capture it in a regression test](../testing/SKILL.md). For archive scoring, use the [benchmark rules](../references/benchmark.md).
