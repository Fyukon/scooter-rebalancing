import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend.dispatch import run_demo
from backend.providers.scenario import load_scenario
from backend.scenario_io import load_scenario_file


class ScenarioFileTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "scenario.json"

    def write_scenario(self, scenario):
        self.path.write_text(json.dumps(scenario, ensure_ascii=False), encoding="utf-8")

    def test_loaded_map_works_with_the_dispatch_replay(self):
        self.write_scenario(load_scenario("detour"))
        scenario = load_scenario_file(self.path)
        self.assertEqual(scenario["graph"]["basemap"], "innopolis")
        self.assertEqual(scenario["graph"]["nodes"]["C"]["label"], "Popov Technopark")

        with patch("backend.dispatch.load_scenario", return_value=scenario):
            run = run_demo({"preset": "detour"})

        self.assertIs(run["scenario"], scenario)
        result = run["result"]
        self.assertEqual((result["status"], result["distance_km"], result["makespan_min"],
                          result["deficit_at_deadline"]), ("completed", 4, 7, 0))
        self.assertEqual(result["frames"][-1]["vans"]["v1"]["traveled_edges"], ["AB", "BD", "DC"])

    def test_round_trip_preserves_city_map_and_returns_fresh_data(self):
        scenario = load_scenario("evening")
        scenario["graph"]["nodes"]["A"]["label"] = "Кампус"
        self.write_scenario(scenario)

        loaded = load_scenario_file(self.path)
        self.assertEqual(loaded, scenario)
        loaded["zones"]["A"]["stock"] = 0
        self.assertEqual(load_scenario_file(self.path), scenario)

    def test_reports_fields_for_invalid_scenario_data(self):
        for path, value in (
            ("graph.nodes.A.x", "zero"),
            ("graph.edges.BC.end", "missing"),
            ("graph.edges.BC.minutes", -1),
            ("graph.edges.BC.minutes", 0),
            ("graph.edges.BC.km", -1),
            ("zones.A.node_id", "missing"),
            ("zones.A.stock", True),
            ("zones.A.target", 1.5),
            ("vans.v1.node_id", "missing"),
            ("vans.v1.capacity", 0),
            ("vans.v1.load", 11),
            ("deadline_min", -1),
            ("service_minutes_per_scooter", -1),
        ):
            with self.subTest(path=path, value=value):
                scenario = load_scenario()
                parts = path.split(".")
                field = scenario
                for part in parts[:-1]:
                    field = field[part]
                field[parts[-1]] = value
                self.write_scenario(scenario)
                with self.assertRaises(ValueError) as error:
                    load_scenario_file(self.path)
                self.assertIn(path, str(error.exception))
                if value == "missing":
                    self.assertIn("missing", str(error.exception))

    def test_rejects_missing_fields(self):
        scenario = load_scenario()
        del scenario["graph"]["edges"]["BC"]["minutes"]
        self.write_scenario(scenario)
        with self.assertRaisesRegex(ValueError, r"graph\.edges\.BC\.minutes"):
            load_scenario_file(self.path)

    def test_reports_file_and_json_location(self):
        self.path.write_text('{\n  "graph":', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, r"scenario\.json.*line 2, column"):
            load_scenario_file(self.path)

    def test_rejects_duplicate_keys_and_nonfinite_json_numbers(self):
        for data, message in (
            ('{"id": "one", "id": "two"}', "Duplicate JSON key 'id'"),
            ('{"deadline_min": NaN}', "NaN is not a JSON number"),
            ('{"deadline_min": 1e999}', "JSON number '1e999' is out of range"),
        ):
            with self.subTest(data=data):
                self.path.write_text(data, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, message):
                    load_scenario_file(self.path)

    def test_can_omit_display_and_simulator_defaults(self):
        scenario = load_scenario()
        del scenario["graph"]["basemap"]
        del scenario["graph"]["nodes"]["A"]["label"]
        del scenario["vans"]["v1"]["load"]
        del scenario["service_minutes_per_scooter"]
        self.write_scenario(scenario)
        self.assertEqual(load_scenario_file(self.path), scenario)

    def test_reports_unreadable_file(self):
        with self.assertRaisesRegex(ValueError, r"scenario\.json"):
            load_scenario_file(self.path)
