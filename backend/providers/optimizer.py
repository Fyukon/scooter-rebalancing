from copy import deepcopy
from itertools import combinations
from math import inf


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


def _swap_neighbors(plan):
    for route_index, route in enumerate(plan["routes"]):
        stops = route["stops"]
        trips = [stops[index:index + 2] for index in range(0, len(stops), 2)]
        if len(stops) % 2 or any(
            pickup["action"] != "pickup" or dropoff["action"] != "dropoff"
            or pickup["quantity"] != dropoff["quantity"]
            for pickup, dropoff in trips
        ):
            continue

        for first, second in combinations(range(len(trips)), 2):
            candidate = deepcopy(plan)
            candidate_stops = candidate["routes"][route_index]["stops"]
            left, right = first * 2, second * 2
            candidate_stops[left:left + 2], candidate_stops[right:right + 2] = (
                candidate_stops[right:right + 2],
                candidate_stops[left:left + 2],
            )
            yield candidate


def improve_plan(scenario, base_plan, find_path, evaluate_plan):
    """Select the best single trip swap using the shared evaluator."""
    best_plan = deepcopy(base_plan)
    best_score = _score(scenario, evaluate_plan(scenario, best_plan, find_path))
    if best_score is None:
        return best_plan

    for candidate in _swap_neighbors(best_plan):
        score = _score(scenario, evaluate_plan(scenario, candidate, find_path))
        if score is not None and score < best_score:
            best_plan, best_score = candidate, score

    return best_plan
