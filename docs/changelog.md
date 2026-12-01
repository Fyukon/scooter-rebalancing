# Changelog

Add one entry per commit, in that same commit, under its date (newest first). Start with **the exact commit subject**, then state what this commit changed, in which module, and what changed for its consumers. List the checks actually run and any limits. If one task spans several commits, describe each increment separately. Add corrections as new entries; do not rewrite earlier ones. Record proposals and hypotheses in [solutions_potential.md](solutions_potential.md).

## 2026-12-01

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
- **City-scale demonstrations.** Added morning and evening fleet scenarios, multi-trip assignments, cascading closures, and shortest-time routing on directed graphs. The dispatch engine and dashboard consume the same Plan and PathResult contracts for reference and city cases. The dashboard can follow each van individually.
- **Contributor guide.** Integrated the task-specific guides from main and retained the feature-branch and review workflow. All 13 tests passed and the Sites build succeeded.
- **Review requests.** Documented reviewer selection for pull requests opened by Fyukon.
- **Road validation.** Reject undeclared intermediate nodes before path search. Verified the A → X → C regression and all 19 tests.
