import unittest

from backend.dispatch import run_demo
from backend.providers.city_examples import city_plan
from backend.providers.routing import find_path
from backend.providers.scenario import load_scenario, preset_events
from backend.simulator import evaluate_plan, simulate


def fixture_run(preset):
    """Replay the hand-written city assignments, independent of the planner."""
    scenario = load_scenario(preset)
    plan = city_plan(preset)
    result = simulate(scenario, plan, find_path, preset_events(preset))
    return dict(scenario=scenario, plan=plan, result=result)


class CityExamples(unittest.TestCase):
    def test_city_runs(self):
        for preset, fleet, stock, expected, roads in [
            ("morning", 3, 180, ("completed", 14, 31, 0),
             {"v1": "AB BE EF FC CB BA AB BE EF FC", "v2": "GH HI", "v3": "EF"}),
            ("evening", 4, 192, ("partial", 16.5, None, 16),
             {"v1": "CB BA AB BC CB BA", "v2": "FI IH HG", "v3": "EF FE EH", "v4": "CF FE EH"}),
        ]:
            with self.subTest(preset=preset):
                run = fixture_run(preset)
                r = run["result"]
                self.assertEqual(len(run["scenario"]["vans"]), fleet)
                self.assertEqual((r["status"], r["distance_km"], r["makespan_min"],
                                  r["deficit_at_deadline"]), expected)
                self.assertEqual(r["deadline_met"], preset == "morning")
                final = r["frames"][-1]
                for van_id, route in roads.items():
                    self.assertEqual(final["vans"][van_id]["traveled_edges"], route.split())
                stocks = final["stocks"]
                for zone, data in run["scenario"]["zones"].items():
                    shortage = 16 if preset == "evening" and zone == "I" else 0
                    self.assertEqual(stocks[zone], data["target"] - shortage)
                for frame in r["frames"]:
                    loads = [v["load"] for v in frame["vans"].values()]
                    self.assertTrue(all(0 <= load <= 10 for load in loads))
                    self.assertEqual(sum(frame["stocks"].values()) + sum(loads), stock)
                events = [e for f in r["frames"] for e in f["events"]]
                self.assertTrue(any(e["kind"] == "reroute" for e in events))
                if preset == "evening":
                    self.assertEqual({e["van_id"] for e in events if e["kind"] == "unreachable"},
                                     {"v3", "v4"})
                    self.assertTrue(any(e["kind"] == "dropoff" and e["minute"] > 14.5 for e in events))

    def test_improved_city_plan_is_evaluated_offline_and_replayed_with_closures(self):
        for preset in ("morning", "evening"):
            with self.subTest(preset=preset):
                baseline = run_demo({"preset": preset, "method": "baseline"})
                improved = run_demo({"preset": preset})
                self.assertEqual(improved["method"], "improved")
                scenario = baseline["scenario"]
                baseline_metrics = evaluate_plan(scenario, baseline["plan"], find_path)
                improved_metrics = evaluate_plan(scenario, improved["plan"], find_path)
                self.assertTrue(baseline_metrics["deadline_met"])
                self.assertTrue(improved_metrics["deadline_met"])
                self.assertLessEqual(
                    (improved_metrics["distance_km"], improved_metrics["makespan_min"]),
                    (baseline_metrics["distance_km"], baseline_metrics["makespan_min"]),
                )
                if preset == "morning":
                    self.assertEqual(
                        (baseline_metrics["distance_km"], improved_metrics["distance_km"]), (10, 10)
                    )
                else:
                    self.assertEqual(
                        (baseline_metrics["makespan_min"], improved_metrics["makespan_min"]), (24, 19)
                    )
                self.assertEqual(improved["events"], baseline["events"])
                self.assertEqual(
                    improved["result"],
                    simulate(scenario, improved["plan"], find_path, baseline["events"]),
                )
