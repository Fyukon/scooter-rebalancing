# Introduction to AI course materials

Start with [Week 14](course-materials/week-14.pdf) for the scooter assignment and [the hackathon brief](../skills/references/brief.md) for the team's summary. The sections below extract the course methods and show how to apply them through the [shared contracts](../skills/references/data-contracts.md). Page numbers refer to PDF pages.

## 1. Build the scenario and define success

**Week 14, pp. 21–25.** Rebalance 150–200 scooters with 2–5 vans of capacity 10 before the next demand period. The four periods are 07:00–10:00, 10:00–17:00, 17:00–22:00 and 22:00–07:00. Travel times depend on traffic. A road can close during execution. The optimization objective is total fleet distance subject to serving demand and respecting capacity. The reported completion time is the time the last van finishes. Charging is automatic.

**Lab 2, pp. 2–4.** The PEAS exercise asks for a performance measure, environment, actuators and sensors. For our dispatcher these correspond to fulfilled demand, distance and completion time; the road graph, zones and vans; pickup, delivery and route decisions; and observations of stocks, van positions, loads and announced closures. The simulator can schedule a closure in advance, but the planner first observes it at its event time.

**Project input.** Supply target stock per zone for the next period. For each zone compute `balance = initial_stock - target_stock`. A positive balance supplies scooters and a negative balance requests them. Store road length in km separately from travel time in minutes. Preserve direction on one-way roads.

## 2. Construct a feasible allocation before optimizing it

**Lecture 5, pp. 31–36.** Greedy search repeatedly chooses the best available move under a local score. Its output gives us a baseline to compare against. It does not certify the minimum fleet distance.

**Project adaptation.** For an empty van and a candidate source–destination pair, propose `q = min(unreserved_surplus, remaining_deficit, van_capacity)`. Skip zero quantities. Use the router to price both legs from the van's last planned location through the source to the destination. Include service time and discard candidates that miss the deadline. Among feasible candidates a simple score is added km per scooter delivered. Break ties by van and zone IDs for repeatability. Append the two stops, reserve the quantity, advance the van's projected location and clock, then repeat. If no candidate fits, return the partial plan and outstanding demand. Reservations belong to the planner. The simulator changes actual stocks only when the corresponding action executes.

**Check.** With 13 surplus scooters, one empty capacity-10 van and a deficit of 13, the baseline needs two trips carrying 10 and 3 if time permits. With two vans, their combined reservations must stay within the same 13 available scooters.

## 3. Find road paths and respond to closures

**Lecture 6, pp. 14–18 and 24; Lab 5, pp. 11–20 and 26–28.** A* ranks frontier nodes by `g + h`. Here `g` is the accumulated cost from the start and `h` estimates the remaining cost. The lab works through choosing the lowest estimated total, then repeats the search with obstacles. On our map the neighbors are the open outgoing roads.

1. For a fixed traffic period, initialize the start cost to zero. Pop the lowest-priority-cost node, ignoring stale queue entries. For each open outgoing edge, relax its endpoint when the new accumulated cost improves its best known value. Save the incoming edge as its parent.
2. On popping the destination, follow parents back to the start and reverse the edges. Return both km and minutes. An empty frontier means unreachable. Start equal to goal returns an empty path with zero cost.
3. Choose units before searching. A fastest path sums minutes; a shortest path sums km. Use `h = 0` as a correct Dijkstra baseline with positive weights. A straight-line heuristic requires coordinates calibrated in km; for time, divide that lower-bound distance by a valid maximum speed in km/min. A screen layout alone supplies neither bound.
4. On a closure, preserve executed stops, cargo and the road already entered. At the next junction, rerun search for the next pending stop with the known closed edges removed. If no path exists, record the stranded load and unfinished stop. Never replay a pickup to restart a route.

## 4. Improve the stop sequence

**Lecture 5, pp. 37–39 and 54–55; Tutorial 6, pp. 3–13.** Hill climbing examines neighboring solutions, accepts an improvement and stops when the neighborhood offers none. The tutorial uses the traveling salesman problem to explain why this can stop at a local optimum. Its two alternatives are tabu search and simulated annealing.

**Project adaptation.** Start with the feasible baseline. Reverse a contiguous segment of pending stops (2-opt), then route the modified sequence on the directed graph. Replay the plan against shared stocks, van capacity and the deadline. For example, reversing a pickup of eight and its matching delivery makes the first delivery impossible for an empty van. Reject that candidate before comparing km. Keep the best feasible plan and stop at a fixed evaluation budget or when no improving move remains. Include a return trip only if the scenario requires it.

| Optional method | Implementation rule from Tutorial 6 | Benchmark control |
|---|---|---|
| Tabu search, pp. 7–9 | Choose the best admissible feasible neighbor, even if it is worse than the current plan. Remember the inverse move for a fixed number of iterations. An aspiration rule may admit a tabu move that beats the best plan seen. | Record tenure and evaluation count. Return the best feasible plan seen. |
| Simulated annealing, pp. 10–13 | For a feasible candidate let Δ be candidate km minus current km. Accept all improvements and accept a worse move with probability exp(−Δ/T). Reduce positive temperature T after each iteration. | Record the seed, temperature schedule and evaluation budget. Compare using the same baseline plan. |

## 5. Verify the simulator and render its results

