import unittest
from copy import deepcopy

from backend.providers.optimizer import improve_plan
from backend.providers.routing import find_path
from backend.simulator import evaluate_plan


class OptimizerTests(unittest.TestCase):
    def test_reorders_two_trips_to_reduce_distance_without_changing_baseline(self):
        edges = {
            start + end: {"start": start, "end": end, "km": 1, "minutes": 1}
            for start, end in ("AB", "BA", "BC", "CB", "CD", "DC")
        }
        scenario = {
            "graph": {"nodes": {zone: {} for zone in "ABCD"}, "edges": edges},
            "zones": {
                zone: {"node_id": zone, "stock": stock, "target": 1 - stock}
                for zone, stock in zip("ABCD", (1, 0, 1, 0))
            },
            "vans": {"v1": {"node_id": "A", "load": 0, "capacity": 10}},
            "deadline_min": 8,
            "service_minutes_per_scooter": 0,
        }
        baseline = {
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
