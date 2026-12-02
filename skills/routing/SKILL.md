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

The router uses A* to find the fastest open path. Every path from a non-goal node starts with an open outgoing road. The shortest travel time among those roads gives a lower bound on remaining minutes. At the goal the estimate is zero. Before searching, follow open roads backward from the goal to find which junctions can reach it. A* only explores those junctions. A* ranks candidates by elapsed time plus the bound and compares completed paths by actual (minutes, km).

A closure prevents new entries. A van already on the edge finishes traversing it. At the next node, request a detour if the remaining path is affected. If none exists, record the reason and let other vans continue.

A* adds durations and distances exactly as represented by their decimal inputs. Its lower bound uses the same minute weights. Equal travel times favor the shorter distance, so each junction needs only the best pair of totals. The public totals are numbers. Replay rounds each event timestamp separately, which can matter at extreme precision.

Run the [three fixture cases](../references/integration.md) through the [simulator](../simulation/SKILL.md) so the check covers cargo and stop history as well as the returned edges.
