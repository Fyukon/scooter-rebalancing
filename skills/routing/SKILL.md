---
name: routing
description: Use for edge-entry costs, fastest paths, closures, and detours from the next node.
---

# Road costs, pathfinding and rerouting

| Owner and module | Input → output | Acceptance check |
|---|---|---|
| 3 · Road cost | Graph, edge ID, entry time, known closures → travel minutes and kilometers, or entry denied | The same road has different travel times in morning and daytime scenarios. Exclude a closed road. |
| 3 · Path finder | find_path(graph, start, end, departure_min, blocked_edges) → PathResult | Find the quicker open path. If both take the same time, return the shorter one in kilometers. |
| 3 + 5 · Rerouting | Current node, next stop, updated restrictions → remaining path or unreachable | A detour after pickup preserves the load and completed stops. If no path exists, log the missed delivery. |

Trace the callback from [dispatch](../../backend/dispatch.py) into [simulate](../../backend/simulator.py) and the [path provider](../../backend/providers/routing.py). The simulator uses the [PathResult handoff](../references/data-contracts.md#pathresult-owner-3-to-planning-optimization-and-simulation) for each required path search. Planning and optimization receive the callback too, but the fixture providers do not call it. The demo uses Dijkstra on open directed roads with fixed positive travel times for the selected period; it does not switch traffic periods within a run.

The planned router is A* from [Lecture 6 and Assignment 1](../../reference/course_algorithms/README.md); the demo does not implement it. Rank frontier nodes by elapsed minutes plus a lower bound on remaining minutes. Check the [geometry requirements](../../reference/course_algorithms/README.md#geometry-check-for-a) before deriving that bound from map coordinates. Preserve the [PathResult and traffic conventions](../references/data-contracts.md), including unreachable results.

A closure prevents new entries. A van already on the edge finishes traversing it. At the next node, request a detour if the remaining path is affected. If none exists, record the reason and let other vans continue.

Run the [three fixture cases](../references/integration.md) through the [simulator](../simulation/SKILL.md) so the check covers cargo and stop history as well as the returned edges.
