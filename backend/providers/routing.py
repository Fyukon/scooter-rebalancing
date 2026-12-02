"""A* on directed demo roads with fixed travel times per run."""

from heapq import heappop, heappush
from math import inf, isfinite


def _dominates(first, second):
    return first[0] <= second[0] and first[1] <= second[1]


def _prepare_roads(graph, end, blocked):
    """Index open roads and compute a lower bound in minutes at each junction."""
    roads = graph["edges"]
    outgoing = {}
    remaining_minutes = {end: 0}
    max_minutes = 0
    float_minutes = False
    for edge_id in sorted(roads):
        edge = roads[edge_id]
        for endpoint in (edge["start"], edge["end"]):
            if endpoint not in graph["nodes"]:
                raise ValueError(f"Road {edge_id} references unknown node {endpoint}.")
        if not isfinite(edge["minutes"]) or edge["minutes"] <= 0:
            raise ValueError(f"Road {edge_id} needs a positive finite duration.")
        if not isfinite(edge["km"]) or edge["km"] < 0:
            raise ValueError(f"Road {edge_id} needs a nonnegative finite distance.")
        if edge_id not in blocked:
            origin = edge["start"]
            outgoing.setdefault(origin, []).append(edge_id)
            # A route from a non-goal node must pay for at least its first road.
            remaining_minutes[origin] = min(remaining_minutes.get(origin, inf), edge["minutes"])
            max_minutes = max(max_minutes, edge["minutes"])
            float_minutes = float_minutes or not isinstance(edge["minutes"], int)
    return outgoing, remaining_minutes, max_minutes, float_minutes


def _nodes_that_can_reach(roads, outgoing, goal):
    """Follow open roads backward from the goal."""
    incoming = {}
    for origin, edge_ids in outgoing.items():
        for edge_id in edge_ids:
            destination = roads[edge_id]["end"]
            incoming.setdefault(destination, []).append(origin)

    reachable = {goal}
    pending = [goal]
    while pending:
        for origin in incoming.get(pending.pop(), ()):
            if origin not in reachable:
                reachable.add(origin)
                pending.append(origin)
    return reachable


def find_path(graph, start, end, departure_min, blocked_edges):
    """Minimize minutes, then kilometers. The fixed period ignores departure_min."""
    roads = graph["edges"]
    unreachable = dict(status="unreachable", edges=[], minutes=[], total_minutes=None, km=0)
    if start not in graph["nodes"] or end not in graph["nodes"]:
        return unreachable
    blocked = set(blocked_edges or ())
    outgoing, remaining_minutes, max_minutes, float_minutes = _prepare_roads(graph, end, blocked)
    reachable = _nodes_that_can_reach(roads, outgoing, end)
    if start not in reachable:
        return unreachable
    # Beyond binary64's exact integer range a float road can round away whole
    # minutes. Use h = 0 if even a simple path could reach that scale.
    if float_minutes and len(remaining_minutes) * max_minutes >= 2**53:
        remaining_minutes = dict.fromkeys(remaining_minutes, 0)
    best = {start: [(0, 0)]}
    previous = {}
    queue = [(remaining_minutes[start], 0, 0, start)]
    while queue:
        _, elapsed, distance, node = heappop(queue)
        current = (elapsed, distance)
        if current not in best[node]:
            continue
        if node == end:
            path = []
            while node != start:
                node, current, edge_id = previous[node, current]
                path.append(edge_id)
            path.reverse()
            return dict(status="ok", edges=path, minutes=[roads[e]["minutes"] for e in path],
                        total_minutes=elapsed, km=distance)
        for edge_id in outgoing[node]:
            edge = roads[edge_id]
            dest = edge["end"]
            if dest not in reachable:
                continue
            cost = (elapsed + edge["minutes"], distance + edge["km"])
            candidates = best.get(dest, [])
            if float_minutes:
                # A shared suffix can round different elapsed times to a tie.
                if any(_dominates(candidate, cost) for candidate in candidates):
                    continue
                best[dest] = [candidate for candidate in candidates if not _dominates(cost, candidate)]
                best[dest].append(cost)
            elif candidates and candidates[0] <= cost:
                continue
            else:
                best[dest] = [cost]
            previous[dest, cost] = (node, current, edge_id)
            estimate = cost[0] + remaining_minutes[dest]
            heappush(queue, (estimate, *cost, dest))
    return unreachable
