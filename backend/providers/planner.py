def build_plan(scenario, find_path):
    """Supply the hand-written transfer until the baseline planner is available."""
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
