# Smart rebalancing and routing of shared scooters

This guide records the hackathon brief and the interfaces proposed by the five-person team as of December 1, 2026. Check the code and tests for each module's implementation status.

## Working in this repository

1. Write project documents and artifacts in English, including code comments, UI text, handoff notes, and changelog entries. Reply to the project owner in Russian.
2. Before starting a small task, choose a row from the module table below and share its contract using the template. If the task spans two modules, name both sides of the interface.
3. Check requirements against slides 15–25 of the Week 14 lecture, instructor clarifications, and the current shared benchmark format. For existing code, check behavior, callers, and tests. Call out any discrepancy with this guide.
4. The algorithms, function names, package structure, and UI below are design proposals. Record better options in [solutions_potential.md](solutions_potential.md) with the rationale, a way to test them, and the impact on other modules. You can make compatible improvements within a module independently. Coordinate changes to a shared format with its consumers and update both sides together.
5. After completing a change, record what works, the affected contract, and the checks you ran in [changelog.md](changelog.md). Keep proposals in the proposals log until implementation. Preserve the history and other contributors' entries.

### Contract for a small task

Use these five lines in the task description or handoff:

    Deliverable and owner:
    Provider → input (type, units, example):
    Output → consumer (type, example):
    Scope and failure case:
    Acceptance check (specific input → expected outcome):

Identify dependencies you can temporarily replace with a fixed example. At handoff, identify the entry point and report the check you ran.

## Brief and defense criteria

Scooter riders move between neighborhoods during the working day. In the morning, they travel from residential areas to transit hubs and universities. Daytime demand shifts toward business and leisure districts. In the evening, riders return home or travel to leisure destinations. At night, the operator prepares for the morning. Rebalance the fleet before the next period starts. The four periods are 07:00–10:00, 10:00–17:00, 17:00–22:00, and 22:00–07:00.

- Model 150–200 scooters and 2–5 vans, each with a starting position on the city map, **initially empty**, and with a capacity of 10 scooters. Represent the simplified city as a weighted graph with travel times that vary with traffic.
- Assign zones to vans, specify pickup and drop-off quantities, order the stops, and find a road path between them. Minimize total driving distance while meeting demand and respecting capacity. If a road closes while a van is moving, promptly replan the remaining path.
- For each benchmark, report the assignments, each van's route sheet with stops, roads, and times, and two final metrics: **Final metric 1** is the operation completion time (the longest van route duration, makespan, under a common start), and **Final metric 2** is the total distance traveled by all vans. Identify any unfinished work explicitly.
- The brief gives a battery range of 20–50 km (40–75 minutes) and an average rental duration of 10–12 minutes. Charging is automatic. The model may simplify the map and omit individual people and vehicles, weather, breakdowns, battery degradation, refueling, and competitors. The brief leaves demand forecasting open. We propose providing numeric target stocks as scenario inputs.
- Libraries, LLMs, and any technical stack are allowed. The course expects Introduction to AI algorithms (**algorithms not considered in the course may only be used additionally in a very limited way**), an understanding of the methodology from each team member, and compliance with its academic conduct rules. Relevant materials include Lecture 6 for A*, Lecture 5 for hill climbing, Tutorial 6 for Simulated Annealing and Tabu Search on TSP, Week 9 for Genetic Algorithms, and Tutorial 10 for Ant Colony Optimization (ACO).
- By **December 2 at 19:00**, a single PDF listing all teams must reach the Telegram chat. Include the team name and every member's IU email. Teams normally have five members. According to the slides, omission from the list means declining participation, and there is no retake.
- By **December 3 at 08:50**, one member submits `TeamName.PDF` to Moodle. Include each member's contribution (identify inactive members), algorithms, pros and cons, future work, benchmark results, any functionality used from other teams, and a **GitLab** link. GitHub hosts the working repository. The brief calls for keeping GitLab private until the deadline and making it public afterward. The team manages publication.
- **December 3 from 11:00**: in-person defenses run in two parallel queues. The schedule and rooms are announced by 10:30. Each team has up to 10 minutes for the presentation and mandatory demo, followed by 5 minutes of questions. All members attend unless officially excused.
- Of the 10 points, 3 are for the benchmark demo, 2 for methodology and algorithms, 2 for individual contributions, and 1 each for presentation quality, pros and cons, and future work. Problem-related extra functionality can earn a bonus. One team can also provide the shared benchmark for all teams.

