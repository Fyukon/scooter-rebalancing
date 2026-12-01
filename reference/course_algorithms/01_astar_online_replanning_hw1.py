import heapq


SIZE = 11
DIRECTIONS = ((-1, 0), (1, 0), (0, -1), (0, 1))


def distance(first, second):
    """Find the Manhattan distance between two positions.

    Args:
        first (tuple): The first position or state.
        second (tuple): The second position or state.

    Returns:
        int: Minimum number of moves without obstacles.
    """
    return abs(first[0] - second[0]) + abs(first[1] - second[1])


def heuristic(state, goal, eleven, require_eleven):
    """Estimate the remaining distance to the goal.

    Args:
        state (tuple): Mike's position and item flags.
        goal (tuple): The target position.
        eleven (tuple): Eleven's position.
        require_eleven (bool): Whether Mike must visit Eleven first.

    Returns:
        int: Estimated number of moves left.
    """
    if require_eleven and not state[2]:
        return distance(state, eleven) + distance(eleven, goal)
    return distance(state, goal)


def neighbors(state, normal_safe, active_safe, eleven, blindfold):
    """Find safe next states from the current state.

    Args:
        state (tuple): Mike's position and item flags.
        normal_safe (set): Known safe cells without an active blindfold.
        active_safe (set): Known safe cells with an active blindfold.
        eleven (tuple): Eleven's position.
        blindfold (tuple or None): Blindfold position, if known.

    Returns:
        list: Possible next states, including updated item flags.
    """
    # Use the safety map for the current blindfold state.
    x, y, found, collected = state
    if found and collected:
        safe = active_safe
    else:
        safe = normal_safe

    result = []
    # Check each of the four possible moves.
    for dx, dy in DIRECTIONS:
        row = x + dx
        column = y + dy
        position = (row, column)
        # Skip cells outside the board or not known to be safe.
        if row < 0 or row >= SIZE or column < 0 or column >= SIZE:
            continue
        if position not in safe:
            continue

        # Record any item collected by entering this cell.
        next_found = found or position == eleven
        next_collected = collected or position == blindfold
        result.append((row, column, next_found, next_collected))
    return result


def astar(start, goal, normal_safe, active_safe, eleven, blindfold,
          require_eleven=False):
    """Use A* to find a shortest path through known safe cells.

    Args:
        start (tuple): The starting state.
        goal (tuple): The target position.
        normal_safe (set): Known safe cells before activation.
        active_safe (set): Known safe cells after activation.
        eleven (tuple): Eleven's position.
        blindfold (tuple or None): Blindfold position, if known.
        require_eleven (bool): Whether the path must visit Eleven.

    Returns:
        list or None: Path of states, or None if no path is found.
    """
    # Start with a queue, best known costs, and previous states.
    priority = heuristic(start, goal, eleven, require_eleven)
    queue = [(priority, 0, start)]
    costs = {start: 0}
    parents = {start: None}

    # Always check the state with the lowest estimated total cost.
    while queue:
        priority, cost, state = heapq.heappop(queue)
        # Ignore old entries after finding a better path.
        if cost != costs[state]:
            continue

        # The goal counts only after Eleven is found, when required.
        if state[:2] == goal and (state[2] or not require_eleven):
            # Follow parent links backward, then reverse the path.
            path = []
            while state is not None:
                path.append(state)
                state = parents[state]
            path.reverse()
            return path

        # Try each safe neighbor and update shorter routes.
        for next_state in neighbors(state, normal_safe, active_safe, eleven, blindfold):
            next_cost = cost + 1
            if next_state not in costs or next_cost < costs[next_state]:
                costs[next_state] = next_cost
                parents[next_state] = state
                # Add the neighbor with its new A* priority (g + h).
                priority = next_cost + heuristic(next_state, goal, eleven, require_eleven)
                heapq.heappush(queue, (priority, next_cost, next_state))
    return None


