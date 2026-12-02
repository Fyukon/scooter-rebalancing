"""Read scenario files at the boundary of the simulator."""

import json
from math import isfinite
from pathlib import Path
from sys import float_info


class _ObjectPairs(list):
    """Keep keys and duplicates until their full paths are known."""


def _decode(value, field=""):
    if isinstance(value, _ObjectPairs):
        result = {}
        for key, item in value:
            child = f"{field}.{key}" if field else key
            if key in result:
                raise ValueError(f"{child}: duplicate JSON key.")
            result[key] = _decode(item, child)
        return result
    if isinstance(value, list):
        return [_decode(item, f"{field}[{index}]") for index, item in enumerate(value)]
    if isinstance(value, float) and not isfinite(value):
        raise ValueError(f"{field or 'scenario'}: JSON number is out of range.")
    return value


def _reject_constant(value):
    raise ValueError(f"{value} is not a JSON number.")


def _records(value, field):
    if not isinstance(value, dict):
        raise ValueError(f"{field}: expected an object.")
    for identifier, record in value.items():
        if not identifier.strip():
            raise ValueError(f"{field}: expected a nonempty ID.")
        if not isinstance(record, dict):
            raise ValueError(f"{field}.{identifier}: expected an object.")
    return value


def _number(value, field):
    if type(value) not in (int, float) or abs(value) > float_info.max or not isfinite(value):
        raise ValueError(f"{field}: expected a finite number.")
    return value


def _count(value, field, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{field}: expected an integer of at least {minimum}.")
    return value


def _node(value, nodes, field):
    if not isinstance(value, str) or value not in nodes:
        raise ValueError(f"{field}: unknown node {value!r}.")


def _validate_scenario(scenario):
    if not isinstance(scenario, dict):
        raise ValueError("scenario: expected an object.")
    scenario_id = scenario.get("id")
    if not isinstance(scenario_id, str) or not scenario_id.strip():
        raise ValueError("id: expected a nonempty string.")

    graph = scenario.get("graph")
    if not isinstance(graph, dict):
        raise ValueError("graph: expected an object.")
    if "basemap" in graph and not isinstance(graph["basemap"], str):
        raise ValueError("graph.basemap: expected a string.")
    nodes = _records(graph.get("nodes"), "graph.nodes")
    if not nodes:
        raise ValueError("graph.nodes: expected at least one node.")
    for identifier, node in nodes.items():
        field = f"graph.nodes.{identifier}"
        _number(node.get("x"), f"{field}.x")
        _number(node.get("y"), f"{field}.y")
        if "label" in node and not isinstance(node["label"], str):
            raise ValueError(f"{field}.label: expected a string.")

    for identifier, edge in _records(graph.get("edges"), "graph.edges").items():
        field = f"graph.edges.{identifier}"
        _node(edge.get("start"), nodes, f"{field}.start")
        _node(edge.get("end"), nodes, f"{field}.end")
        if _number(edge.get("km"), f"{field}.km") < 0:
            raise ValueError(f"{field}.km: expected a nonnegative distance.")
        if _number(edge.get("minutes"), f"{field}.minutes") <= 0:
            raise ValueError(f"{field}.minutes: expected a positive travel time.")

    for identifier, zone in _records(scenario.get("zones"), "zones").items():
        field = f"zones.{identifier}"
        _node(zone.get("node_id"), nodes, f"{field}.node_id")
        _count(zone.get("stock"), f"{field}.stock")
        _count(zone.get("target"), f"{field}.target")

    largest_capacity = 0
    for identifier, van in _records(scenario.get("vans"), "vans").items():
        field = f"vans.{identifier}"
        _node(van.get("node_id"), nodes, f"{field}.node_id")
        capacity = _count(van.get("capacity"), f"{field}.capacity", minimum=1)
        load = _count(van.get("load", 0), f"{field}.load")
        if load > capacity:
            raise ValueError(f"{field}.load: cannot exceed capacity {capacity}.")
        largest_capacity = max(largest_capacity, capacity)

    if _number(scenario.get("deadline_min"), "deadline_min") < 0:
        raise ValueError("deadline_min: expected a nonnegative time.")
    service_field = "service_minutes_per_scooter"
    service = _number(scenario.get(service_field, 0), service_field)
    if service < 0:
        raise ValueError(f"{service_field}: expected a nonnegative time.")
    try:
        _number(service * largest_capacity, service_field)
    except (OverflowError, ValueError) as exc:
        raise ValueError(
            f"{service_field}: service time at van capacity {largest_capacity} must be finite."
        ) from exc


def load_scenario_file(path):
    """Read a UTF-8 JSON file and return a fresh, validated Scenario dictionary."""
    path = Path(path)
    try:
        with path.open(encoding="utf-8") as source:
            raw = json.load(source, object_pairs_hook=_ObjectPairs, parse_constant=_reject_constant)
        scenario = _decode(raw)
        _validate_scenario(scenario)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc
    except (OSError, ValueError) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    return scenario
