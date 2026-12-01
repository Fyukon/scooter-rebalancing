# Introduction to AI — Course Algorithm References

This folder contains lightweight, output-stripped copies of the relevant *Introduction to AI* course notebooks and assignment references, renamed by algorithmic purpose so every team member can inspect and adapt the exact patterns taught in the course (per revised Week 14 Slide 20).

> **Note:** All `.ipynb` files here had cell outputs and Colab `widgets` metadata stripped to keep the repository lightweight while preserving code, markdown notes, and hyperparameters. In `07_bfs_and_benchmark_harness_hw1.py`, the sibling import was pointed at `01_astar_online_replanning_hw1.py` so the script loads without a missing `solution.py`.

## Reference Catalog & Mapping to `AGENTS.md` / `backend/`

| File | Original Course Source | Key Algorithm / Pattern | Proposed application to scooter rebalancing |
| :--- | :--- | :--- | :--- |
| [01_astar_online_replanning_hw1.py](01_astar_online_replanning_hw1.py) | [Lecture 6](../../docs/course-materials.md#lectures) (A*); Assignment 1 (`kostya.py`) | Min-heap **A\*** with lazy deletion (`heapq`, `costs`, `parents`), admissible waypoint heuristics, and online `observe → update_knowledge → plan_path → move` loop | Owner 3 plans to adapt A* to find the fastest open road path to the next stop, including after a closure. The demo's `find_path` currently uses Dijkstra; it does not call the Assignment 1 implementation. |
| [02_ga_validity_first_path_planning.ipynb](02_ga_validity_first_path_planning.ipynb) | Path Planning Lab (`path_planning_solution.ipynb`) | **Genetic Algorithm** with *validity-first* vs *distance-only* scoring (`penalized_cost`), `restricted` valid initialization, `select_tournament` + `ELITES_N` | **`backend/providers/optimizer.py` (Owner 4):** Adopt the *validity-first* hierarchy using strict lexicographic checks (reject physically invalid plans first, then rank valid partial/complete plans cleanly rather than relying on an unbounded offset constant). |
| [03_simulated_annealing_tsp_2opt.ipynb](03_simulated_annealing_tsp_2opt.ipynb) | Tutorial 6 (`Tutorial_06_Simulated_Annealing.ipynb`) | **Simulated Annealing** initialized by `nearest_neighbor_tour`, `two_opt_neighbor`, Metropolis acceptance $e^{-\Delta/T}$, geometric cooling, separate `best` tracking | **`backend/providers/optimizer.py` (Owner 4):** Primary metaheuristic candidate alongside Hill Climbing: extend `2-opt` (see directed-graph warning below) and inter-van `relocate` / `swap` moves while enforcing `0 <= load <= capacity` on every leg. |
| [04_tabu_search_tsp_2opt.ipynb](04_tabu_search_tsp_2opt.ipynb) | Tutorial 6 (`Tutorial_06_TSP_Tabu_Search.ipynb`) | **Tabu Search** with `2-opt`, edge-attribute memory `tabu_until[(min(u,v), max(u,v))]`, and aspiration rule (`new_cost < best_cost`) | **`backend/providers/optimizer.py` (Owner 4):** Deterministic local-search refiner preventing cycles. **Important directed-graph warning below:** do not copy the notebook's $O(1)$ 4-edge delta directly. |
| [05_ga_tsp_permutation_week9.ipynb](05_ga_tsp_permutation_week9.ipynb) | Week 9 Lab (`Week9_Lab_solution.ipynb`) | Permutation **Genetic Algorithm** with duplicate-repair crossover (`cross`), `swap` mutation, and $(\mu + \lambda)$ elitist survival | **`backend/providers/optimizer.py` (Owner 4):** Reference for permutation crossover/repair when encoding multi-van stop tours. |
| [06_aco_tsp_ant_system.ipynb](06_aco_tsp_ant_system.ipynb) | Tutorial 10 (`Tutorial_10_ACO_TSP.ipynb`) | **Ant Colony Optimization (`AntSystem`)** with $\tau_{ij}^\alpha \eta_{ij}^\beta$, evaporation $\rho$, and $Q / L_k$ deposit | **`backend/providers/planner.py` / `optimizer.py` (Owners 2 / 4):** Optional course comparison solver restricting `construct_tour` candidates to stops keeping `0 <= load + delta <= capacity`. |
| [07_bfs_and_benchmark_harness_hw1.py](07_bfs_and_benchmark_harness_hw1.py) | Assignment 1 (`report_experiment.py`) | Exact **BFS** (`collections.deque`) connectivity/shortest-hop verifier + `time.perf_counter_ns()` & `statistics` harness | **`backend/providers/scenario.py` / `tests/` (Owners 1 / 3 / 5):** Graph reachability sanity checks under closures and reproducible multi-seed benchmarking across scenarios. |

## Geometry check for A*

For the planned A*, dividing straight-line distance in kilometers by maximum speed in km/min gives a lower bound in minutes only if the coordinates are calibrated, every active road is at least as long as its endpoints' straight-line distance, and the positive speed bound covers the whole period. Use zero if those checks fail. The reference A→B edge spans two display units but is only 1 km long. The [routing proposal](../../docs/solutions_potential.md) includes a graph where treating display units as kilometers returns a slower path.

## Important Warning: `2-opt` on Directed Graphs (`04_tabu_search_tsp_2opt.ipynb`)

The constant-time four-edge delta in `04_tabu_search_tsp_2opt.ipynb` (`distances[a, c] + distances[b, d] - distances[a, b] - distances[c, d]`) assumes **symmetric (undirected) travel costs**.

In our repository ([`skills/references/data-contracts.md`](../../skills/references/data-contracts.md)), city streets are **directed edges** (`start`, `end`, `minutes`, `km`) and travel times/reachability can be asymmetric. Reversing a stop segment in `2-opt` reverses all **internal legs** inside that segment too, which can change their travel times, violate van load feasibility, or even make a leg unreachable. Always re-evaluate the affected route through the shared `find_path` / `evaluate_plan` engine rather than copying the four-edge shortcut.

## Scope of the course references

- The [team's course-only policy](../../README.md#course-references) applies to comparisons as well as implementation. A course source makes a method eligible for consideration; its presence in this catalog does not mean the demo implements it. External solvers such as OR-Tools, PyVRP and Gurobi are outside the plan.
- **Dynamic VRP (`dvrpsim` / interactive dashboard pattern):** `backend/simulator.py` and `frontend/` already implement Tier-1 `find_path` rerouting on closures. Higher-tier rolling-horizon re-allocation proposals live in [docs/solutions_potential.md](../../docs/solutions_potential.md).
- **Why PSO and classical PDDL are excluded (Defense Q&A):**
  - **PSO** operates on continuous vector spaces (`X + V`), requiring non-course random-key encodings for discrete stop sequences and capacity invariants.
  - **Classical PDDL** (`:strips :typing` from Week 11) lacks numeric fluents for van load `0..10`, fractional travel times, and parallel makespan, and suffers state explosion at 150–200 scooters.
