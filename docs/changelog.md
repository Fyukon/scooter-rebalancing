# Changelog

Add one entry per commit, in that same commit, under its date (newest first). Start with **the exact commit subject**, then state what this commit changed, in which module, and what changed for its consumers. List the checks actually run and any limits. If one task spans several commits, describe each increment separately. Add corrections as new entries; do not rewrite earlier ones. Record proposals and hypotheses in [solutions_potential.md](solutions_potential.md).

## 2026-12-02

- **Prune roads that cannot reach the routing goal**. Mark the junctions that can reach the goal via open directed roads before running A*. Dispatch receives the same route results. The regression covers a route with an isolated branch and a fully blocked destination. All 30 Python unit tests passed. A 14-node unreachable case now returns before A* removes any queue entries.

- **Sync A* with the merged routing contract tests**. Kept the changelog entries from both branches and ran all 29 Python unit tests together. The junction detour integration test passed separately with the new router.

- **Sync the A* branch with the Innopolis replay**. Kept both changelog histories and combined the updated Innopolis road example with the open-exit routing estimate. All 25 Python unit tests and the diff whitespace check passed.

- **Focus the routing documentation on behavior**. Updated the README and routing skill to describe path selection and the remaining-time estimate. Restored the course-materials guide to its version before the branch. Verified documentation scope with Git diffs and checked whitespace.

- **Route with A* using the cheapest open exit**. Estimate remaining minutes from the fastest open exit at each junction. Preserve shorter alternatives when rounding on a shared road can create a time tie. Updated the routing notes and provider tests. All 25 branch tests passed, plus the four routing contract tests from PR #10.

- **Sync routing contract tests with main**. Resolved the changelog conflict and kept the entries from both branches. All 28 Python unit tests and the diff whitespace check passed.

- **Test the public routing contract**. Added direct provider tests for time-first route selection, distance ties, closures, improved routes to an intermediate node, and the unreachable result used by routing clients. All 28 unit tests passed. The new cases also detected six in-memory faults in route selection, closure handling and result fields.

- **Integrated the course audit with Innopolis replay**. Kept both sets of changelog entries and updated the UI guide for the reachable evening endpoint. Rebuilt and checked Python and Chrome replay tests.

- **Mapped the replay to Innopolis landmarks**. Added an offline OpenStreetMap backdrop, projected city locations and local names across both preset families and the route sheet. The demo uses synthetic directed links and costs. Checked 24 Python tests, five Chrome regressions and desktop and phone screenshots.

- **Cover dispatch replay regressions in Chromium**. Added browser tests for reduced-motion pause during travel and service, dispatch updates at a junction closure, unknown destination markers, stock badge expiry between frames and repeat closure flashes. Documented how to run them against the local server. The five tests reproduced all five defects on `011b85f` and passed on `5577c29`; all 24 standard-library tests, JavaScript syntax checks and the hosted build passed. No simulator or dashboard code changed in this commit.

- **Corrected incident and pause feedback in replay**. Show grouped closures alongside the selected van’s outcome, skip unknown destination markers, redraw on pause, expire stock badges by replay time and flash only the first closure. Checked the five cases in Chrome with local and packaged transports, rebuilt the site and ran all 24 Python tests.

- **Pin the verified benchmark archive digest**: Recorded the SHA-256 of the team copy in the benchmark guide. Recounted all 1,000 scenario JSON files and verified the 128-scooter gap in all 83 hard/daytime cases. No archive contents were added to the repository.

- **Correct the audit’s sources, transfer legs and completion reporting**: Restored the revised Week 14 slide numbers and identified how to find the deck and request the reviewed benchmark ZIP. The archive digest is unverified. Corrected the original audit entry’s bold subject. The planning guide now prices the loaded trip from pickup after loading; the defense brief reports no makespan while demand remains unmet. Checked the directed two-minute transfer and a two-stop partial run (2 km, one scooter short), all 24 unit tests, the hosted build and the audit’s relative Markdown links. No runtime code changed.

- **Merge main A* routing into the evidence audit**: Kept the audit’s allocation and closure examples and both branches’ changelog entries. The course walkthrough now follows the implemented reverse-BFS time bound and the router’s frontier order, including the elapsed-time and distance tie-breaks. All 24 unit tests passed; `npm ci` and `npm run build` succeeded.

## 2026-12-01

- **Synced the replay with the updated main router**. Integrated the upstream course A* implementation and its tests. Rebuilt the web package and replayed the manual and preset incident checks on both transports.

- **Linked each van’s destination to its route sheet**. Highlighted the next stop on the map, marked stranded assignments immediately, and aligned in-service rows with the van panel. Condensed the desktop and phone layouts and suppressed repeated screen-reader announcements. Checked desktop and mobile screenshots, manual closures, terminal seek, service, rewind, reduced motion and pause in Chrome, using the local server and the built Pyodide worker.

