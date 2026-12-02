# Shared data and provider contracts

These are the dictionaries and callbacks wired by [run_demo](../../backend/dispatch.py). Names such as `Plan` describe JSON-compatible shapes, not Python classes. IDs are strings, quantities are whole scooters, distances are km, and timestamps are minutes since simulation start (fractions allowed). The [integration fixture](integration.md) follows one request across all five owners.

## Scenario from owner 1 for owners 2 through 5

[load_scenario(preset)](../../backend/providers/scenario.py) returns a fresh `dict`. Dispatch passes it to planning, optimization and simulation; its graph goes to routing. The UI receives the initial scenario unchanged.

| Key | Shape and meaning |
|---|---|
| `id`, `graph` | `id` names the scenario; `graph.nodes` maps node ID to `{x, y, label}` (display coordinates). `graph.edges` maps directed edge ID to `{start, end, km, minutes}`. Endpoints are node IDs; distances are finite and nonnegative; durations are finite and positive. A reverse road needs its own edge. |
| `zones` | Zone ID → `{node_id, stock, target}`. `stock - target` is available surplus if positive and unmet demand if negative. A zone ID need not equal its node ID. |
| `vans` | Van ID → `{node_id, capacity, load}`. Counts are in scooters; the brief's vans start empty with capacity 10. |
| `deadline_min`, `service_minutes_per_scooter` | Time limit and duration of service per scooter. Servicing a stop takes the rate times its quantity. |

[load_scenario_file(path)](../../backend/scenario_io.py) reads a UTF-8 JSON file containing one `Scenario` and returns a fresh dictionary. It raises `ValueError` with the filename and a field path for schema errors (for example, `graph.edges.BC.end`). Missing `label` uses the node ID in the dashboard. Missing `load` and `service_minutes_per_scooter` default to zero in the simulator. Set `graph.basemap` to `"innopolis"` to use the city backdrop with matching display coordinates. Directed road distances and travel times remain explicit inputs.

