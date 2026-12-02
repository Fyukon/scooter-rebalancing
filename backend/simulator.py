"""Replay scooter transfers and road closures on a common simulation clock."""

from collections import defaultdict, deque
from copy import deepcopy
from dataclasses import dataclass, field
from fractions import Fraction
from math import isfinite
from sys import float_info
from typing import Optional


class FleetDistanceError(ValueError):
    """The total fleet distance cannot be represented in browser replay."""


def fleet_distance(roads, van_snapshots):
    """Sum completed road lengths exactly using each input's decimal spelling."""
    total = 0
    for van in van_snapshots.values():
        for edge_id in van["traveled_edges"]:
            km = roads[edge_id]["km"]
            total += km if isinstance(km, int) else Fraction(str(km))
    return total


class _FleetDistance(float):
    """Keep the exact sum with the price that serializes as a JSON number."""

    def __init__(self, total):
        self.exact = total


def _ranking_distance(result):
    price = result["distance_km"]
    return price.exact if isinstance(price, _FleetDistance) else price


@dataclass
class _Van:
    node_id: Optional[str]
    load: int
    capacity: int
    stops: list
    next_stop_index: int = 0
    path: deque = field(default_factory=deque)
    traveled_edges: list = field(default_factory=list)
    edge_id: Optional[str] = None
    entry_min: Optional[float] = None
    exit_min: Optional[float] = None
    service_start: Optional[float] = None
    service_end: Optional[float] = None
    failed: bool = False

    def at_stop(self, zones):
        return (
            not self.failed
            and self.node_id is not None
            and self.service_end is None
            and self.next_stop_index < len(self.stops)
            and self.node_id == zones[self.stops[self.next_stop_index]["zone_id"]]["node_id"]
        )

    def snapshot(self):
        return {
            "node_id": self.node_id,
            "edge_id": self.edge_id,
            "entry_min": self.entry_min,
            "exit_min": self.exit_min,
            "load": self.load,
            "next_stop_index": self.next_stop_index,
            "remaining_edges": [edge_id for edge_id, _ in self.path],
            "traveled_edges": list(self.traveled_edges),
        }


def _number(value):
    try:
        return type(value) in (int, float) and isfinite(value)
    except OverflowError:
        return False


def _end_minute(start, duration, count=1):
    # Add decimal input minutes before rounding once to a JSON timestamp.
    try:
        elapsed = Fraction(str(duration)) * count
        end = Fraction(str(start)) + elapsed
        minute = end.numerator if end.denominator == 1 else float(end)
        if elapsed > 0 and minute <= start:
            return None
        return minute if isfinite(minute) else None
    except (OverflowError, ValueError):
        return None


def _routes(plan, vans, zones):
    routes = plan.get("routes") if isinstance(plan, dict) else None
    if not isinstance(routes, list):
        raise ValueError("The plan must contain a routes list.")
    by_van = {}
    for route in routes:
        van_id = route.get("van_id") if isinstance(route, dict) else None
        if not isinstance(van_id, str) or van_id not in vans:
            raise ValueError(f"The plan uses an unknown van {van_id!r}.")
        if van_id in by_van:
            raise ValueError(f"The plan has multiple routes for van {van_id}.")
        stops = route.get("stops")
        if not isinstance(stops, list):
            raise ValueError(f"The route for van {van_id} must contain a stops list.")
        for index, stop in enumerate(stops, start=1):
            prefix = f"Van {van_id}, stop {index}"
            if not isinstance(stop, dict):
                raise ValueError(f"{prefix} must be an object.")
            zone_id = stop.get("zone_id")
            if not isinstance(zone_id, str) or zone_id not in zones:
                raise ValueError(f"{prefix} has an unknown zone {zone_id!r}.")
            if stop.get("action") not in ("pickup", "dropoff"):
                raise ValueError(f"{prefix} must use pickup or dropoff.")
            quantity = stop.get("quantity")
            if type(quantity) is not int or quantity <= 0:
                raise ValueError(f"{prefix} must have a positive integer quantity.")
        by_van[van_id] = stops
    return by_van


