import json
import unittest
from copy import deepcopy

from backend.providers.optimizer import improve_plan
from backend.providers.planner import build_plan
from backend.providers.routing import find_path
from backend.providers.scenario import load_scenario, preset_events
from backend.simulator import evaluate_plan, simulate


def events_of_kind(result, kind):
    return [
        (frame["minute"], event)
        for frame in result["frames"]
        for event in frame["events"]
        if event["kind"] == kind
    ]


class ReferenceSimulationTests(unittest.TestCase):
    def setUp(self):
        self.scenario = load_scenario()
        self.plan = build_plan(self.scenario, find_path)

    def run_preset(self, preset):
        return simulate(self.scenario, self.plan, find_path, preset_events(preset))

    def assert_metrics(self, result, status, deadline_met, deficit, distance, makespan):
        self.assertEqual(result["status"], status)
        self.assertEqual(result["deadline_met"], deadline_met)
        self.assertEqual(result["deficit_at_deadline"], deficit)
        self.assertEqual(result["distance_km"], distance)
        self.assertEqual(result["makespan_min"], makespan)

    def assert_cargo(self, result, kind, expected):
        actual = [
            (minute, event["van_id"], event["quantity"], event["load_before"], event["load_after"])
            for minute, event in events_of_kind(result, kind)
        ]
        self.assertEqual(actual, expected)

    def assert_conserved(self, result):
        for frame in result["frames"]:
            cargo = sum(van["load"] for van in frame["vans"].values())
            self.assertEqual(sum(frame["stocks"].values()) + cargo, 8)

    def test_normal_run_delivers_eight_in_four_minutes(self):
        result = self.run_preset("normal")
        self.assert_metrics(result, "completed", True, 0, 2, 4)
        self.assert_cargo(result, "pickup", [(0, "v1", 8, 0, 8)])
        self.assert_cargo(result, "dropoff", [(4, "v1", 8, 8, 0)])
        last_frame = result["frames"][-1]
        self.assertEqual(last_frame["stocks"], {"A": 0, "C": 8})
        self.assertEqual(last_frame["vans"]["v1"]["traveled_edges"], ["AB", "BC"])
        self.assert_conserved(result)

    def test_integer_kilometers_survive_the_json_round_trip(self):
        self.scenario["graph"]["edges"]["AB"]["km"] = 2**53
        result = self.run_preset("normal")
        payload = json.loads(json.dumps(result, allow_nan=False))
        self.assertEqual(payload["distance_km"], 2**53 + 1)
    def test_integer_distance_preserves_the_kilometer_above_float_precision(self):
        self.scenario["graph"]["edges"]["AB"]["km"] = 2**53
        result = self.run_preset("normal")
        self.assert_metrics(result, "completed", True, 0, 2**53 + 1, 4)

    def test_fleet_distance_outside_the_finite_json_range_is_rejected(self):
        edges = self.scenario["graph"]["edges"]
        edges["AB"]["km"] = 1e308
        edges["BD"]["km"] = 1e308
        for last_km in (1, 0.5):
            with self.subTest(last_km=last_km):
                edges["DC"]["km"] = last_km
                with self.assertRaisesRegex(ValueError, "Fleet distance exceeds the supported range"):
                    self.run_preset("detour")

    def test_closure_reroutes_only_the_remaining_path(self):
        result = self.run_preset("detour")
        self.assert_metrics(result, "completed", True, 0, 4, 7)
        self.assert_cargo(result, "pickup", [(0, "v1", 8, 0, 8)])
        self.assert_cargo(result, "dropoff", [(7, "v1", 8, 8, 0)])
        frames = {frame["minute"]: frame for frame in result["frames"]}
        self.assertEqual(frames[1]["blocked_edges"], ["BC"])
        on_road = frames[1]["vans"]["v1"]
        self.assertEqual((on_road["edge_id"], on_road["entry_min"], on_road["exit_min"]), ("AB", 0, 2))
        self.assertEqual([minute for minute, _ in events_of_kind(result, "reroute")], [2])
        self.assertEqual(frames[2]["vans"]["v1"]["load"], 8)
        self.assertEqual(frames[7]["vans"]["v1"]["traveled_edges"], ["AB", "BD", "DC"])
        self.assert_conserved(result)

    def test_unreachable_van_keeps_its_load_and_reports_no_makespan(self):
        result = self.run_preset("unreachable")
        self.assert_metrics(result, "partial", False, 8, 1, None)
        self.assertTrue(result["reason"])
        self.assert_cargo(result, "pickup", [(0, "v1", 8, 0, 8)])
        self.assert_cargo(result, "dropoff", [])
        self.assertEqual([minute for minute, _ in events_of_kind(result, "unreachable")], [2])
        van = result["frames"][-1]["vans"]["v1"]
        self.assertEqual((van["node_id"], van["load"], van["traveled_edges"]), ("B", 8, ["AB"]))
        self.assert_conserved(result)

    def test_van_finishes_the_edge_it_entered_before_the_closure(self):
        events = [{"id": "close-current-road", "minute": 1, "edges": ["AB"]}]
        result = simulate(self.scenario, self.plan, find_path, events)
        self.assert_metrics(result, "completed", True, 0, 2, 4)
        self.assertEqual(events_of_kind(result, "reroute"), [])
        self.assertEqual(result["frames"][-1]["vans"]["v1"]["traveled_edges"], ["AB", "BC"])

    def test_closure_at_the_junction_is_applied_before_entering_a_road(self):
        events = [{"id": "close-before-entry", "minute": 2, "edges": ["BC"]}]
        result = simulate(self.scenario, self.plan, find_path, events)
        self.assert_metrics(result, "completed", True, 0, 4, 7)
        self.assertEqual([minute for minute, _ in events_of_kind(result, "reroute")], [2])

    def test_duplicate_command_and_replay_keep_stock_unchanged(self):
        commands = preset_events("detour")
        commands.append(deepcopy(commands[0]))
        inputs = deepcopy((self.scenario, self.plan, commands))
        result = simulate(self.scenario, self.plan, find_path, commands)
        snapshot = deepcopy(result["frames"][0])

        self.assertEqual(len(events_of_kind(result, "closure")), 1)
        self.assertEqual(result, self.run_preset("detour"))
        self.assertEqual(result["frames"][0], snapshot)
        self.assertEqual((self.scenario, self.plan, commands), inputs)
        self.assert_metrics(self.run_preset("normal"), "completed", True, 0, 2, 4)

    def test_equal_plans_produce_equal_runs_and_independent_routes(self):
        improved = improve_plan(self.scenario, self.plan, find_path, evaluate_plan)
        self.assertEqual(improved, self.plan)
        self.assertIsNot(improved["routes"][0]["stops"], self.plan["routes"][0]["stops"])
        for preset in ("normal", "detour", "unreachable"):
            with self.subTest(preset=preset):
                result = simulate(self.scenario, improved, find_path, preset_events(preset))
                self.assertEqual(result, self.run_preset(preset))

    def test_deadline_deficit_is_captured_before_late_unloading_finishes(self):
        self.scenario["deadline_min"] = 7
        self.scenario["service_minutes_per_scooter"] = 0.25
        result = self.run_preset("normal")
        self.assert_metrics(result, "completed", False, 8, 2, 8)
        self.assertEqual(evaluate_plan(self.scenario, self.plan, find_path), result)
        self.assert_cargo(result, "pickup", [(2, "v1", 8, 0, 8)])
        self.assert_cargo(result, "dropoff", [(8, "v1", 8, 8, 0)])
        self.assert_conserved(result)

    def test_simultaneous_routes_use_shared_stock_and_the_maximum_duration(self):
        self.scenario["vans"]["v2"] = {"node_id": "B", "load": 4, "capacity": 10}
        self.scenario["zones"]["A"]["stock"] = 4
        first_route = self.plan["routes"][0]
        for stop in first_route["stops"]:
            stop["quantity"] = 4
        second_route = {
            "van_id": "v2",
            "stops": [{"zone_id": "C", "action": "dropoff", "quantity": 4}],
        }
        self.plan["routes"].append(second_route)

        result = self.run_preset("normal")
        self.assert_metrics(result, "completed", True, 0, 3, 4)
        self.assert_cargo(result, "dropoff", [(2, "v2", 4, 4, 0), (4, "v1", 4, 4, 0)])
        self.assert_conserved(result)
        self.plan["routes"].reverse()
        self.assertEqual(self.run_preset("normal"), result)

        self.scenario["vans"]["v3"] = {"node_id": "D", "load": 0, "capacity": 10}
        with_idle_van = self.run_preset("normal")
        self.assert_metrics(with_idle_van, "completed", True, 0, 3, 4)
        self.assert_cargo(with_idle_van, "dropoff", [(2, "v2", 4, 4, 0), (4, "v1", 4, 4, 0)])
        self.assertEqual(with_idle_van["frames"][-1]["stocks"], result["frames"][-1]["stocks"])

    def test_competing_pickups_use_stock_once_in_van_id_order(self):
        self.scenario["vans"]["v2"] = deepcopy(self.scenario["vans"]["v1"])
        second_route = deepcopy(self.plan["routes"][0])
        second_route["van_id"] = "v2"
        self.plan["routes"].insert(0, second_route)

        result = self.run_preset("normal")
        self.assertEqual(result["status"], "invalid")
        self.assert_cargo(result, "pickup", [(0, "v1", 8, 0, 8)])
        self.assert_cargo(result, "dropoff", [(4, "v1", 8, 8, 0)])
        self.assertEqual(result["frames"][-1]["vans"]["v2"]["load"], 0)
        self.assert_conserved(result)

    def test_pickup_cannot_use_a_dropoff_at_a_future_minute(self):
        self.scenario["vans"]["v2"] = {"node_id": "C", "load": 0, "capacity": 10}
        self.plan["routes"].append({
            "van_id": "v2",
            "stops": [{"zone_id": "C", "action": "pickup", "quantity": 8}],
        })

        result = self.run_preset("normal")
        self.assertEqual(result["status"], "invalid")
        self.assert_cargo(result, "pickup", [(0, "v1", 8, 0, 8)])
        self.assert_cargo(result, "dropoff", [(4, "v1", 8, 8, 0)])
        self.assertEqual(result["frames"][-1]["stocks"], {"A": 0, "C": 8})
        self.assert_conserved(result)

    def test_simultaneous_dropoff_provides_stock_for_pickup(self):
        self.scenario["zones"]["A"]["stock"] = 0
        self.scenario["vans"]["v2"] = {"node_id": "A", "load": 8, "capacity": 10}
        self.plan["routes"].append({
            "van_id": "v2",
            "stops": [{"zone_id": "A", "action": "dropoff", "quantity": 8}],
        })

        result = self.run_preset("normal")
        self.assert_metrics(result, "completed", True, 0, 2, 4)
        self.assert_cargo(result, "pickup", [(0, "v1", 8, 0, 8)])
        self.assert_cargo(result, "dropoff", [(0, "v2", 8, 8, 0), (4, "v1", 8, 8, 0)])
        self.assert_conserved(result)


if __name__ == "__main__":
    unittest.main()
