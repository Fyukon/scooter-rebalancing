from copy import deepcopy


def improve_plan(scenario, base_plan, find_path, evaluate_plan):
    """Supply an independent copy until the optimizer is available."""
    return deepcopy(base_plan)
