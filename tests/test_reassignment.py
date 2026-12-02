import unittest
from copy import deepcopy
from functools import partial
from unittest.mock import patch

from backend.benchmark_v2 import solve

from backend.providers.optimizer import reassign_trips
from backend.providers.routing import find_path
from backend.simulator import simulate


def trip(source, target):
    return [dict(zone_id=source, action="pickup", quantity=1),
            dict(zone_id=target, action="dropoff", quantity=1)]


class ReassignmentTests(unittest.TestCase):
    def setUp(self):
        self.case = {
            "graph": {"nodes": dict.fromkeys("HABCDEF"),
                      "edges": {r: dict(start=r[0], end=r[1], minutes=2, km=1)
                                for r in ("HA", "AB", "BC", "CD", "EF", "FC")}},
            "zones": {k: dict(node_id=k, stock=int(k in "ACE"), target=int(k in "BDF"))
                      for k in "ABCDEF"},
            "vans": {"v0": dict(node_id="H", capacity=1), "v1": dict(node_id="E", capacity=1)},
            "service_minutes_per_scooter": 1, "deadline_min": 20,
        }
        self.plan = {"routes": [
            dict(van_id="v0", stops=trip("A", "B") + trip("C", "D")),
            dict(van_id="v1", stops=trip("E", "F")),
        ]}

    def run_closure(self, minute, extra=(), allow_idle=True):
        close = dict(id="first", minute=minute, edges=["BC"])
        return simulate(self.case, self.plan, find_path, [close, close, *extra],
                        reassign=partial(reassign_trips, allow_idle=allow_idle))

    def test_pending_trip_moves_without_interrupting_approach_service_or_cargo(self):
        original = deepcopy(self.plan)
        for minute in (1, 2.5, 3.5, 4):
            with self.subTest(minute=minute):
                result = self.run_closure(minute, allow_idle=False)
                self.assertTrue(result["deadline_met"])
                self.assertEqual(result["makespan_min"], 10)
                frame = next(f for f in result["frames"] if f["minute"] == minute)
                change, = [e for e in frame["events"] if e["kind"] == "reassign"]
                self.assertEqual(change["after"], {"v0": trip("A", "B"), "v1": trip("E", "F") + trip("C", "D")})
                self.assertNotIn("routes", result["frames"][0])
                self.assertEqual(frame["vans"]["v0"]["load"], int(minute >= 3))
                end = result["frames"][-1]
                self.assertEqual(end["stocks"], {k: z["target"] for k, z in self.case["zones"].items()})
                self.assertEqual(end["vans"]["v1"]["traveled_edges"], ["EF", "FC", "CD"])
                self.assertEqual(self.plan, original)

    def test_later_closure_cannot_change_an_earlier_assignment(self):
        first = self.run_closure(1)
        later = self.run_closure(1, [dict(id="second", minute=3, edges=["FC"])])
        self.assertEqual([f for f in first["frames"] if f["minute"] < 3],
                         [f for f in later["frames"] if f["minute"] < 3])
        self.assertFalse(later["deadline_met"])

    def test_idle_van_can_restart_only_when_the_format_supports_waiting(self):
        live = self.run_closure(5)
        self.assertEqual(live["makespan_min"], 11)
        self.assertTrue(live["deadline_met"])
        self.assertFalse(self.run_closure(5, allow_idle=False)["deadline_met"])

    def test_shorter_continuation_cannot_delay_forecast_finish(self):
        roads = self.case["graph"]["edges"]
        roads["BC"]["km"] = 10
        roads["FC"]["minutes"] = 5
        roads["BH"] = dict(start="B", end="H", minutes=2, km=1)
        event = dict(id="side-road", minute=2.5, edges=["BH"])
        fixed = simulate(self.case, self.plan, find_path, [event])
        adaptive = simulate(self.case, self.plan, find_path, [event], reassign=reassign_trips)
        self.assertEqual((fixed["distance_km"], fixed["makespan_min"]), (14, 12))
        self.assertEqual(adaptive, fixed)
        roads["FC"]["minutes"] = 4
        adaptive = simulate(self.case, self.plan, find_path, [event], reassign=reassign_trips)
        self.assertEqual((adaptive["distance_km"], adaptive["makespan_min"]), (5, 12))

    def test_benchmark_exports_actual_roads_but_keeps_initial_stop_plan(self):
        case = {
            "id": "transfer", "period": "morning", "deadline_minutes": 20,
            "nodes": [{"id": k} for k in "HABCDEF"],
            "edges": [{"id": k, "from": k[0], "to": k[1], "distance_km": 1,
                       "travel_minutes": {"morning": 2}} for k in self.case["graph"]["edges"]],
            "stations": [dict(id=k, node_id=k, available=v["stock"], target=v["target"])
                         for k, v in self.case["zones"].items()],
            "trucks": [dict(id=k, start_node_id=v["node_id"], capacity=1, initial_load=0)
                       for k, v in self.case["vans"].items()],
            "events": [{"at_minute": 1, "edge_ids": ["BC"]}],
        }
        with patch("backend.benchmark_v2.plan_dispatch", return_value=self.plan):
            fixed, original, _ = solve(case, adaptive=False)
            actual, stops, changes = solve(case)
        self.assertIn("error", fixed)
        self.assertEqual(stops, original)
        self.assertEqual([len(r["stops"]) for r in stops["routes"]], [4, 2])
        self.assertEqual([len(r["stops"]) for r in actual["routes"]], [2, 4])
        self.assertEqual(actual["routes"][1]["stops"][2]["edge_ids"], ["FC"])
        self.assertEqual([(e["kind"], e["at_minute"]) for e in changes], [("reassign", 1)])
