from backend.providers.city_examples import city_plan


def build_plan(scenario, find_path):
    """Supply the hand-written transfer until the baseline planner is available."""
    if scenario.get("id") in ("morning", "evening"):
        return city_plan(scenario["id"])
    return {
        "routes": [
            {
                "van_id": "v1",
                "stops": [
                    {"zone_id": "A", "action": "pickup", "quantity": 8},
                    {"zone_id": "C", "action": "dropoff", "quantity": 8},
                ],
            },
        ],
    }
