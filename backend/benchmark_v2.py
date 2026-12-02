"""Export the team's replay in both Benchmark V2 solution formats."""

from fractions import Fraction
from functools import partial
from math import inf, nextafter

from backend.dispatch import plan_dispatch
from backend.providers.optimizer import reassign_trips
from backend.providers.routing import find_path
from backend.simulator import FleetDistanceError, simulate


_EVALUATOR_EPS = 1e-9


def _closure_minute(at_minute):
    # Match the evaluator's at_minute <= minute + EPS on the simulator's exact clock.
    # IEEE 754 addition rounds to at_minute starting at the midpoint below it.
    previous = nextafter(at_minute, 0)
    boundary = (Fraction(at_minute) + Fraction(previous)) / 2 - Fraction(_EVALUATOR_EPS)
    minute = max(0.0, float(boundary))
    return minute if minute + _EVALUATOR_EPS >= at_minute else nextafter(minute, inf)


def _scenario(case):
    period = case["period"]
    return {
        "id": case["id"],
        "graph": {
            "nodes": {node["id"]: {} for node in case["nodes"]},
            "edges": {
                edge["id"]: {
                    "start": edge["from"], "end": edge["to"],
                    "km": edge["distance_km"], "minutes": edge["travel_minutes"][period],
                }
                for edge in case["edges"]
            },
        },
        "zones": {
            station["id"]: {
                "node_id": station["node_id"], "stock": station["available"], "target": station["target"],
            }
            for station in case["stations"]
        },
        "vans": {
            truck["id"]: {
                "node_id": truck["start_node_id"], "capacity": truck["capacity"], "load": truck["initial_load"],
            }
            for truck in case["trucks"]
        },
        "deadline_min": case["deadline_minutes"],
        "service_minutes_per_scooter": 0,
    }


def _submission_stop(zone_id, action, quantity):
    return {"station_id": zone_id, "pickup" if action == "pickup" else "drop": quantity}


def solve(case, *, optimize=True, adaptive=True):
    """Return the actual route, pre-departure stops and online decisions."""
    scenario = _scenario(case)
    paths = {}

    def route(graph, start, end, departure_min, blocked):
        # The router uses one fixed period, so queries with different times can share the result.
        key = (start, end, blocked)
        if key not in paths:
            paths[key] = find_path(graph, start, end, departure_min, blocked)
        return paths[key]

    try:
        plan = plan_dispatch(scenario, route, optimize=optimize)
    except FleetDistanceError as exc:
        # The evaluator can still route the unoptimized stops independently.
        if not optimize:
            raise
        _, baseline_stops, _ = solve(case, optimize=False)
        return {"error": f"{case['id']}: {exc}"}, baseline_stops, []
    stops_only = {"routes": [
        {
            "truck_id": van["van_id"],
            "stops": [_submission_stop(stop["zone_id"], stop["action"], stop["quantity"]) for stop in van["stops"]],
        }
        for van in plan["routes"]
    ]}
    closures = [
        {"id": f"closure-{index}", "minute": _closure_minute(event["at_minute"]), "edges": event["edge_ids"]}
        for index, event in enumerate(case["events"])
    ]
    try:
        replay = simulate(scenario, plan, route, closures,
                          reassign=partial(reassign_trips, allow_idle=False) if optimize and adaptive else None)
    except ValueError as exc:
        return {"error": f"{case['id']}: {exc}"}, stops_only, []
    if replay["status"] == "invalid":
        return {"error": f"{case['id']}: {replay['reason']}"}, stops_only, []

    roads = scenario["graph"]["edges"]
    final_routes = replay["frames"][-1].get("routes", plan["routes"])
    stops = {van["van_id"]: [] for van in final_routes}
    legs = {truck_id: [] for truck_id in stops}
    decisions = []
    reported_minutes = {cmd["minute"]: event["at_minute"] for cmd, event in zip(closures, case["events"])}
    for frame in replay["frames"]:
        for event in frame["events"]:
            action = event["kind"]
            if action == "arrive":
                legs[event["van_id"]].append(event["edge_id"])
            elif action in ("pickup", "dropoff"):
                truck_id = event["van_id"]
                stops[truck_id].append({
                    **_submission_stop(event["zone_id"], action, event["quantity"]), "edge_ids": legs[truck_id],
                })
                legs[truck_id] = []
            elif action == "reassign":
                decisions.append({"kind": action, "at_minute": reported_minutes[event["minute"]],
                                  "before": event["before"], "after": event["after"]})
            elif action == "reroute":
                before = event["remaining_edges_before"]
                decisions.append({
                    "truck_id": event["van_id"], "at_minute": event["minute"],
                    "node_id": roads[before[0]]["start"],
                    "closed_edge_ids": sorted(set(before).intersection(frame["blocked_edges"])),
                    "previous_edge_ids": before,
                    "new_edge_ids": event["remaining_edges_after"],
                })

    explicit_routes = []
    for van in final_routes:
        truck_id = van["van_id"]
        delivered_stops = stops[truck_id]
        if len(delivered_stops) != len(van["stops"]):
            error = f"{case['id']}: {truck_id} could not reach every planned stop. {replay['reason']}"
            return {"error": error}, stops_only, decisions
        explicit_routes.append({"truck_id": truck_id, "stops": delivered_stops})

    return {"routes": explicit_routes}, stops_only, decisions
