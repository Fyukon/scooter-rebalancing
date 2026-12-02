import unittest

from backend.benchmark_v2 import solve


def _case(roads, closures):
    return {
        "version": 2,
        "id": "test_replay",
        "distance_model": "weighted_graph",
        "period": "daytime",
        "day_type": "weekday",
        "deadline_minutes": 30,
        "nodes": [{"id": node} for node in ("A", "B", "C", "D", "X")],
        "edges": [
            {
                "id": start + end,
                "from": start,
                "to": end,
                "distance_km": 1,
                "travel_minutes": dict(morning=1, daytime=minutes, evening=1, night=1),
            }
            for start, end, minutes in roads
        ],
        "stations": [
            {"id": "supply", "node_id": "A", "available": 6, "target": 0},
            {"id": "demand", "node_id": "D", "available": 144, "target": 150},
        ],
        "trucks": [
            {"id": "v0", "start_node_id": "A", "capacity": 10, "initial_load": 0},
            {"id": "v1", "start_node_id": "D", "capacity": 10, "initial_load": 0},
        ],
        "events": [{"at_minute": minute, "edge_ids": edges} for minute, edges in closures],
    }


class BenchmarkV2Tests(unittest.TestCase):
    def test_default_optimizer_reassigns_the_trip_to_save_distance(self):
        case = _case([("B", "A", 1), ("C", "A", 1), ("A", "D", 1)], [])
        case["edges"][0]["distance_km"] = 5
        case["trucks"][0]["start_node_id"] = "B"
        case["trucks"][1]["start_node_id"] = "C"
        for solution, expected in [(solve(case), "v1"), (solve(case, optimize=False), "v0")]:
            for plan in solution[:2]:
                self.assertEqual([r["truck_id"] for r in plan["routes"] if r["stops"]], [expected])

    def test_explicit_legs_record_team_detour_after_entering_the_first_road(self):
        case = _case(
            [("A", "B", 2), ("B", "X", 1), ("X", "D", 1), ("A", "C", 1), ("B", "C", 3), ("C", "D", 5)],
            [(1, ["AB"]), (2, ["XD"])],
        )

        explicit, stops_only, decisions = solve(case)

        self.assertEqual(explicit, {"routes": [{"truck_id": "v0", "stops": [
            {"station_id": "supply", "pickup": 6, "edge_ids": []},
            {"station_id": "demand", "drop": 6, "edge_ids": ["AB", "BC", "CD"]},
        ]}]})
        self.assertEqual(stops_only, {"routes": [{"truck_id": "v0", "stops": [
            {"station_id": "supply", "pickup": 6},
            {"station_id": "demand", "drop": 6},
        ]}]})
        self.assertEqual(decisions, [{
            "truck_id": "v0", "at_minute": 2, "node_id": "B",
            "closed_edge_ids": ["XD"], "previous_edge_ids": ["BX", "XD"], "new_edge_ids": ["BC", "CD"],
        }])

    def test_decimal_tie_closes_the_road_before_entry(self):
        case = _case(
            [("A", "X", 0.1), ("X", "B", 0.7), ("B", "D", 0.1), ("B", "C", 1), ("C", "D", 1)],
            [(0.8, ["BD"])],
        )

        explicit, _, decisions = solve(case)

        self.assertEqual(explicit["routes"][0]["stops"][1]["edge_ids"], ["AX", "XB", "BC", "CD"])
        decision, = decisions
        self.assertAlmostEqual(decision["at_minute"], 0.8, delta=1e-9)
        self.assertEqual({key: value for key, value in decision.items() if key != "at_minute"}, {
            "truck_id": "v0", "node_id": "B",
            "closed_edge_ids": ["BD"], "previous_edge_ids": ["BD"], "new_edge_ids": ["BC", "CD"],
        })

    def test_closure_underway_does_not_invalidate_the_rest_of_the_leg(self):
        case = _case([("A", "B", 2), ("B", "D", 2)], [(1, ["AB"])])

        explicit, _, decisions = solve(case)

        self.assertEqual(explicit["routes"][0]["stops"][1]["edge_ids"], ["AB", "BD"])
        self.assertEqual(decisions, [])
