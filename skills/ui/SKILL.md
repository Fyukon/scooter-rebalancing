---
name: ui
description: Use for the map, playback, manual closures, route sheets, and plan comparisons.
---

# Dashboard, replay and defense demo

| Owner and module | Input → output | Acceptance check |
|---|---|---|
| 5 · UI and demo | Scenario, RunResult, selected step or closure → map, log, route sheets | Show current and target stocks, van loads, the closed road, detour, and actual times. Compare two plans using the same snapshot and events. |

Trace `loadRun` in the [dashboard](../../frontend/app.js) through the [local transport](../../frontend/transport.js), [server](../../server.py), and [run_demo](../../backend/dispatch.py). Follow the returned frames back to `renderSnapshot`. For hosted transport changes, check the [browser worker](../../hosting/worker.js) against the same dispatch entry point.

## Integration layer and UI

The scenario provides the initial state. The engine receives a command with its simulation time, computes events, and returns a read-only snapshot for the UI to display. Pause and next-event controls operate independently of rendering speed. Stepping through events is sufficient for the first version.

| Object | Minimum fields | Consumer |
|---|---|---|
| Closure command | Event ID, simulation minute, directed edge IDs | The simulator applies each event once, including across redraws. |
| Log event | Time, type, and van or road ID. Cargo operations include zone, quantity, and load before and after the action. Reroutes include the reason and the remaining edges before and after the change. | Replay, verification, and route sheets |
| Van snapshot | Current node or edge with entry time and expected exit time, load, and next stop index | Map, van panel, and subsequent replanning |
| Result row | Scenario and method IDs, completed/partial/invalid status, whether the deadline was met, deficit at the deadline, kilometers, full completion time or an empty value, and reason | Comparison table and presentation |

Use different line styles for traveled and upcoming roads and mark a closed road with ×. Selecting a van shows its load, next stop, and actual event sequence. For a manual closure, save the edge ID and simulation minute. This allows both the baseline and improved plans to encounter the same incident during the defense.

The defense report includes actual stops, actions, roads, times, and reasons for deviations. Label predicted and observed values separately.

Use the [integration checks](../references/integration.md) for playback, closure replay, and equal-plan comparisons. For a defense run, use the [demo instructions](../../README.md) and [defense criteria](../references/brief.md).
