# Benchmark algorithm guide

Illustrative example: A has eight spare scooters and C needs eight. The van can travel via B, with D available as a detour. In the improvement example a second van can take the pending trip.

## Baseline

```mermaid
flowchart TD
    G["Greedy selects the earliest feasible delivery: take 8 from A to C"] --> S{"Van already at A?"}
    S -->|No| P["A* finds an open path to A"]
    P --> L["Load 8 at A"]
    S -->|Yes| L
    L --> R["A* chooses A → B → C"]
    R --> Q{"Can the van enter B → C?"}
    Q -->|Yes| C["Drive to C and unload"]
    Q -->|No| D["A* searches again from B: take B → D → C"]
    D --> C
```

Greedy minimizes the finish time of the next feasible delivery. A* minimizes travel time to the next stop on known open roads and breaks time ties by distance.

## Improved

```mermaid
flowchart TD
    G["Greedy assigns A → C to the first van"] --> H["Hill climbing tries moving the pending trip to the second van"]
    H --> Q{"Feasible, within finish-time bound, and improves the score?"}
    Q -->|Yes| Y["Use the candidate assignment"]
    Q -->|No| N["Keep the best existing assignment"]
    Y --> L["Selected van takes 8 from A"]
    N --> L
    L --> R{"A* route blocked at B?"}
    R -->|No| C["Drive to C and unload"]
    R -->|Yes| D["A* finds B → D → C"]
    D --> C
```

Hill climbing changes trip order and van assignments to reduce fleet distance while respecting feasibility and the completed forecast's finish-time ceiling. A* still chooses the fastest open road path to each stop.

## Archive Greedy

```mermaid
flowchart TD
    G["Archive Greedy prioritizes stations by initial shortage"] --> A["Saved plan: pickup 8 at A and deliver to C"]
    A --> L["Evaluator records pickup and routes toward C"]
    L --> R{"B → C open at entry?"}
    R -->|Yes| C["Drive to C and unload"]
    R -->|No| D["Evaluator finds an open route via D"]
    D --> C
```

The archive assigns pickups and deliveries. The evaluator selects the road path, checks the transfers, and reports total fleet distance and last-van finish time.
