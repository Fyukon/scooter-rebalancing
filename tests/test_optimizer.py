import unittest
from copy import deepcopy
from unittest.mock import Mock, patch
from weakref import ref

from backend.providers.optimizer import _neighbors, _relocations, _swaps, improve_plan
from backend.providers.planner import build_plan
from backend.providers.routing import find_path
from backend.providers.scenario import load_scenario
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

    def test_out_of_range_neighbor_does_not_discard_feasible_baseline(self):
        scenario = self.scenario
        scenario["zones"]["C"]["stock"] = 0
        scenario["zones"]["D"]["target"] = 0
        scenario["vans"]["v2"] = {"node_id": "C", "load": 0, "capacity": 10}
        for road in ("CB", "AB"):
            scenario["graph"]["edges"][road]["km"] = 1e308
        baseline = build_plan(scenario, find_path)
        self.assertEqual(evaluate_plan(scenario, baseline, find_path)["status"], "completed")
        self.assertEqual(improve_plan(scenario, baseline, find_path, evaluate_plan), baseline)
        evaluator = Mock(side_effect=[
            evaluate_plan(scenario, baseline, find_path), ValueError("Unexpected evaluator error"),
        ])
        with self.assertRaisesRegex(ValueError, "Unexpected evaluator error"):
            improve_plan(scenario, baseline, find_path, evaluator)
        baseline["routes"][0]["van_id"] = "v2"
        with self.assertRaisesRegex(ValueError, "Fleet distance exceeds"):
            improve_plan(scenario, baseline, find_path, evaluate_plan)

    def test_custom_evaluator_price_takes_precedence_over_frame_distance(self):
        scenario = load_scenario("morning")
        baseline = build_plan(scenario, find_path)

        def evaluate(scenario, plan, router):
            return dict(evaluate_plan(scenario, plan, router), distance_km=42)

        improved = improve_plan(scenario, baseline, find_path, evaluate)
        self.assertLessEqual(
            evaluate(scenario, improved, find_path)["makespan_min"],
            evaluate(scenario, baseline, find_path)["makespan_min"],
        )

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
        fractional = metrics(12.5, 30)
        fractional["frames"][0]["events"] = [{"kind": "arrive", "minute": 1, "edge_id": "AB"}]
        cases = (
            ("shorter but slower", baseline, metrics(10, 35), False),
            ("evaluator supplies fractional km", metrics(13, 30), fractional, True),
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

    def test_moves_a_whole_trip_to_a_free_van(self):
        self.scenario["vans"]["v2"] = {"node_id": "C", "load": 0, "capacity": 10}
        first_trip, second_trip = (
            self.baseline["routes"][0]["stops"][:2],
            self.baseline["routes"][0]["stops"][2:],
        )
        expected = {"routes": [
            {"van_id": "v1", "stops": second_trip},
            {"van_id": "v2", "stops": first_trip},
        ]}
        for explicit_route in (False, True):
            with self.subTest(explicit_route=explicit_route):
                baseline = deepcopy(self.baseline)
                if explicit_route:
                    baseline["routes"].append({"van_id": "v2", "stops": []})
                original = deepcopy(baseline)

                improved = improve_plan(self.scenario, baseline, find_path, evaluate_plan)

                self.assertEqual(improved, expected)
                self.assertEqual(baseline, original)
                result = evaluate_plan(self.scenario, improved, find_path)
                self.assertTrue(result["deadline_met"])
                self.assertEqual(result["distance_km"], 2)
                self.assertEqual(result["makespan_min"], 1)

    def test_skips_relocation_when_fleet_distance_overflows(self):
        scenario = self.scenario
        scenario["graph"] = {
            "nodes": {node: {} for node in "HAB"},
            "edges": {
                start + end: {"start": start, "end": end, "km": 1e308, "minutes": 1}
                for start, end in ("HA", "AB")
            },
        }
        scenario["zones"] = {zone: scenario["zones"][zone] for zone in "AB"}
        scenario["vans"]["v2"] = {"node_id": "H", "load": 0, "capacity": 10}
        self.baseline["routes"][0]["stops"] = self.baseline["routes"][0]["stops"][2:]
        base_result = evaluate_plan(scenario, self.baseline, find_path)
        self.assertTrue(base_result["deadline_met"])
        self.assertEqual(float(base_result["distance_km"]), 1e308)
        evaluate = Mock(wraps=evaluate_plan)

        improved = improve_plan(scenario, self.baseline, find_path, evaluate)

        self.assertEqual(improved, self.baseline)
        self.assertEqual(evaluate.call_count, 2)

    def test_propagates_other_evaluation_errors_for_candidates(self):
        baseline_result = evaluate_plan(self.scenario, self.baseline, find_path)
        evaluate = Mock(side_effect=(baseline_result, ValueError("Evaluator failed.")))

        with self.assertRaisesRegex(ValueError, "Evaluator failed"):
            improve_plan(self.scenario, self.baseline, find_path, evaluate)

    def test_rejects_relocation_to_a_van_with_insufficient_capacity(self):
        self.scenario["vans"]["v2"] = {"node_id": "C", "load": 0, "capacity": 1}
        self.scenario["zones"]["C"]["stock"] = 2
        self.scenario["zones"]["D"]["target"] = 2
        stops = self.baseline["routes"][0]["stops"]
        for stop in stops[:2]:
            stop["quantity"] = 2
        evaluated = []

        def evaluate(scenario, plan, router):
            result = evaluate_plan(scenario, plan, router)
            evaluated.append((plan, result["status"]))
            return result

        improved = improve_plan(self.scenario, self.baseline, find_path, evaluate)

        rejected = {"routes": [
            {"van_id": "v1", "stops": stops[2:]},
            {"van_id": "v2", "stops": stops[:2]},
        ]}
        self.assertIn((rejected, "invalid"), evaluated)
        self.assertEqual(improved, {"routes": [{"van_id": "v1", "stops": stops[2:] + stops[:2]}]})

    def test_rejects_relocation_before_stock_arrives(self):
        self.scenario["vans"]["v1"]["node_id"] = "C"
        self.scenario["vans"]["v2"] = {"node_id": "A", "load": 0, "capacity": 10}
        self.scenario["zones"]["A"]["stock"] = 0
        self.scenario["zones"]["D"]["target"] = 0
        stops = self.baseline["routes"][0]["stops"]
        stops[1]["zone_id"] = "A"
        evaluated = []

        def evaluate(scenario, plan, router):
            result = evaluate_plan(scenario, plan, router)
            evaluated.append((plan, result["status"]))
            return result

        improved = improve_plan(self.scenario, self.baseline, find_path, evaluate)

        rejected = {"routes": [
            {"van_id": "v1", "stops": stops[:2]},
            {"van_id": "v2", "stops": stops[2:]},
        ]}
        self.assertIn((rejected, "invalid"), evaluated)
        self.assertEqual(improved, self.baseline)

    def test_inserts_a_trip_at_each_boundary_of_an_active_route(self):
        self.scenario["vans"]["v2"] = {"node_id": "C", "load": 0, "capacity": 10}
        self.scenario["zones"]["A"]["stock"] = 2
        self.scenario["zones"]["D"]["target"] = 2
        receiving_trip, first_trip = (
            self.baseline["routes"][0]["stops"][:2],
            self.baseline["routes"][0]["stops"][2:],
        )
        second_trip = deepcopy(first_trip)
        second_trip[1]["zone_id"] = "D"
        self.baseline["routes"][0]["stops"] = first_trip + second_trip
        self.baseline["routes"].append({"van_id": "v2", "stops": receiving_trip})
        evaluated = []

        def evaluate(scenario, plan, router):
            evaluated.append(plan)
            return evaluate_plan(scenario, plan, router)

        improve_plan(self.scenario, self.baseline, find_path, evaluate)

        for stops in (second_trip + receiving_trip, receiving_trip + second_trip):
            with self.subTest(stops=stops):
                self.assertIn({"routes": [
                    {"van_id": "v1", "stops": first_trip},
                    {"van_id": "v2", "stops": stops},
                ]}, evaluated)

    def test_continues_from_an_improved_plan_until_no_move_helps(self):
        for van_id in ("v2", "v3"):
            self.scenario["vans"][van_id] = {"node_id": "A", "load": 0, "capacity": 10}
        self.scenario["zones"]["A"]["stock"] = 3
        self.scenario["zones"]["B"]["target"] = 3
        self.scenario["zones"]["C"]["stock"] = 0
        self.scenario["zones"]["D"]["target"] = 0
        stops = self.baseline["routes"][0]["stops"]
        stops[:] = [deepcopy(stop) for _ in range(3) for stop in stops[2:]]
        original = deepcopy(self.baseline)
        baseline = evaluate_plan(self.scenario, self.baseline, find_path)
        self.assertEqual((baseline["distance_km"], baseline["makespan_min"]), (5, 5))

        improved = improve_plan(self.scenario, self.baseline, find_path, evaluate_plan)
        result = evaluate_plan(self.scenario, improved, find_path)
        self.assertTrue(result["deadline_met"])
        self.assertEqual((result["distance_km"], result["makespan_min"]), (3, 1))
        self.assertEqual(self.baseline, original)
        self.assertEqual(
            improve_plan(self.scenario, self.baseline, find_path, evaluate_plan),
            improved,
        )

    def test_stops_on_tied_neighbors(self):
        metrics = evaluate_plan(self.scenario, self.baseline, find_path)
        evaluated = []

        def evaluate(scenario, plan, router):
            evaluated.append(plan)
            return metrics

        self.assertEqual(improve_plan(self.scenario, self.baseline, find_path, evaluate), self.baseline)
        self.assertEqual(len(evaluated), 2)

    def test_preserves_best_move_when_budget_ends_mid_round(self):
        self.scenario["vans"]["v2"] = {"node_id": "C", "load": 0, "capacity": 10}
        for budget, distance in ((2, 3), (3, 2)):
            with self.subTest(budget=budget):
                evaluate = Mock(wraps=evaluate_plan)
                with patch("backend.providers.optimizer._MAX_EVALUATIONS", budget), \
                        patch("backend.providers.optimizer.deepcopy", wraps=deepcopy) as copies:
                    improved = improve_plan(self.scenario, self.baseline, find_path, evaluate)

                self.assertEqual(evaluate.call_count, budget)
                self.assertEqual(copies.call_count, budget)
                result = evaluate_plan(self.scenario, improved, find_path)
                self.assertTrue(result["deadline_met"])
                self.assertEqual(result["distance_km"], distance)

    def test_distinct_routes_with_equal_decimal_distance_keep_the_faster_van(self):
        scenario = {
            "graph": {
                "nodes": {node: {} for node in "AXBSD"},
                "edges": {
                    start + end: {"start": start, "end": end, "km": km, "minutes": minutes}
                    for start, end, km, minutes in (
                        ("A", "X", 0.1, 1), ("X", "S", 0.2, 1),
                        ("B", "S", 0.3, 4), ("S", "D", 0.4, 1),
                    )
                },
            },
            "zones": {
                "S": {"node_id": "S", "stock": 150, "target": 140},
                "D": {"node_id": "D", "stock": 0, "target": 10},
            },
            "vans": {
                van: {"node_id": node, "load": 0, "capacity": 10}
                for van, node in (("v1", "A"), ("v2", "B"))
            },
            "deadline_min": 10,
            "service_minutes_per_scooter": 0,
        }
        baseline = build_plan(scenario, find_path)
        for shorter in (False, True):
            with self.subTest(shorter=shorter):
                if shorter:
                    # Both totals round to 0.7 as floats.
                    scenario["graph"]["edges"]["BS"]["km"] = 0.29999999999999993
                improved = improve_plan(scenario, baseline, find_path, evaluate_plan)
                result = evaluate_plan(scenario, improved, find_path)
                self.assertEqual(result["distance_km"], 0.7)
                self.assertEqual(result["makespan_min"], 3)

    def test_first_neighbor_opens_only_one_relocation_stream(self):
        vans = {f"v{i}": {} for i in range(100)}
        plan = {"routes": [
            {"van_id": van_id, "stops": self.baseline["routes"][0]["stops"][:2]}
            for van_id in vans
        ]}
        with (
            patch("backend.providers.optimizer.deepcopy", wraps=deepcopy) as copy_plan,
            patch("backend.providers.optimizer._relocations", wraps=_relocations) as relocations,
        ):
            next(_neighbors(plan, vans))
        self.assertEqual(copy_plan.call_count, 1)
        self.assertEqual(relocations.call_count, 1)

    def test_neighbor_streams_release_consumed_plan_copies(self):
        class Candidate(dict):
            pass

        vans = {f"v{i}": {} for i in range(100)}
        plan = {"routes": [
            {"van_id": van_id, "stops": self.baseline["routes"][0]["stops"][:2]}
            for van_id in vans
        ]}
        copies = []

        def copy_candidate(original):
            candidate = Candidate(deepcopy(original))
            copies.append(ref(candidate))
            return candidate

        with patch("backend.providers.optimizer.deepcopy", side_effect=copy_candidate):
            neighbors = _neighbors(plan, vans)
            for _ in range(4):
                next(neighbors)
            self.assertEqual(len(copies), 4)
            self.assertTrue(all(candidate() is None for candidate in copies[:-1]))

    def test_identical_trips_skip_swap_pair_enumeration(self):
        route = self.baseline["routes"][0]
        route["stops"] = route["stops"][:2] * 10_000
        with patch("backend.providers.optimizer.combinations", return_value=iter(())) as pairs:
            self.assertEqual(list(_swaps(self.baseline, 0)), [])
        pairs.assert_not_called()

    def test_equal_fractional_distance_keeps_the_faster_greedy_plan(self):
        scenario = self.scenario
        scenario["vans"]["v2"] = dict(scenario["vans"]["v1"])
        scenario["zones"]["A"]["stock"] = 40
        scenario["zones"]["B"]["target"] = 40
        scenario["zones"]["C"]["stock"] = 0
        scenario["zones"]["D"]["target"] = 0
        scenario["graph"]["edges"]["AB"]["km"] = 0.1
        scenario["graph"]["edges"]["BA"]["km"] = 0.2
        scenario["deadline_min"] = 45

        baseline = build_plan(scenario, find_path)
        improved = improve_plan(scenario, baseline, find_path, evaluate_plan)

        for plan in (baseline, improved):
            result = evaluate_plan(scenario, plan, find_path)
            self.assertTrue(result["deadline_met"])
            self.assertEqual((result["distance_km"], result["makespan_min"]), (0.8, 3))

    def two_van_approach_scenario(self):
        scenario = self.scenario
        scenario["graph"] = {
            "nodes": {node: {} for node in "ABXSD"},
            "edges": {
                road: dict(start=road[0], end=road[1], km=km, minutes=minutes)
                for road, km, minutes in [("AX", 0.1, 1), ("XS", 0.2, 1),
                                          ("BS", 0.3, 4), ("SD", 0.4, 1)]
            },
        }
        scenario["zones"] = {"S": dict(node_id="S", stock=10, target=0),
                             "D": dict(node_id="D", stock=0, target=10)}
        scenario["vans"]["v2"] = dict(node_id="B", load=0, capacity=10)
        return scenario

    def test_distance_across_different_roads_breaks_only_real_ties_by_time(self):
        scenario = self.two_van_approach_scenario()
        # Both totals serialize as 0.7. Only the second approach saves distance.
        for approach_km, winner, minutes in [(0.3, "v1", 3), (0.29999999999999993, "v2", 3)]:
            with self.subTest(approach_km=approach_km):
                scenario["graph"]["edges"]["BS"]["km"] = approach_km
                scenario["graph"]["edges"]["BS"]["minutes"] = 2
                baseline = build_plan(scenario, find_path)
                improved = improve_plan(scenario, baseline, find_path, evaluate_plan)
                result = evaluate_plan(scenario, improved, find_path)
                self.assertEqual([r["van_id"] for r in improved["routes"] if r["stops"]], [winner])
                self.assertEqual((result["distance_km"], result["makespan_min"]), (0.7, minutes))

    def test_wrapping_the_evaluator_preserves_the_strictly_shorter_route(self):
        scenario = self.two_van_approach_scenario()
        scenario["graph"]["edges"]["BS"]["km"] = 0.29999999999999993
        scenario["graph"]["edges"]["BS"]["minutes"] = 2
        baseline = build_plan(scenario, find_path)
        wrapped = Mock(wraps=evaluate_plan)
        improved = improve_plan(scenario, baseline, find_path, wrapped)
        self.assertEqual([r["van_id"] for r in improved["routes"] if r["stops"]], ["v2"])

    def test_equal_custom_prices_keep_the_faster_van_with_or_without_frames(self):
        scenario = self.two_van_approach_scenario()

        def fixed_price(*args):
            return dict(evaluate_plan(*args), distance_km=0.7)

        def price_without_frames(*args):
            result = fixed_price(*args)
            del result["frames"]
            return result

        for approach_km in (0.6, 0.29999999999999993):
            scenario["graph"]["edges"]["BS"]["km"] = approach_km
            baseline = build_plan(scenario, find_path)
            for evaluator in (fixed_price, price_without_frames):
                with self.subTest(approach_km=approach_km, evaluator=evaluator.__name__):
                    plan = improve_plan(scenario, baseline, find_path, evaluator)
                    result = evaluate_plan(scenario, plan, find_path)
                    self.assertEqual([r["van_id"] for r in plan["routes"] if r["stops"]], ["v1"])
                    self.assertEqual(result["makespan_min"], 3)

    def test_identical_trips_are_recognized_in_one_pass(self):
        comparisons = 0

        class CountedStop(dict):
            def __eq__(self, other):
                nonlocal comparisons
                comparisons += 1
                return super().__eq__(other)

        trips = 6
        route = self.baseline["routes"][0]
        trip = route["stops"][2:]
        route["stops"] = [CountedStop(stop) for _ in range(trips) for stop in trip]
        self.scenario["zones"]["A"]["stock"] = trips
        self.scenario["zones"]["B"]["target"] = trips
        self.scenario["deadline_min"] = 20
        result = improve_plan(self.scenario, self.baseline, find_path, evaluate_plan)
        self.assertLessEqual(comparisons, 2 * trips)
        self.assertEqual(result, self.baseline)

    def test_identical_trip_swaps_leave_budget_for_relocation(self):
        self.scenario["vans"]["v2"] = {"node_id": "A", "load": 0, "capacity": 10}
        self.scenario["zones"]["A"]["stock"] = 24
        self.scenario["zones"]["B"]["target"] = 24
        self.scenario["zones"]["C"]["stock"] = 0
        self.scenario["zones"]["D"]["target"] = 0
        self.scenario["deadline_min"] = 50
        stops = self.baseline["routes"][0]["stops"]
        stops[:] = [deepcopy(stop) for _ in range(24) for stop in stops[2:]]

        baseline = evaluate_plan(self.scenario, self.baseline, find_path)
        self.assertTrue(baseline["deadline_met"])
        self.assertEqual(baseline["distance_km"], 47)

        improved = improve_plan(self.scenario, self.baseline, find_path, evaluate_plan)
        result = evaluate_plan(self.scenario, improved, find_path)

        self.assertTrue(result["deadline_met"])
        self.assertEqual(result["distance_km"], 46)

    def test_interleaves_moves_before_exhausting_the_budget(self):
        quantities = list(range(1, 11)) * 2 + [1, 2, 3, 4]
        self.scenario["vans"]["v2"] = {"node_id": "A", "load": 0, "capacity": 10}
        self.scenario["zones"]["A"]["stock"] = sum(quantities)
        self.scenario["zones"]["B"]["target"] = sum(quantities)
        self.scenario["zones"]["C"]["stock"] = 0
        self.scenario["zones"]["D"]["target"] = 0
        self.scenario["deadline_min"] = 45
        stops = self.baseline["routes"][0]["stops"]
        stops[:] = [dict(stop, quantity=quantity) for quantity in quantities for stop in stops[2:]]
        evaluate = Mock(wraps=evaluate_plan)

        improved = improve_plan(self.scenario, self.baseline, find_path, evaluate)

        result = evaluate_plan(self.scenario, improved, find_path)
        self.assertTrue(result["deadline_met"])
        self.assertEqual(result["deficit_at_deadline"], 0)
        self.assertEqual(result["distance_km"], 46)
        self.assertLessEqual(evaluate.call_count, 256)

    def test_evaluates_equivalent_relocations_once_per_direction(self):
        self.scenario["vans"]["v2"] = {"node_id": "A", "load": 0, "capacity": 10}
        self.scenario["zones"]["A"]["stock"] = 3
        self.scenario["zones"]["B"]["target"] = 3
        self.scenario["zones"]["C"]["stock"] = 0
        self.scenario["zones"]["D"]["target"] = 0
        trip = self.baseline["routes"][0]["stops"][2:]
        self.baseline["routes"][0]["stops"] = deepcopy(trip + trip)
        self.baseline["routes"].append({"van_id": "v2", "stops": deepcopy(trip)})
        metrics = evaluate_plan(self.scenario, self.baseline, find_path)
        evaluate = Mock(return_value=metrics)

        improve_plan(self.scenario, self.baseline, find_path, evaluate)

        self.assertEqual(evaluate.call_count, 3)  # Baseline and one move in each direction.

    def test_idle_recipient_gets_a_turn_before_budget_runs_out(self):
        for edge in ("BC", "CB"):
            del self.scenario["graph"]["edges"][edge]
        for edge in ("CD", "DC"):
            self.scenario["graph"]["edges"][edge]["minutes"] = 0.5
        for van_id, node in (("v2", "C"), ("v3", "A")):
            self.scenario["vans"][van_id] = {"node_id": node, "load": 0, "capacity": 10}
        for source, target in ("AB", "CD"):
            self.scenario["zones"][source]["stock"] = 84
            self.scenario["zones"][target]["target"] = 84
        self.scenario["deadline_min"] = 45
        self.baseline["routes"] = [
            {"van_id": van_id, "stops": [
                {"zone_id": zone, "action": action, "quantity": quantity}
                for quantity in (3, 4) * 12
                for zone, action in ((source, "pickup"), (target, "dropoff"))
            ]}
            for van_id, source, target in (("v1", "A", "B"), ("v2", "C", "D"))
        ]
        evaluate = Mock(wraps=evaluate_plan)

        improved = improve_plan(self.scenario, self.baseline, find_path, evaluate)

        result = evaluate_plan(self.scenario, improved, find_path)
        self.assertTrue(result["deadline_met"])
        self.assertEqual(result["deficit_at_deadline"], 0)
        self.assertEqual((result["distance_km"], result["makespan_min"]), (93, 45))
        self.assertLessEqual(evaluate.call_count, 256)
