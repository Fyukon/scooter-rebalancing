# Smart rebalancing and routing of shared scooters

At the start of every agent session and every time you read this file, fetch the latest `origin/main` and fast-forward local `main` to it before proceeding, while staying on the current branch.

Write project artifacts in English, including code comments, UI text, handoffs, and changelog entries. Reply to the project owner in Russian. The five-person team's December 1, 2026 guide describes proposed interfaces, algorithms, package structure, and UI. Check implementation status in the current code and tests.

## Choose a task

Before implementing, debugging, or reviewing a change, select the matching skill and contract row. Each row is an independent deliverable. For work across modules, identify the producer and consumer and read both sides.

| When the task concerns | Open |
|---|---|
| Input files, validation, zone balances, or scenario generation | [1 · Scenario](skills/scenario/SKILL.md) |
| Candidate transfers, van assignment, or the baseline plan | [2 · Planning](skills/planning/SKILL.md) |
| Traffic costs, path search, or replanning after a closure | [3 · Routing](skills/routing/SKILL.md) and, for rerouting, [5 · Simulation](skills/simulation/SKILL.md) |
| Neighboring plans, hill climbing, or candidate ranking | [4 · Optimization](skills/optimization/SKILL.md) |
| Stock and load updates, event order, or metrics | [5 · Simulation](skills/simulation/SKILL.md) |
| Playback, manual closures, map, or route sheets | [5 · UI and demo](skills/ui/SKILL.md) |

Use the [shared data contracts](skills/references/data-contracts.md) for fields, units, and time semantics. For end-to-end testing, use the [worked example and integration sequence](skills/references/integration.md). For archive adaptation or scoring, use the [benchmark notes](skills/references/benchmark.md). For assignment scope, submission, or defense, check the [brief and criteria](skills/references/brief.md). Use the [README](README.md) to run the demo and regression suite.

## Contract for a small task

Use these five lines in the task description or handoff:

    Deliverable and owner:
    Provider → input (type, units, example):
    Output → consumer (type, example):
    Scope and failure case:
    Acceptance check (specific input → expected outcome):

Share the contract before starting. Identify dependencies you can replace with a fixed example. A small map and fixed plan suffice to check an interface.

## Development and handoff

- Push changes to a feature branch and open a pull request targeting main. Request a teammate’s approval before merging. When opening a pull request authored by Fyukon, request review from every other current human collaborator in this repository. Check the collaborator list at the time of the request. One approval is sufficient.
- Check applicable requirements against Week 14 slides 15–25, instructor clarifications, and the current shared benchmark format. Report discrepancies with the guide.
- Trace a concrete input from the entry point through the provider to its callers, downstream consumers, and relevant tests. Choose a regression case with an observable expected outcome. For a bug, reproduce it on that path and recheck it after the fix.
- Start with one working implementation per interface. Compatible improvements within a module can proceed independently. Record alternatives, rationale, comparison method, and impact on other modules in the [implementation options](docs/solutions_potential.md). Coordinate shared-format changes with consumers and update both sides together. For example, a plan that selects a shorter but slower path must retain that choice for dispatch.
- Before publishing, inspect the scoped diff, including new files, against the task contract. At handoff, identify the entry point, tests actually run and their outcomes, and any unverified behavior.
- Every commit must include its own dated entry in the [changelog](docs/changelog.md), including documentation-only and merge commits. Start the entry with the exact commit subject in bold. Before committing, compare the entry with the staged diff: describe only this commit's changes, their effect on the affected modules and consumers, and the checks actually run. Preserve earlier entries and both sides of changelog conflicts. Keep proposals in the proposals log until implementation.
