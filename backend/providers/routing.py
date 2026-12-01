"""Fastest paths for demo road graphs with fixed travel times per run."""

from heapq import heappop, heappush


def find_path(graph, start, end, departure_min, blocked_edges):
    """Return a shortest-time route through currently open directed roads."""
    roads = graph["edges"]
    outgoing = {}
    for edge_id, edge in roads.items():
        if edge_id not in blocked_edges:
            outgoing.setdefault(edge["start"], []).append(edge_id)
    best = {start: 0}
    previous = {}
    queue = [(0, start)]
    while queue:
        elapsed, node = heappop(queue)
        if elapsed != best[node]:
            continue
        if node == end:
            path = []
            while node != start:
                edge_id = previous[node]
                path.append(edge_id)
                node = roads[edge_id]["start"]
            path.reverse()
            return dict(status="ok", edges=path, minutes=[roads[e]["minutes"] for e in path],
                        total_minutes=elapsed, km=sum(roads[e]["km"] for e in path))
        for edge_id in outgoing.get(node, []):
            edge = roads[edge_id]
            arrival = elapsed + edge["minutes"]
            dest = edge["end"]
            if arrival < best.get(dest, float("inf")):
                best[dest] = arrival
                previous[dest] = edge_id
                heappush(queue, (arrival, dest))
    return dict(status="unreachable", edges=[], minutes=[], total_minutes=None, km=0)
