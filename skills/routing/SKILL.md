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

Trace the callback from [dispatch](../../backend/dispatch.py) into [simulate](../../backend/simulator.py) and the [path provider](../../backend/providers/routing.py). The simulator uses the [PathResult handoff](../references/data-contracts.md#pathresult-owner-3-to-planning-optimization-and-simulation) for each required path search. Planning and optimization receive the callback too, but the fixture providers do not call it. Directed roads have fixed positive travel times for the selected period; the demo does not switch traffic periods within a run.

The demo router implements A* from [Lecture 6 and Assignment 1](../../reference/course_algorithms/README.md). A reverse breadth-first search from the destination counts the fewest open roads still needed. Every one takes at least the minimum open-road duration; their product is a lower bound in minutes. A* ranks the frontier by elapsed time plus that bound, but compares routes using actual `(minutes, km)`. Nodes absent from the reverse search cannot reach the goal. The router never reads display coordinates.

A closure prevents new entries. A van already on the edge finishes traversing it. At the next node, request a detour if the remaining path is affected. If none exists, record the reason and let other vans continue.

For fractional times, add each minimum-duration hop to the elapsed minutes in travel order: grouping them can round above the actual trip and lose the kilometer tie-break. If the path-length bound reaches the scale where floats cannot represent every whole minute, use a zero time estimate for the remaining leg instead.

Run the [three fixture cases](../references/integration.md) through the [simulator](../simulation/SKILL.md) so the check covers cargo and stop history as well as the returned edges.
