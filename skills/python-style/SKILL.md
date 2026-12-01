---
name: python-style
description: Use when writing or reviewing project Python.
---

# Python in the simulator

Use Python 3.9-compatible standard-library code. The local server imports the same `backend` package that the [hosted build](../../hosting/build.py) bundles for the browser. Keep HTTP, filesystem access and browser concerns outside the providers.

- Match the surrounding module: four-space indentation, `snake_case` functions and fields, uppercase constants, and a leading underscore for private helpers. Name quantities by their meaning: `departure_min` is a time, `distance_km` a distance, and `quantity` an integer count. A comment should explain a choice, such as why the fixed-period router accepts but ignores departure time.
- Return the dictionaries and lists the [consumers expect](../references/data-contracts.md). Use richer types privately when useful: `_Van` tracks execution state in the [simulator](../../backend/simulator.py), and `snapshot()` exports a plain dictionary. Give each run its own mutable state; a later pickup must not alter an earlier frame.
- Keep distinct outcomes distinct. In [routing](../../backend/providers/routing.py), the same known start and end give `status="ok"` with an empty edge list; an unknown node gives `status="unreachable"`. Checking only whether the list is empty loses that distinction.
- Validate at the boundary that owns the input. For example, [dispatch](../../backend/dispatch.py) rejects a non-finite or negative closure minute before simulation. Include the offending field or ID in errors where available. Keep deterministic tie-breaks when iterating over roads or vans.

Verify changes through the public provider or simulator with [unittest](../testing/SKILL.md). Avoid broad formatting changes: the repository defines no Python formatter or lint command.
