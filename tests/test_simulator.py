import json
import unittest
from copy import deepcopy

from backend.dispatch import run_demo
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
        self.scenario: dict = load_scenario()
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

    def test_fractional_closure_distinguishes_arrival_from_an_edge_already_entered(self):
        roads = self.scenario["graph"]["edges"]
        del roads["BC"]  # The only route is AB, BD, DC.
        roads["AB"]["minutes"] = 0.1
        roads["BD"]["minutes"] = 0.2

        def close_at(minute):
            closure = {"id": "at-D", "minute": minute, "edges": ["BD", "DC"]}
            result = simulate(self.scenario, self.plan, find_path, [closure])
            self.assert_conserved(result)
            frame = next(f for f in result["frames"] if f["blocked_edges"])
            self.assertEqual((frame["minute"], frame["blocked_edges"]), (minute, ["BD", "DC"]))
            return result, frame["vans"]["v1"]

        blocked, van = close_at(0.3)
        self.assertEqual((van["node_id"], van["traveled_edges"], van["load"]), ("D", ["AB", "BD"], 8))
        self.assertEqual(blocked["status"], "partial")

        admitted, van = close_at(0.30000000000000004)
        self.assertEqual((van["edge_id"], van["entry_min"], van["load"]), ("DC", 0.3, 8))
        self.assert_cargo(admitted, "dropoff", [(3.3, "v1", 8, 8, 0)])

    def test_unrepresentable_road_exit_keeps_the_van_at_the_junction(self):
        roads = self.scenario["graph"]["edges"]
        del roads["BC"]  # Force the route AB, BD, DC.
        roads["AB"]["minutes"] = roads["BD"]["minutes"] = 1e308
        roads["DC"]["minutes"] = 0.1
        result = self.run_preset("normal")

        self.assert_metrics(result, "invalid", False, 8, 1, None)
        self.assertIn("BD", result["reason"])
        self.assertEqual([e["edge_id"] for _, e in events_of_kind(result, "depart")], ["AB"])
        van = result["frames"][-1]["vans"]["v1"]
        self.assertEqual((van["node_id"], van["load"], van["traveled_edges"]), ("B", 8, ["AB"]))
        json.dumps(result, allow_nan=False)

    def test_positive_road_must_advance_the_clock(self):
        roads = self.scenario["graph"]["edges"]
        roads["AB"]["minutes"] = 0.1
        roads["BC"]["minutes"] = 1e-17
        self.scenario["deadline_min"] = 0.1
        with self.subTest("greedy plan"):
            self.assertEqual(build_plan(self.scenario, find_path), {"routes": []})

        result = self.run_preset("normal")  # Replay the original eight-scooter plan.
        self.assert_metrics(result, "invalid", False, 8, 1, None)
        self.assertEqual([frame["minute"] for frame in result["frames"]], [0, 0.1])
        self.assertEqual([e["edge_id"] for _, e in events_of_kind(result, "depart")], ["AB"])
        van = result["frames"][-1]["vans"]["v1"]
        self.assertEqual((van["node_id"], van["load"], van["traveled_edges"]), ("B", 8, ["AB"]))

    def test_three_tenth_minute_roads_meet_the_deadline(self):
        for edge_id in ("AB", "BD", "DC"):
            self.scenario["graph"]["edges"][edge_id]["minutes"] = 0.1
        self.scenario["deadline_min"] = 0.3
        plan = build_plan(self.scenario, find_path)
        self.assert_metrics(simulate(self.scenario, plan, find_path), "completed", True, 0, 4, 0.3)

    def test_nonadvancing_unload_leaves_cargo_aboard(self):
        self.scenario["service_minutes_per_scooter"] = 1e-18
        result = self.run_preset("normal")
        self.assert_metrics(result, "invalid", False, 8, 2, None)
        self.assert_cargo(result, "dropoff", [])
        final = result["frames"][-1]
        self.assertEqual(final["stocks"], {"A": 0, "C": 0})
        self.assertEqual(final["vans"]["v1"]["load"], 8)

    def test_replay_logs_only_roads_newly_closed_by_each_command(self):
        manual = {"id": "manual-1", "minute": 0.5, "edges": ["BC"]}
        for preset, preset_edges, later_changes in [
            ("detour", ["BC"], []),
            ("unreachable", ["BC", "BD"], [(1, "unreachable", ["BD"])]),
        ]:
            with self.subTest(preset=preset):
                run = run_demo({"preset": preset, "events": [manual]})
                self.assertIn({"id": preset, "minute": 1, "edges": preset_edges}, run["events"])
                self.assertIn(manual, run["events"])
                closures = [(minute, e["command_id"], e["edge_ids"])
                            for minute, e in events_of_kind(run["result"], "closure")]
                self.assertEqual(closures, [(0.5, "manual-1", ["BC"])] + later_changes)

    def test_manual_closure_logs_each_road_once_in_first_seen_order(self):
        for edges, logged, blocked in [
            (["BC", "BC"], ["BC"], ["BC"]),
            (["BD", "BC", "BD"], ["BD", "BC"], ["BC", "BD"]),
        ]:
            with self.subTest(edges=edges):
                manual = {"id": "manual-1", "minute": 1, "edges": edges.copy()}
                run: dict = run_demo({"preset": "normal", "events": [manual]})
                self.assertEqual(run["events"], [{"id": "manual-1", "minute": 1, "edges": edges}])
                frame = next(f for f in run["result"]["frames"] if f["minute"] == 1)
                closures = [(e["command_id"], e["edge_ids"]) for e in frame["events"] if e["kind"] == "closure"]
                self.assertEqual(closures, [("manual-1", logged)])
                self.assertEqual(frame["blocked_edges"], blocked)

    def test_dispatch_replays_equivalent_closure_once(self):
        first = {"id": "manual-1", "minute": 1, "edges": ["BD", "BC", "BD"]}
        repeat = {"id": "manual-1", "minute": 1, "edges": ["BC", "BD"]}
        control = run_demo({"preset": "normal", "events": [deepcopy(first)]})
        replay = run_demo({"preset": "normal", "events": [deepcopy(first), repeat]})

        self.assertEqual(replay, control)
        self.assertEqual(replay["events"], [first])
        closures = [(minute, event["command_id"], event["edge_ids"])
                    for minute, event in events_of_kind(replay["result"], "closure")]
        self.assertEqual(closures, [(1, "manual-1", ["BD", "BC"])])

    def test_dispatch_rejects_conflicting_closure_id(self):
        first = {"id": "manual-1", "minute": 1, "edges": ["BD", "BC"]}
        for change in [{"minute": 2}, {"edges": ["BD"]}]:
            with self.subTest(change=change):
                with self.assertRaisesRegex(ValueError, r"^This closure ID is already in use\.$"):
                    run_demo({"preset": "normal", "events": [first, {**first, **change}]})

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

    def test_detour_unloading_counts_at_the_exact_fractional_deadline(self):
        self.scenario["service_minutes_per_scooter"] = 0.05
        closure = [{"id": "detour", "minute": 1.4, "edges": ["BC"]}]
        # Two 0.4-minute stops and seven minutes of driving finish at 7.8.
        for deadline, on_time, deficit in [(7.8, True, 0), (7.799999999999999, False, 8)]:
            with self.subTest(deadline=deadline):
                self.scenario["deadline_min"] = deadline
                result = simulate(self.scenario, self.plan, find_path, closure)
                self.assert_metrics(result, "completed", on_time, deficit, 4, 7.8)
                self.assert_cargo(result, "pickup", [(0.4, "v1", 8, 0, 8)])
                self.assert_cargo(result, "dropoff", [(7.8, "v1", 8, 8, 0)])
                self.assertEqual([t for t, _ in events_of_kind(result, "reroute")], [2.4])
                frames = {frame["minute"]: frame for frame in result["frames"]}
                self.assertEqual(frames[deadline]["vans"]["v1"]["load"], deficit)
                self.assertEqual(frames[7.8]["stocks"], {"A": 0, "C": 8})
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

    def test_excessive_dropoff_is_rejected_before_service_without_moving_cargo(self):
        self.scenario["vans"]["v1"].update(node_id="C", load=3)
        self.scenario["zones"]["A"]["stock"] = 5
        self.scenario["service_minutes_per_scooter"] = 1
        self.scenario["deadline_min"] = 6
        stop = {"zone_id": "C", "action": "dropoff", "quantity": 4}
        plan = {"routes": [{"van_id": "v1", "stops": [stop]}]}

        result = simulate(self.scenario, plan, find_path, [])

        failures = [(t, e["van_id"], e["zone_id"]) for t, e in events_of_kind(result, "invalid")]
        self.assertEqual(failures, [(0, "v1", "C")])
        for kind in ("service_start", "pickup", "dropoff"):
            self.assertEqual(events_of_kind(result, kind), [], kind)
        self.assertEqual(result["frames"][-1]["minute"], 6)
        for frame in result["frames"]:
            with self.subTest(minute=frame["minute"]):
                self.assertEqual(frame["stocks"], {"A": 5, "C": 0})
                self.assertEqual(frame["vans"]["v1"]["load"], 3)
        self.assert_conserved(result)
        self.assert_metrics(result, "invalid", False, 8, 0, None)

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

    def test_competing_pickups_reserve_stock_until_service_finishes(self):
        self.scenario["service_minutes_per_scooter"] = 1
        self.scenario["vans"]["v2"] = deepcopy(self.scenario["vans"]["v1"])
        for order in (("v1", "v2"), ("v2", "v1")):
            with self.subTest(order=order):
                routes = [
                    {"van_id": van_id, "stops": [{"zone_id": "A", "action": "pickup", "quantity": 5}]}
                    for van_id in order
                ]
                result = simulate(self.scenario, {"routes": routes}, find_path, [])
                starts = [(t, e["van_id"], e["quantity"]) for t, e in events_of_kind(result, "service_start")]
                failures = [(t, e["van_id"]) for t, e in events_of_kind(result, "invalid")]
                self.assertEqual(starts, [(0, "v1", 5)])
                self.assertEqual(failures, [(0, "v2")])
                self.assertEqual(result["status"], "invalid")
                self.assert_cargo(result, "pickup", [(5, "v1", 5, 0, 5)])

                for frame in result["frames"]:
                    vans = frame["vans"]
                    state = (frame["stocks"]["A"], vans["v1"]["load"], vans["v2"]["load"])
                    self.assertEqual(state, (8, 0, 0) if frame["minute"] < 5 else (3, 5, 0))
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


    def test_arriving_van_can_start_pickup_when_timed_dropoff_finishes(self):
        self.scenario["service_minutes_per_scooter"] = 0.25
        self.scenario["zones"]["A"]["stock"] = 0
        self.scenario["zones"]["B"] = {"node_id": "B", "stock": 0, "target": 0}
        self.scenario["vans"]["v2"] = {"node_id": "B", "load": 8, "capacity": 10}
        self.plan["routes"][0]["stops"][0]["zone_id"] = "B"
        self.plan["routes"].append({
            "van_id": "v2",
            "stops": [{"zone_id": "B", "action": "dropoff", "quantity": 8}],
        })

        result = self.run_preset("normal")
        self.assert_metrics(result, "completed", True, 0, 2, 8)
        frames = {frame["minute"]: frame for frame in result["frames"]}
        self.assertEqual(
            [(e["kind"], e["van_id"]) for e in frames[2]["events"]],
            [("arrive", "v1"), ("dropoff", "v2"), ("service_start", "v1")],
        )
        starts = [(t, e["van_id"], e["action"], e["zone_id"])
                  for t, e in events_of_kind(result, "service_start")]
        self.assertEqual(starts, [(0, "v2", "dropoff", "B"), (2, "v1", "pickup", "B"),
                                  (6, "v1", "dropoff", "C")])
        for minute, stock, receiving_load, delivering_load in [(0, 0, 0, 8), (2, 8, 0, 0), (4, 0, 8, 0)]:
            with self.subTest(minute=minute):
                frame = frames[minute]
                self.assertEqual(frame["stocks"]["B"], stock)
                self.assertEqual(frame["vans"]["v1"]["load"], receiving_load)
                self.assertEqual(frame["vans"]["v2"]["load"], delivering_load)
        self.assert_cargo(result, "pickup", [(4, "v1", 8, 0, 8)])
        self.assert_cargo(result, "dropoff", [(2, "v2", 8, 8, 0), (8, "v1", 8, 8, 0)])
        self.assert_conserved(result)
        self.plan["routes"].reverse()
        self.assertEqual(self.run_preset("normal"), result)

    def test_dispatch_rejects_unrepresentable_closure_minute(self):
        closure = {"id": "manual-1", "minute": 10**400, "edges": ["BC"]}
        with self.assertRaisesRegex(ValueError, r"^A closure needs a valid simulation minute\.$"):
            run_demo({"preset": "normal", "events": [closure]})


if __name__ == "__main__":
    unittest.main()
