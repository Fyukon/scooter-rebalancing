# External benchmark and adapter

Use [Benchmark v2](../../docs/benchmark-v2.md) for the current graph-based replay. The audit below applies only to the earlier archive.

## Legacy archive

The December 1 [PR #5 audit](https://github.com/Fyukon/scooter-rebalancing/pull/5) records the scenario counts and scoring rules below. To reproduce the counts, request `benchmarks.zip` from the PR author through the team’s private channel. The verified copy has SHA-256 `680b4d55b9619baac17385a8ef12834a83fa0b804f02e243edd1293334e04c4c`. Run `shasum -a 256 benchmarks.zip` before comparing results; the ZIP is not redistributed in this repository.

That snapshot contains 991 standard scenarios, 9 edge cases, an evaluator and saved baseline results. Confirm which version the teams adopt. Report archive scores separately from the brief’s requirements.

- The archive uses Euclidean distances, a speed of 30 km/h, a common depot with mandatory return, shift and distance limits, and separate collection of low-battery scooters. Its files omit road edges and closure events. Use a graph scenario for the rerouting demo.
- Easy, medium, and hard vehicle capacities are 8, 12, and 16 respectively. The 991 standard cases include 499 weekend and 492 weekday snapshots; the nine edge cases omit this label. In all 83 hard/daytime cases, total target stock exceeds available stock by 128. Preserve the original inputs when reporting comparable scores on this dataset. Label runs using the brief's capacity of 10 separately.
- The evaluator sums route durations in `vehicle_minutes`. For common-start route duration use the maximum of `routes[].minutes` (zero for no routes). For example, route times of 35 and 50 minutes give 85 vehicle-minutes and a 50-minute last arrival. If demand is unfinished, label that maximum as time spent on the submitted routes. It cannot certify full task completion.
- Across the supplied cases, `score = 100 × unmet_target + 50 × uncollected + distance_km`. Lower is better. A one-scooter reduction in shortage can therefore lose on archive score if it costs more than 100 additional km and collection is unchanged. Record the component metrics alongside the score. The archive replays whole routes in list order; a delivery written first may supply a pickup that would occur earlier on a common clock. Check shared stock chronologically in the road simulator.
- The proposed adapter belongs to the scenario and integration owners. The current demo accepts named presets and supports pickup and drop-off. It cannot run archive JSON or execute battery collection directly. Input is a JSON case from the chosen archive version. Output includes the original case and an ID mapping. For external evaluation, export the actual solution using the archive's routes/stops with pickup/drop/collect and depot rules. Additional collections and returns must reflect operations in the plan. Report unsupported archive features and keep the external score separate from road simulation metrics.
