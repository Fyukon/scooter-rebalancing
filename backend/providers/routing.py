"""Fastest paths for demo road graphs with fixed travel times per run."""

from heapq import heappop, heappush
from math import inf, isfinite


def find_path(graph, start, end, departure_min, blocked_edges):
    """Minimize minutes, then kilometers. The fixed period ignores departure_min."""
    roads = graph["edges"]
    unreachable = dict(status="unreachable", edges=[], minutes=[], total_minutes=None, km=0)
    if start not in graph["nodes"] or end not in graph["nodes"]:
        return unreachable
    blocked = set(blocked_edges or ())
    outgoing = {}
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
    best = {start: (0, 0)}
    previous = {}
    queue = [(0, 0, start)]
    while queue:
        elapsed, distance, node = heappop(queue)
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
            if cost < best.get(dest, (inf, inf)):
                best[dest] = cost
                previous[dest] = edge_id
                heappush(queue, (*cost, dest))
    return unreachable
