import unittest
from copy import deepcopy
from math import isfinite

from backend.dispatch import run_demo
from backend.providers.planner import build_plan, compute_balances
from backend.providers.routing import find_path
from backend.providers.scenario import load_scenario, preset_events
from backend.simulator import evaluate_plan, simulate


def line_scenario(stock, target, minutes=4, rate=0, deadline=60, vans=None):
    """Two zones S and T joined by one road in each direction."""
    return {
        "id": "line",
        "graph": {
            "nodes": {"S": {}, "T": {}},
            "edges": {
                "ST": dict(start="S", end="T", km=1, minutes=minutes),
                "TS": dict(start="T", end="S", km=1, minutes=minutes),
            },
        },
        "zones": {
            "S": dict(node_id="S", stock=stock, target=target),
            "T": dict(node_id="T", stock=0, target=stock - target),
        },
        "vans": vans or {"v1": dict(node_id="S", load=0, capacity=10)},
        "deadline_min": deadline,
        "service_minutes_per_scooter": rate,
    }


def stops_of(plan):
    return {route["van_id"]: [(s["action"], s["zone_id"], s["quantity"]) for s in route["stops"]]
            for route in plan["routes"]}


class BalanceTests(unittest.TestCase):
    def test_morning_surpluses_and_deficits(self):
        surplus, deficit = compute_balances(load_scenario("morning"))
        self.assertEqual(surplus, {"A": 18, "E": 8, "G": 10})
        self.assertEqual(deficit, {"C": 18, "F": 8, "I": 10})

    def test_balanced_zones_are_omitted(self):
        scenario = load_scenario("morning")
        scenario["zones"]["A"]["target"] = scenario["zones"]["A"]["stock"]
        surplus, _ = compute_balances(scenario)
        self.assertNotIn("A", surplus)