The file loader is a Python entry point. [Run a custom file with an explicit plan](../scenario/SKILL.md#run-a-custom-file) whose IDs match the scenario. The dispatch API still selects named presets, with closure commands supplied separately. Each scenario carries travel times for one period. See the [benchmark adapter proposal](benchmark.md) for the external archive format.

[compute_balances(scenario)](../../backend/providers/scenario.py) returns `(surplus, deficit)` as fresh dictionaries keyed by zone ID. Counts are positive integers and zones at their initial target appear in neither. Planning can update these projections while keeping the initial scenario intact.

## Plan: owner 2 to owners 4 and 5

[build_plan(scenario, find_path)](../../backend/providers/planner.py) returns a `dict` of ordered stops, not paths or actual deliveries. It prices candidate transfers with the supplied router and commits them greedily by earliest finish. For example:

```json
{"routes":[{"van_id":"v1","stops":[{"zone_id":"A","action":"pickup","quantity":8},{"zone_id":"C","action":"dropoff","quantity":8}]}]}
```

The return value contains only the routes. The evaluator reports any outstanding demand. A van has at most one route; omitted vans are idle. Repeat visits are valid. Each stop names an existing zone, one of the two actions above, and a positive integer `quantity`. The greedy planner reserves projected quantities. During execution, a pickup reserves available stock at service start and transfers it to the van at service completion. The [allocation algorithm](../planning/SKILL.md) returns a partial plan if no feasible transfer remains. A malformed stop, insufficient stock or a capacity violation produces an `invalid` simulation result, not a successful partial delivery.

## PathResult: owner 3 to planning, optimization and simulation

[find_path(graph, start, end, departure_min, blocked_edges)](../../backend/providers/routing.py) takes **node** IDs and the IDs of roads closed at departure. The simulator calls it at a junction; the planner and optimizer receive the same callback for pricing future candidates. The [A* router](../routing/SKILL.md) uses fixed travel times per run and breaks equal-minute ties by km. Node IDs and road weights suffice for routing; coordinates are for display.

- Success: `{"status":"ok","edges":["BD","DC"],"minutes":[2,3],"total_minutes":5,"km":3}`. Durations correspond one-to-one with contiguous, open, directed edges. A known node to itself succeeds with empty lists and zero totals.
- No path or unknown endpoint in the request: `status="unreachable"`, empty `edges` and `minutes`, `total_minutes=None`, `km=0`. Malformed roads, such as a road referencing an undeclared node, can raise `ValueError`. A bad traversal returned to the simulator yields an `invalid` run; a genuinely unreachable stop leaves the van's cargo aboard.

## Evaluation and improved plan between owners 4 and 5

[evaluate_plan(scenario, plan, find_path)](../../backend/simulator.py) runs the same simulator with an **empty closure list**. It returns the full `RunResult` described below, not a score or just a number. The optimizer can read `status`, `deadline_met`, `deficit_at_deadline`, `distance_km`, `makespan_min` and `reason`; future closures are unavailable to it. An impossible drop-off produces `invalid` and a reason; a physically valid run can be `partial` or finish late.

[improve_plan(scenario, base_plan, find_path, evaluate_plan)](../../backend/providers/optimizer.py) returns the same `Plan` shape to dispatch. It keeps the input independent and passes each candidate to the supplied evaluator with the same router. [Hill climbing](../optimization/SKILL.md) rejects invalid candidates and prefers on-time completion. When the starting plan completes, candidates cannot exceed its forecast finish time. Within on-time plans it compares distance, then makespan. For simulator results it compares exact sums of the traversed road lengths, interpreting fractional inputs by their decimal spelling. The replay still exposes a JSON number in `distance_km`, using an exact integer for whole totals and a float for fractional totals. In Python the fractional price carries its exact sum. An evaluator wrapper preserves precision by forwarding the price unchanged. A custom evaluator can replace it with its own numeric price, even when the rounded values match. Serializing to JSON retains only the public number. An out-of-range fleet distance disqualifies a candidate. If the baseline exceeds the range, the caller receives the error. For late or partial plans it compares deadline deficit, final deficit, distance, then makespan if available. Final dispatch simulates the selected plan with the actual events. Adaptive replay emits a `reassign` event containing `before` and `after` stop lists by affected van. From that frame onward, `frame.routes` supersedes the initial assignments. Earlier frames retain their original assignments.

## Closure command: owners 1 and 5 to dispatch and simulation

[preset_events](../../backend/providers/scenario.py) supplies preset incidents; the [dashboard](../../frontend/app.js) sends manual ones in `events`, e.g. `{"id":"manual-1","minute":1,"edges":["BC"]}`. `id` is nonempty, `minute` finite and nonnegative, and `edges` a nonempty list of directed road IDs. Dispatch ignores an identical repeat, rejects a conflicting ID or unknown edge with `ValueError`, and passes accepted events separately from the scenario to `simulate`. The simulator only blocks new entries at or after the event minute; a van already on a road finishes it.

## RunResult and replay: owner 5 to the UI (and evaluator)

[simulate(scenario, plan, find_path, events)](../../backend/simulator.py) returns a fresh result without changing its inputs. `status` is `completed`, `partial` or `invalid`; `reason` is text or `None`. `distance_km` sums fleet distance. If the total exceeds the largest finite number supported by browser replay, simulation raises `ValueError`. `makespan_min` is the last completion time, or `None` when work is unfinished. `deadline_met` is independent of completion: late completion has a numeric makespan and a false deadline flag. `deficit_at_deadline` sums positive zone shortages at the deadline, or at completion if earlier. Completion requires all assigned stops to finish successfully and every stock to reach at least its target. On a balanced case with empty starting vans, conservation then implies exact target stocks and empty vans. An unbalanced case can finish with surplus stock.

- `frames` is chronological. Each frame has `minute`, `stocks` by zone ID, `blocked_edges`, `vans` by van ID and `events` for that minute. Stock plus onboard cargo is conserved in a valid rebalancing run. Read final stocks and loads from the last frame.
- A van snapshot has `node_id` or `edge_id`, `entry_min`, `exit_min`, `load`, `next_stop_index`, `remaining_edges` and `traveled_edges`. Each event has `kind`, `minute` and `message`. Cargo events include `van_id`, `zone_id`, `quantity`, `load_before` and `load_after`; reroutes include `reason`, `remaining_edges_before` and `remaining_edges_after`. Use arrival events for roads actually traversed.
- The UI sends `{preset, method, events}` to `requestRun` and receives `{scenario, method, plan, events, result}`. The [local server](../../server.py) and [hosted worker](../../hosting/worker.js) both call `run_demo`. A rejected dispatch request becomes an HTTP 400 error object locally or a worker error message when hosted; both transports reject the request. A valid reply with `result.status="partial"` is still replayable. Redrawing a frame never executes a stop.
