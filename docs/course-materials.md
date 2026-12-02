# Introduction to AI course materials

Each section describes a decision the dispatcher must make, the algorithm behind it and a worked check. Use the [shared contracts](../skills/references/data-contracts.md) for field names and units.

## 1. Build the scenario and define success

Rebalance 150–200 scooters with 2–5 initially empty vans of capacity 10 before the next demand period. The four periods are 07:00–10:00, 10:00–17:00, 17:00–22:00 and 22:00–07:00. Travel times depend on traffic. A road can close during execution. The optimization objective is total fleet distance subject to serving demand and respecting capacity. Report total fleet km and the time when all tasks are complete. If demand remains unmet, the last arrival is not a full completion time. Report order does not establish a tie-break rule. Charging is automatic.

Model the dispatcher as an agent using PEAS. Measure fulfilled demand, distance and completion time (performance). The graph, zones and vans form its environment. Its actions are pickup, delivery and route decisions (actuators). It observes stocks, van positions, loads and announced closures (sensors). Dispatch builds the plan before passing scheduled incidents to the simulator. When a closure occurs, the simulator updates the blocked roads and asks the router for an affected van’s remaining path at the next junction. The van keeps its assigned stops.

**Project input.** Supply target stock per zone for the next period. For each zone compute `balance = initial_stock - target_stock`. A positive balance supplies scooters and a negative balance requests them. Store road length in km separately from travel time in minutes. Preserve direction on one-way roads.

## 2. Construct a feasible allocation before optimizing it

Greedy search repeatedly chooses the best available move under a local score. Its output gives us a baseline to compare against. It does not certify the minimum fleet distance.

**Proposed baseline.** The current presets use fixed assignments. For their greedy replacement, evaluate one empty van, surplus zone and deficit zone at a time:

1. Set the load limit to the minimum of unreserved surplus, remaining demand and free capacity. Route the empty van from its projected node to the pickup node, departing when it is next available.
2. For a candidate quantity `q`, load at the pickup, then route from the pickup node to the delivery node, departing when loading finishes. Skip the transfer if either leg is unreachable. Include unloading in the finish time; each service operation takes `q × service_minutes_per_scooter`. Use the largest positive whole quantity up to the load limit that finishes by the deadline. With 4 minutes of travel, 1 minute of service per scooter at each end and 10 minutes left, only 3 scooters fit.
3. Choose the transfer with the earliest delivery completion. Break exact ties by van, source and destination ID. Reserve its quantity in the projection and advance the van’s position and clock. The [planning contract](../skills/planning/SKILL.md) specifies earliest finish. The external archive uses km per scooter on depot round trips.
4. Return the ordered stops as a single `Plan` when no candidate remains. A greedy plan can leave demand unmet even if another assignment would succeed. Read actual unmet demand from the simulator’s `deficit_at_deadline`. At execution a pickup reserves stock at service start; stock and load change together at service completion.

**Check.** On directed roads V→S and S→D taking one minute each, a van at V reaches pickup S at minute 1 and delivery D at minute 2 with zero service time. That transfer meets a minute-2 deadline. With 13 surplus scooters, one empty capacity-10 van and a deficit of 13, the baseline needs two trips carrying 10 and 3 if time permits. With two vans, their combined reservations must stay within the same 13 available scooters.

## 3. Find road paths and respond to closures

For the [routing contract](../skills/routing/SKILL.md), the primary cost is travel time and the secondary cost is km. Minimize fleet km when comparing feasible plans under that routing rule. A fastest path on each leg does not prove a global minimum for fleet km.

A* ranks frontier nodes by `g + h`. Here `g` is the accumulated cost from the start and `h` estimates the remaining cost. Expand the node with the smallest estimated total. Generate neighbors from open outgoing roads, so a newly closed edge drops out of the next search.

1. For a fixed traffic period, initialize the start cost to zero. Pop the smallest estimated cost, ignoring stale queue entries. Store the best `(elapsed minutes, km)` pair at each node. The frontier orders entries by `(estimated total minutes, elapsed minutes, km so far, node ID)`. For each open outgoing edge, relax its endpoint when its new pair is lexicographically smaller. Save the incoming edge as its parent.
2. On popping the destination, follow parents back to the start and reverse the edges. Return both km and minutes. An empty frontier means unreachable. Start equal to goal returns an empty path with zero cost.
3. Use minutes for both `g` and `h`. The demo computes `h` as the fewest open roads left (counted by reverse breadth-first search) times the minimum duration of an open road. For example, if at least three roads remain and no open road takes less than two minutes, the trip needs at least six more minutes. The estimate is zero at the goal. Kilometers break ties between equally fast paths; display coordinates do not affect the search.
4. On a closure, preserve executed stops, cargo and the road already entered. At the next junction, rerun search if a blocked road occurs in the remaining path. Price the path to the same pending stop with known closed edges removed. If no path exists, record the stranded load and unfinished stop. Never replay a pickup to restart a route.

