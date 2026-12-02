# Scooter rebalancing simulator

Run the local demo with Python 3.9 or newer. It uses the Python standard library and runs the dispatch screen in your browser.

~~~sh
python3 server.py
~~~

Open http://127.0.0.1:8765. To use another port, pass `--port 8766`. Run the regression checks with `python3 -m unittest -v`.

To run the replay regressions in Chromium with the local HTTP server, use [uv](https://docs.astral.sh/uv/) for the optional Playwright dependency:

```sh
PLAYWRIGHT_SKIP_BROWSER_GC=1 uv run --no-project --with playwright playwright install chromium
uv run --no-project --with playwright python -m unittest -v tests.browser_replay
```

The default planner runs greedy assignment followed by hill climbing. A completed baseline sets a ceiling on forecast finish time. When roads close, Relay can move or reorder whole trips that have yet to start. The van keeps its current trip, cargo and any active service. This applies to the interactive map, the JSON example and the benchmark exporter. Select **Baseline** in Innopolis or send `"method": "baseline"` to run the greedy assignment alone.

## Benchmark v2

Both maps support English and Russian. The language selector preserves the current replay position. Use `?lang=ru` or `?lang=en` to share a language-specific view. Without a URL preference the page uses the saved choice, then the browser language. Scenario and road IDs stay unchanged.

The home page replays all 1,000 cases in the pinned V2 archive. Use **Browse cases** to filter by group, period or ID. The default case is `easy_morning_s11`. Click a comparison row to inspect the same van and minute (capped at that run’s finish). Switch to **All 1000** for means over cases completed by all four methods. The map stays on the individual case. The adaptive row uses Relay A*, while the three fixed plans use evaluator routing. Another case, `medium_night_s36`, starts with 13 scooters already picked up at minute zero. Select the gold reroute at 3.12 min to see van v2 avoid the road that closed at minute 2.

**Results & method** compares actual A* routes against the previous release and pre-departure stop plans against our baseline and archive greedy. Try `easy_morning_s11` and select the reassignment at minute 2. It separates explicit routes from stop plans with evaluator routing. Download the team's explicit solution for the selected case from that section. See [Benchmark v2](docs/benchmark-v2.md) for the data contract, measured results, limitations and regeneration steps. The hosted and local benchmark pages read the same static records.

## Innopolis map

Select **Innopolis demo** (or open `/innopolis.html`) to run the live simulator with manual closures and hill climbing.

The offline backdrop and approximate landmark positions come from [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), licensed under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/). The [map extract](frontend/innopolis.js) retains building, street, green-space and water geometry from the [city center](https://www.openstreetmap.org/#map=16/55.751/48.748). Local coordinates are rounded from `x = (longitude − 48.74) × 62500`, `y = (55.755 − latitude) × 111300`. North is up. Both axes use the same scale. The directed connections, traffic times, distances and scooter stocks are simulation inputs. Each preset has its own node IDs.

## City-scale examples

Select **Baseline** to reproduce the table below. Use the Scenario selector to switch between city operations and the three guided examples. Select a van to follow its assigned stops and highlighted roads. The larger cases use the greedy baseline planner, nonzero service times and A* routing on a nine-node, 24-edge city map.

| Scenario | What to watch with Baseline | Baseline replay outcome |
|---|---|---|
| Morning rush | Three vans serve six zones with 180 scooters. Van 1 reroutes at minute 4.5 after University → Robotics Center (BC) closes. Van 3 finishes Kindergarten 2 → Popov Technopark first, then returns for the remaining eight at Campus 5. | 36 delivered, 15 km across the fleet, finished in 25 minutes. |
| Evening closures | Four vans share a fleet of 192 scooters. Popov Technopark → Tsentralnaya St (FI) closes at minute 3 and Art Space → Tsentralnaya St (HI) at minute 9. Van 3 reaches Art Space with eight scooters while the others finish their stops. | 30 delivered, 8 still onboard, 22 km, partial at the 45-minute deadline. |

The city travel times are in `backend/providers/city_examples.py`. That file also keeps the earlier hand-written assignments as a comparison fixture. With every road open, the greedy plan takes 20 minutes over 10 km in the morning case versus 21 minutes over 9 km for the fixture, and 24 minutes over 19 km in the evening case versus 19 minutes over 13.5 km. The improved method runs hill climbing on the greedy plan before replaying actual closures. See the [open-road and replay comparisons](docs/optimization-results.md).

## Demonstrate a road closure

Choose One closure under Guided examples. Follow the van as it picks up eight scooters at A and enters A→B. At minute 1, B→C closes. At B, the van takes B→D→C with all eight scooters on board and delivers them at minute 7. For a live intervention, select Open roads under Guided examples and close a road using the dashboard controls. The closure uses the current simulation time.

| Scenario | Actual distance | Full completion | Deficit at deadline |
|---|---:|---:|---:|
| Normal | 2 km | 4 min | 0 |
| Detour | 4 km | 7 min | 0 |
| Both exits from B closed | 1 km | Incomplete | 8 |

## Run the JSON scenario example

From the repository root, run:

```sh
python3 -m examples.scenario_demo
```

The [Innopolis scenario](examples/innopolis-detour.json) starts with a surplus of 14 at Campus 5, a deficit of 8 at Popov Technopark, and the target stock at Sports Complex. The command loads the file, prints the initial balances, and runs the planner and simulator. With BC closed at minute 1, the van delivers eight scooters via AB → BD → DC in 7 minutes over 4 km. The deadline deficit is zero.

To demonstrate validation, copy the example to another file, set `graph.edges.BC.end` to `"missing"`, and run `python3 -m examples.scenario_demo path/to/your-copy.json`. The error identifies the filename, the field `graph.edges.BC.end`, and the unknown node.

## Course references

The team selects only algorithms taught in Introduction to AI. This is stricter than the [revised Week 14 brief](skills/references/brief.md), which allows limited use of additional methods. Each proposal must name the problem it solves and cite the lecture, tutorial, lab or assignment that teaches the method. Methods without a course source stay outside the implementation plan, including as comparison solvers.

The router uses A* to find open road paths and detours. It minimizes travel time, then kilometers. Its [time estimate](skills/routing/SKILL.md) uses the cheapest open road leaving each junction.

The baseline planner uses [greedy search](docs/course-materials.md#2-construct-a-feasible-allocation-before-optimizing-it): at each step it commits the transfer that finishes earliest. See the [planning guide](skills/planning/SKILL.md) for its rules and known weakness.

## Repository layout

| Directory | Responsibility |
|---|---|
| `backend/` | Event simulation in `simulator.py` and provider wiring in `dispatch.py`. |
| `backend/providers/` | The four replaceable contracts: `scenario.py`, `planner.py`, `routing.py`, and `optimizer.py`. Each teammate can replace the corresponding demo implementation independently. |
| `frontend/` | Browser dashboard, road map, playback controls and local API transport. |
| `hosting/` | Sites build, browser worker and hosted transport. |
| `tests/` | Simulator, provider and planner regression tests and reference scenarios used in assertions. |
| `docs/` | [Implementation proposals](docs/solutions_potential.md) and [changelog](docs/changelog.md). |

Run `server.py` from the root to start the local HTTP server. Every agent must start at [AGENTS.md](AGENTS.md) and follow the instructions for its task.

## Build the shared Site

Run `npm ci` and `npm run build` from the repository root. Serve the resulting directory with `python3 -m http.server 8766 --directory dist`. The hosted build runs the same Python dispatch entry point in a browser worker using bundled Pyodide. Each visitor has an independent session. Manual closures work without a running backend or an external runtime CDN.

The build packages Python modules under `backend/` into `dist/backend.zip`. Rebuilding includes new provider modules automatically. To release an update, build from the desired GitHub commit, synchronize its source with the Sites repository, then save and deploy that version.
