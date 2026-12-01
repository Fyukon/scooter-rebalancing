# Changelog

After completing a subtask, add an entry under the appropriate date. Put the newest dates first. Identify the module, the observable outcome, any changes to its contract, the affected consumers, and the checks you ran. If you verified only part of the change, specify which part. Record proposals and hypotheses in [solutions_potential.md](solutions_potential.md).

## 2026-12-01

- **Contracts and integration.** Added AGENTS.md with the hackathon requirements, contracts for the five team roles, example inputs and outputs, integration order, and details of the external benchmark. Added the proposal log and this changelog. The interfaces are proposals. Checked local links and the sample route JSON. Simulator implementation and an end-to-end run are still pending.
- **Implementation options and evaluation.** Documented request and vehicle assignment, routing by time and distance, local optimization, exact enumeration for small instances, and a lower bound on fleet distance in solutions_potential.md. Added the visualization event contract and three end-to-end reference cases to AGENTS.md. These are proposals for all five contributors. Checked local links and the arithmetic for the example routes. Measurements on the team's implementation are still pending.
- **Project language.** Translated the contributor guide, implementation proposals, and changelog into English. Documented the language preference for English project artifacts and Russian replies to the project owner.
- **Simulation and dispatch screen.** Added a local event-based simulator, a browser dashboard, three reference runs and replaceable scenario, route, planner and optimizer stubs. The dashboard supports playback and manual road closures. Verified 12 simulator tests and exercised all three runs, manual closure at minute 1, method selection, playback and reset in Chromium. See README.md for startup instructions and expected results.
- **Shared dispatch demo.** Added a reproducible Sites build that runs the repository's Python simulation in the browser. The hosted and local dashboards share their interface, request contract and dispatch logic.
