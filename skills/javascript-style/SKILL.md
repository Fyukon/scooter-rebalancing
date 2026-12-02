---
name: javascript-style
description: Use when editing dashboard, transport, or worker JavaScript.
---

# JavaScript in the dashboard

The [Innopolis page](../../frontend/innopolis.html) loads plain deferred scripts: `transport.js` first, then `app.js`. Keep browser code runnable without a transpiler. Follow the surrounding two-space indentation, semicolons and `camelCase` function names. Use `const` unless a binding changes. Read backend keys as supplied: `selectedVan` is view state; `next_stop_index` belongs to the [van snapshot](../references/data-contracts.md).

Keep these responsibilities separate:

- **Request:** `loadRun` awaits `requestRun({ preset, method, events })`. Preserve the same return value and rejection behavior in the [local HTTP transport](../../frontend/transport.js) and the [hosted worker transport](../../hosting/transport.js). The worker's `{ run: ... }` wrapper is internal to the hosted transport. Keep one request in flight while its handlers are assigned to that request.
- **Playback:** `seek` selects a frame by simulation minute. Rendering that frame twice must not send another command or change stock. Read the selected van's route from events and traveled edges, not the planned stops. Format time and distance for display; keep raw minutes and km in the payload.
- **Display:** In [app.js](../../frontend/app.js), use `textContent` for data-derived text and `replaceChildren` for lists. Keep error and retry states usable after a failed run. Display a missing `makespan_min` as unavailable; zero is a valid duration.

For an interaction change, exercise the affected control in the [demo](../../README.md#demonstrate-a-road-closure) and state what you saw. For a hosted change, build and exercise the generated site as well. A successful build alone does not exercise playback or the worker.
