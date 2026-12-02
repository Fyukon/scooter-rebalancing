from copy import deepcopy
from itertools import combinations, islice
from math import inf


_MAX_EVALUATIONS = 256  # Includes the baseline evaluation.


def _score(scenario, result):
    if result["status"] == "invalid":
        return None

    distance = result["distance_km"]
    makespan = result["makespan_min"]
    if result["deadline_met"]:
        return (0, distance, makespan)

    stocks = result["frames"][-1]["stocks"]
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


def _neighbors(plan, vans):
    routes = plan["routes"]
    route_indices = {route["van_id"]: index for index, route in enumerate(routes)}
    paired = {
        van_id: index for van_id, index in route_indices.items()
        if _has_paired_stops(routes[index]["stops"])
    }
    receivers = paired | dict.fromkeys(sorted(vans.keys() - route_indices.keys()))

    for van_id, route_index in paired.items():
        original_stops = routes[route_index]["stops"]
        trip_starts = range(0, len(original_stops), 2)
        for left, right in combinations(trip_starts, 2):
            if original_stops[left:left + 2] == original_stops[right:right + 2]:
                continue
            candidate = deepcopy(plan)
            stops = candidate["routes"][route_index]["stops"]
            stops[left:left + 2], stops[right:right + 2] = (
                stops[right:right + 2], stops[left:left + 2],
            )
            yield candidate

        for receiver_id, receiver_index in receivers.items():
            if receiver_id == van_id:
                continue
            stop_count = 0 if receiver_index is None else len(routes[receiver_index]["stops"])
            for pickup in trip_starts:
                for position in range(0, stop_count + 1, 2):
                    candidate = deepcopy(plan)
                    source = candidate["routes"][route_index]["stops"]
                    trip = source[pickup:pickup + 2]
                    del source[pickup:pickup + 2]
                    if receiver_index is None:
                        candidate["routes"].append({"van_id": receiver_id, "stops": trip})
                    else:
                        target = candidate["routes"][receiver_index]["stops"]
                        target[position:position] = trip
                    yield candidate


def improve_plan(scenario, base_plan, find_path, evaluate_plan):
    """Repeat the best improving move within a fixed simulation budget."""
    best_plan = deepcopy(base_plan)
    best_score = _score(scenario, evaluate_plan(scenario, best_plan, find_path))
    if best_score is None:
        return best_plan

    remaining = _MAX_EVALUATIONS - 1
    while remaining > 0:
        starting_score = best_score
        for candidate in islice(_neighbors(best_plan, scenario["vans"]), remaining):
            remaining -= 1
            score = _score(scenario, evaluate_plan(scenario, candidate, find_path))
            if score is not None and score < best_score:
                best_plan, best_score = candidate, score

        if best_score == starting_score:
            break

    return best_plan