def _closures(events, roads):
    if not isinstance(events, (list, tuple)):
        raise ValueError("Closure commands must be a list.")
    by_id = {}
    for event in events:
        command_id = event.get("id") if isinstance(event, dict) else None
        if not isinstance(command_id, str) or not command_id:
            raise ValueError("Every closure command must have an ID.")
        minute = event.get("minute")
        edges = event.get("edges")
        if not _number(minute) or minute < 0:
            raise ValueError(f"Closure {command_id} must have a nonnegative minute.")
        if not isinstance(edges, (list, tuple)) or not edges:
            raise ValueError(f"Closure {command_id} must list directed edges.")
        for edge_id in edges:
            if not isinstance(edge_id, str) or edge_id not in roads:
                raise ValueError(f"Closure {command_id} has an unknown edge {edge_id!r}.")
        command = (minute, dict.fromkeys(edges))
        if by_id.setdefault(command_id, command) != command:
            raise ValueError(f"Closure ID {command_id} is used for different commands.")
    by_minute = defaultdict(list)
    for command_id, (minute, edges) in sorted(by_id.items()):
        by_minute[minute].append((command_id, edges))
    return by_minute


def _path(result, roads, start, end, blocked):
    if isinstance(result, dict) and result.get("status") == "unreachable":
        return None
    if not isinstance(result, dict) or result.get("status") != "ok":
        raise ValueError("The path finder returned an invalid status.")
    edges = result.get("edges")
    minutes = result.get("minutes")
    if not isinstance(edges, (list, tuple)) or not isinstance(minutes, (list, tuple)):
        raise ValueError("The path finder must return edge IDs and durations.")
    if len(edges) != len(minutes):
        raise ValueError("The path finder must return one duration per edge.")
    node = start
    for edge_id, duration in zip(edges, minutes):
        if not isinstance(edge_id, str) or edge_id not in roads or edge_id in blocked:
            raise ValueError(f"The path finder returned an unavailable edge {edge_id!r}.")
        if roads[edge_id]["start"] != node or not _number(duration) or duration <= 0:
            raise ValueError(f"The path finder returned an invalid traversal of {edge_id}.")
        node = roads[edge_id]["end"]
    if node != end:
        raise ValueError(f"The path finder did not reach {end} from {start}.")
    return deque(zip(edges, minutes))