- **Showed transfers and closure changes during playback**. The map displays signed stock changes at service completion and a short incident ring at the affected edge. Paired service and next-stop details, widened the phone map, and grouped simultaneous road closures in dispatch updates. Verified JavaScript syntax and morning rendering at two viewport sizes.

- **Animated road and service activity on the replay map**. Draw service progress at occupied stations and animate direction along the selected van’s upcoming road. The run timeline now spans recorded frames; the mobile play control precedes the map. Compared desktop and phone layouts in Chrome and checked JavaScript syntax.

- **Added fleet telemetry to the dispatch map**. The replay now shows completed deliveries, vans’ current cargo and remaining station demand at the selected frame. Reshaped the map surface and header and allowed the timeline to reach its exact endpoint. Checked JavaScript syntax, diff whitespace, and default morning telemetry in desktop and mobile Chrome.
- **Use course A* for demo routing**: The route provider estimates remaining travel time from open-road hop counts. Dispatch and simulation keep the same route contract and prefer fewer kilometers when travel times tie. Updated the routing guides and added regression coverage for search behavior, rounding and city routes. All 24 tests passed and the hosted site built successfully.

- **Aligned the hackathon guide with course evidence and simulator behavior**. Clarified the Week 14 revision, grading, required outputs, baseline selection, deadline-limited loads, rerouting and completion semantics. Corrected notebook provenance, PSO and PDDL claims, and external benchmark scoring. Recorded two reproducible limitations for the simulator and dashboard owners. Reviewed 28 course PDFs and the external corpus, ran 22 repository tests and 21 archive tests, compared all five presets under both methods, built the site and checked detour and evening replay in Chrome with both transports.

- **Require agents to sync main before working**: Updated `AGENTS.md` to require fetching and fast-forwarding local `main` at session start and every time agents read the guide, while keeping the current branch checked out. All 22 unit tests passed.

- **Unify development practices for project agents**: Added repository guides for Python, JavaScript, provider contracts, testing, debugging, review and publication. The six domain guides now point the five owners to the same field definitions and closure fixture. The walkthrough separates the optimizer's offline evaluation from the live result delivered to the dashboard. No runtime, test or configuration files changed. Checked local Markdown links and headings, ran all 22 tests with `python3 -m unittest -v`, and built the hosted site with `npm run build`. A direct dispatch check gave 2 km in 4 minutes offline versus 4 km in 7 minutes after the closure; browser playback was not exercised.

- **Document course-only algorithm selection and planned A* routing**: The contributor docs now require a course source for each proposed algorithm and separate historical options from the implementation plan. The routing guide identifies Lecture 6 and Assignment 1 as the sources for planned A*; the demo still uses Dijkstra. No code, tests or data contracts changed. `python3 -m unittest -v` passed all 22 tests, and `npm run build` produced the hosted site with the unchanged routing provider.

- **Merge city fleet changelog guidance into main**: Kept the stricter contributor instructions from main and retained both branches' changelog entries. No runtime or data contract changed. All 22 unit tests passed and the hosted site built successfully.

- **Made the changelog entry mandatory for every commit.** Replaced the closing handoff rule in `AGENTS.md` with a per-commit requirement: one entry, written in the same commit, opened with the commit subject in bold so `git log` and this file can be matched. Corrections get a new dated entry, and a merge conflict keeps both sides. Aligned the header of this file with that wording, since the two documents state the same rule. Consumers: every contributor and every agent working in this repository. Checked the wording of both files; no tests apply to a documentation-only change.

- **Merge updated main into course references branch**: Integrated the commit-specific changelog rule and preserved all entries from both branches. The Assignment 1 benchmark and its test files are unchanged in this merge. Verified changelog preservation, the staged diff, and all 22 unit tests.

- **PR 3 benchmark review.** The Assignment 1 reference benchmark now verifies gate arrival after finding Eleven for solvable maps and reports verified answers alongside the solvable and unsolvable counts for each variant. The CSV schema is unchanged. Preserved both branches' changelog entries when merging main. All 22 unit tests passed, and the full CLI benchmark verified 2,000 answers, including 83 unsolvable maps per variant.

- **Require a changelog entry for every commit**: Updated the agent guide and changelog instructions to tie each entry to one commit by its exact subject and staged changes. No runtime or data contract changed. Checked the scoped diff, whitespace, and preservation of existing entries.

- **Merge main into city fleet scenarios.** Preserved the city scenario and course documentation entries. No runtime contract changed. All 19 unit tests passed and the hosted site built successfully.

