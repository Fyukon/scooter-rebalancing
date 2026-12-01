"""A* on directed demo roads with fixed travel times per run."""

from collections import deque
from heapq import heappop, heappush
from math import inf, isfinite


def _remaining_hops(incoming, goal):
    """Minimum number of open roads to the goal, independent of display coordinates."""
    hops = {goal: 0}
    queue = deque([goal])
    while queue:
        node = queue.popleft()
        for parent in incoming.get(node, ()):
            if parent not in hops:
                hops[parent] = hops[node] + 1
                queue.append(parent)
    return hops


def _estimated_minutes(elapsed, hops, min_minutes):
    if not min_minutes:
        return elapsed
    if isinstance(elapsed, int) and isinstance(min_minutes, int):
        return elapsed + hops * min_minutes
    # Match the route's edge-by-edge rounding: g + (hops * step) can round
    # above an equally fast route and hide its shorter distance.
    for _ in range(hops):
        elapsed += min_minutes
    return elapsed


def find_path(graph, start, end, departure_min, blocked_edges):
    """Minimize minutes, then kilometers. The fixed period ignores departure_min."""
    roads = graph["edges"]
    unreachable = dict(status="unreachable", edges=[], minutes=[], total_minutes=None, km=0)
    if start not in graph["nodes"] or end not in graph["nodes"]:
        return unreachable
    blocked = set(blocked_edges or ())
    outgoing = {}
    incoming = {}
    min_minutes = inf
    max_minutes = 0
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
            outgoing.setdefault(edge["start"], []).append(edge_id)
            incoming.setdefault(edge["end"], []).append(edge["start"])
            min_minutes = min(min_minutes, edge["minutes"])
            max_minutes = max(max_minutes, edge["minutes"])
    hops = _remaining_hops(incoming, end)
    if start not in hops:
        return unreachable
    # Beyond binary64's exact integer range a float road can round away whole
    # minutes. Use h = 0 if even a simple path could reach that scale.
    if len(hops) * max_minutes >= 2**53:
        min_minutes = 0
    best = {start: (0, 0)}
    previous = {}
    queue = [(_estimated_minutes(0, hops[start], min_minutes), 0, 0, start)]
    while queue:
        _, elapsed, distance, node = heappop(queue)
        if (elapsed, distance) != best[node]:
            continue
        if node == end:
            path = []
            while node != start:
                edge_id = previous[node]
                path.append(edge_id)
                node = roads[edge_id]["start"]
            path.reverse()
            return dict(status="ok", edges=path, minutes=[roads[e]["minutes"] for e in path],
                        total_minutes=elapsed, km=distance)
        for edge_id in outgoing.get(node, []):
            edge = roads[edge_id]
            cost = (elapsed + edge["minutes"], distance + edge["km"])
            dest = edge["end"]
            if dest in hops and cost < best.get(dest, (inf, inf)):
                best[dest] = cost
                previous[dest] = edge_id
                estimate = _estimated_minutes(cost[0], hops[dest], min_minutes)
                heappush(queue, (estimate, *cost, dest))
    return unreachable
