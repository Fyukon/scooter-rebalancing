# Proposed improvements

Use this file to record alternatives worth trying. Track each proposal separately from its implementation. Check the existing proposals and code before adding an entry. If a change affects a shared interface, list its consumers and explain how they can migrate. Once implemented, reference the proposal by title or link in [the changelog](changelog.md).

## Entry template

- Date, author, module, and status (proposed / under evaluation / accepted / deferred / rejected).
- For an algorithm, name the problem and cite the Introduction to AI lecture, tutorial, lab or assignment that teaches it. An option without a course source stays outside the [team plan](../README.md#course-references), even as a comparison solver.
- Current behavior and an example that demonstrates the problem.
- Proposed change and the option of keeping the current approach.
- Affected contracts and compatibility with scenarios and other modules.
- Scenario, metric, and decision criterion for comparing the options.
- Team decision and experimental results when available.

## 2026-12-01 · Road routing · Implemented

Owner 3 replaced the demo's Dijkstra search with A* from [Lecture 6](course-materials.md#lectures) and [Assignment 1](../reference/course_algorithms/01_astar_online_replanning_hw1.py). A* estimates remaining minutes from the cheapest open road leaving the current node. The estimate is zero at the destination. The router computes this bound while reading the roads, and closures can change it.

`PathResult` still reports minutes first, kilometers to break ties, and unreachable when no open path exists. The simulator calls the same router from the next junction after a closure. In the [closure fixture](../skills/references/integration.md), closing B→C at minute 1 yields B→D→C from B and delivery of all eight scooters at minute 7.

## 2026-12-01 · Route optimization · Proposed

If hill climbing stalls from several different starting plans, team member 4 can try [simulated annealing from Tutorial 6](../reference/course_algorithms/03_simulated_annealing_tsp_2opt.ipynb). Use the same `Plan` format, evaluator, time budget, and scenarios. Compare the fraction of feasible solutions, total distance, makespan, and variability across a fixed set of seeds. [Lecture 5](course-materials.md#lectures) supplies the hill-climbing baseline for the proposed comparison; the demo Hill Climbing implementation and its [initial results](optimization-results.md) supply the comparison baseline.

## 2026-12-01 · Objective priority (Lexicographic makespan-first vs. distance-first) · Proposed

- **Date, author, module, status:** 2026-12-01 · Owner 4 (Optimization) / Owner 5 (Evaluation) · `Proposed`
- **Current behavior & problem:** [The optimization skill](../skills/optimization/SKILL.md) keeps `distance-first` (`reduce distance, using makespan to break ties`) for feasible, on-time plans. However, minimizing distance first can overload a single nearby van while leaving other vans idle, hurting Final metric 1 (`makespan`) from revised Week 14 Slide 24. Note also that a naive weighted scalarization such as `makespan + 1e-4 * total_distance` does **not** enforce strict makespan priority (for example, `(20.0 min, 30 km) -> 20.003` would lose to a slower `(20.001 min, 10 km) -> 20.002`).
- **Proposed change vs. keeping current:** Keep `distance-first` as the active rule in [skills/optimization/SKILL.md](../skills/optimization/SKILL.md) until the team compares both, and experiment in `improve_plan` with a **strict lexicographic `(makespan, total_distance)`** objective after physical feasibility and deadline checks (or name any weighted trade-off explicitly as a separate weighted mode). Always report both Final metric 1 (`makespan`) and Final metric 2 (`total_distance`).
- **Affected contracts:** Internal experiment flag in `backend/providers/optimizer.py` (`improve_plan`); `skills/optimization/SKILL.md`, `Plan`, and `backend/simulator.py` stay unchanged.
- **Comparison criterion:** Compare `distance-first` vs. lexicographic `(makespan, total_distance)` on 2–5 van scenarios by on-time completion rate, Final metric 1 (`makespan`), and Final metric 2 (`total_distance`).

## 2026-12-01 · Course-grounded metaheuristics & strict validity-first ranking · Proposed

- **Date, author, module, status:** 2026-12-01 · Owner 2 (Planner) / Owner 4 (Optimizer) · `Proposed`
- **Current behavior & problem:** Revised Week 14 Slide 20 states that non-course algorithms may only be used additionally *in a very limited way*, making `OR-Tools` or pure external heuristics risky as a primary solver. Plain Hill Climbing can also stall on multi-van pickup–delivery routing, while copying an unbounded penalty offset (`FEASIBILITY_OFFSET`) without bounding other terms can let an illegal short route beat a valid long one. In addition, zones with `|imbalance| > capacity` require split visits, and `04_tabu_search_tsp_2opt.ipynb`'s $O(1)$ four-edge `2-opt` delta is invalid on directed graphs.
- **Proposed change vs. keeping current:**
  1. Exclude external solvers, including `OR-Tools`, from this comparison. Draw the optimization candidates from [../reference/course_algorithms/README.md](../reference/course_algorithms/README.md):
     - **Strict lexicographic validity-first ranking** (adapted from [02_ga_validity_first_path_planning.ipynb](../reference/course_algorithms/02_ga_validity_first_path_planning.ipynb)): discard results with `status == "invalid"`. Rank valid results by ascending `(deficit_at_deadline, service_rank, primary, secondary)`. The deadline deficit is the sum of `max(0, target - stock)` across zones at the deadline, using final stocks if the run completes earlier. At equal deadline deficit, `service_rank` is 0 for on-time completion, 1 for late completion, and 2 for partial runs. Completed plans use `(distance_km, makespan_min)` or the reverse, depending on the selected objective. Partial plans use `(final_remaining_deficit, distance_km)`, deriving the remaining deficit from the last frame's stocks and the same zone targets. Partial plans never use `makespan_min`.
     - **Ranking acceptance:** Set the A→C fixture deadline to minute 3. Both the empty plan and the eight-scooter delivery have a deadline deficit of 8. The delivery must win under both objectives because it completes at minute 4. At equal deadline deficit between two partial plans, prefer the lower final deficit even when that plan drives farther.
     - **Simulated Annealing** ([03_simulated_annealing_tsp_2opt.ipynb](../reference/course_algorithms/03_simulated_annealing_tsp_2opt.ipynb)): begin with a completed plan and restrict the first experiment to valid completed neighbors with the same `(deficit_at_deadline, service_rank)`. Use the scalar `Δ = candidate_primary - current_primary` in `exp(-Δ/T)` for worsening moves, with temperature in the primary metric's units. Track the best plan with the full tuple. Hill Climbing and [Tabu Search](../reference/course_algorithms/04_tabu_search_tsp_2opt.ipynb) compare full tuples. Within one tier, a move from 20 min / 30 km to 21 min / 29 km must yield `Δ = +1 min` in makespan-first mode and `Δ = -1 km` in distance-first mode. Optionally compare [GA](../reference/course_algorithms/05_ga_tsp_permutation_week9.ipynb) and [ACO](../reference/course_algorithms/06_aco_tsp_ant_system.ipynb). Re-evaluate each `2-opt` reversal through `find_path` / `evaluate_plan` because costs on the directed graph can change on every reversed leg.
     - Generate split visits for zones with `|imbalance| > capacity`. Slide 22's empty vans require a pickup before their first delivery at scenario start. For a replanned suffix, use the van's load at its next available time. Each pickup must fit the remaining capacity and each drop-off must fit the available load. In the A→C fixture with BC closed after pickup, a van carrying eight scooters must be able to start its suffix with the drop-off at C via B→D→C, with no second pickup.
  2. For the defense, explain the additional modeling each classroom example would need. Week 10’s sorted real-valued keys encode a stop permutation for PSO, but need a decoder for feasible transfers. The Week 11 PDDL example models action preconditions and effects; concurrent vans and numerical durations would require a richer model. The team has no fleet-scale performance measurements for either option.
- **Affected contracts:** Internal to `backend/providers/planner.py` (`build_plan`) and `backend/providers/optimizer.py` (`improve_plan`); `Plan` and `evaluate_plan` stay unchanged.
- **Comparison criterion:** Multi-seed ablation across Greedy vs. Hill Climbing vs. Simulated Annealing vs. Tabu Search (reporting feasibility rate, deadline deficit, final remaining deficit, makespan, total distance, and runtime).

## 2026-12-01 · Two-tier road-closure replanning with in-progress service freeze · Proposed

- **Date, author, module, status:** 2026-12-01 · Owner 3 (Routing) + Owner 5 (Simulator) + Owner 2 (Planner) · `Proposed`
- **Current behavior & problem:** `backend/simulator.py` already performs Tier-1 `find_path` rerouting when a blocked edge lies on a van's remaining path, leaving all unvisited stops pinned to the same van. However, a severe closure can make one van miss the deadline or become `unreachable` while another van is free nearby. Crucially, in `backend/simulator.py`, starting a `pickup` increments `reserved_pickups[zone_id]` at `service_start`, whereas `stocks[zone_id]` and `van.load` update only at `finish_service` (`dropoff` updates both at `finish_service`), and `_Van.snapshot()` does not yet expose in-progress service details. A naive Macro replanner reading only `stocks` and `van.load` during an active service would double-allocate reserved scooters to another van.
- **Proposed change vs. keeping current:** Use Tier-1 rerouting by default. Try Tier-2 reassignment of unstarted stops when the detour is unreachable or would miss the deadline. Pass the partial simulation's stocks, loads, pickup reservations, committed in-progress actions (`service_zone_id`, `service_action`, `service_quantity`, `service_end`), and each van's next available node and time to suffix planning and evaluation. Pending pickups reserve stock immediately. Apply stock and load changes once at `service_end`, release completed pickup reservations, and process those completions before admitting new pickups at the same time. A drop-off's scooters become available only at completion. A van in service starts its suffix at the service zone at `service_end` with its updated load. A van on an entered edge starts its suffix at that edge's destination at `exit_min`. Keep committed actions fixed and use only closures known at the snapshot.
- **Affected contracts:** Extend the replanning snapshot and let `build_plan`, `improve_plan`, and suffix evaluation consume it. The snapshot carries pending events and per-van availability along with the actual stocks and loads at the snapshot minute.
- **Comparison criterion:** Test a detour that is unreachable or misses the deadline with a free second van, and a closure at minute 2 during a drop-off that completes at minute 5. A second van waiting at that zone must be denied a pickup of the incoming scooters at minute 2 and allowed to start it at minute 5. Check conservation, single application of the drop-off, and continued reservation of any pending pickup until it completes.

## 2026-12-01 · Timestamp normalization in simulator.py & A* admissibility guard · Proposed

**Routing decision:** The geometric guard below was considered but is not needed by the [implemented A* router](#2026-12-01--road-routing--implemented). The simulator timestamp proposal remains open.

- **Date, author, module, status:** 2026-12-01 · Owner 3 (Routing) / Owner 5 (Simulator) · `Proposed`
- **Current behavior & problem:** `backend/simulator.py` advances simulation time using raw `float` equality (`van.exit_min == minute`, `van.service_end == minute`, `closures.pop(minute, [])`, `minute = min(next_actions)`). In IEEE-754 floating-point arithmetic, a departure at `0.3` sorts before a closure timestamp computed as `0.1 + 0.2` (`0.30000000000000004`), allowing a van to enter an edge that should already be closed. The same issue changes deadline scoring: on the normal preset with AB = 0.1 min, BC = 0.2 min and deadline = 0.3 min, the existing engine reports a completed run at 0.30000000000000004 with eight scooters missing at the deadline. The intended result is an on-time delivery with zero deficit. Separately, an `A*` heuristic `straight_line_dist_km / v_max` loses admissibility if `v_max` underestimates the fastest edge speed or uses inconsistent units (e.g., `km/h` instead of `km/min` for minute edge weights).
- **Proposed change vs. keeping current:** Use integer ticks of 0.0000001 min. At scenario and closure ingress, validate decimal inputs at their supplied precision before converting to ticks. Accept finite, nonnegative times and durations that are exact multiples of the tick, with edge durations requiring at least one tick. For programmatically supplied floats, require a unique tick whose canonical float value is within one ULP; this absorbs binary representation error such as `0.1 + 0.2`. Reject off-grid values and perform all scheduling and comparisons on ticks after conversion. For a fixed traffic period, the [A* reference](../reference/course_algorithms/README.md) suggests a Euclidean heuristic only when coordinates are in known distance units convertible to km and every active edge's endpoint distance is at most its road length. Then use `straight_line_km / max(edge.km / edge.minutes)` over all active edges. Use `h = 0` for display coordinates, failed geometry checks, or an unavailable positive speed bound.
- **Affected contracts:** Scenario and closure producers must supply times on the supported grid. `RunResult` and `PathResult` still expose minutes. The routing provider needs validated distance units and edge geometry to enable the Euclidean heuristic.
- **Comparison criterion:** A closure at `0.1 + 0.2` must block departure at `0.3`. A closure at `0.3000004` must allow departure at `0.3`. Accept an edge duration of `0.0000001` min and reject `0.00000004` min. Check the planned A* against hand-calculated fastest paths. Include display nodes S=(0,0), X=(10,0), G=(1,0) with directed edges S→G (5 km, 5 min), S→X (1 km, 1 min), X→G (1 km, 1 min). Treating display units as kilometers gives `h(X)=9` and can return the 5-minute direct path. With the geometry guard, the result must be the 2-minute path via X.

## 2026-12-01 · Keep v1 pathfinding single-objective & mark collect unsupported in v1 · Proposed

- **Date, author, module, status:** 2026-12-01 · Owner 1 / Owner 3 / Owner 4 / Owner 5 · `Proposed`
- **Current behavior & problem:** Section 3 below considers multi-objective `(minutes, km)` path labels and changing `Plan` to store chosen edges, which adds contract risk before the December 3 deadline. Meanwhile, `backend/simulator.py` (`_routes`) explicitly rejects actions other than `"pickup"` and `"dropoff"`, so `collect` (from `benchmarks.zip`) is not currently executable by the simulator.
- **Proposed change vs. keeping current:** Require the general v1 `find_path` provider to return a path with minimum travel time in minutes under the active traffic profile and known closures, with the sum of its edge kilometers reported separately. The current demo provider minimizes minutes and breaks ties by kilometers. Defer multi-objective `(minutes, km)` path labels and `Plan` edge overrides. Explicitly mark `collect` / battery collection as **unsupported in v1**. If the team later adopts low-battery collection for an external benchmark comparison, define the full contract first: add `"collect"` handling in `backend/simulator.py`, specify whether collected scooters consume van `capacity` until depot drop-off, add `Zone.low_battery: int = 0`, and export `collection` metrics separately from normal `pickup`/`dropoff` rebalancing.
- **Affected contracts:** Avoids breaking `Plan` or `backend/simulator.py` in v1; clarifies scope for the `benchmarks.zip` adapter.
- **Comparison criterion:** With both paths open, set B→C to 10 minutes and B→D→C to 5 minutes (2 + 3). The provider must return BD and DC with a 5-minute total. Keep the existing closure fallback case. Require simulator tests for any later `collect` extension.

## Historical design notes (outside the implementation plan)

These earlier alternatives are retained for context. In particular, regret-2 insertion, transportation flow, large neighborhood search, multi-objective path labels and external solvers have no cited course source here. None is scheduled for implementation or comparison. The [routing decision above](#2026-12-01--road-routing--implemented) supersedes the earlier pathfinding options.

<details>
<summary>Earlier design options and suggested comparisons</summary>


| Owner | Initial idea | Alternative considered | Motivation |
|---|---|---|---|
| 1 · Scenarios | A small city with a hand-calculated outcome | Derive a larger feasible case from a known plan | The team needs to distinguish an impossible target from a heuristic that missed a solution |
| 2 · Assignment | Greedily assign the transfer that finishes earliest | Account for insertion cost and the availability of alternatives with regret-2 | A greedy choice leaves a remote zone without a van |
| 3 · Pathfinding | Find a fastest open path from the next reachable vertex | Precompute destination-specific bounds or prices to all zones | Repeated path searches can dominate planning time |
| 4 · Optimization | Relocate or swap pickup–delivery pairs | Remove and reinsert several transfers using large neighborhood search | Moving one pair at a time stops reducing distance |
| 5 · Integration | One event engine for evaluation and visualization | Replay the same logged closure in two runs | The team wants to isolate the effect of a planning decision |

### 1. Build scenarios with known answers

Start with two types of scenarios. In the hand-calculated case, the route and expected metrics are known in advance. See [the worked example in integration.md](../skills/references/integration.md). For a larger case, one known feasible plan is enough. For example, take a city with 170 scooters and three vans, choose starting stocks, execute a series of feasible transfers, and use the resulting stocks as targets. Set a deadline at or after the reference plan's completion time. Keep that plan separately to check the generator. Give the algorithm under test only the starting state and targets. Recheck the reference plan whenever traffic or a road closure changes.

Use paired variants of the same city to make results interpretable. Change one value at a time, such as the second van's starting position, one road's travel time, or the closure time. For an infeasible case, choose a known cause, such as closing the only road into a zone with a deficit. After each action, check that every zone has nonnegative stock, every van is within capacity, and the total number of scooters in zones and vans is conserved. Include depot stock when evaluating the archive's model.

### 2. Select transfers and assign vans

**Baseline — greedy assignment.** For each combination of van, source, and destination, compute the finish time from the van's projected position and availability. Include the approach, loading, travel with cargo, and unloading. Move up to the minimum of spare capacity, available surplus, and outstanding demand. Reserve the assigned quantity. A useful counterexample has two vans that can both handle the nearby request, while only one can reach a remote destination before the deadline. Assigning the nearby job to that van leaves the remote job unserved.

**Candidate A — regret-2 insertion.** Start with requests of the form (source, destination, quantity). For each request, try each van and each pair of insertion positions. Pickup must precede delivery, and other stops may occur between them. Compute the additional total distance for each feasible insertion that meets the deadline. Find the cheapest and second-cheapest choices for each request. Prioritize a request with just one feasible choice, then the request with the largest difference between its two costs. Insert it in its best position and recompute the candidates. Break ties using stable IDs. Defer a request with no feasible insertion or try splitting its quantity. After insertion, check the van load on every leg, stock across zones, and deadlines. Consumers receive the same `Plan` format.

**Candidate B — solve a transportation problem before assignment.** Surplus and deficit zones form a bipartite network. Integer flow between two zones gives the number of scooters to transfer, with road distance as the per-scooter cost. When supply is insufficient, first maximize quantity delivered, then minimize cost at that quantity. Convert the flow to requests that may be split across trips. This identifies promising source–destination pairs. The planner still needs to account for empty travel, shared loads, and deadlines. On a highly asymmetric map, check whether a different source is preferable given the actual van's starting position.

**OR-Tools (historical external baseline, excluded).** The earlier comparison idea used the following model. Supply fixed pickup–delivery pairs to the Routing Solver. Assign each pair to the same van and enforce pickup precedence, cumulative load, service time, and time limits. Set individual starting positions and the scenario's route-end condition. Decide how to split quantities before building the paired-request model. Replay its output in the shared simulator. Record both the solution and the search duration. A run that reaches a heuristic time limit leaves optimality unproven. [OR-Tools pickup and delivery example](https://developers.google.com/optimization/routing/pickup_delivery)

### 3. Choose paths and respond to map changes

Earlier ideas included precomputing remaining-time bounds for repeated queries to one destination, or pricing all destinations in one search from a common origin. A new, faster road can invalidate a precomputed bound.

**Distance and travel time.** Two paths from A to B take 2 km in 8 minutes and 5 km in 4 minutes. With 6 minutes left, only the detour fits. With 10 minutes left, the shorter path saves 3 km. The first implementation always returns the fastest path. An upgrade can offer the planner both the shortest and the fastest paths. These extremes can miss the best intermediate option. On a small map, retain nondominated (minutes, km) labels. Discard a label if another label reaches the same vertex no later, covers no greater distance, and has the same onward options. **Contract change:** if the optimizer chooses a path by distance, the plan must preserve its routing policy or selected edges for that leg. The evaluator and simulator must replay the same choice. A closure replaces only the affected remainder.

**Crossing a traffic-period boundary.** The baseline uses one traffic profile per run. For a trip that spans periods, compute arrival from the remaining edge length and the speeds in effect during traversal. Check the first-in, first-out (FIFO) property: entering the same edge later must never allow a van to exit earlier than a van that entered before it. An abrupt change in tabulated travel time can violate this property. If it does, reconsider algorithms that keep only the earliest arrival at each vertex. Include the graph version and traffic profile in the path cache key. Include departure time when path costs depend on it. Revalidate cached paths after a closure.

**Road closure and dispatch.** First try to repair the remaining path to the assigned stop. If the detour would miss the deadline, a stronger policy can reassign transfers that have yet to begin. Scooters already loaded stay with their actual van. Supply the dispatcher with each van's current vertex or expected exit point from its current edge, availability time, cargo, and outstanding commitments. Check that the original and revised executions have identical histories up to the event, and that total stock and cargo remain conserved afterward.

### 4. Improve and verify the fleet plan

Start with two moves: relocate a transfer's pickup and delivery to new positions, and swap two transfers between vans. A transfer ID linking pickup to delivery helps the optimizer handle repeated visits to a zone. Every trial insertion must preserve action order and load limits along the entire route. Verify the best plan with a full simulation.

**Large neighborhood search (LNS).** Remove several complete requests, for example from the longest route or a single neighborhood, and reinsert them using regret-2. This can change several routes in one iteration. Keep the best feasible plan separately and return it at the time limit. Compare with simple pair relocation under the same time budget. The simulated annealing proposal above provides a separate rule for accepting intermediate regressions. Publish the seeds and results from multiple runs.

**Exact check for small instances.** Use up to three fixed, indivisible requests supplied from initial stock, up to two vans, a static map, and a fixed path selection rule. Enumerate assignments to vans and feasible stop orders for each van. Evaluate every combination using the same evaluator. Exhaustive enumeration yields an optimum for this specific search space. A planner that splits loads or changes zone pairings operates in a different space. Compare to the exact optimum under matching restrictions. If the optimum distance is zero, report an absolute difference.

**Lower bound for larger instances.** Assume vans start empty, each has capacity 10, total supply matches the targets, and all demand must be served. Compute the minimum transportation flow cost `C` in scooter-kilometers, using shortest road distances. Then `C / 10` is a lower bound on total van distance because a van can carry at most ten scooters for each kilometer it travels. For example, moving eight scooters over 5 km gives `C = 40` and a lower bound of 4 km, although a van must travel at least 5 km. Partial service and preloaded vans require a different model. Distances from before a closure can serve as optimistic distances for the bound.

### 5. Compare methods and explain the result

1. **Control the inputs.** Use the same snapshot, starting positions, deadline, and events at the same simulated times. Record the scenario version, method, seed, and search budget. Measure algorithm runtime separately from simulated trip duration.
2. **Check physical feasibility.** For negative stock, an overload, an unknown ID, or entry onto a closed edge, report where the violation occurred and why. Count invalid runs separately.
3. **Measure service by the deadline.** Capture the state at the deadline even if the animation continues. Report the sum of `max(0, target − actual)` across zones at that instant, plus the number and fraction of complete, on-time solutions. In generated balanced scenarios with initially empty vans, this accounts for all specified demand. For arbitrary targets, agree in advance whether they represent minimum or exact final stocks.
4. **Compare efficiency on matched cases.** For scenarios both methods complete, compare total distance and makespan pairwise and report the number of pairs. For partial results, report the remaining deficit and last event time, identifying the run as incomplete. Put the archive's score in its own column. If the more complex method ever takes longer or drives farther, explain one such example at the defense.
5. **Isolate each component's contribution.** Compare greedy assignment with regret-2 using the same pathfinder. Then compare the same planner with and without local search.

</details>

## Local dashboard implementation choice (2026-12-01)

The integration prototype uses a local Python HTTP server and a browser canvas. The reference scenario can run offline with Python alone, including playback and interaction. The event engine and its frames can also support the proposed Streamlit interface if the team later adopts it.

## Benchmark dashboard visualization handoff

The dashboard replays saved Benchmark V2 evaluations. This proposal is an implementation handoff for the main benchmark dashboard. Preserve the existing route and scoreboard data and verify the UI in English and Russian.

### Requested changes

- Add a **Show the working day** control. For a case family with matching snapshots, present morning (07:00), daytime (10:00), evening (17:00), and night (22:00), in that order. Keep the case family and active planning mode. Show current stock, target, and shortage or surplus on the map or in the selected station panel for each snapshot. Label the sequence as separate benchmark snapshots. Keep the existing elapsed-time playback controls for each run. Some case families and controls lack matching periods. Disable or clearly identify missing periods without switching to an unrelated case.
- Show exactly three primary modes: **Baseline** (Relay greedy + A*), **Improved** (same greedy and A* plus current hill climbing), and **Archive Greedy** (archived assignments and evaluator routing). Keep incident policy identical for Baseline and Improved to isolate hill climbing. Label archive routing explicitly. Replace the old four-row primary selector.
- Regenerate and independently score both Relay modes on the pinned 1,000-case suite. Run Python and browser regressions. Report completion and errors separately, plus lower/tied/higher counts for each metric. Verify any claim of universal improvement from paired results.
- Replace the scenario dialog Close text with an accessible close icon. Align difficulty and period select chevrons with identical sizes, right insets and vertical centers. Keep downward indicators in the closed state and verify keyboard behavior and disabled styling.
- Optional design proposal: add a compact visual guide below the dashboard showing the three algorithm pipelines.
- Replace the fullscreen text button with a fullscreen icon and the Play/Pause text with play/pause icons. Retain localized accessible names, keyboard focus, and fullscreen exit behavior.
- Center the previous/next event icons and align the playback controls. Align each legend marker with its label, including surplus, shortage, balanced, route and closed, across responsive widths.
- Align the speed selector with adjacent controls and offer 1×, 1.5×, 2× and 4×. Use 1× as the default. The optional 8× is outside the initial change.

### Acceptance checks

- From `medium_night_s36`, the day sequence opens the four matching `medium_*_s36` snapshots in chronological order, updates station values from each case, and keeps time-of-day distinct from replay elapsed time.
- The three playback labels identify the planning method and router. Switching between them selects the corresponding stored run and shows its actual metrics. The chooser close icon works by keyboard, and both filter chevrons align.
- At desktop and mobile widths, the icon controls, speed selector, and legend align without clipping or overlap. Play/pause, event stepping, fullscreen and keyboard operation remain usable. Verify both locales.

### Open discussion

- The case picker filters by difficulty and the results section already aggregates saved complete runs by group. The browser has no batch recompute. Decide separately whether users need a filtered group report, a playlist of saved cases, or an offline command that re-scores a selected group. No batch feature is requested in this handoff.
- Station inspection currently follows the selected van's next stop or a manually selected station. It exposes current stock, target, balance and pickup/drop history. Retain it pending a decision on its presentation.

### Algorithm walkthroughs and control-case hints

- Replace the abstract algorithm labels in the optional visual guide with three small flowcharts using the same concrete pickup, delivery and closure. Show where the van starts, which step picks the stops, which step finds roads, and a yes/no junction for a blocked next road. Explain that A* uses travel time already spent plus an estimate to the destination. For Improved, branch on whether a candidate passes feasibility and improves the score within the finish-time bound. For Archive Greedy, show the saved assignments entering the shared evaluator for routing.
- Add a localized “What to check” line in every control-case chooser row. Keep the searchable case ID. Cover all nine controls: zero trips when balanced, a single pickup/delivery, parallel vans, capacity requiring multiple trips, detour after closure, no entry at closure time, finish an edge already entered, route changes with traffic weights, and validation of a submitted detour. Verify English and Russian at narrow widths.
- Keep the explicit Relay JSON export and use a download icon with a localized accessible label and tooltip that identifies the scenario solution.
- Move the scooter status below the benchmark map and use the Innopolis status and road legend as the reference. Show Delivered, On vans and Shortage for the current replay minute. Use the same layout in both locales and ensure that narrow widths retain all values and labels.

### Screenshot references

- [Comparison](benchmark-ui-references/comparison.png)
- [Fullscreen](benchmark-ui-references/fullscreen.png)
- [Language](benchmark-ui-references/language.png)
- [Speed control](benchmark-ui-references/speed-control.png)
- [Playback](benchmark-ui-references/playback.png)
- [Legend](benchmark-ui-references/legend.png)
- [Station](benchmark-ui-references/station.png)
- [Speed menu](benchmark-ui-references/speed-menu.png)
- [Close](benchmark-ui-references/close.png)
- [Filter arrows](benchmark-ui-references/filter-arrows.png)
- [Json export](benchmark-ui-references/json-export.png)
- [Innopolis status](benchmark-ui-references/innopolis-status.png)
- [Benchmark status](benchmark-ui-references/benchmark-status.png)

### Collapsible algorithm guide

- Add a collapsed-by-default **How the algorithms work** section below the dashboard with a dedicated subsection for each of the three modes. Include the concrete flowcharts from the algorithm walkthrough above, with visible yes/no decisions. Use the same example in both locales.
- Add an accessible information icon beside each mode label. Activating it expands the guide, navigates to that mode's subsection, and moves keyboard focus to its heading. This action preserves the selected scenario, mode, van and playback position. Check keyboard activation, repeated navigation between modes, and manual collapse in English and Russian.
- Below each flowchart, explain the objective at each step. Relay greedy picks the next feasible pickup–delivery assignment by earliest delivery completion. A* finds the fastest route between the current node and the next stop on known open roads, breaking time ties by distance. Hill climbing compares whole trip swaps or moves between vans to reduce fleet distance while respecting feasibility and the completed forecast's finish-time ceiling. The archive view uses saved assignments and evaluator routing. Distinguish the duration of a road leg from overall fleet finish time.
- The worked example starts with eight spare scooters at A and a shortage of eight at C. Show how a van reaches A, picks up the scooters, and goes via B to C if the road stays open or B → D → C when B → C is closed. For the improved mode, introduce a second trip or van so an accepted or rejected reassignment can be illustrated. For the archived mode, identify the evaluator as the component choosing the roads.

Additional reference screenshots:

- [Incident list](benchmark-ui-references/incident-list.png)
- [Dashboard context](benchmark-ui-references/dashboard-context.png)
- [Van details](benchmark-ui-references/van-details.png)
- [Station details](benchmark-ui-references/station-details.png)

### Fleet overview and incident wording

- Replace the selected-van-only sidebar card with one row per scenario van, including idle vans. At the current replay time show cargo/capacity, current activity and next stop when available. Derive states from recorded visits and traversals. Keep map selection and highlighting behavior intact.
- Remove nested vertical scrolling from the sidebar. Let the desktop grid grow with its content and stack the sidebar below the map at narrow widths. Test a five-van case with a long event list and normal page scrolling.
- Give incident rows explicit action labels: Road closed, Trip reassigned, Detour started. Explain closure direction, distinguish reassignment of an unstarted trip from physical handover, and name the junction where a detour begins. Clicking an event should retain existing replay navigation. [Reference](benchmark-ui-references/incident-wording.png)

### Shared navigation and station inventory

- Use the Benchmark header as the common Relay header on both pages. Render Benchmark V2 and Innopolis as sibling navigation tabs with a visible active state. Preserve the locale when navigating. Put a compact, consistently styled RU/EN selector at the right edge, using the supplied header and selector references. Keep page-specific actions accessible.
- Replace the single-station summary with the Innopolis-style station inventory list: station name or ID, shortage/surplus/balanced label, and right-aligned stock / target. Update all rows at the current replay time. Keep station selection and history accessible from the list.
- Use the concrete [algorithm flowcharts](benchmark-algorithm-flowcharts.md) in the collapsible guide. Put the algorithm objectives immediately below their diagram and localize diagrams and captions in English and Russian.

- [innopolis-station-inventory](benchmark-ui-references/innopolis-station-inventory.png)
- [innopolis-header](benchmark-ui-references/innopolis-header.png)
- [benchmark-header](benchmark-ui-references/benchmark-header.png)
- [language-selector-reference](benchmark-ui-references/language-selector-reference.png)
- [brief-fleet](benchmark-ui-references/brief-fleet.png)
- [brief-routing](benchmark-ui-references/brief-routing.png)

### Local preview review corrections

- Keep the map and its playback controls within the initial desktop viewport. Restore vertical scrolling inside the sidebar, even on a five-van or long-inventory case. Leave breathing room between the van controls and period controls.
- Show exactly Baseline, Improved and Archive in the primary comparison. Drop the repeated Relay prefix and place an information button beside each individual mode. The buttons open the corresponding real flowchart with connectors and labeled yes/no branches.
- Match the actual Benchmark header styling on Innopolis, including the brand mark, tab underline, alignment and language selector. Use a single working fullscreen toggle with distinct expand and collapse icons; do not show a dead close button.
- Use the Innopolis inventory layout with a status dot and aligned stock/target values. Remove the Follow Next Stop dropdown. Show fleet details inside the selected row of the fleet list, with the original segmented capacity meter; omit the duplicate standalone van heading and card.
- For a family with all four saved cases, play morning, daytime, evening and night sequentially with distinct snapshot boundaries. Disable the action for incomplete families. No state carryover is present in Benchmark V2.

Review references:
- [review-innopolis-header](benchmark-ui-references/review-innopolis-header.png)
- [review-benchmark-header](benchmark-ui-references/review-benchmark-header.png)
- [review-period-spacing](benchmark-ui-references/review-period-spacing.png)
- [review-station-list-before](benchmark-ui-references/review-station-list-before.png)
- [review-station-list-target](benchmark-ui-references/review-station-list-target.png)

### Hard case and scenario picker follow-up

- Keep Hard networks readable at normal desktop size. Allocate more canvas height for dense graphs and reduce unused projection margins while preserving aspect ratio and map hit targets.
- Make the station inventory a collapsed-by-default disclosure. Keep the existing inventory rows inside it.
- Move the selected plan's archive comparison below the replay. Keep the three plan rows spacious and remove the play marker from the separate information icon.
- Make under-map stock counts and their labels readable against the dark map panel. Keep semantic colors secondary to explicit labels.
- Place Difficulty, Period and Case Number selectors above the map. Populate dependent choices directly from the catalogue. Offer only case IDs that exist for the selected group and period. Preserve a discoverable list for control-case hints.
- Implement the supplied flowcharts in code with labeled decisions and connected branches. Precede each flowchart with a short overview and follow it with a specific explanation of each algorithm's role. Prototype a compact comparison by trip assignment, hill climbing and road routing separately from score tables. Confirm the final comparison columns with the owner.

References:
- [hard-map-scale](benchmark-ui-references/hard-map-scale.png)
- [station-disclosure](benchmark-ui-references/station-disclosure.png)
- [archive-comparison-placement](benchmark-ui-references/archive-comparison-placement.png)

### Benchmark review: case chooser, method guide and export

- Label the right-aligned catalogue button **Choose case** in both locales. It selects a specific benchmark from the archive.
- Give the implementation comparison a full-width table with comfortable spacing. Use three independently collapsible method panels, with headings side by side where space permits. Each information button must open only its matching method. Match the worked Mermaid references node-for-node, with visible split and merge connectors rather than disconnected arrows.
- Restore the text label **Download Relay route JSON**. Add a keyboard-accessible asterisk tooltip that explains the selected case's explicit solution format and evaluator use.
- Align chevrons consistently in every select across Benchmark and Innopolis, including filters, playback speed, language and report controls.
- Discussion only: the results section currently mixes replay, like-for-like evaluation and historical trends. Consider one current-case report synced to the three visible modes, plus a separate expandable historical report. For bulk runs, distinguish saved catalogue aggregates and a fresh offline evaluator run with progress and per-case export. Preserve the existing reports and batch behavior pending agreement.

References:
- [review-map-junctions](benchmark-ui-references/review-map-junctions.png)
- [review-method-table](benchmark-ui-references/review-method-table.png)
- [review-flow-branches](benchmark-ui-references/review-flow-branches.png)
- [review-allocation-brief](benchmark-ui-references/review-allocation-brief.png)
- [review-closure-rows](benchmark-ui-references/review-closure-rows.png)
- [review-select-chevrons](benchmark-ui-references/review-select-chevrons.png)

### Approved event timeline and results views

- Rename the incident panel **Route events**. Group rows by elapsed simulation minute, with one timestamp such as “2.00 min from start” per group. Use concise localized titles and one detail line. A bidirectional closure, a pending-trip reassignment, a trip reorder and a road detour are different events. Keep case IDs visible and keep click-to-seek; a detour action selects the van and takes the replay to the decision. Verify both Russian and English.
- Replace the default results view with a **Current case / Suite summary** switcher. Current case must use the same three stored runs as the map. Show completed/errors, fleet distance and time of the last van. Use separate zero-based bars and label their units. Suite summary filters saved results by difficulty and compares averages on the same completed cases while reporting completion counts separately. Put the historical release and evaluator-only comparisons inside **Validation details**.
- This replaces the earlier report-layout discussion. Fresh suite execution remains discussion-only. Station categories are input metadata and are outside the scoring changes.
- Screenshot references: [event rows](benchmark-ui-references/review-closure-rows.png), [current comparison](benchmark-ui-references/comparison.png), [legacy report](benchmark-ui-references/json-export.png).

### Final annotated controls and capabilities review

- Speed must show exactly one chevron and language must show a visible, contrasting chevron. Keep native select keyboard behavior. Test the dark header and dark playback control in both locales.
- Align Stock / target with the numeric column on the right, matching the Innopolis reference.
- Remove the standalone What the benchmark tests disclosure and the separate Archive comparison block. Keep Current case, Suite summary and Validation details.
- Use a capabilities matrix with functions as rows and the three modes as columns. Cover assignment source, hill climbing, router, closure detours and reassignment of pending trips. Label the actual replay router per mode.
- Station kind is descriptive in the supplied cases. The adapter passes stock, target and location to dispatch. Do not introduce priority weights by station kind as part of this UI work.

Existing references: [inventory layout](benchmark-ui-references/innopolis-station-inventory.png), [speed control](benchmark-ui-references/speed-control.png), [language control](benchmark-ui-references/language-selector-reference.png), [method comparison](benchmark-ui-references/review-method-table.png).

### Review: compact map controls and open demo questions

- Browser comments 2, 3 and 6: remove the map-side This case / All 1000 switcher, the header results link and the duplicate Choose case action. Keep the three plan rows scoped to the displayed case. Keep suite statistics in the lower Results section. Existing difficulty, period and case-number selectors provide case navigation.
- Browser comment 1, discussion: separate assigned pickup/drop trips from road-by-road playback, with collapsible road details per leg. Keep allocation by van distinct from chronological route sheets. See slide 24 for both deliverables.
- Browser comment 4, discussion: the selected run summary shows final completion, total fleet distance, finish time, remaining shortage, deadline and detours. It is not the live simulation counter.
- Browser comment 5, discussion: keep the current day-sequence control pending a decision. The attached Week 14 brief requires rebalancing before the next period. Benchmark V2 evaluates independent cases with their own initial state and deadline; concatenating saved replays does not carry over fleet state.
- Browser comment 7, discussion: the JSON button exports the selected case's explicit Relay solution for evaluator validation. The reviewed slides require the allocation plan, route sheets and two final metrics. They do not prescribe an on-page export button.

Related screenshot references: [route and van details](benchmark-ui-references/van-details.png), [case controls](benchmark-ui-references/review-period-spacing.png), [JSON export](benchmark-ui-references/json-export.png).