## Shared data and prototype conventions

The proposed stack uses Python functions in a single process, with Streamlit and Plotly for visualization. The algorithms can run independently of the UI. The names below define shared concepts. File layout is an implementation decision.

| Type | Contents and meaning |
|---|---|
| Scenario | Graph, zones, vans, start time, deadline, service duration, and optional events. Independent runs can reuse the same initial snapshot. |
| Graph | Each node has an ID and coordinates. Each directed edge has an ID, endpoints, length in kilometers, and positive travel time for each period. Represent a two-way street with two directed edges. |
| Zone / Van | A zone has an ID, node_id, initial stock, and target stock. A van has an ID, starting node, capacity, and initial load (`0` by default and required to be `0` in brief scenarios). Quantities are integers. |
| Plan | A list of routes with van_id and ordered stops. Each stop has zone_id, action (pickup or dropoff), and quantity > 0. Repeat visits are allowed. An omitted van remains idle. |
| PathResult | A successful path contains ordered edge IDs, time on each edge, and total minutes and kilometers. Return a distinct unreachable status if needed. A path from a node to itself succeeds with zero length and duration. |
| RoadClosure | Minutes since the start and a list of directed edge IDs. Specify both edges to close an entire two-way street. The event becomes known at the specified time. |
| RunResult | Status, event log, actual routes and timestamps, final stocks and loads, reasons for unfinished actions, and metrics. The UI obtains the state at a selected time from the log or snapshots. |

Use minutes for durations and minutes since the common start for event timestamps. The scenario's clock time determines the traffic profile. For the demo, we propose one period per run, with the deadline at its boundary. Compute edge-entry cost from the active profile. The planner and simulator use the same calculation. The planner sees only restrictions known at the current time. Include depot returns and service time when the selected scenario requires them. The stop list records planned actions. The event log records what happened.

Example route:

~~~json
{"routes":[{"van_id":"v1","stops":[
  {"zone_id":"metro","action":"pickup","quantity":8},
  {"zone_id":"university","action":"dropoff","quantity":8}
]}]}
~~~

## Module contracts and integration points

Each row is an independent deliverable. The number in the first column identifies its owner. A small map and a fixed plan are sufficient to check an interface.

