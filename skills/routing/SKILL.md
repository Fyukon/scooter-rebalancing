---
name: routing
description: Use for edge-entry costs, fastest paths, closures, and detours from the next node.
---

# Road costs, pathfinding and rerouting

| Owner and module | Input → output | Acceptance check |
|---|---|---|
| 3 · Road cost | Graph, edge ID, entry time, known closures → travel minutes and kilometers, or entry denied | The same road has different travel times in morning and daytime scenarios. Exclude a closed road. |
| 3 · Path finder | find_path(graph, start, end, departure_min, blocked_edges) → PathResult | Find the quicker of two graph paths. For A*, use a lower bound on travel time, such as straight-line distance divided by maximum speed in consistent units. When a lower bound cannot be established, use zero, which gives Dijkstra's algorithm. |
| 3 + 5 · Rerouting | Current node, next stop, updated restrictions → remaining path or unreachable | A detour after pickup preserves the load and completed stops. If no path exists, log the missed delivery. |

Trace the callback from [dispatch](../../backend/dispatch.py) into [simulate](../../backend/simulator.py) and the [path provider](../../backend/providers/routing.py). The current provider uses Dijkstra on open directed roads with fixed positive travel times for the selected period and breaks equal-time ties by distance. Match the [PathResult and traffic conventions](../references/data-contracts.md) when replacing it.

A closure prevents new entries. A van already on the edge finishes traversing it. At the next node, request a detour if the remaining path is affected. If none exists, record the reason and let other vans continue.

Run the [three fixture cases](../references/integration.md) through the [simulator](../simulation/SKILL.md) so the check covers cargo and stop history as well as the returned edges.
