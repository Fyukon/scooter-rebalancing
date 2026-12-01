# Integration fixture and checks

Use this proposed fixture across all five modules. The directed roads are A→B (1 km, 2 min), B→C (1 km, 2 min), B→D (1 km, 2 min), and D→C (2 km, 3 min). One van starts at A. Zone A holds 8 scooters with a target of 0. Zone C holds 0 with a target of 8. B and D are intersections. The van starts empty, has capacity 10, and has a 10-minute deadline. Service is instantaneous and a return to base is optional and disabled in this fixture. For owners 2 and 4, picking up 8 at A and dropping off 8 at C is a feasible plan. This reduced map is for verification.

| Run | What the dispatcher sees | Expected result |
|---|---|---|
| Normal | Pickup at minute 0, arrival at B at minute 2, drop-off at C at minute 4 | 2 km, makespan 4, deficit 0 |
| Close B→C at minute 1 | The van is still on A→B when the closure occurs. At B it takes B→D→C with a load of 8, reaching D at minute 4 and C at minute 7. | 4 km, makespan 7, deficit 0, one pickup and one drop-off |
| Close B→C and B→D at minute 1 | On arrival at B, the destination is unreachable. The van retains all 8 scooters. | 1 km, deficit 8 at the deadline, status partial, no full completion time |

## Incremental integration

1. **End-to-end example.** Use a fixed scenario, the hand-written pickup and delivery from the fixture, and a lookup table of known paths. Show a van picking up 8 scooters, a road closing, the van taking a detour, and the destination receiving 8. Check that the load is deducted only once.
2. **Road graph.** Replace the lookup table with owner 3's path finder. Rerun the small example and check an unreachable destination.
3. **Two vans.** Connect owner 2's baseline planner. Check access to shared stock over time, final stocks, and the longest route duration for makespan.
4. **Comparison.** Connect owner 4's optimizer. Keep both plans and the results of independent runs on the same scenario. Show equal results when there is no improvement.
5. **Benchmark and defense.** Use owner 1's scenarios, run the agreed shared benchmark, and save route sheets and metrics. Demonstrate a closure on the graph and explain each member's contribution.

## Integration acceptance

Run all three fixture cases. Then check two simultaneously active vans, repeated rendering of one snapshot, and a fresh run from the original Scenario. Reordering routes in JSON or adding an idle van must preserve deliveries and metrics. A UI refresh must not reapply operations. Until the optimizer is available, use a function that returns the baseline Plan. If both plans have identical route lists, independent runs must produce identical metrics.
