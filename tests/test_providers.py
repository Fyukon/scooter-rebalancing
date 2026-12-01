import unittest

from backend.providers.city_examples import city_graph, city_plan, city_scenario
from backend.providers.planner import build_plan
from backend.providers.routing import find_path
from backend.providers.scenario import load_scenario


class ProviderTests(unittest.TestCase):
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
