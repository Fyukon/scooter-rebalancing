"""Offline reference for the demo's fixed transfers and per-van trip counts."""

from itertools import permutations
from time import perf_counter

from backend.simulator import FleetDistanceError, _ranking_distance, evaluate_plan, simulate


def rank(result):
    return (
        not result["deadline_met"],
        result["deficit_at_deadline"],
        result["status"] != "completed",
        _ranking_distance(result),
        result["makespan_min"] or 0,
    )


def compare(scenario, plan, closures, find_path, planning_ms, imported=None, *, reassign=None):
    trips = []
    for route in plan["routes"]:
        stops = route["stops"]
        for i in range(0, len(stops), 2):
            pair = stops[i:i + 2]
            if ([s["action"] for s in pair] != ["pickup", "dropoff"]
                    or pair[0]["quantity"] != pair[1]["quantity"]):
                raise ValueError("Comparison requires paired pickup and drop-off stops.")
            trips.append(pair)
    if not 1 <= len(trips) <= 6:
        raise ValueError("Comparison supports one to six trips.")
    ids = list(range(1, len(trips) + 1))

    def assign(order):
        stops = iter(stop for number in order for stop in trips[number - 1])
        return {"routes": [
            dict(route, stops=[next(stops) for _ in route["stops"]])
            for route in plan["routes"]
        ]}

    def replay(order, forecast, elapsed, count, adaptive=None):
        candidate = assign(order)
        return dict(order=order, plan=candidate, planning_ms=elapsed, trials=count,
                    forecast={k: v for k, v in forecast.items() if k != "frames"},
                    result=simulate(scenario, candidate, find_path, closures, reassign=adaptive))

    if imported is not None:
        if (not isinstance(imported, list) or len(imported) != len(ids)
                or any(type(i) is not int for i in imported) or sorted(imported) != ids):
            raise ValueError("Use each trip number exactly once.")
        forecast = evaluate_plan(scenario, assign(imported), find_path)
        if forecast["status"] == "invalid":
            raise ValueError(forecast["reason"])
        return {"imported": replay(imported, forecast, None, None)}

    start = perf_counter()
    best = None
    for count, order in enumerate(permutations(ids), 1):
        try:
            forecast = evaluate_plan(scenario, assign(order), find_path)
        except FleetDistanceError:
            if count == 1:
                raise
            continue
        if count == 1:
            original = forecast
        if forecast["status"] != "invalid" and (best is None or rank(forecast) < rank(best)):
            best, best_order = forecast, order
    elapsed = (perf_counter() - start) * 1000
    if best is None:
        raise ValueError("No valid trip order.")
    return dict(ours=replay(ids, original, planning_ms, 0, reassign),
                reference=replay(list(best_order), best, planning_ms + elapsed, count))
