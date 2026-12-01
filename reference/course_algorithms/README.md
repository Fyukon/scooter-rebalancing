# Introduction to AI — Course Algorithm References

This folder contains lightweight, output-stripped copies of the relevant *Introduction to AI* course notebooks and assignment references, renamed by algorithmic purpose so every team member can inspect and adapt the exact patterns taught in the course (per revised Week 14 Slide 20).

> **Note:** All `.ipynb` files here had cell outputs and Colab `widgets` metadata stripped to keep the repository lightweight while preserving code, markdown notes, and hyperparameters. In `07_bfs_and_benchmark_harness_hw1.py`, the sibling import was pointed at `01_astar_online_replanning_hw1.py` so the script loads without a missing `solution.py`.

## Reference Catalog & Mapping to `AGENTS.md` / `backend/`

| File | Original Course Source | Key Algorithm / Pattern | How We Adapt It to Scooter Rebalancing |
| :--- | :--- | :--- | :--- |
| [01_astar_online_replanning_hw1.py](01_astar_online_replanning_hw1.py) | Assignment 1 (`kostya.py`) | Min-heap **A\*** with lazy deletion (`heapq`, `costs`, `parents`), admissible waypoint heuristics, and online `observe → update_knowledge → plan_path → move` loop | **`backend/providers/routing.py` (Owner 3):** Weighted directed road-graph shortest paths (`find_path`) using $h(n) = \text{Euclid}_{\text{km}}(n, \text{goal}) / v_{\max,\text{km/min}}$ (minutes; see geometry check below), plus event-triggered A\* rerouting in `backend/simulator.py`. |
| [02_ga_validity_first_path_planning.ipynb](02_ga_validity_first_path_planning.ipynb) | Path Planning Lab (`path_planning_solution.ipynb`) | **Genetic Algorithm** with *validity-first* vs *distance-only* scoring (`penalized_cost`), `restricted` valid initialization, `select_tournament` + `ELITES_N` | **`backend/providers/optimizer.py` (Owner 4):** Adopt the *validity-first* hierarchy using strict lexicographic checks (reject physically invalid plans first, then rank valid partial/complete plans cleanly rather than relying on an unbounded offset constant). |
| [03_simulated_annealing_tsp_2opt.ipynb](03_simulated_annealing_tsp_2opt.ipynb) | Tutorial 6 (`Tutorial_06_Simulated_Annealing.ipynb`) | **Simulated Annealing** initialized by `nearest_neighbor_tour`, `two_opt_neighbor`, Metropolis acceptance $e^{-\Delta/T}$, geometric cooling, separate `best` tracking | **`backend/providers/optimizer.py` (Owner 4):** Primary metaheuristic candidate alongside Hill Climbing: extend `2-opt` (see directed-graph warning below) and inter-van `relocate` / `swap` moves while enforcing `0 <= load <= capacity` on every leg. |
| [04_tabu_search_tsp_2opt.ipynb](04_tabu_search_tsp_2opt.ipynb) | Tutorial 6 (`Tutorial_06_TSP_Tabu_Search.ipynb`) | **Tabu Search** with `2-opt`, edge-attribute memory `tabu_until[(min(u,v), max(u,v))]`, and aspiration rule (`new_cost < best_cost`) | **`backend/providers/optimizer.py` (Owner 4):** Deterministic local-search refiner preventing cycles. **Important directed-graph warning below:** do not copy the notebook's $O(1)$ 4-edge delta directly. |
| [05_ga_tsp_permutation_week9.ipynb](05_ga_tsp_permutation_week9.ipynb) | Week 9 Lab (`Week9_Lab_solution.ipynb`) | Permutation **Genetic Algorithm** with duplicate-repair crossover (`cross`), `swap` mutation, and $(\mu + \lambda)$ elitist survival | **`backend/providers/optimizer.py` (Owner 4):** Reference for permutation crossover/repair when encoding multi-van stop tours. |
| [06_aco_tsp_ant_system.ipynb](06_aco_tsp_ant_system.ipynb) | Tutorial 10 (`Tutorial_10_ACO_TSP.ipynb`) | **Ant Colony Optimization (`AntSystem`)** with $\tau_{ij}^\alpha \eta_{ij}^\beta$, evaporation $\rho$, and $Q / L_k$ deposit | **`backend/providers/planner.py` / `optimizer.py` (Owners 2 / 4):** Optional course comparison solver restricting `construct_tour` candidates to stops keeping `0 <= load + delta <= capacity`. |
| [07_bfs_and_benchmark_harness_hw1.py](07_bfs_and_benchmark_harness_hw1.py) | Assignment 1 (`report_experiment.py`) | Exact **BFS** (`collections.deque`) connectivity/shortest-hop verifier + `time.perf_counter_ns()` & `statistics` harness | **`backend/providers/scenario.py` / `tests/` (Owners 1 / 3 / 5):** Graph reachability sanity checks under closures and reproducible multi-seed benchmarking across scenarios. |

## Geometry check for A*

Use the Euclidean heuristic only when coordinate units can be converted to kilometers and the straight-line distance between the endpoints of every active edge is at most its road length. Calculate the maximum edge speed in km/min over the entire active period. Together, these conditions bound the remaining travel time from below. Use `h = 0` (Dijkstra) when the coordinates are for display, their units or edge geometry are unvalidated, or no positive speed bound is available. The reference A→B edge spans two display units but is 1 km long. The [routing proposal](../../docs/solutions_potential.md) includes a graph where the unguarded heuristic can return a slower path.

## Important Warning: `2-opt` on Directed Graphs (`04_tabu_search_tsp_2opt.ipynb`)

The constant-time four-edge delta in `04_tabu_search_tsp_2opt.ipynb` (`distances[a, c] + distances[b, d] - distances[a, b] - distances[c, d]`) assumes **symmetric (undirected) travel costs**.

In our repository ([`skills/references/data-contracts.md`](../../skills/references/data-contracts.md)), city streets are **directed edges** (`start`, `end`, `minutes`, `km`) and travel times/reachability can be asymmetric. Reversing a stop segment in `2-opt` reverses all **internal legs** inside that segment too, which can change their travel times, violate van load feasibility, or even make a leg unreachable. Always re-evaluate the affected route through the shared `find_path` / `evaluate_plan` engine rather than copying the four-edge shortcut.

## Adapting External Literature Ideas onto Course Algorithms

- **Capacity-constrained Pickup & Delivery (`1-PDVRP`) & `MinMax-MTSP`:** Instead of relying on black-box external solvers (`OR-Tools`, `PyVRP`, `Gurobi`), we adopt the two-stage decomposition (greedy feasible construction → metaheuristic improvement) and implement it with our course **SA / Tabu Search / GA / ACO**. Per revised Slide 20, `OR-Tools` is restricted to an optional external comparison baseline.
- **Dynamic VRP (`dvrpsim` / interactive dashboard pattern):** `backend/simulator.py` and `frontend/` already implement Tier-1 `find_path` rerouting on closures. Higher-tier rolling-horizon re-allocation proposals live in [docs/solutions_potential.md](../../docs/solutions_potential.md).
- **Why PSO and classical PDDL are excluded (Defense Q&A):**
  - **PSO** operates on continuous vector spaces (`X + V`), requiring non-course random-key encodings for discrete stop sequences and capacity invariants.
  - **Classical PDDL** (`:strips :typing` from Week 11) lacks numeric fluents for van load `0..10`, fractional travel times, and parallel makespan, and suffers state explosion at 150–200 scooters.
