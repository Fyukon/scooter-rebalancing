# Proposed improvements

Use this file to record alternatives worth trying. Track each proposal separately from its implementation. Check the existing proposals and code before adding an entry. If a change affects a shared interface, list its consumers and explain how they can migrate. Once implemented, reference the proposal by title or link in [the changelog](changelog.md).

## Entry template

- Date, author, module, and status (proposed / under evaluation / accepted / deferred / rejected).
- Current behavior and an example that demonstrates the problem.
- Proposed change and the option of keeping the current approach.
- Affected contracts and compatibility with scenarios and other modules.
- Scenario, metric, and decision criterion for comparing the options.
- Team decision and experimental results when available.

## 2026-12-01 · Route optimization · Proposed

If hill climbing stalls from several different starting plans, team member 4 can try simulated annealing from Lecture 6. Use the same `Plan` format, evaluator, time budget, and scenarios. Compare the fraction of feasible solutions, total distance, makespan, and variability across a fixed set of seeds. Hill climbing remains the baseline. This experiment is pending.

## Choosing an implementation for the hackathon

The options below are candidates for experiments. Measurements on the team's implementation are pending. The first build needs greedy assignment, pathfinding, chronological execution, and a hand-calculated road closure case. The first upgrade worth trying is regret-2 insertion followed by local search. Compare it with the baseline on the same inputs and explain its effect on one delivery.

| Owner | First build | Where to invest the next hour | When the extra work pays off |
|---|---|---|---|
| 1 · Scenarios | A small city with a hand-calculated outcome | Derive a larger feasible case from a known plan | The team needs to distinguish an impossible target from a heuristic that missed a solution |
| 2 · Assignment | Greedily assign the transfer that finishes earliest | Account for insertion cost and the availability of alternatives with regret-2 | A greedy choice leaves a remote zone without a van |
| 3 · Pathfinding | Dijkstra by travel time, with replanning from the next reachable vertex | A* with a verified lower bound, or one search from a source to all zones | Pathfinding accounts for a substantial share of planning time |
| 4 · Optimization | Relocate or swap pickup–delivery pairs | Remove and reinsert several transfers using large neighborhood search | Moving one pair at a time stops reducing distance |
| 5 · Integration | One event engine for evaluation and visualization | Replay the same logged closure in two runs | The team wants to isolate the effect of a planning decision |

### 1. Build scenarios with known answers

Start with two types of scenarios. In the hand-calculated case, the route and expected metrics are known in advance. See [the worked example in AGENTS.md](AGENTS.md). For a larger case, one known feasible plan is enough. For example, take a city with 170 scooters and three vans, choose starting stocks, execute a series of feasible transfers, and use the resulting stocks as targets. Set a deadline at or after the reference plan's completion time. Keep that plan separately to check the generator. Give the algorithm under test only the starting state and targets. Recheck the reference plan whenever traffic or a road closure changes.

Use paired variants of the same city to make results interpretable. Change one value at a time, such as the second van's starting position, one road's travel time, or the closure time. For an infeasible case, choose a known cause, such as closing the only road into a zone with a deficit. After each action, check that every zone has nonnegative stock, every van is within capacity, and the total number of scooters in zones and vans is conserved. Include depot stock when evaluating the archive's model.

### 2. Select transfers and assign vans

**Baseline — greedy assignment.** For each combination of van, source, and destination, compute the finish time from the van's projected position and availability. Include the approach, loading, travel with cargo, and unloading. Move up to the minimum of spare capacity, available surplus, and outstanding demand. Reserve the assigned quantity. A useful counterexample has two vans that can both handle the nearby request, while only one can reach a remote destination before the deadline. Assigning the nearby job to that van leaves the remote job unserved.

**Candidate A — regret-2 insertion.** Start with requests of the form (source, destination, quantity). For each request, try each van and each pair of insertion positions. Pickup must precede delivery, and other stops may occur between them. Compute the additional total distance for each feasible insertion that meets the deadline. Find the cheapest and second-cheapest choices for each request. Prioritize a request with just one feasible choice, then the request with the largest difference between its two costs. Insert it in its best position and recompute the candidates. Break ties using stable IDs. Defer a request with no feasible insertion or try splitting its quantity. After insertion, check the van load on every leg, stock across zones, and deadlines. Consumers receive the same `Plan` format.

**Candidate B — solve a transportation problem before assignment.** Surplus and deficit zones form a bipartite network. Integer flow between two zones gives the number of scooters to transfer, with road distance as the per-scooter cost. When supply is insufficient, first maximize quantity delivered, then minimize cost at that quantity. Convert the flow to requests that may be split across trips. This identifies promising source–destination pairs. The planner still needs to account for empty travel, shared loads, and deadlines. On a highly asymmetric map, check whether a different source is preferable given the actual van's starting position.

**Alternative for a team familiar with OR-Tools.** Supply fixed pickup–delivery pairs to the Routing Solver. Assign each pair to the same van and enforce pickup precedence, cumulative load, service time, and time limits. Set individual starting positions and the scenario's route-end condition. Decide how to split quantities before building the paired-request model. Replay its output in the shared simulator. Record both the solution and the search duration. A run that reaches a heuristic time limit leaves optimality unproven. [OR-Tools pickup and delivery example](https://developers.google.com/optimization/routing/pickup_delivery)

### 3. Choose paths and respond to map changes

With a fixed traffic profile and positive edge travel times, Dijkstra is sufficient. When a van is considering dozens of destinations on the same map, a single search from its position finds travel times to all of them. For individual origin–destination queries, A* can use a lower bound on remaining time. Some simplified maps use coordinates purely for display. In that case, give each edge its minimum possible travel time, reverse the edges, run Dijkstra from the destination, and save the bounds. Closures and travel-time increases preserve the lower bounds. A new, faster road may require recomputing them. Compare A* and Dijkstra on the same vertex pairs. Different paths can have the same minimum cost.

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
5. **Isolate each component's contribution.** Compare greedy assignment with regret-2 using the same pathfinder. Then compare the same planner with and without local search. For A* and Dijkstra, compare computation time and path cost. On a fixed graph with a correct heuristic, both should find the same minimum cost. A lower cost from A* warrants an implementation check.

## Local dashboard implementation choice (2026-12-01)

The integration prototype uses a local Python HTTP server and a browser canvas. The reference scenario can run offline with Python alone, including playback and interaction. The event engine and its frames can also support the proposed Streamlit interface if the team later adopts it.
