import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend.dispatch import run_demo
from backend.providers.routing import find_path
from backend.providers.scenario import compute_balances, load_scenario, preset_events
from backend.scenario_io import load_scenario_file
from backend.simulator import simulate


REPO_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "examples" / "innopolis-detour.json"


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

    def test_balances_for_a_loaded_scenario_use_zone_ids(self):
        scenario = json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))
        loaded = load_scenario_file(EXAMPLE_PATH)

        first_surplus, first_deficit = compute_balances(loaded)
        surplus, deficit = compute_balances(loaded)
        first_surplus["campus"] = 0
        first_deficit["tech-park"] = 0

        self.assertEqual(surplus, {"campus": 14})
        self.assertEqual(deficit, {"tech-park": 8})
        self.assertEqual(loaded, scenario)

    def test_demo_command_replays_the_checked_in_detour(self):
        completed = subprocess.run(
            [sys.executable, "-m", "examples.scenario_demo"],
            cwd=REPO_ROOT, capture_output=True, text=True, check=True,
        )
        summary = json.loads(completed.stdout)
        self.assertEqual(summary["roads_traveled"], {"v1": ["AB", "BD", "DC"]})
        self.assertEqual(
            (summary["status"], summary["distance_km"], summary["makespan_min"],
             summary["deficit_at_deadline"]),
            ("completed", 4, 7, 0),
        )
        self.assertTrue(summary["deadline_met"])
        self.assertIsNone(summary["reason"])

    def test_demo_command_reports_late_completion(self):
        scenario = load_scenario_file(EXAMPLE_PATH)
        scenario["deadline_min"] = 5
        self.write_scenario(scenario)

        completed = subprocess.run(
            [sys.executable, "-m", "examples.scenario_demo", str(self.path)],
            cwd=REPO_ROOT, capture_output=True, text=True, check=True,
        )
        summary = json.loads(completed.stdout)
        self.assertEqual(summary["status"], "completed")
        self.assertFalse(summary["deadline_met"])
        self.assertEqual(summary["reason"], "Completed after the deadline.")
        self.assertEqual(summary["makespan_min"], 7)
        self.assertEqual(summary["deficit_at_deadline"], 8)

    def test_demo_command_reports_an_invalid_replay_as_an_error(self):
        scenario = load_scenario_file(EXAMPLE_PATH)
        edges = scenario["graph"]["edges"]
        edges["direct"] = edges.pop("BC")
        self.write_scenario(scenario)

        completed = subprocess.run(
            [sys.executable, "-m", "examples.scenario_demo", str(self.path)],
            cwd=REPO_ROOT, capture_output=True, text=True,
        )
        self.assertEqual(completed.returncode, 2)
        self.assertEqual(completed.stdout, "")
        self.assertIn(str(self.path), completed.stderr)
        self.assertIn("unknown edge 'BC'", completed.stderr)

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

    def test_reports_file_and_nested_field_for_duplicate_and_overflow(self):
        for minutes_field, message in (
            ('"minutes": 2, "minutes": 3', "duplicate"),
            ('"minutes": 1e999', "out of range"),
        ):
            with self.subTest(minutes_field=minutes_field):
                scenario = load_scenario()
                edge = scenario["graph"]["edges"]["BC"]
                edge["minutes"] = "replace-duration"
                raw = json.dumps(scenario).replace('"minutes": "replace-duration"', minutes_field)
                self.path.write_text(raw, encoding="utf-8")
                with self.assertRaises(ValueError) as error:
                    load_scenario_file(self.path)
                self.assertIn("scenario.json: graph.edges.BC.minutes:", str(error.exception))
                self.assertIn(message, str(error.exception))

    def test_rejects_nonstandard_json_constant(self):
        self.path.write_text('{"deadline_min": NaN}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "NaN is not a JSON number"):
            load_scenario_file(self.path)

    def test_rejects_service_time_overflow_at_largest_van_capacity(self):
        scenario = load_scenario()
        scenario["vans"] = {
            "v1": {"node_id": "A", "capacity": 1},
            "v2": {"node_id": "A", "capacity": 10},
        }
        scenario["service_minutes_per_scooter"] = 1e308
        self.write_scenario(scenario)
        with self.assertRaises(ValueError) as error:
            load_scenario_file(self.path)
        self.assertIn("scenario.json: service_minutes_per_scooter:", str(error.exception))

    def test_simulator_preserves_finite_frames_when_service_time_overflows(self):
        scenario = load_scenario("detour")
        scenario["service_minutes_per_scooter"] = 1.2e307
        self.write_scenario(scenario)
        loaded = load_scenario_file(self.path)
        plan = {
            "routes": [{
                "van_id": "v1",
                "stops": [
                    {"zone_id": "A", "action": "pickup", "quantity": 8},
                    {"zone_id": "C", "action": "dropoff", "quantity": 8},
                ],
            }],
        }
        result = simulate(loaded, plan, find_path, preset_events("detour"))

        json.dumps(result, allow_nan=False)
        self.assertEqual(result["status"], "invalid")
        self.assertIn("service completion time", result["reason"])
        self.assertIsNone(result["makespan_min"])
        final = result["frames"][-1]
        self.assertEqual(final["stocks"], {"A": 0, "C": 0})
        self.assertEqual(final["vans"]["v1"]["load"], 8)

    def test_custom_zone_ids_work_with_a_matching_plan(self):
        scenario = load_scenario("detour")
        scenario["zones"]["campus"] = scenario["zones"].pop("A")
        scenario["zones"]["tech-park"] = scenario["zones"].pop("C")
        self.write_scenario(scenario)
        plan = {
            "routes": [{
                "van_id": "v1",
                "stops": [
                    {"zone_id": "campus", "action": "pickup", "quantity": 8},
                    {"zone_id": "tech-park", "action": "dropoff", "quantity": 8},
                ],
            }],
        }
        events = [{"id": "roadworks", "minute": 1, "edges": ["BC"]}]
        result = simulate(load_scenario_file(self.path), plan, find_path, events)
        self.assertEqual((result["status"], result["distance_km"], result["makespan_min"],
                          result["deficit_at_deadline"]), ("completed", 4, 7, 0))
        self.assertEqual(result["frames"][-1]["stocks"], {"campus": 0, "tech-park": 8})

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
