import unittest
from heapq import heappop
from unittest.mock import patch

from backend.providers.city_examples import city_graph, city_plan, city_scenario
from backend.providers.planner import build_plan
from backend.providers.routing import find_path
from backend.providers.scenario import load_scenario


class ProviderTests(unittest.TestCase):
    def test_cheapest_open_outgoing_road_guides_expansion(self):
        graph = {"nodes": {n: {} for n in "SABXG"}, "edges": {
            pair: dict(start=pair[0], end=pair[1], minutes=minutes, km=1)
            for pair, minutes in (("SA", 1), ("AG", 20), ("AX", 1), ("XG", 1),
                                  ("SB", 2), ("BG", 3))
        }}
        self.assertEqual(find_path(graph, "S", "G", 0, [])["edges"], ["SA", "AX", "XG"])
        popped = []

        def record_pop(queue):
            entry = heappop(queue)
            popped.append(entry[-1])
            return entry

        # A can still reach G via AG, but its only open departure now takes 20 minutes.
        with patch("backend.providers.routing.heappop", record_pop):
            route = find_path(graph, "S", "G", 0, ["AX"])
        self.assertEqual(route["edges"], ["SB", "BG"])
        self.assertNotIn("A", popped)

    def test_zero_route_requires_existing_node(self):
        graph = city_graph(True)
        self.assertEqual(find_path(graph, "?", "?", 0, None)["status"], "unreachable")
        self.assertEqual(find_path(graph, "G", "G", 0, None)["edges"], [])

    def test_undeclared_intermediate_node(self):
        graph = {"nodes": {"A": {}, "C": {}}, "edges": {
            pair: dict(start=pair[0], end=pair[1], minutes=1, km=1)
            for pair in ("AX", "XC")
        }}
        with self.assertRaisesRegex(ValueError, "Road AX references unknown node X"):
            find_path(graph, "A", "C", 0, [])

    def test_equal_time_routes_minimize_distance(self):
        route = find_path(city_graph(True), "G", "E", 0, None)
        self.assertEqual((route["edges"], route["total_minutes"], route["km"]),
                         (["GH", "HE"], 10, 2.5))

    def test_time_tie_is_not_lost_to_heuristic_rounding(self):
        for first, step, total in ((0.25, 0.1, 0.45), (2**53, 1.0, 2**53 + 2)):
            with self.subTest(first=first, step=step):
                graph = {"nodes": {"S": {}, "X": {"x": "bad"}, "Y": None, "G": {}}, "edges": {
                    pair: dict(start=pair[0], end=pair[1], minutes=minutes, km=km)
                    for pair, minutes, km in (("GS", 1, 5), ("SG", total, 5), ("SX", first, 1),
                                              ("XY", step, 1), ("YG", step, 1))
                }}
                route = find_path(graph, "S", "G", 0, [])
                self.assertEqual((route["edges"], route["total_minutes"], route["km"]),
                                 (["SX", "XY", "YG"], total, 3))

    def test_equal_decimal_minutes_at_junction_break_tie_by_distance(self):
        graph = {"nodes": {n: {} for n in "SAXG"}, "edges": {
            pair: dict(start=pair[0], end=pair[1], minutes=minutes, km=km)
            for pair, minutes, km in (("SX", 0.3, 10), ("SA", 0.1, 1),
                                      ("AX", 0.2, 1), ("XG", 1, 1))
        }}
        route = find_path(graph, "S", "G", 0, [])
        self.assertEqual((route["edges"], route["total_minutes"], route["km"]),
                         (["SA", "AX", "XG"], 1.3, 3))

    def test_directed_costs_and_closures(self):
        graph = city_graph(True)
        self.assertEqual(find_path(graph, "B", "E", 0, [])["total_minutes"], 4)
        self.assertEqual(find_path(graph, "E", "B", 0, [])["total_minutes"], 2)
        self.assertNotIn("BC", find_path(graph, "B", "C", 0, ["BC"])["edges"])
        self.assertEqual(find_path(graph, "C", "B", 0, ["BC"])["edges"], ["CB"])

    def test_parallel_edges_and_invalid_travel_times(self):
        graph = city_graph(False)
        graph["edges"]["AA-copy"] = dict(graph["edges"]["AB"])
        self.assertEqual(find_path(graph, "A", "B", 0, [])["edges"], ["AA-copy"])
        for duration in (0, -1):
            graph["edges"]["AB"]["minutes"] = duration
            with self.assertRaises(ValueError):
                find_path(graph, "A", "B", 0, [])

    def test_reference_plan_without_id_and_city_preset_typos(self):
        reference = load_scenario()
        expected = build_plan(reference, find_path)
        del reference["id"]
        self.assertEqual(build_plan(reference, find_path), expected)
        for provider in (city_scenario, city_plan):
            with self.assertRaises(ValueError):
                provider("mornign")