def simulate(scenario, plan, find_path, events=(), *, reassign=None, _state=None):
    """Return chronological frames and metrics without changing the inputs."""
    graph = scenario["graph"]
    roads = graph["edges"]
    zones = scenario["zones"]
    deadline = scenario["deadline_min"]
    service_rate = scenario.get("service_minutes_per_scooter", 0)
    valid_deadline = _number(deadline) and deadline >= 0
    if not valid_deadline:
        deadline = 0
    stocks = {zone_id: zone["stock"] for zone_id, zone in zones.items()}
    vans = {
        van_id: _Van(van["node_id"], van.get("load", 0), van["capacity"], [])
        for van_id, van in sorted(scenario["vans"].items())
    }
    blocked = set()
    reserved_pickups = defaultdict(int)
    frames = []
    errors = []
    unreachable = []
    minute = 0
    deficit_at_deadline = None
    frame_events = []

    revised_routes = None

    def forecast(updated):
        # Fork the current clock, reservations, cargo and entered edges. No future events.
        trial = deepcopy(vans)
        for key, stops in updated.items():
            trial[key].stops = stops
        state = minute, trial, stocks.copy(), reserved_pickups.copy(), blocked.copy()
        return simulate(scenario, {"routes": []}, find_path, _state=state)

    def deficit():
        return sum(max(0, zone["target"] - stocks[zone_id]) for zone_id, zone in zones.items())

    def log(kind, message, **details):
        frame_events.append({"kind": kind, "message": message, "minute": minute, **details})

    def frame():
        return {
            "minute": minute,
            "events": frame_events,
            "stocks": dict(stocks),
            "blocked_edges": sorted(blocked),
            **({"routes": revised_routes} if revised_routes is not None else {}),
            "vans": {van_id: van.snapshot() for van_id, van in vans.items()},
        }

    def finish_service(van_id, van):
        stop = van.stops[van.next_stop_index]
        zone_id = stop["zone_id"]
        action = stop["action"]
        quantity = stop["quantity"]
        before = van.load
        if action == "pickup":
            reserved_pickups[zone_id] -= quantity
            stocks[zone_id] -= quantity
            van.load += quantity
        else:
            stocks[zone_id] += quantity
            van.load -= quantity
        log(
            action, f"{van_id} completed {action} of {quantity} scooters at {zone_id}.",
            van_id=van_id, zone_id=zone_id, quantity=quantity, load_before=before,
            load_after=van.load, service_start_min=van.service_start, service_end_min=minute,
        )
        van.next_stop_index += 1
        van.service_start = van.service_end = None

    def fail(van_id, van, kind, message, **details):
        van.failed = True
        van.path.clear()
        (errors if kind == "invalid" else unreachable).append(message)
        log(kind, message, van_id=van_id, **details)

    try:
        if not valid_deadline:
            raise ValueError("The scenario must have a nonnegative deadline minute.")
        if not _number(service_rate) or service_rate < 0:
            raise ValueError("The scenario must have a nonnegative service time per scooter.")
        routes = _routes(plan, vans, zones)
        closures = _closures(events, roads)
    except ValueError as exc:
        errors.append(str(exc))
        log("invalid", errors[0])
        closures = {}
        routes = {}
    for van_id, stops in routes.items():
        vans[van_id].stops = stops

    if _state is not None:
        minute, vans, stocks, reserved_pickups, blocked = _state

    while True:
        for command_id, edges in closures.pop(minute, []):
            newly_closed = [edge for edge in edges if edge not in blocked]
            if newly_closed:
                blocked.update(newly_closed)
                log("closure", f"Closed roads {', '.join(newly_closed)}.",
                    command_id=command_id, edge_ids=newly_closed)

        if reassign and frame_events and not errors and minute <= deadline:
            changed = reassign(scenario, vans, minute, forecast)
            if changed:
                previous = {key: vans[key].stops for key in changed}
                for key, stops in changed.items():
                    vans[key].stops = stops
                revised_routes = [{"van_id": key, "stops": v.stops} for key, v in vans.items() if v.stops]
                log("reassign", "Replanned pending trips for " + ", ".join(changed) + ".",
                    before=previous, after=changed)

        for van_id, van in vans.items():
            if van.exit_min == minute:
                edge_id = van.edge_id
                road = roads[edge_id]
                van.node_id = road["end"]
                van.traveled_edges.append(edge_id)
                log(
                    "arrive", f"{van_id} arrived at {van.node_id} via {edge_id}.",
                    van_id=van_id, edge_id=edge_id, node_id=van.node_id,
                    entry_min=van.entry_min, exit_min=minute, km=road["km"],
                )
                van.edge_id = van.entry_min = van.exit_min = None

        finishing = [(van_id, van) for van_id, van in vans.items() if van.service_end == minute]
        finishing.sort(key=lambda pair: pair[1].stops[pair[1].next_stop_index]["action"] == "pickup")
        for van_id, van in finishing:
            finish_service(van_id, van)

        while True:
            eligible = [
                (van.stops[van.next_stop_index]["action"], van_id)
                for van_id, van in vans.items() if van.at_stop(zones)
            ]
            if not eligible:
                break
            action, van_id = min(eligible, key=lambda pair: (pair[0] == "pickup", pair[1]))
            van = vans[van_id]
            stop = van.stops[van.next_stop_index]
            zone_id = stop["zone_id"]
            quantity = stop["quantity"]
            if action == "pickup":
                if van.load + quantity > van.capacity:
                    fail(van_id, van, "invalid", f"Van {van_id} exceeds its capacity at {zone_id}.", zone_id=zone_id)
                    continue
                if quantity > stocks[zone_id] - reserved_pickups[zone_id]:
                    fail(van_id, van, "invalid", f"Zone {zone_id} has insufficient stock for van {van_id}.", zone_id=zone_id)
                    continue
            elif quantity > van.load:
                fail(van_id, van, "invalid", f"Van {van_id} has insufficient load at {zone_id}.", zone_id=zone_id)
                continue
            service_end = _end_minute(minute, service_rate, quantity)
            if service_end is None:
                fail(
                    van_id, van, "invalid",
                    f"The clock cannot represent a later service completion time for {van_id} at {zone_id}.",
                    zone_id=zone_id,
                )
                continue
            if action == "pickup":
                reserved_pickups[zone_id] += quantity
            van.path.clear()
            van.service_start = minute
            van.service_end = service_end
            if van.service_end == minute:
                finish_service(van_id, van)
            else:
                log(
                    "service_start", f"{van_id} started {action} at {zone_id}.",
                    van_id=van_id, zone_id=zone_id, action=action, quantity=quantity,
                    service_start_min=minute, service_end_min=van.service_end,
                )

        for van_id, van in vans.items():
            if van.failed or van.node_id is None or van.service_end is not None or van.next_stop_index == len(van.stops):
                continue
            zone_id = van.stops[van.next_stop_index]["zone_id"]
            destination = zones[zone_id]["node_id"]
            before = [edge_id for edge_id, _ in van.path]
            reroute = any(edge_id in blocked for edge_id in before)
            if not van.path or reroute:
                try:
                    result = find_path(graph, van.node_id, destination, minute, frozenset(blocked))
                    path = _path(result, roads, van.node_id, destination, blocked)
                except (KeyError, TypeError, ValueError) as exc:
                    fail(van_id, van, "invalid", f"Van {van_id} could not route to {zone_id}. {exc}", zone_id=zone_id)
                    continue
                if reroute:
                    log(
                        "reroute", f"{van_id} recalculated the route to {zone_id} after a closure.",
                        van_id=van_id, zone_id=zone_id, reason="Road closure",
                        remaining_edges_before=before,
                        remaining_edges_after=[edge_id for edge_id, _ in path] if path else [],
                    )
                if path is None:
                    fail(van_id, van, "unreachable", f"Van {van_id} cannot reach zone {zone_id} from {van.node_id}.", zone_id=zone_id)
                    continue
                van.path = path

            edge_id, duration = van.path.popleft()
            van.exit_min = _end_minute(minute, duration)
            if van.exit_min is None:
                fail(
                    van_id, van, "invalid",
                    f"The clock cannot represent a later exit time for {van_id} on {edge_id}.",
                    edge_id=edge_id,
                )
                continue
            log(
                "depart", f"{van_id} entered {edge_id} from {van.node_id}.",
                van_id=van_id, edge_id=edge_id, node_id=van.node_id,
                entry_min=minute, exit_min=van.exit_min,
            )
            van.edge_id = edge_id
            van.node_id = None
            van.entry_min = minute

        final_deficit = deficit()
        completed = not errors and final_deficit == 0 and all(
            not van.failed and van.next_stop_index == len(van.stops) for van in vans.values()
        )
        if minute == deadline:
            deficit_at_deadline = final_deficit
            if not completed:
                log("deadline", f"Deadline reached with a deficit of {final_deficit} scooters.")
        frames.append(frame())

        next_actions = [
            time for van in vans.values() for time in (van.exit_min, van.service_end)
            if time is not None
        ]
        if completed or (deficit_at_deadline is not None and not next_actions):
            break
        next_actions.extend(closures)
        if deficit_at_deadline is None:
            next_actions.append(deadline)
        minute = min(next_actions)
        frame_events = []

    if errors:
        status, reason = "invalid", " ".join(errors)
    elif completed:
        status, reason = "completed", None if minute <= deadline else "Completed after the deadline."
    else:
        status, reason = "partial", " ".join(unreachable) or f"Target stocks are short by {final_deficit} scooters."
    total_distance = fleet_distance(roads, frames[-1]["vans"])
    if total_distance > float_info.max:
        raise FleetDistanceError("Fleet distance exceeds the supported range for browser replay.")
    distance = int(total_distance) if total_distance.denominator == 1 else _FleetDistance(total_distance)

    return {
        "status": status,
        "deadline_met": completed and minute <= deadline,
        "deficit_at_deadline": final_deficit if deficit_at_deadline is None else deficit_at_deadline,
        "distance_km": distance,
        "makespan_min": minute if completed else None,
        "reason": reason,
        "frames": frames,
    }


def evaluate_plan(scenario, plan, find_path):
    """Evaluate an offline plan before the dispatcher receives any live closures."""
    return simulate(scenario, plan, find_path, [])
