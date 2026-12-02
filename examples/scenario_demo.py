"""Show initial balances and replay the Innopolis example with road BC closed."""

import argparse
import json
from pathlib import Path

from backend.dispatch import plan_dispatch
from backend.providers.optimizer import reassign_trips
from backend.providers.routing import find_path
from backend.providers.scenario import compute_balances, preset_events
from backend.scenario_io import load_scenario_file
from backend.simulator import simulate


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="The detour closes road BC at minute 1. Keep the BC edge ID in an edited copy.",
    )
    parser.add_argument("path", nargs="?", type=Path,
                        default=Path(__file__).with_name("innopolis-detour.json"),
                        help="Path to a copy of the example JSON.")
    args = parser.parse_args()
    try:
        scenario = load_scenario_file(args.path)
    except ValueError as exc:
        parser.error(str(exc))

    surplus, deficit = compute_balances(scenario)
    plan = plan_dispatch(scenario, find_path)
    result = simulate(scenario, plan, find_path, preset_events("detour"), reassign=reassign_trips)
    if result["status"] == "invalid":
        parser.error(f"{args.path}: {result['reason']}")
    final_vans = result["frames"][-1]["vans"]
    summary = {
        "initial_surplus": surplus,
        "initial_deficit": deficit,
        "roads_traveled": {van_id: van["traveled_edges"] for van_id, van in final_vans.items()},
        "status": result["status"],
        "distance_km": result["distance_km"],
        "makespan_min": result["makespan_min"],
        "deadline_met": result["deadline_met"],
        "deficit_at_deadline": result["deficit_at_deadline"],
        "reason": result["reason"],
    }
    print(json.dumps(summary, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