class GreedyPlannerTests(unittest.TestCase):
    def assert_valid(self, scenario, plan):
        """Every trip is a pickup from a surplus zone followed by a dropoff of the same load."""
        surplus, deficit = compute_balances(scenario)
        taken, given = {}, {}
        for route in plan["routes"]:
            capacity = scenario["vans"][route["van_id"]]["capacity"]
            stops = route["stops"]
            self.assertEqual(len(stops) % 2, 0)
            for pickup, dropoff in zip(stops[::2], stops[1::2]):
                self.assertEqual((pickup["action"], dropoff["action"]), ("pickup", "dropoff"))
                self.assertEqual(pickup["quantity"], dropoff["quantity"])
                self.assertTrue(1 <= pickup["quantity"] <= capacity)
                taken[pickup["zone_id"]] = taken.get(pickup["zone_id"], 0) + pickup["quantity"]
                given[dropoff["zone_id"]] = given.get(dropoff["zone_id"], 0) + dropoff["quantity"]
        for zone_id, amount in taken.items():
            self.assertLessEqual(amount, surplus.get(zone_id, 0))
        for zone_id, amount in given.items():
            self.assertLessEqual(amount, deficit.get(zone_id, 0))

    def test_reference_scenario_reproduces_the_worked_example(self):
        plan = build_plan(load_scenario(), find_path)
        self.assertEqual(stops_of(plan), {"v1": [("pickup", "A", 8), ("dropoff", "C", 8)]})

    def test_morning_plan_completes_with_and_without_closure(self):
        scenario = load_scenario("morning")
        plan = build_plan(scenario, find_path)
        self.assert_valid(scenario, plan)
        self.assertEqual(stops_of(plan), {
            "v1": [("pickup", "A", 10), ("dropoff", "C", 10)],
            "v2": [("pickup", "G", 10), ("dropoff", "I", 10)],
            "v3": [("pickup", "E", 8), ("dropoff", "F", 8), ("pickup", "A", 8), ("dropoff", "C", 8)],
        })
        for events, expected in (([], (10, 20)), (preset_events("morning"), (15, 25))):
            with self.subTest(closures=bool(events)):
                result = simulate(scenario, plan, find_path, events)
                self.assertEqual(result["status"], "completed")
                self.assertTrue(result["deadline_met"])
                self.assertEqual((result["distance_km"], result["makespan_min"]), expected)

    def test_evening_plan_is_valid_and_partial_after_closures(self):
        scenario = load_scenario("evening")
        plan = build_plan(scenario, find_path)
        self.assert_valid(scenario, plan)
        open_roads = simulate(scenario, plan, find_path, [])
        self.assertEqual((open_roads["status"], open_roads["distance_km"], open_roads["makespan_min"]),
                         ("completed", 19, 24))
        closed = simulate(scenario, plan, find_path, preset_events("evening"))
        self.assertEqual((closed["status"], closed["deficit_at_deadline"]), ("partial", 8))

    def test_capacity_splits_a_large_transfer_into_trips(self):
        scenario = line_scenario(stock=14, target=0)
        scenario["zones"]["T"]["target"] = 12
        plan = build_plan(scenario, find_path)
        self.assertEqual(stops_of(plan)["v1"], [
            ("pickup", "S", 10), ("dropoff", "T", 10), ("pickup", "S", 2), ("dropoff", "T", 2)])
        self.assertEqual(simulate(scenario, plan, find_path)["status"], "completed")

    def test_service_time_reduces_the_load_to_meet_the_deadline(self):
        # 4 minutes of driving and 1 minute per scooter at each end leave room for 3.
        scenario = line_scenario(stock=8, target=0, minutes=4, rate=1, deadline=10)
        plan = build_plan(scenario, find_path)
        self.assertEqual(stops_of(plan)["v1"], [("pickup", "S", 3), ("dropoff", "T", 3)])
        result = simulate(scenario, plan, find_path)
        self.assertEqual(result["deficit_at_deadline"], 5)

    def test_fractional_deadlines_match_the_simulator_clock(self):
        # Planned deliveries must be exactly the deliveries the evaluator counts by the deadline.
        cases = (
            # One scooter, a road just over the 10-minute deadline: nothing fits.
            ("road over the deadline", dict(stock=1, minutes=10.0000000005, deadline=10), 0),
            # The same road at exactly the deadline is on time.
            ("road at the deadline", dict(stock=1, minutes=10, deadline=10), 1),
            # Loading and unloading seven scooters each take 2.1 minutes.
            ("unload at the deadline", dict(stock=7, minutes=0.1, rate=0.3, deadline=4.3), 7),
            ("unload just after the deadline", dict(stock=7, minutes=0.1, rate=0.3, deadline=4.299999999999999), 6),
            ("depart at 0.3 and unload at 0.9", dict(stock=3, minutes=0.3, rate=0.1, deadline=0.9), 3),
            ("one scooter at 0.9", dict(stock=1, minutes=0.7, rate=0.1, deadline=0.9), 1),
            ("one scooter just too late", dict(stock=1, minutes=0.7, rate=0.1, deadline=0.8999999999999999), 0),
        )
        for name, options, delivered in cases:
            with self.subTest(name):
                scenario = line_scenario(target=0, **options)
                plan = build_plan(scenario, find_path)
                planned = sum(stop["quantity"] for route in plan["routes"]
                              for stop in route["stops"] if stop["action"] == "dropoff")
                self.assertEqual(planned, delivered)
                result = evaluate_plan(scenario, plan, find_path)
                self.assertEqual(options["stock"] - result["deficit_at_deadline"], delivered)

    def test_two_fractional_roads_deliver_at_the_exact_deadline(self):
        scenario = load_scenario()
        roads = scenario["graph"]["edges"]
        roads["AB"]["minutes"] = 0.1
        roads["BC"]["minutes"] = 0.2
        for deadline, deficit, finish in ((0.3, 0, 0.3), (0.29999999999999993, 8, None)):
            with self.subTest(deadline=deadline):
                scenario["deadline_min"] = deadline
                plan = build_plan(scenario, find_path)
                result = simulate(scenario, plan, find_path)
                self.assertEqual((result["deficit_at_deadline"], result["makespan_min"]), (deficit, finish))

    def test_unrepresentable_pickup_time_still_allows_a_smaller_load(self):
        scenario = line_scenario(stock=3, target=0, rate=8e307, deadline=1.7e308)

        def finite_path(graph, start, end, departure_min, blocked_edges):
            self.assertTrue(isfinite(departure_min))
            return find_path(graph, start, end, departure_min, blocked_edges)

        plan = build_plan(scenario, finite_path)
        self.assertEqual(stops_of(plan), {"v1": [("pickup", "S", 1), ("dropoff", "T", 1)]})

    def test_reduced_load_is_repriced_at_its_own_departure(self):
        # A departure-dependent road: 20 minutes before minute 4, 4 minutes afterwards.
        def timed_path(graph, start, end, departure_min, blocked_edges):
            result = find_path(graph, start, end, departure_min, blocked_edges)
            if result["status"] == "ok" and result["edges"]:
                minutes = [20 if departure_min < 4 else 4 for _ in result["edges"]]
                result.update(minutes=minutes, total_minutes=sum(minutes))
            return result

        # Eight scooters, one minute per scooter at each end, deadline 10.
        # A smaller load leaves before minute 4 and arrives too late, so nothing fits.
        scenario = line_scenario(stock=8, target=0, rate=1, deadline=10)
        self.assertEqual(build_plan(scenario, timed_path), {"routes": []})

        # With a 30-minute deadline the full load leaves at minute 8 and finishes at minute 20.
        scenario["deadline_min"] = 30
        plan = build_plan(scenario, timed_path)
        self.assertEqual(stops_of(plan)["v1"], [("pickup", "S", 8), ("dropoff", "T", 8)])
        result = evaluate_plan(scenario, plan, timed_path)
        self.assertEqual((result["deadline_met"], result["makespan_min"]), (True, 20))

    def test_smaller_load_is_tried_when_the_loaded_leg_closes_later(self):
        # The road from S to T is open only to departures before minute 4.
        def early_road(graph, start, end, departure_min, blocked_edges):
            if start != end and departure_min >= 4:
                return dict(status="unreachable", edges=[], minutes=[], total_minutes=None, km=0)
            return find_path(graph, start, end, departure_min, blocked_edges)

        # Eight scooters would leave at minute 8; three leave at minute 3, arrive at 5 and finish at 8.
        scenario = line_scenario(stock=8, target=0, minutes=2, rate=1, deadline=10)
        plan = build_plan(scenario, early_road)
        self.assertEqual(stops_of(plan)["v1"], [("pickup", "S", 3), ("dropoff", "T", 3)])
        result = evaluate_plan(scenario, plan, early_road)
        dropoffs = [(e["minute"], e["quantity"]) for f in result["frames"] for e in f["events"]
                    if e["kind"] == "dropoff"]
        self.assertEqual((dropoffs, result["deficit_at_deadline"]), ([(8, 3)], 5))

    def test_transfers_that_cannot_meet_the_deadline_are_skipped(self):
        # The van must drive T→S→T (12 minutes) before unloading, past the 10-minute deadline.
        vans = {"v1": dict(node_id="T", load=0, capacity=10)}
        scenario = line_scenario(stock=8, target=0, minutes=6, rate=1, deadline=10, vans=vans)
        self.assertEqual(build_plan(scenario, find_path), {"routes": []})

    def test_unreachable_destination_returns_an_empty_plan(self):
        scenario = line_scenario(stock=8, target=0)
        del scenario["graph"]["edges"]["ST"]
        self.assertEqual(build_plan(scenario, find_path), {"routes": []})

    def test_idle_van_and_closest_van_selection(self):
        vans = {"v1": dict(node_id="T", load=0, capacity=10),
                "v2": dict(node_id="S", load=0, capacity=10)}
        scenario = line_scenario(stock=6, target=0, vans=vans)
        plan = build_plan(scenario, find_path)
        self.assertEqual(stops_of(plan), {"v2": [("pickup", "S", 6), ("dropoff", "T", 6)]})

    def test_two_vans_share_one_surplus_without_overdrawing(self):
        # Two empty vans start at S, whose 12 spare scooters must cover T and U.
        scenario = line_scenario(stock=12, target=0)
        scenario["graph"]["nodes"].update(U={}, W={})
        scenario["graph"]["edges"].update(
            SU=dict(start="S", end="U", km=1, minutes=4), US=dict(start="U", end="S", km=1, minutes=4))
        scenario["zones"]["T"]["target"] = 6
        scenario["zones"]["U"] = dict(node_id="U", stock=0, target=6)
        scenario["vans"]["v2"] = dict(node_id="S", load=0, capacity=10)
        plan = build_plan(scenario, find_path)
        self.assertEqual(stops_of(plan), {"v1": [("pickup", "S", 6), ("dropoff", "T", 6)],
                                          "v2": [("pickup", "S", 6), ("dropoff", "U", 6)]})
        result = simulate(scenario, plan, find_path)
        self.assertEqual((result["status"], result["deficit_at_deadline"]), ("completed", 0))

        # Route order in the JSON and an idle, isolated van change neither deliveries nor metrics.
        reordered = {"routes": list(reversed(plan["routes"]))}
        self.assertEqual(simulate(scenario, reordered, find_path), result)
        scenario["vans"]["v3"] = dict(node_id="W", load=0, capacity=10)
        with_idle = build_plan(scenario, find_path)
        self.assertEqual(with_idle, plan)
        idle_result = simulate(scenario, with_idle, find_path)
        self.assertEqual((idle_result["distance_km"], idle_result["makespan_min"]),
                         (result["distance_km"], result["makespan_min"]))

    def test_planner_is_deterministic_and_leaves_the_scenario_unchanged(self):
        scenario = load_scenario("evening")
        before = deepcopy(scenario)
        first = build_plan(scenario, find_path)
        self.assertEqual(scenario, before)
        self.assertEqual(build_plan(scenario, find_path), first)

    def test_baseline_dispatch_uses_the_greedy_plan(self):
        for preset, status, deficit in (("morning", "completed", 0), ("evening", "partial", 8)):
            with self.subTest(preset=preset):
                run = run_demo({"preset": preset, "method": "baseline"})
                self.assertEqual(run["plan"], build_plan(load_scenario(preset), find_path))
                self.assertEqual(run["events"], preset_events(preset))
                self.assertEqual((run["result"]["status"], run["result"]["deficit_at_deadline"]),
                                 (status, deficit))


if __name__ == "__main__":
    unittest.main()
