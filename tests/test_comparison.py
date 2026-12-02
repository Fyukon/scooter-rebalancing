import unittest

from backend.comparison import compare
from backend.dispatch import run_demo
from backend.providers.planner import build_plan
from backend.providers.routing import find_path
from backend.simulator import FleetDistanceError


class ComparisonTests(unittest.TestCase):
    def test_explicit_null_is_an_invalid_import(self):
        request = dict(preset="normal", compare=True)
        self.assertEqual(set(run_demo(request)), {"ours", "reference"})
        with self.assertRaisesRegex(ValueError, "trip"):
            run_demo(dict(request, order=None))
        self.assertEqual(set(run_demo(dict(request, order=[1]))), {"imported"})

    def test_search_is_blind_to_incidents(self):
        request = dict(preset="morning", method="improved", compare=True)
        base = run_demo(request)
        request["events"] = [dict(id="extra", minute=0, edges=["AB"])]
        changed = run_demo(request)
        self.assertEqual(base["reference"]["trials"], 24)
        self.assertEqual(base["reference"]["order"], changed["reference"]["order"])
        self.assertEqual(base["reference"]["forecast"], changed["reference"]["forecast"])
        self.assertNotEqual(base["reference"]["result"], changed["reference"]["result"])
        self.assertEqual(base["ours"]["forecast"], changed["ours"]["forecast"])
        forecast = base["ours"]["forecast"]
        self.assertEqual((forecast["distance_km"], forecast["makespan_min"]), (10, 20))
        ordinary = run_demo(dict(request, compare=False))
        self.assertEqual(changed["ours"]["plan"], ordinary["plan"])
        self.assertEqual(changed["ours"]["result"], ordinary["result"])

    def test_reference_and_import_use_same_evaluator(self):
        request = dict(preset="evening", method="baseline", compare=True)
        ref = run_demo(request)["reference"]
        self.assertEqual(ref["trials"], 720)
        self.assertEqual(ref["forecast"]["makespan_min"], 20)
        model = run_demo(dict(request, order=ref["order"]))["imported"]
        self.assertIsNone(model["planning_ms"])
        self.assertEqual(model["result"], ref["result"])
        for order in [[True, 2, 3, 4, 5, 6], [1] * 6, []]:
            with self.assertRaises(ValueError):
                run_demo(dict(request, order=order))

    def test_reference_prefers_a_shorter_order_even_when_json_km_match(self):
        # A and B each send one scooter to D. Only the drive from H differs by order.
        edges = [("HA", 0.3, 1), ("HB", 0.29999999999999993, 2),
                 ("AD", 0.2, 1), ("BD", 0.2, 1), ("DA", 0, 1), ("DB", 0, 1)]
        scenario = {
            "graph": {"nodes": {n: {} for n in "HABD"}, "edges": {
                road: dict(start=road[0], end=road[1], km=km, minutes=minutes)
                for road, km, minutes in edges
            }},
            "zones": {n: dict(node_id=n, stock=stock, target=target)
                      for n, stock, target in [("A", 1, 0), ("B", 1, 0), ("D", 0, 2)]},
            "vans": {"v1": dict(node_id="H", capacity=1)},
            "deadline_min": 10,
        }
        plan = build_plan(scenario, find_path)
        rows = compare(scenario, plan, [], find_path, 0)
        for name, order, finish in [("ours", [1, 2], 4), ("reference", [2, 1], 5)]:
            row = rows[name]
            self.assertEqual(row["order"], order)
            self.assertEqual((row["forecast"]["distance_km"], row["forecast"]["makespan_min"]), (0.7, finish))

    def test_reference_skips_an_order_outside_the_replay_distance_range(self):
        distances = dict(HA=1, HB=1e308, AD=1, BD=1, DA=1e308, DB=1)
        scenario = {
            "graph": {"nodes": {n: {} for n in "HABD"}, "edges": {
                road: dict(start=road[0], end=road[1], km=km, minutes=1)
                for road, km in distances.items()
            }},
            "zones": {n: dict(node_id=n, stock=stock, target=target)
                      for n, stock, target in [("A", 1, 0), ("B", 1, 0), ("D", 0, 2)]},
            "vans": {"v1": dict(node_id="H", capacity=1)},
            "deadline_min": 10,
        }
        plan = build_plan(scenario, find_path)
        with self.assertRaisesRegex(FleetDistanceError, "Fleet distance exceeds the supported range"):
            compare(scenario, plan, [], find_path, 0, imported=[2, 1])

        rows = compare(scenario, plan, [], find_path, 0)
        for row in rows.values():
            self.assertEqual(row["order"], [1, 2])
            for run in (row["forecast"], row["result"]):
                self.assertEqual((run["status"], run["distance_km"]), ("completed", 4))
        self.assertEqual(rows["reference"]["trials"], 2)
