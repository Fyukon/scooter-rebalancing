"""Shared dispatch entry point for the local server and hosted browser runtime."""

import math
from time import perf_counter

from backend.comparison import compare
from backend.providers.optimizer import improve_plan, reassign_trips
from backend.providers.planner import build_plan
from backend.providers.routing import find_path
from backend.providers.scenario import load_scenario, preset_events
from backend.simulator import evaluate_plan, simulate


def plan_dispatch(scenario, router, *, optimize=True):
    """Assign transfers and improve the open-road forecast before incidents arrive."""
    plan = build_plan(scenario, router)
    return improve_plan(scenario, plan, router, evaluate_plan) if optimize else plan


def run_demo(request):
    if not isinstance(request, dict):
        raise ValueError("Expected a JSON object.")
    preset = request.get("preset", "detour")
    method = request.get("method", "improved")
    if preset not in ("normal", "detour", "unreachable", "morning", "evening"):
        raise ValueError("Unknown demo scenario.")
    if method not in ("baseline", "improved"):
        raise ValueError("Unknown planning method.")
    comparing = request.get("compare") is True
    if comparing and "order" in request and request["order"] is None:
        raise ValueError("Expected a list of trip numbers for order.")

    scenario = load_scenario(preset)
    closures = preset_events(preset)
    known = {event["id"]: event for event in closures}
    manual_events = request.get("events", [])
    if not isinstance(manual_events, list):
        raise ValueError("Expected a list of closure events.")
    for event in manual_events:
        if not isinstance(event, dict):
            raise ValueError("Expected an object for each closure.")
        event_id = event.get("id")
        minute = event.get("minute")
        edges = event.get("edges")
        if not isinstance(event_id, str) or not event_id:
            raise ValueError("A closure needs an event ID.")
        try:
            valid_minute = (type(minute) is int or type(minute) is float) and minute >= 0 and math.isfinite(minute)
        except OverflowError:
            valid_minute = False
        if not valid_minute:
            raise ValueError("A closure needs a valid simulation minute.")
        if not isinstance(edges, list) or not edges or any(
            not isinstance(edge, str) or edge not in scenario["graph"]["edges"] for edge in edges
        ):
            raise ValueError("Select an existing directed road.")
        if event_id in known:
            first = known[event_id]
            if first["minute"] != minute or set(first["edges"]) != set(edges):
                raise ValueError("This closure ID is already in use.")
            continue
        closures.append(event)
        known[event_id] = event

    start = perf_counter()
    plan = plan_dispatch(scenario, find_path, optimize=method == "improved")
    reassign = reassign_trips if method == "improved" else None
    if comparing:
        return compare(scenario, plan, closures, find_path, (perf_counter() - start) * 1000, request.get("order"), reassign=reassign)
    result = simulate(scenario, plan, find_path, closures, reassign=reassign)
    return dict(scenario=scenario, method=method, plan=plan, events=closures, result=result)