## 4. Improve the stop sequence

Hill climbing examines neighboring solutions, accepts an improvement and stops when the neighborhood offers none. For a van, a neighbor is another ordering of its pending stops. Every single reversal can make the current route longer even when several changes together would shorten it. Tabu search and simulated annealing can leave that local optimum.

**Project adaptation.** Start with the baseline and generate neighbors by swapping two complete pickup/drop-off trips in one route or moving a trip to another van. Replay each neighbor against shared stocks, capacity and the deadline. For example, moving a pickup to a van that arrives before the stock is replenished produces an invalid plan. Reject candidates that exceed the forecast finish time of the starting plan. Among completed on-time plans, compare fleet distance and use makespan to break ties. Continue from the best strict improvement until no neighbor improves the plan or the evaluation budget runs out. Reversing arbitrary stop segments (2-opt) is a separate neighborhood to explore because a reversal can put delivery before pickup. See the [measured results](optimization-results.md). A return trip is included only when the scenario requires it.

| Optional method | How to select the next plan | Benchmark control |
|---|---|---|
| Tabu search | Choose the best admissible feasible neighbor, even if it is worse than the current plan. Remember the inverse move for a fixed number of iterations. An aspiration rule may admit a tabu move that beats the best plan seen. | Record tenure and evaluation count. Return the best feasible plan seen. |
| Simulated annealing | For a feasible candidate let Δ be candidate km minus current km. Accept all improvements and accept a worse move with probability exp(−Δ/T). Reduce positive temperature T after each iteration. | Record the seed, temperature schedule and evaluation budget. Compare using the same baseline plan. |

## 5. Verify the simulator and render its results

Produce an allocation, a route sheet for each van showing zones, road paths and times, and both fleet metrics for each benchmark: total km across vans and time until all work finishes. Vans finishing at minutes 12 and 18 from a common start give a makespan of 18 minutes. In the UI, draw the actual edges from the event log. At every pickup or delivery, total scooters in zones plus scooters aboard vans must remain constant in a rebalancing-only run. A partial run reports remaining demand at the deadline and has no full completion time.

The [integration fixture](../skills/references/integration.md) gives a hand-checkable example. Pickup at A loads eight scooters. Without a closure, A→B→C covers 2 km in 4 min. If B→C closes at minute 1, the van reaches B at minute 2 with all eight scooters, travels B→D→C, and delivers them at minute 7 after 4 km total. If both exits from B close, it has driven 1 km, retains eight scooters and leaves a deficit of eight. These three outcomes exercise the planner, router, simulator and dashboard together.

## Source catalog

The Drive links open the course PDFs with the viewer's existing permissions. File names follow the source collection. Week 13 and the earlier Week 14 deck are bundled below. The [team brief](../skills/references/brief.md) maps the revised requirements to their slides. The original catalog covers 13 lecture PDFs, eight tutorials and seven lab documents (including one solution edition). Separate Week 8 and Week 12 lecture decks were not found in the reviewed collection.

### Lectures

