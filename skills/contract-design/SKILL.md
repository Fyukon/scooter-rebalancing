---
name: contract-design
description: Use when changing provider boundaries or shared fields.
---

# Make a change across a provider boundary

1. Start with the [task contract](../../AGENTS.md#contract-for-a-small-task). Name the producing function and every consumer that relies on the changed behavior. Follow one real request through [run_demo](../../backend/dispatch.py); an argument passed to a provider does not mean the provider uses it. For example, `improve_plan` receives an evaluator but currently returns an independent copy without scoring anything.
2. Find the handoff in the [shared contracts](../references/data-contracts.md). Specify input and output shapes, units, ownership of mutable data, and the result for empty, invalid or unreachable input as applicable. Preserve those commitments when changing just the implementation. Keep the search inside `find_path`; its callers need the ordered edges and costs, not the search frontier.
3. If the interface must change, trace it all the way to execution. A planner that picks a shorter but slower path cannot convey that choice in a stop-only `Plan`: the simulator asks its router for the fastest path. Agree how the choice will be encoded and honored before changing either side. Update the producing and consuming code, shared contract and regression together.
4. Check the boundary with the [shared fixture](../references/integration.md). Use a fixed plan when testing routing; use a fixed path result when testing assignment. Then exercise the change with the real neighbor on each affected side. At [review](../review/SKILL.md), show that the consumer actually used the changed field.

Keep a second solver or new abstraction in the [options log](../../docs/solutions_potential.md) until there is a specific problem, a comparison case, and agreement on its effect on callers. For algorithms, use the [course-source rule](../../README.md#course-references).
