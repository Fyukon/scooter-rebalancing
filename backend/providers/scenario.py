from backend.providers.city_examples import city_scenario, landmark


def load_scenario(preset="normal"):
    """Load a city preset or the small scenario from skills/references/integration.md."""
    if preset in ("morning", "evening"):
        return city_scenario(preset)
    return {
        "id": "reference",
        "graph": {
            "basemap": "innopolis",
            "nodes": {"A": landmark("A"), "B": landmark("B"), "C": landmark("F"), "D": landmark("D")},
            "edges": {
                "AB": {"start": "A", "end": "B", "km": 1, "minutes": 2},
                "BC": {"start": "B", "end": "C", "km": 1, "minutes": 2},
                "BD": {"start": "B", "end": "D", "km": 1, "minutes": 2},
                "DC": {"start": "D", "end": "C", "km": 2, "minutes": 3},
            },
        },
        "zones": {
            "A": {"node_id": "A", "stock": 8, "target": 0},
            "C": {"node_id": "C", "stock": 0, "target": 8},
        },
        "vans": {"v1": {"node_id": "A", "load": 0, "capacity": 10}},
        "deadline_min": 10,
        "service_minutes_per_scooter": 0,
    }


def compute_balances(scenario):
    """Split initial zone stocks into surpluses and deficits relative to their targets.

    Returns two dictionaries keyed by zone ID with positive integer amounts.
    Balanced zones appear in neither.
    """
    surplus, deficit = {}, {}
    for zone_id, zone in sorted(scenario["zones"].items()):
        difference = zone["stock"] - zone["target"]
        if difference > 0:
            surplus[zone_id] = difference
        elif difference < 0:
            deficit[zone_id] = -difference
    return surplus, deficit


def preset_events(preset):
    """Return the closure commands for a reference run."""
    if preset == "morning":
        return [dict(id="market-repairs", minute=4, edges=["BC"])]
    if preset == "evening":
        return [dict(id="east-road-closure", minute=3, edges=["FI"]),
                dict(id="bridge-closure", minute=9, edges=["HI"])]
    if preset == "normal":
        return []
    closed_edges = {"detour": ["BC"], "unreachable": ["BC", "BD"]}
    return [{"id": preset, "minute": 1, "edges": closed_edges[preset]}]