- [Lecture 1.pdf — course expectations and academic conduct](https://drive.google.com/file/d/1OEKZlzT6zNxubxX0fyRjawXI3XIKv43j/view)
- [Lecture 2.pdf — intelligence and logic](https://drive.google.com/file/d/1vSwAMjEnUUojOWpJRuYqJY2iF1pxKGIe/view)
- [Lecture 3.pdf — agents, PEAS and environments](https://drive.google.com/file/d/1gve60RIxtRdOIfc1NB7QLowCZ-NmSGay/view)
- [Lecture 4.pdf — expert systems and Prolog](https://drive.google.com/file/d/1xmstA_6vU3WMzEwZqyBHSlh5x9bsexO_/view)
- [Lecture 5.pdf — search, greedy choice and hill climbing](https://drive.google.com/file/d/16_-L8iF_-yW_h5kPDJWkoSysFMVp4d6i/view)
- [Lecture 6.pdf — A*, simulated annealing and tabu search](https://drive.google.com/file/d/1Ai0TIVpdgyCNZrjic6RXJLoLbofq4jHg/view)
- [Lecture 7.pdf — Monte Carlo tree search](https://drive.google.com/file/d/16QdQEZsDmxXLjggAGL9yUa8NJCHGMqfT/view)
- [Week 9 Lecture.pdf — evolutionary algorithms](https://drive.google.com/file/d/1METQvyT3RvyW-TOreimT0xGBIKqsTg_N/view)
- [Week 10 Lecture.pdf — representations, permutations and crossover](https://drive.google.com/file/d/1OW6cvhUPWvRycuMbt3ZRaEB3VnHVUXRr/view)
- [Week 11 Lecture.pdf — particle swarms and ant colonies](https://drive.google.com/file/d/15sij6FOLf6LHsjFCpxSWQ0WL0BoScKDP/view)
- [IntroAI - Lecture 11 (PDDL).pdf — classical planning](https://drive.google.com/file/d/1OzqhYLORZ25wyq0QNoEwi09GaiICSLPV/view)
- [Week 13 Lecture.pdf — neural networks and the perceptron](course-materials/week-13.pdf)
- [Week 14 Lecture Slides.pdf — earlier edition of the hackathon brief](course-materials/week-14.pdf)
- Revised Week 14 (December 1): look for `Week 14 Lecture Slides.pdf` in the team’s local hackathon materials. Both editions have the same source filename. In the revision, slide 24 lists two final metrics: makespan and total fleet km. The [reviewer who compared the copies](https://github.com/Fyukon/scooter-rebalancing/pull/5#discussion_r4765337714) can identify the file if you only have the earlier edition.

### Tutorials

- [Tutorial 1.pdf — AI in industry](https://drive.google.com/file/d/13tzZq5JHfd-XffbVIoU9OrOGZuni_KAu/view)
- [Tutorial 2.pdf — propositional logic](https://drive.google.com/file/d/1HZHRAj0wUo6BbhQdKDRiVYGVTpNlRu6r/view)
- [Tutorial 3.pdf — deductive and inductive reasoning](https://drive.google.com/file/d/1WXxvXDl1_uoH7lec2723bV3webZB7XZO/view)
- [Tutorial 4.pdf — logic programming](https://drive.google.com/file/d/12KzKQqmTXX30zG03vfFxYf_UTEJzMW1d/view)
- [Tutorial 5.pdf — minimax and alpha–beta pruning](https://drive.google.com/file/d/1VPw34aQ4Zfoar30xKfHdN-eUfh898cca/view)
- [Tutorial 6.pdf — TSP neighborhoods, tabu search and annealing](https://drive.google.com/file/d/1z5D_NJ4YbwYFkElYmPyuEXWzQKVZpSyw/view)
- [IntroAI - Tutorial 10.pdf — ant colony optimization](https://drive.google.com/file/d/11TuLrCUVniAX2lh1BrdgY4r7MoNXhIJC/view)
- [IntroAI - Tutorial 11 (PDDL).pdf — planning actions and predicates](https://drive.google.com/file/d/1w3M6RZ8dbyRfTZgyMmFjKFnoLox8-4Wn/view)

### Labs

- [Lab 1.pdf — logic exercises](https://drive.google.com/file/d/1zMJ9S0z495R0z6i2TtM7q-ISTxnG8IQm/view)
- [Lab 2.pdf — agent observations and actions](https://drive.google.com/file/d/1nOIB_IelCocK1fFFc7RxL6B-U7F44hab/view)
- [Lab 3 with solutions.pdf — worked Prolog exercises](https://drive.google.com/file/d/1k4babQkbkkeaZBtZYbuxaS-Gvu9rcNf-/view)
- [Lab 3.pdf — Prolog exercises](https://drive.google.com/file/d/18F-PPPDQc8EsLGw_FPfE46eOMc8VjB3A/view)
- [Lab 4.pdf — backtracking and pruning](https://drive.google.com/file/d/1I6aR7sWb5lAqVyPGUys-2HG67iCSpqzW/view)
- [Lab 5 (without solution).pdf — A* with obstacles and limited observations](https://drive.google.com/file/d/10dSImPrFakhyxNhVANSiVmPNmPgf3UCv/view)
- [Week 7 Lab.pdf — MCTS for Connect Four](https://drive.google.com/file/d/1cpAkUpoCY49jH0T8hzzCLLLsqdYiRtE5/view)
