# Shared data and prototype conventions

The integration prototype uses Python functions in a single process and a browser dashboard served locally by server.py. See [README.md](../../README.md) to start the demo. The algorithms can run independently of the UI. The names below define shared concepts. File layout is an implementation decision.

| Type | Contents and meaning |
|---|---|
| Scenario | Graph, zones, vans, start time, deadline, service duration, and optional events. Independent runs can reuse the same initial snapshot. |
| Graph | Each node has an ID and coordinates. Each directed edge has an ID, endpoints, length in kilometers, and positive travel time for each period. Represent a two-way street with two directed edges. |
| Zone / Van | A zone has an ID, node_id, initial stock, and target stock. A van has an ID, starting node, capacity, and initial load (default 0; brief Slide 22 specifies initially empty vans). Quantities are integers. |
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