| Owner and module | Input → output | Acceptance check |
|---|---|---|
| 1 · Scenario loader | File → Scenario or an error identifying the ID and field | Flag a road with an unknown endpoint. Reject a negative travel time. |
| 1 · Zone balances | Stocks → surpluses and deficits by zone ID | Stock 24, target 10 → pick up at most 14. Stock 4, target 12 → deliver 8. |
| 1 · Scenario set | City description → small hand-worked case and a case at the scale of the brief | The small case has a known feasible plan, known final stocks, and an alternative path. |
| 2 · Candidate transfers | Working copy of stocks, van positions and availability, path finder → candidates with van, source, destination, quantity, and finish time | With surplus 14, deficit 12, and 10 free spaces, move at most 10. Skip unreachable candidates. |
| 2 · Baseline planner | Scenario, find_path → build_plan(...) → Plan | Choose the earliest-finishing transfer, breaking ties by ID. Update projected stocks and availability. Return a partial plan when no candidates remain. |
| 3 · Road cost | Graph, edge ID, entry time, known closures → travel minutes and kilometers, or entry denied | The same road has different travel times in morning and daytime scenarios. Exclude a closed road. |
| 3 · Path finder | find_path(graph, start, end, departure_min, blocked_edges) → PathResult | Find the quicker of two graph paths. For A*, use a lower bound on travel time, such as straight-line distance divided by maximum speed in consistent units. When a lower bound cannot be established, use zero, which gives Dijkstra's algorithm. |
| 3 + 5 · Rerouting | Current node, next stop, updated restrictions → remaining path or unreachable | A detour after pickup preserves the load and completed stops. If no path exists, log the missed delivery. |
| 4 · Candidate plans | Baseline Plan → neighboring plans | Move a pickup–delivery pair between vans or change the order of trips. Preserve the original plan. |
| 4 · Local improvement | improve_plan(scenario, base_plan, find_path, evaluate_plan) → Plan | Hill climbing (or course metaheuristics such as SA / Tabu Search) compares candidates using one evaluator. For a feasible plan, preserve completion, deadline, and capacity, then optimize Final metric 1 (makespan) and Final metric 2 (total distance) according to the configured objective mode (see `solutions_potential.md`). For partial plans, reduce the deficit first. |
| 5 · Stop execution | State, action → updated state or failure reason | Pickup updates zone stock and van load atomically. Respect capacity, keep stocks valid, and conserve the fleet total. A rejected operation leaves state intact. |
| 5 · Event simulation | simulate(scenario, plan, find_path, events) → RunResult | Process all vans' events chronologically. A pickup at minute 5 cannot use a delivery made at minute 40. Reordering routes in JSON preserves the result. |
| 5 · Evaluation and metrics | Run log → evaluate_plan(...) for the optimizer and a report for the UI | Van durations of 35 and 50 give makespan 50. Sum kilometers and report residual deficit, violations, lateness, and completion status separately. |
| 5 · UI and demo | Scenario, RunResult, selected step or closure → map, log, route sheets | Show current and target stocks, van loads, the closed road, detour, and actual times. Compare two plans using the same snapshot and events. |

### Execution rules

- Owners 2 and 4 work with projections. Only the simulator changes actual city state. Execute stops in order for each van. A zero-length path is valid. Loading and unloading remain separate actions.
- Use a deterministic order within a simulation minute. Process closures and completion of travel already in progress, then eligible drop-offs and pickups, then departures onto new edges. When vans compete for the same stock, process them in ID order. Preserve action order within each route. The evaluator and simulator must use identical service start and end times.
- A closure prevents new entries. A van already on the edge finishes traversing it. At the next node, request a detour if the remaining path is affected. If none exists, record the reason and let other vans continue.
- For owner 4, evaluate_plan(scenario, plan, find_path) returns metrics from the same engine, without requiring the UI or revealing future hidden events. Return a reason for an invalid plan and discard candidates that violate physical constraints. The final simulation can include closures. Label partial runs so the reported elapsed time cannot be mistaken for the completion time of all deliveries.
- The defense report includes actual stops, actions, roads, times, and reasons for deviations. Label predicted and observed values separately.

## Incremental integration

1. **End-to-end example.** Use a fixed scenario, the hand-written plan above, and a lookup table of known paths. Show a van picking up 8 scooters, a road closing, the van taking a detour, and the destination receiving 8. Check that the load is deducted only once.
2. **Road graph.** Replace the lookup table with owner 3's path finder. Rerun the small example and check an unreachable destination.
3. **Two vans.** Connect owner 2's baseline planner. Check access to shared stock over time, final stocks, and the longest route duration for makespan.
4. **Comparison.** Connect owner 4's optimizer. Keep both plans and the results of independent runs on the same scenario. Show equal results when there is no improvement.
5. **Benchmark and defense.** Use owner 1's scenarios, run the agreed shared benchmark, and save route sheets and metrics. Demonstrate a closure on the graph and explain each member's contribution.

## Notes on benchmarks.zip

The reviewed archive contains 991 standard scenarios, 9 edge cases, an evaluator, and saved baseline results. It uses a proposed synthetic format. Confirm which version the teams adopt. Use the archive to evaluate allocation and report its scoring separately from the brief's requirements.

