"""A* on directed demo roads with fixed travel times per run."""

from fractions import Fraction
from functools import lru_cache
from heapq import heappop, heappush
from math import inf, isfinite


def _reported_total(value):
    try:
        return value.numerator if value.denominator == 1 else float(value)
    except OverflowError:
        # Replay still needs the individual edges to report where its clock fails.
        return inf


@lru_cache(maxsize=256)
def _decimal_weight(value):
    weight = Fraction(str(value))
    return weight.numerator if weight.denominator == 1 else weight


def _prepare_roads(graph, end, blocked):
    """Index open roads and compute a lower bound in minutes at each junction."""
    roads = graph["edges"]
    outgoing = {}
    remaining_minutes = {end: 0}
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
            origin, destination = edge["start"], edge["end"]
            minutes, km = edge["minutes"], edge["km"]
            minutes = minutes if isinstance(minutes, int) else _decimal_weight(minutes)
            km = km if isinstance(km, int) else _decimal_weight(km)
            outgoing.setdefault(origin, []).append((edge_id, destination, minutes, km))
            # A route from a non-goal node must pay for at least its first road.
            least = remaining_minutes.get(origin)
            if least is None or minutes < least:
                remaining_minutes[origin] = minutes
    return outgoing, remaining_minutes


def _nodes_that_can_reach(outgoing, goal):
    """Follow open roads backward from the goal."""
    incoming = {}
    for origin, edges in outgoing.items():
        for _, destination, _, _ in edges:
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
    outgoing, remaining_minutes = _prepare_roads(graph, end, blocked)
    reachable = _nodes_that_can_reach(outgoing, end)
    if start not in reachable:
        return unreachable
    best = {start: (0, 0)}
    previous = {}
    queue = [(remaining_minutes[start], 0, 0, start)]
    while queue:
        _, elapsed, distance, node = heappop(queue)
        current = (elapsed, distance)
        if current != best[node]:
            continue
        if node == end:
            path = []
            while node != start:
                node, current, edge_id = previous[node, current]
                path.append(edge_id)
            path.reverse()
            return dict(status="ok", edges=path, minutes=[roads[e]["minutes"] for e in path],
                        total_minutes=_reported_total(elapsed), km=_reported_total(distance))
        for edge_id, dest, minutes, km in outgoing[node]:
            if dest not in reachable:
                continue
            cost = (elapsed + minutes, distance + km)
            if dest in best and best[dest] <= cost:
                continue
            best[dest] = cost
            previous[dest, cost] = (node, current, edge_id)
            estimate = cost[0] + remaining_minutes[dest]
            heappush(queue, (estimate, *cost, dest))
    return unreachable