- **City scenario review.** Fixed route cost ties, validated road costs and endpoints, and preserved the reference planner contract for scenarios without IDs. The dispatch map distinguishes the selected van, lists directional travel times and reports service starts. Failed scenario requests can be retried. Regression checks cover providers and the final stocks of both city runs.

- **Course guide.** Replaced slide pointers with direct explanations of dispatcher observations, graph expansion and local optima. Checked that the source catalog and worked cases remain available.

- **Implementation readings.** Extracted the relevant course algorithms with page references, project adaptations and hand-checkable outcomes for all five roles. Checked the page references and the three closure fixture outcomes.

- **Course references.** Indexed the lecture, tutorial and lab PDFs, included the Week 13 and 14 decks, and mapped four project decisions to course readings. Verified the catalog against the source inventory and checked its repository links.


- **Contracts and integration.** Added AGENTS.md with the hackathon requirements, contracts for the five team roles, example inputs and outputs, integration order, and details of the external benchmark. Added the proposal log and this changelog. The interfaces are proposals. Checked local links and the sample route JSON. Simulator implementation and an end-to-end run are still pending.
- **Implementation options and evaluation.** Documented request and vehicle assignment, routing by time and distance, local optimization, exact enumeration for small instances, and a lower bound on fleet distance in solutions_potential.md. Added the visualization event contract and three end-to-end reference cases to AGENTS.md. These are proposals for all five contributors. Checked local links and the arithmetic for the example routes. Measurements on the team's implementation are still pending.
- **Project language.** Translated the contributor guide, implementation proposals, and changelog into English. Documented the language preference for English project artifacts and Russian replies to the project owner.
- **Simulation and dispatch screen.** Added a local event-based simulator, a browser dashboard, three reference runs and replaceable scenario, route, planner and optimizer stubs. The dashboard supports playback and manual road closures. Verified 12 simulator tests and exercised all three runs, manual closure at minute 1, method selection, playback and reset in Chromium. See README.md for startup instructions and expected results.
- **Shared dispatch demo.** Added a reproducible Sites build that runs the repository's Python simulation in the browser. The hosted and local dashboards share their interface, request contract and dispatch logic.
- **Repository layout.** Grouped the simulation and dispatch code under backend/, separated the four provider stubs, and moved the dashboard, tests and documentation into their own directories. The local launch command stays the same. The Sites build now loads the backend as a Python package.
- **Dispatch visualization.** Grouped playback with the route map, labeled road travel times, and added a van marker, assignment summary and event-based dispatch updates. Station rows explain shortages, and final metrics appear at the end of replay.
- **Slide alignment, course references, and architecture proposals.** Updated `skills/references/brief.md` and `skills/references/data-contracts.md` with exact citations and quotes from the revised Week 14 slides (Slides 20, 22, 24), preserving the existing `distance-first` optimizer rule in `skills/optimization/SKILL.md` pending team review. Added lightweight, output-stripped course references under `reference/course_algorithms/` (`01` through `07` plus `README.md`, with sibling import fixed in `07` and a directed-graph `2-opt` warning in `README.md`). Added five structured proposals in `docs/solutions_potential.md` covering lexicographic `(makespan, total_distance)`, course metaheuristics with strict validity-first ranking, two-tier replanning with in-progress service freeze, timestamp normalization in `backend/simulator.py`, and keeping v1 pathfinding single-objective with `collect` unsupported in v1 (plus fixing the `../skills/references/integration.md` link). Verified `unittest`, notebook JSON validity, `.py` syntax/imports, and relative markdown links.
- **PR 3 review.** Clarified deadline and completion ranking, annealing cost, loaded-van replanning, stock availability at service completion, the proposed time grid, and the fastest-path and A* acceptance cases for the planning, optimization, routing, and simulation owners. Fixed the course BFS reference to take both blocked-cell sets explicitly, removed the automatic widget install, excluded the symmetric 2-opt no-op, and bound TSP fitness to its input matrix. The TSP notebook now generates frames in temporary storage and exports a GIF only when a destination is specified. Verified 13 unit tests, 2,000 BFS benchmark runs with zero mismatches, the three edited notebooks' affected paths (including all 500 TSP generations), and notebook schema and code syntax.
- **City-scale demonstrations.** Added morning and evening fleet scenarios, multi-trip assignments, cascading closures, and shortest-time routing on directed graphs. The dispatch engine and dashboard consume the same Plan and PathResult contracts for reference and city cases. The dashboard can follow each van individually.
- **Contributor guide.** Integrated the task-specific guides from main and retained the feature-branch and review workflow. All 13 tests passed and the Sites build succeeded.
- **Review requests.** Documented reviewer selection for pull requests opened by Fyukon.
- **Road validation.** Reject undeclared intermediate nodes before path search. Verified the A → X → C regression and all 19 tests.
