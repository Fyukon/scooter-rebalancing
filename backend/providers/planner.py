"""Greedy baseline planner: assign scooter transfers to vans, earliest finish first.

The planner works on a projected copy of the scenario. Each step considers every
(van, surplus zone, deficit zone) combination, prices it with the shared path
finder, and commits the transfer that would finish earliest. A transfer is one
pickup immediately followed by one dropoff, so a van always leaves a dropoff
empty and never exceeds its capacity.

Feasibility rules that keep the plan valid for the simulator:
- pick up only from zones with surplus, and never more than the remaining surplus;
- drop off only at zones with a deficit, and never more than the remaining deficit;
- carry at most the van's free capacity on each trip;
- skip unreachable zones and transfers that cannot finish before the deadline.

Finish times follow the simulator's clock exactly: each road is added edge by edge
from the departure minute, service adds rate * quantity, and the deadline is
compared without tolerance. A planned delivery is therefore counted by the
evaluator at the deadline.
"""


def compute_balances(scenario):
    """Split zones into surpluses and deficits relative to their target stock.

    Returns two dictionaries keyed by zone ID with positive integer amounts.
    Balanced zones appear in neither.
    """
    surplus, deficit = {}, {}
    for zone_id, zone in sorted(scenario["zones"].items()):
        difference = zone["stock"] - zone["target"]
        if difference > 0:
            surplus[zone_id] = difference
        elif difference < 0:
            deficit[zone_id] = -difference
    return surplus, deficit


class _TravelTimes:
    """Cache road legs so each origin, destination and departure is searched once."""

    def __init__(self, graph, find_path):
        self.graph = graph
        self.find_path = find_path
        self.cache = {}

    def arrival(self, start, end, departure_min):
        """Return the arrival minute at `end`, or None if it cannot be reached."""
        key = (start, end, departure_min)
        if key not in self.cache:
            # The planner only knows the roads that are open now. Closures that
            # appear later are handled by the simulator when they happen.
            result = self.find_path(self.graph, start, end, departure_min, frozenset())
            if isinstance(result, dict) and result.get("status") == "ok":
                # Add each road in order from the departure minute, as the simulator does.
                minute = departure_min
                for duration in result["minutes"]:
                    minute += duration
                self.cache[key] = minute
            else:
                self.cache[key] = None
        return self.cache[key]


def _finish(van, source_node, destination_node, quantity, rate, travel):
    """Return the minute a transfer's dropoff ends, or None if a leg is unreachable."""
    at_source = travel.arrival(van["node_id"], source_node, van["ready_min"])
    if at_source is None:
        return None
    # The loaded leg departs once this load is aboard, so its timing depends on the quantity.
    at_destination = travel.arrival(source_node, destination_node, at_source + rate * quantity)
    if at_destination is None:
        return None
    return at_destination + rate * quantity


def _price_transfer(van, source, destination, quantity, scenario, travel):
    """Return (quantity, finish minute) for one transfer, or None if it is infeasible.

    The timeline matches the simulator: drive to the source, load each scooter,
    drive to the destination, then unload each scooter. When the full quantity
    would miss the deadline, smaller loads are priced again at their own departure
    and the largest one that still finishes by the deadline is returned.
    """
    zones = scenario["zones"]
    rate = scenario.get("service_minutes_per_scooter", 0)
    deadline = scenario["deadline_min"]
    source_node, destination_node = zones[source]["node_id"], zones[destination]["node_id"]

    for load in range(quantity, 0, -1):
        finish = _finish(van, source_node, destination_node, load, rate, travel)
        if finish is None:
            return None
        if finish <= deadline:
            return load, finish
        if rate <= 0:
            # Without service time a smaller load departs and arrives at the same minutes.
            return None
    return None


def build_plan(scenario, find_path):
    """Build a feasible Plan with the earliest-finish greedy rule.

    Returns {"routes": [{"van_id", "stops": [...]}, ...]} for vans that received
    work, ordered by van ID. If supply, reachability or time runs out, the plan
    is partial and the simulator reports the remaining deficit.
    """
    surplus, deficit = compute_balances(scenario)
    travel = _TravelTimes(scenario["graph"], find_path)
    vans = {
        van_id: {
            "node_id": van["node_id"],
            "ready_min": 0,
            "free": van["capacity"] - van.get("load", 0),
            "stops": [],
        }
        for van_id, van in sorted(scenario["vans"].items())
    }

    while surplus and deficit:
        best = None
        for van_id, van in vans.items():
            if van["free"] <= 0:
                continue
            for source, available in surplus.items():
                for destination, needed in deficit.items():
                    quantity = min(available, needed, van["free"])
                    priced = _price_transfer(van, source, destination, quantity, scenario, travel)
                    if priced is None:
                        continue
                    amount, finish = priced
                    # Earliest finish wins; IDs break ties so runs are repeatable.
                    key = (finish, van_id, source, destination)
                    if best is None or key < best[0]:
                        best = (key, amount)
        if best is None:
            break

        (finish, van_id, source, destination), amount = best
        van = vans[van_id]
        van["stops"].append({"zone_id": source, "action": "pickup", "quantity": amount})
        van["stops"].append({"zone_id": destination, "action": "dropoff", "quantity": amount})
        van["node_id"] = scenario["zones"][destination]["node_id"]
        van["ready_min"] = finish
        for balances, zone_id in ((surplus, source), (deficit, destination)):
            balances[zone_id] -= amount
            if balances[zone_id] == 0:
                del balances[zone_id]

    return {
        "routes": [
            {"van_id": van_id, "stops": van["stops"]}
            for van_id, van in vans.items() if van["stops"]
        ],
    }