def read_observation():
    """Read the cells reported in the current view.

    Returns:
        dict: Visible cell positions and their object types.
    """
    # First read the number of visible objects and danger cells.
    count = int(input())
    observations = {}
    for i in range(count):
        x, y, kind = input().split()
        position = (int(x), int(y))
        observations[position] = kind
    return observations


def read_gate():
    """Read the Gate position sent after finding Eleven.

    Returns:
        tuple: The Gate's row and column.
    """
    # The last two words in the message are the Gate coordinates.
    words = input().split()
    x = int(words[-2])
    y = int(words[-1])
    return (x, y)


def new_world(radius, eleven):
    """Create Mike's initial state and known safe cells.

    Args:
        radius (int): The observation radius, 1 or 2.
        eleven (tuple): Eleven's known position.

    Returns:
        dict: Mike's initial position, items, and safe-cell maps.
    """
    # Only the start and Eleven are known to be safe at first.
    return {
        "radius": radius,
        "position": (0, 0),
        "eleven": eleven,
        "blindfold": None,
        "gate": None,
        "has_eleven": False,
        "has_blindfold": False,
        "normal_safe": {(0, 0), eleven},
        "active_safe": {(0, 0), eleven},
        "moves": 0,
    }


def update_knowledge(world, observations):
    """Update the known map using the latest observation.

    Args:
        world (dict): Mike's stored map and state; updated in place.
        observations (dict): Visible positions and their object types.
    """
    x, y = world["position"]
    radius = world["radius"]
    active = world["has_eleven"] and world["has_blindfold"]

    # Check every cell in the current observation area.
    for row in range(max(0, x - radius), min(SIZE, x + radius + 1)):
        for column in range(max(0, y - radius), min(SIZE, y + radius + 1)):
            position = (row, column)
            kind = observations.get(position, ".")
            # Mark reported threats as unsafe; other visible cells as safe.
            if kind in ("P", "D", "A", "V"):
                world["active_safe"].discard(position)
                if not active:
                    world["normal_safe"].discard(position)
            else:
                world["active_safe"].add(position)
                if not active:
                    world["normal_safe"].add(position)

    # Remember the positions of items seen in this observation.
    for position, kind in observations.items():
        if kind == "B":
            world["blindfold"] = position
        if kind == "G":
            world["gate"] = position
            world["normal_safe"].add(position)
            world["active_safe"].add(position)


def current_state(world):
    """Get Mike's current position and item flags.

    Args:
        world (dict): Mike's stored map and state.

    Returns:
        tuple: Row, column, Eleven flag, and blindfold flag.
    """
    x, y = world["position"]
    return (x, y, world["has_eleven"], world["has_blindfold"])


def plan_path(world, goal, avoid=None):
    """Plan a path using the current known safe cells.

    Args:
        world (dict): Mike's stored map and state.
        goal (tuple): The target position.
        avoid (str or None): Name of an item to avoid, if any.

    Returns:
        list or None: Planned path, or None if no path is found.
    """
    # Use copies so temporary changes do not affect the stored maps.
    normal_safe = world["normal_safe"].copy()
    active_safe = world["active_safe"].copy()
    # Optionally leave one item out of the planned route.
    if avoid is not None:
        forbidden = world[avoid]
        normal_safe.discard(forbidden)
        active_safe.discard(forbidden)
    return astar(current_state(world), goal, normal_safe, active_safe,
                 world["eleven"], world["blindfold"])