class RoutingContractTests(unittest.TestCase):
    def test_decimal_minutes_distinguish_ties_from_faster_routes(self):
        for first, expected_edges, expected_km in (
            (0.1, ["SA", "AG"], 2),
            (0.10000000000000002, ["SG"], 9),
        ):
            with self.subTest(first=first):
                graph = {"nodes": {node: {} for node in "SAG"}, "edges": {
                    edge: dict(start=edge[0], end=edge[1], minutes=minutes, km=km)
                    for edge, minutes, km in (("SA", first, 1), ("AG", 0.2, 1), ("SG", 0.3, 9))
                }}
                route = find_path(graph, "S", "G", 0, [])
                self.assertEqual((route["edges"], route["total_minutes"], route["km"]),
                                 (expected_edges, 0.3, expected_km))

    def test_prunes_open_roads_that_cannot_reach_goal(self):
        graph = {"nodes": {node: {} for node in "SABXG"}, "edges": {
            name: dict(start=name[0], end=name[1], minutes=minutes, km=1)
            for name, minutes in (("SA", 1.0), ("AX", 1), ("XA", 1), ("AG", 1),
                                  ("SB", 4), ("BG", 4))
        }}
        for blocked, expected in ((["AG"], ["SB", "BG"]),
                                  (["AG", "BG"], [])):
            with self.subTest(blocked=blocked):
                with patch("backend.providers.routing.heappop", wraps=heappop) as pop:
                    result = find_path(graph, "S", "G", 0, blocked)
                self.assertEqual(result["edges"], expected)
                self.assertEqual(result["status"], "ok" if expected else "unreachable")
                self.assertEqual(pop.call_count, 3 if expected else 0)

    def _route_choice_graph(self):
        return {
            "nodes": {node: {} for node in ("S", "A", "B", "C", "G")},
            "edges": {
                edge: dict(start=edge[0], end=edge[1], minutes=minutes, km=km)
                for edge, minutes, km in (
                    ("SA", 2, 2), ("AG", 3, 2),
                    ("SB", 3, 1), ("BG", 3, 1),
                    ("SC", 4, 2), ("CG", 1, 1),
                )
            },
        }

    def test_routes_minimize_time_then_distance(self):
        route = find_path(self._route_choice_graph(), "S", "G", 0, [])
        self.assertEqual(route, dict(
            status="ok", edges=["SC", "CG"], minutes=[4, 1], total_minutes=5, km=3,
        ))

    def test_closure_selects_best_remaining_route(self):
        route = find_path(self._route_choice_graph(), "S", "G", 0, ["CG"])
        self.assertEqual(route, dict(
            status="ok", edges=["SA", "AG"], minutes=[2, 3], total_minutes=5, km=4,
        ))

    def test_better_prefix_replaces_discovered_path(self):
        for direct_minutes, direct_km in ((5, 1), (4, 5)):
            with self.subTest(direct_minutes=direct_minutes, direct_km=direct_km):
                graph = {"nodes": {n: {} for n in "SAXG"}, "edges": {
                    "direct": dict(start="S", end="X", minutes=direct_minutes, km=direct_km),
                    "via-A": dict(start="S", end="A", minutes=1, km=2),
                    "to-X": dict(start="A", end="X", minutes=3, km=2),
                    "finish": dict(start="X", end="G", minutes=2, km=1),
                }}
                self.assertEqual(find_path(graph, "S", "G", 0, []),
                                 dict(status="ok", edges=["via-A", "to-X", "finish"],
                                      minutes=[1, 3, 2], total_minutes=6, km=5))

    def test_unreachable_route_returns_full_result(self):
        graph = {"nodes": {"A": {}, "B": {}}, "edges": {
            "AB": dict(start="A", end="B", minutes=1, km=1),
        }}
        expected = dict(status="unreachable", edges=[], minutes=[], total_minutes=None, km=0)
        self.assertEqual(find_path(graph, "A", "B", 0, ["AB"]), expected)
        self.assertEqual(find_path(graph, "A", "?", 0, []), expected)
