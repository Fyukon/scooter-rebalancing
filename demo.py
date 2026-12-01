"""Reference scenario and stand-ins for the team's provider functions."""

from copy import deepcopy


def load_scenario():
    """Return a fresh copy of the hand-worked scenario in AGENTS.md."""
    return {
        "id": "reference",
        "graph": {
            "nodes": {
                "A": {"x": 0, "y": 1, "label": "Metro Station"},
                "B": {"x": 2, "y": 1, "label": "Central Junction"},
                "C": {"x": 4, "y": 1, "label": "Riverside Park"},
                "D": {"x": 3, "y": 0, "label": "Canal Junction"},
            },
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


def improve_plan(scenario, base_plan, find_path, evaluate_plan):
    """Supply an independent copy until the optimizer is available."""
    return deepcopy(base_plan)


# shortcut: This lookup covers only the reference graph. Replace it with owner 3's path finder.
REFERENCE_PATHS = {
    ("A", "B"): (("AB",),),
    ("A", "C"): (("AB", "BC"), ("AB", "BD", "DC")),
    ("A", "D"): (("AB", "BD"),),
    ("B", "C"): (("BC",), ("BD", "DC")),
    ("B", "D"): (("BD",),),
    ("D", "C"): (("DC",),),
}


def find_path(graph, start, end, departure_min, blocked_edges):
    """Look up an open reference path using the fixture's fixed travel times."""
    candidates = REFERENCE_PATHS.get((start, end), ())
    if start == end and start in graph["nodes"]:
        candidates = ((),)
    roads = graph["edges"]
    for path in candidates:
        if all(edge_id in roads and edge_id not in blocked_edges for edge_id in path):
            minutes = [roads[edge_id]["minutes"] for edge_id in path]
            return {
                "status": "ok",
                "edges": list(path),
                "minutes": minutes,
                "total_minutes": sum(minutes),
                "km": sum(roads[edge_id]["km"] for edge_id in path),
            }
    return {"status": "unreachable", "edges": [], "minutes": [], "total_minutes": None, "km": 0}


def preset_events(preset):
    """Return the closure commands for a reference run."""
    if preset == "normal":
        return []
    closed_edges = {"detour": ["BC"], "unreachable": ["BC", "BD"]}
    return [{"id": preset, "minute": 1, "edges": closed_edges[preset]}]
