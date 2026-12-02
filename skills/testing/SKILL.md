---
name: testing
description: Use when adding behavior or regression coverage.
---

# Test one observable behavior at a time

For a feature or bug fix, write a `unittest` case at the narrowest public boundary that can expose the outcome. Use the requested contract or a hand-worked fixture for the expected value. Run the new assertion **before** editing the implementation: it must fail for the intended reason. An import error is not evidence that the regression was caught. If it already passes, confirm what behavior is actually missing.

Make the smallest change that satisfies the assertion. Run that same case, then its neighboring cases. Refactor with passing tests; repeat for the next behavior. For a behavior-preserving refactor, first establish a passing check of the behavior to preserve.

| Observation | Existing home |
|---|---|
| Ordered edge IDs, equal-time tie-break, bad endpoint | [Provider tests](../../tests/test_providers.py) call `find_path` directly. |
| Load at the junction, event order, deadline deficit | [Simulator tests](../../tests/test_simulator.py) replay a small graph and inspect frames and final metrics. |
| Exact replay of the hand-written city fixtures and dispatch with the optimizer | [City tests](../../tests/test_city_examples.py) simulate `city_plan(...)` with the real router and check offline scoring and closure replay with the greedy planner. |
| Transfer selection, shared stock, deadline-limited loads, dispatch wiring | [Planner tests](../../tests/test_planner.py) call `build_plan` and `run_demo` with real providers. |

For example, `BC` closing at minute 1 must not cancel `AB` already in progress. Checking a path excludes `BC` is insufficient: the van must still reach B with its original eight scooters. Assert this in the simulator, not against calls to an internal queue. Use fresh inputs for a control run; do not generate the expected result with the algorithm under test.

From the repository root, an existing focused check and the full suite are:

```sh
python3 -m unittest -v tests.test_simulator.ReferenceSimulationTests.test_closure_reroutes_only_the_remaining_path
python3 -m unittest -v
```

For a dashboard change, check the visible behavior in the [demo](../../README.md). For packaging or transport changes, also use the [hosted build](../../README.md#build-the-shared-site). Report the exact commands and what they exercised; Python tests do not drive a browser.
