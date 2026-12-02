import unittest
from copy import deepcopy

from backend.providers.optimizer import improve_plan
from backend.providers.routing import find_path
from backend.simulator import evaluate_plan


class OptimizerTests(unittest.TestCase):
    def setUp(self):
        edges = {
            start + end: {"start": start, "end": end, "km": 1, "minutes": 1}
            for start, end in ("AB", "BA", "BC", "CB", "CD", "DC")
        }
        self.scenario = {
            "graph": {"nodes": {zone: {} for zone in "ABCD"}, "edges": edges},
            "zones": {
                zone: {"node_id": zone, "stock": stock, "target": 1 - stock}
                for zone, stock in zip("ABCD", (1, 0, 1, 0))
            },
            "vans": {"v1": {"node_id": "A", "load": 0, "capacity": 10}},
            "deadline_min": 8,
            "service_minutes_per_scooter": 0,
        }
        self.baseline = {
            "routes": [
                {
                    "van_id": "v1",
                    "stops": [
                        {"zone_id": "C", "action": "pickup", "quantity": 1},
                        {"zone_id": "D", "action": "dropoff", "quantity": 1},
                        {"zone_id": "A", "action": "pickup", "quantity": 1},
                        {"zone_id": "B", "action": "dropoff", "quantity": 1},
                    ],
                },
            ],
        }

    def test_reorders_two_trips_to_reduce_distance_without_changing_baseline(self):
        scenario, baseline = self.scenario, self.baseline
        original = deepcopy(baseline)
        reordered = deepcopy(baseline)
        stops = reordered["routes"][0]["stops"]
        stops[:] = stops[2:] + stops[:2]

        for plan, expected_cost in ((baseline, 7), (reordered, 3)):
            with self.subTest(expected_cost=expected_cost):
                result = evaluate_plan(scenario, plan, find_path)
                self.assertEqual(result["status"], "completed")
                self.assertTrue(result["deadline_met"])
                self.assertEqual(result["deficit_at_deadline"], 0)
                self.assertEqual(result["distance_km"], expected_cost)
                self.assertEqual(result["makespan_min"], expected_cost)

        improved = improve_plan(scenario, baseline, find_path, evaluate_plan)

        self.assertEqual(baseline, original)
        result = evaluate_plan(scenario, improved, find_path)
        self.assertEqual(result["status"], "completed")
        self.assertTrue(result["deadline_met"])
        self.assertEqual(result["deficit_at_deadline"], 0)
        self.assertEqual(result["distance_km"], 3)
        self.assertEqual(result["makespan_min"], 3)

    def test_selects_only_strictly_better_valid_moves(self):
        self.scenario["deadline_min"] = 40

        def metrics(distance, time, status="completed", on_time=True, deficit=0, remaining=0):
            return {
                "status": status,
                "deadline_met": on_time,
                "deficit_at_deadline": deficit,
                "distance_km": distance,
                "makespan_min": time,
                "frames": [{"stocks": {"A": 0, "B": 1, "C": 0, "D": 1 - remaining}}],
            }

        baseline = metrics(12, 30)
        partial = metrics(12, None, "partial", False, 2, 1)
        cases = (
            ("distance first", baseline, metrics(10, 35), True),
            ("late", baseline, metrics(9, 41, on_time=False, deficit=1), False),
            ("invalid", baseline, metrics(9, None, "invalid", False), False),
            ("time breaks ties", baseline, metrics(12, 29), True),
            ("same score", baseline, baseline, False),
            ("deadline deficit first", partial, metrics(15, None, "partial", False, 1, 1), True),
            ("final deficit breaks ties", partial, metrics(15, 41, on_time=False, deficit=2), True),
        )
        for name, base_result, swap_result, accept in cases:
            with self.subTest(name=name):
                def evaluate(scenario, plan, router):
                    self.assertIs(scenario, self.scenario)
                    self.assertIs(router, find_path)
                    return base_result if plan == self.baseline else swap_result

                improved = improve_plan(self.scenario, self.baseline, find_path, evaluate)

                self.assertEqual(improved != self.baseline, accept)
                self.assertIsNot(improved["routes"][0]["stops"][0], self.baseline["routes"][0]["stops"][0])