def move(world, position):
    """Make one safe move and read the new observation.

    Args:
        world (dict): Mike's stored map and state; updated in place.
        position (tuple): The next cell to enter.

    Returns:
        bool: True if the move was made, otherwise False.
    """
    # Reject moves outside the board or more than one step away.
    x, y = position
    if x < 0 or x >= SIZE or y < 0 or y >= SIZE:
        return False
    if distance(world["position"], position) != 1:
        return False

    # Check safety using the current blindfold state.
    if world["has_eleven"] and world["has_blindfold"]:
        safe = world["active_safe"]
    else:
        safe = world["normal_safe"]
    if position not in safe:
        return False

    # Send the move immediately to the interactor.
    print("m", x, y, flush=True)
    # Update Mike's position and collected items.
    newly_found = not world["has_eleven"] and position == world["eleven"]
    world["position"] = position
    if position == world["eleven"]:
        world["has_eleven"] = True
    if position == world["blindfold"]:
        world["has_blindfold"] = True
    world["moves"] += 1

    # Read the new view and update the known map.
    observations = read_observation()
    update_knowledge(world, observations)
    # Eleven tells Mike where the Gate is after they meet.
    if newly_found:
        gate = read_gate()
        world["gate"] = gate
        world["normal_safe"].add(gate)
        world["active_safe"].add(gate)
    return True


def walk_to(world, goal):
    """Follow a planned path to a target cell.

    Args:
        world (dict): Mike's stored map and state.
        goal (tuple or None): The target position, if known.

    Returns:
        bool: True if Mike reaches the target, otherwise False.
    """
    if goal is None:
        return False
    # Find a route before sending any movement commands.
    path = plan_path(world, goal)
    if path is None:
        return False
    # Follow the route one adjacent cell at a time.
    for state in path[1:]:
        if not move(world, state[:2]):
            return False
    return True


def explore(world, avoid):
    """Explore reachable safe cells, optionally avoiding one item.

    Args:
        world (dict): Mike's stored map and state.
        avoid (str or None): Name of an item to avoid, if any.

    Returns:
        bool: True when exploration finishes; False on a failed move.
    """
    # Track cells visited during this exploration stage.
    visited = {world["position"]}
    while True:
        # Use the map for the current blindfold state.
        if world["has_eleven"] and world["has_blindfold"]:
            safe = world["active_safe"]
        else:
            safe = world["normal_safe"]

        forbidden = None
        if avoid is not None:
            forbidden = world[avoid]

        # Find another reachable cell that has not been visited.
        path = None
        for cell in sorted(safe):
            if cell in visited or cell == forbidden:
                continue
            path = plan_path(world, cell, avoid)
            if path is not None:
                break
        # No reachable target remains in the known safe area.
        if path is None:
            return True

        # Walk along the route and keep track of visited cells.
        for state in path[1:]:
            if avoid is not None and state[:2] == world[avoid]:
                break
            if not move(world, state[:2]):
                return False
            visited.add(world["position"])


def run():
    """Run the interactive mission and report the shortest path length.

    Returns:
        int or None: The reported length, -1, or None if stopped early.
    """
    # Read the game mode, Eleven's position, and the first view.
    radius = int(input())
    if radius != 1 and radius != 2:
        return
    x, y = input().split()
    eleven = (int(x), int(y))
    world = new_world(radius, eleven)
    observations = read_observation()
    update_knowledge(world, observations)

    # Finish exploring the normal map before collecting the second item.
    if not explore(world, "blindfold"):
        return
    # Pick up the blindfold if its position is known.
    walk_to(world, world["blindfold"])
    # If needed, explore more before meeting Eleven.
    if world["has_blindfold"] and not world["has_eleven"]:
        if not explore(world, "eleven"):
            return
        walk_to(world, world["eleven"])
    # Explore cells made accessible by the active blindfold.
    if world["has_eleven"] and world["has_blindfold"]:
        if not explore(world, None):
            return

    # Calculate the shortest full mission path from the original start.
    path = None
    if world["has_eleven"]:
        path = astar((0, 0, False, False), world["gate"], world["normal_safe"],
                     world["active_safe"], eleven, world["blindfold"], require_eleven=True)

    # Report -1 if no path exists in the final known map.
    if path is None:
        answer = -1
    else:
        answer = len(path) - 1
        # Reach the Gate before reporting the result.
        if not walk_to(world, world["gate"]):
            return
    print("e", answer, flush=True)
    return answer


if __name__ == "__main__":
    run()
