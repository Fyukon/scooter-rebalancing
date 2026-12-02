from collections import deque
from copy import deepcopy
from itertools import combinations, islice
from math import inf

from backend.simulator import FleetDistanceError, _ranking_distance


_MAX_EVALUATIONS = 256  # Includes the baseline evaluation.


def _score(scenario, result):
    if result["status"] == "invalid":
        return None

    distance = _ranking_distance(result)
    makespan = result["makespan_min"]
    if result["deadline_met"]:
        return (0, distance, makespan)

    frames = result.get("frames")
    stocks = frames[-1].get("stocks") if frames else None
    final_deficit = 0 if result["status"] == "completed" else inf
    if stocks is not None:
        final_deficit = sum(
            max(0, zone["target"] - stocks[zone_id])
            for zone_id, zone in scenario["zones"].items()
        )
    return (1, result["deficit_at_deadline"], final_deficit, distance,
            inf if makespan is None else makespan)


def _has_paired_stops(stops):
    return len(stops) % 2 == 0 and all(
        pickup["action"] == "pickup" and dropoff["action"] == "dropoff"
        and pickup["quantity"] == dropoff["quantity"]
        for pickup, dropoff in zip(stops[::2], stops[1::2])
    )


def _swap_candidate(plan, route_index, left, right):
    candidate = deepcopy(plan)
    stops = candidate["routes"][route_index]["stops"]
    stops[left:left + 2], stops[right:right + 2] = (
        stops[right:right + 2], stops[left:left + 2],
    )
    return candidate


def _swaps(plan, route_index):
    original_stops = plan["routes"][route_index]["stops"]
    first_trip = original_stops[:2]
    if all(original_stops[i:i + 2] == first_trip for i in range(2, len(original_stops), 2)):
        return
    for left, right in combinations(range(0, len(original_stops), 2), 2):
        if original_stops[left:left + 2] == original_stops[right:right + 2]:
            continue
        yield _swap_candidate(plan, route_index, left, right)


def _relocation_candidate(plan, route_index, pickup, receiver_id, receiver_index, position):
    candidate = deepcopy(plan)
    routes = candidate["routes"]
    source = routes[route_index]["stops"]
    moved = source[pickup:pickup + 2]
    del source[pickup:pickup + 2]
    if receiver_index is None:
        routes.append({"van_id": receiver_id, "stops": moved})
    else:
        routes[receiver_index]["stops"][position:position] = moved
    return candidate


def _relocations(plan, route_index, receiver_id, receiver_index):
    routes = plan["routes"]
    original_stops = routes[route_index]["stops"]
    receiving_stops = [] if receiver_index is None else routes[receiver_index]["stops"]
    for pickup in range(0, len(original_stops), 2):
        trip = original_stops[pickup:pickup + 2]
        # Neighboring identical trips are interchangeable when removed or inserted.
        if pickup and trip == original_stops[pickup - 2:pickup]:
            continue
        for position in range(0, len(receiving_stops) + 1, 2):
            if position and trip == receiving_stops[position - 2:position]:
                continue
            yield _relocation_candidate(
                plan, route_index, pickup, receiver_id, receiver_index, position,
            )


def _neighbor_streams(plan, vans):
    routes = plan["routes"]
    route_indices = {route["van_id"]: index for index, route in enumerate(routes)}
    paired = {
        van_id: index for van_id, index in route_indices.items()
        if _has_paired_stops(routes[index]["stops"])
    }
    receivers = paired | dict.fromkeys(sorted(vans.keys() - route_indices.keys()))

    for index in paired.values():
        yield _swaps(plan, index)
        for van_id, receiver_index in receivers.items():
            if receiver_index != index:
                yield _relocations(plan, index, van_id, receiver_index)


def _neighbors(plan, vans):
    active = deque()
    for stream in _neighbor_streams(plan, vans):
        if (candidate := next(stream, None)) is not None:
            active.append(stream)
            yield candidate
    while active:
        stream = active.popleft()
        if (candidate := next(stream, None)) is not None:
            active.append(stream)
            yield candidate


def improve_plan(scenario, base_plan, find_path, evaluate_plan):
    """Repeat the best improving move within a fixed simulation budget."""
    best_plan = deepcopy(base_plan)
    initial = evaluate_plan(scenario, best_plan, find_path)
    finish_limit = initial["makespan_min"] if initial["status"] == "completed" else None
    best_score = _score(scenario, initial)
    del initial
    if best_score is None:
        return best_plan

    remaining = _MAX_EVALUATIONS - 1
    while remaining > 0:
        starting_score = best_score
        for candidate in islice(_neighbors(best_plan, scenario["vans"]), remaining):
            remaining -= 1
            try:
                result = evaluate_plan(scenario, candidate, find_path)
            except FleetDistanceError:
                continue
            if finish_limit is not None and (result.get("makespan_min") is None
                                             or result["makespan_min"] > finish_limit):
                continue
            score = _score(scenario, result)
            if score is not None and score < best_score:
                best_plan, best_score = candidate, score

        if best_score == starting_score:
            break

    return best_plan


def reassign_trips(scenario, vans, minute, forecast, *, allow_idle=True):
    """Search only untouched pairs. In-flight pickups commit the whole trip."""
    prefix = {}
    routes = []
    for key, van in vans.items():
        if van.failed or not _has_paired_stops(van.stops):
            continue
        index = van.next_stop_index
        if index % 2:
            index += 1
        elif van.edge_id is not None or van.service_end is not None:
            index += 2
        # V2 cannot encode waiting between stops or a delayed first departure.
        if not allow_idle and minute > 0 and van.next_stop_index == len(van.stops):
            continue
        prefix[key] = van.stops[:index]
        routes.append({"van_id": key, "stops": van.stops[index:]})
    if not any(route["stops"] for route in routes):
        return {}

    def join(plan):
        return {r["van_id"]: prefix[r["van_id"]] + r["stops"] for r in plan["routes"]}

    def evaluate(_, plan, router):
        return forecast(join(plan))

    eligible = {key: scenario["vans"][key] for key in prefix}
    best = improve_plan(dict(scenario, vans=eligible), {"routes": routes}, None, evaluate)
    return {key: stops for key, stops in join(best).items() if stops != vans[key].stops}
