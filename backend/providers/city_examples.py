"""Hand-authored city-scale cases for dispatch integration and demonstrations."""


# Local map coordinates shared with frontend/innopolis.js.
LANDMARKS = {
    "A": ("Campus 5", -30, 102),
    "B": ("University", 325, 158),
    "C": ("Robotics Center", 1038, -186),
    "D": ("Sports Complex", 156, 385),
    "E": ("Kindergarten 2", 529, 577),
    "F": ("Popov Technopark", 806, 340),
    "G": ("City Park", 119, 911),
    "H": ("Art Space", 540, 1196),
    "I": ("Tsentralnaya St", 832, 796),
}


def landmark(key):
    label, x, y = LANDMARKS[key]
    return dict(label=label, x=x, y=y)


def city_graph(evening):
    nodes = {key: landmark(key) for key in LANDMARKS}
    edges = {}
    for pair, km, minutes in [
        ("AB", 1, 2), ("BC", 1, 2), ("DE", 1.5, 3), ("EF", 1, 2),
        ("GH", 1, 2), ("HI", 1, 2), ("AD", 2, 4), ("DG", 2, 4),
        ("BE", 1, 2), ("EH", 1.5, 3), ("CF", 1.5, 3), ("FI", 1, 2),
    ]:
        for start, end in (pair, reversed(pair)):
            traffic = 2 if evening and end in ("E", "H") else 1
            edges[start + end] = dict(start=start, end=end, km=km, minutes=minutes * traffic)
    return dict(nodes=nodes, edges=edges, basemap="innopolis")


# (source, destination, scooters) in service order for each van.
MORNING = {
    "v1": [("A", "C", 10), ("A", "C", 8)],
    "v2": [("G", "I", 10)],
    "v3": [("E", "F", 8)],
}
EVENING = {
    "v1": [("C", "A", 10), ("C", "A", 4)],
    "v2": [("F", "G", 8)],
    "v3": [("E", "I", 10)],
    "v4": [("C", "I", 6)],
}


def transfers_for(preset):
    if preset == "morning":
        return MORNING
    if preset == "evening":
        return EVENING
    raise ValueError(f"Unknown city scenario: {preset}")


def city_scenario(preset):
    evening = preset == "evening"
    stock = {"A": 24, "C": 20, "E": 34, "F": 30, "G": 42, "I": 30}
    if evening:
        stock = {"A": 24, "C": 50, "E": 38, "F": 34, "G": 30, "I": 16}
    zones = {key: dict(node_id=key, stock=q, target=q) for key, q in stock.items()}
    vans = {}
    jobs = transfers_for(preset)
    for van, transfers in jobs.items():
        vans[van] = dict(node_id=transfers[0][0], capacity=10, load=0)
        for src, dst, quantity in transfers:
            zones[src]["target"] -= quantity
            zones[dst]["target"] += quantity
    return dict(id=preset, graph=city_graph(evening), zones=zones, vans=vans,
                deadline_min=45, service_minutes_per_scooter=0.25)


def city_plan(preset):
    routes = []
    for van, transfers in transfers_for(preset).items():
        stops = []
        for src, dst, quantity in transfers:
            stops.extend([dict(zone_id=src, action="pickup", quantity=quantity),
                          dict(zone_id=dst, action="dropoff", quantity=quantity)])
        routes.append(dict(van_id=van, stops=stops))
    return dict(routes=routes)