**Week 14, pp. 23–24.** Produce an allocation, a route sheet for each van showing zones, road paths and times, and the fleet completion time for each benchmark. In the UI, draw the actual edges from the event log. At every pickup or delivery, total scooters in zones plus scooters aboard vans must remain constant in a rebalancing-only run. A partial run reports remaining demand at the deadline and has no full completion time.

The [integration fixture](../skills/references/integration.md) gives a hand-checkable example. Pickup at A loads eight scooters. Without a closure, A→B→C covers 2 km in 4 min. If B→C closes at minute 1, the van reaches B at minute 2 with all eight scooters, travels B→D→C, and delivers them at minute 7 after 4 km total. If both exits from B close, it has driven 1 km, retains eight scooters and leaves a deficit of eight. These three outcomes exercise the planner, router, simulator and dashboard together.

## Source catalog

The Drive links open the course PDFs with the viewer's existing permissions. File names follow the source collection. The two additional lecture decks are included directly in this repository.

### Lectures

- [Lecture 1.pdf](https://drive.google.com/file/d/1OEKZlzT6zNxubxX0fyRjawXI3XIKv43j/view)
- [Lecture 2.pdf](https://drive.google.com/file/d/1vSwAMjEnUUojOWpJRuYqJY2iF1pxKGIe/view)
- [Lecture 3.pdf](https://drive.google.com/file/d/1gve60RIxtRdOIfc1NB7QLowCZ-NmSGay/view)
- [Lecture 4.pdf](https://drive.google.com/file/d/1xmstA_6vU3WMzEwZqyBHSlh5x9bsexO_/view)
- [Lecture 5.pdf](https://drive.google.com/file/d/16_-L8iF_-yW_h5kPDJWkoSysFMVp4d6i/view)
- [Lecture 6.pdf](https://drive.google.com/file/d/1Ai0TIVpdgyCNZrjic6RXJLoLbofq4jHg/view)
- [Lecture 7.pdf](https://drive.google.com/file/d/16QdQEZsDmxXLjggAGL9yUa8NJCHGMqfT/view)
- [Week 9 Lecture.pdf](https://drive.google.com/file/d/1METQvyT3RvyW-TOreimT0xGBIKqsTg_N/view)
- [Week 10 Lecture.pdf](https://drive.google.com/file/d/1OW6cvhUPWvRycuMbt3ZRaEB3VnHVUXRr/view)
- [Week 11 Lecture.pdf](https://drive.google.com/file/d/15sij6FOLf6LHsjFCpxSWQ0WL0BoScKDP/view)
- [IntroAI - Lecture 11 (PDDL).pdf](https://drive.google.com/file/d/1OzqhYLORZ25wyq0QNoEwi09GaiICSLPV/view)
- [Week 13 Lecture.pdf — neural networks and the perceptron](course-materials/week-13.pdf)
- [Week 14 Lecture Slides.pdf — hackathon brief](course-materials/week-14.pdf)

### Tutorials

- [Tutorial 1.pdf](https://drive.google.com/file/d/13tzZq5JHfd-XffbVIoU9OrOGZuni_KAu/view)
- [Tutorial 2.pdf](https://drive.google.com/file/d/1HZHRAj0wUo6BbhQdKDRiVYGVTpNlRu6r/view)
- [Tutorial 3.pdf](https://drive.google.com/file/d/1WXxvXDl1_uoH7lec2723bV3webZB7XZO/view)
- [Tutorial 4.pdf](https://drive.google.com/file/d/12KzKQqmTXX30zG03vfFxYf_UTEJzMW1d/view)
- [Tutorial 5.pdf](https://drive.google.com/file/d/1VPw34aQ4Zfoar30xKfHdN-eUfh898cca/view)
- [Tutorial 6.pdf](https://drive.google.com/file/d/1z5D_NJ4YbwYFkElYmPyuEXWzQKVZpSyw/view)
- [IntroAI - Tutorial 10.pdf](https://drive.google.com/file/d/11TuLrCUVniAX2lh1BrdgY4r7MoNXhIJC/view)
- [IntroAI - Tutorial 11 (PDDL).pdf](https://drive.google.com/file/d/1w3M6RZ8dbyRfTZgyMmFjKFnoLox8-4Wn/view)

### Labs

- [Lab 1.pdf](https://drive.google.com/file/d/1zMJ9S0z495R0z6i2TtM7q-ISTxnG8IQm/view)
- [Lab 2.pdf](https://drive.google.com/file/d/1nOIB_IelCocK1fFFc7RxL6B-U7F44hab/view)
- [Lab 3 with solutions.pdf](https://drive.google.com/file/d/1k4babQkbkkeaZBtZYbuxaS-Gvu9rcNf-/view)
- [Lab 3.pdf](https://drive.google.com/file/d/18F-PPPDQc8EsLGw_FPfE46eOMc8VjB3A/view)
- [Lab 4.pdf](https://drive.google.com/file/d/1I6aR7sWb5lAqVyPGUys-2HG67iCSpqzW/view)
- [Lab 5 (without solution).pdf](https://drive.google.com/file/d/10dSImPrFakhyxNhVANSiVmPNmPgf3UCv/view)
- [Week 7 Lab.pdf](https://drive.google.com/file/d/1cpAkUpoCY49jH0T8hzzCLLLsqdYiRtE5/view)