- The archive uses Euclidean distances, a speed of 30 km/h, a common depot with mandatory return, shift and distance limits, and separate collection of low-battery scooters. Its files omit road edges and closure events. Use a graph scenario for the rerouting demo.
- Easy, medium, and hard vehicle capacities are 8, 12, and 16 respectively. Some snapshots are marked as weekends. In hard/daytime cases, total target stock exceeds available stock by 128. Preserve the original inputs when reporting comparable scores on this dataset. Label runs using the brief's capacity of 10 separately.
- The archive evaluator sums vehicle_minutes. Also compute the maximum from the individual van times. Its score includes stock deficits, uncollected low-battery scooters, and kilometers. It replays entire routes in sequence. Check shared stock availability over time with the team's simulator as well.
- The scenario owner and integration owner share responsibility for the adapter. Input is a JSON case from the chosen archive version. Output includes the original case and an ID mapping. For external evaluation, export the actual solution using the archive's routes/stops with pickup/drop/collect and depot rules. Additional collections and returns must reflect operations in the plan. Report unsupported archive features and keep the external score separate from road simulation metrics.

## Starting your module

The [implementation options](solutions_potential.md) describe candidate algorithms, when they apply, and how to compare them for all five roles. Start with one working implementation of each interface. A stronger candidate can then replace it through the same interface. If it requires an extra input or output, document the change for its producer and consumers. For example, when a method selects a shorter but slower path, the plan must retain that choice so the dispatcher can replay it.

### End-to-end example with expected results

Use this proposed fixture across all five modules. The directed roads are A→B (1 km, 2 min), B→C (1 km, 2 min), B→D (1 km, 2 min), and D→C (2 km, 3 min). One van starts at A. Zone A holds 8 scooters with a target of 0. Zone C holds 0 with a target of 8. B and D are intersections. The van starts empty, has capacity 10, and has a 10-minute deadline. Service is instantaneous and a return to base is optional and disabled in this fixture. For owners 2 and 4, picking up 8 at A and dropping off 8 at C is a feasible plan. This reduced map is for verification.

| Run | What the dispatcher sees | Expected result |
|---|---|---|
| Normal | Pickup at minute 0, arrival at B at minute 2, drop-off at C at minute 4 | 2 km, makespan 4, deficit 0 |
| Close B→C at minute 1 | The van is still on A→B when the closure occurs. At B it takes B→D→C with a load of 8, reaching D at minute 4 and C at minute 7. | 4 km, makespan 7, deficit 0, one pickup and one drop-off |
| Close B→C and B→D at minute 1 | On arrival at B, the destination is unreachable. The van retains all 8 scooters. | 1 km, deficit 8 at the deadline, status partial, no full completion time |

### Contract between the integration layer and the UI

The scenario provides the initial state. The engine receives a command with its simulation time, computes events, and returns a read-only snapshot for the UI to display. Pause and next-event controls operate independently of rendering speed. Stepping through events is sufficient for the first version.

| Object | Minimum fields | Consumer |
|---|---|---|
| Closure command | Event ID, simulation minute, directed edge IDs | The simulator applies each event once, including across redraws. |
| Log event | Time, type, and van or road ID. Cargo operations include zone, quantity, and load before and after the action. Reroutes include the reason and the remaining edges before and after the change. | Replay, verification, and route sheets |
| Van snapshot | Current node or edge with entry time and expected exit time, load, and next stop index | Map, van panel, and subsequent replanning |
| Result row | Scenario and method IDs, completed/partial/invalid status, whether the deadline was met, deficit at the deadline, kilometers, full completion time or an empty value, and reason | Comparison table and presentation |

Use different line styles for traveled and upcoming roads and mark a closed road with ×. Selecting a van shows its load, next stop, and actual event sequence. For a manual closure, save the edge ID and simulation minute. This allows both the baseline and improved plans to encounter the same incident during the defense.

**Integration acceptance.** Run all three cases above. Then check two simultaneously active vans, repeated rendering of one snapshot, and a fresh run from the original Scenario. Reordering routes in JSON or adding an idle van must preserve deliveries and metrics. A UI refresh must not reapply operations. Until the optimizer is available, use a function that returns the baseline Plan. If both plans have identical route lists, independent runs must produce identical metrics.
