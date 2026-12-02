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

The engine receives the request and computes a whole run. `loadRun` stores its reply; playback selects a frame from `result.frames` without executing another stop. A manual closure triggers a new request with the accumulated commands. Use the actual [envelope and frame fields](../references/data-contracts.md#runresult-and-replay-owner-5-to-the-ui-and-evaluator) in both transports. The table describes display requirements, not additional API objects: for example, the method is in the envelope, not in each result frame.

| Object | Minimum fields | Consumer |
|---|---|---|
| Closure command | Event ID, simulation minute, directed edge IDs | The simulator applies each event once, including across redraws. |
| Log event | Time, type, and van or road ID. Cargo operations include zone, quantity, and load before and after the action. Reroutes include the reason and the remaining edges before and after the change. | Replay, verification, and route sheets |
| Van snapshot | Current node or edge with entry time and expected exit time, load, and next stop index | Map, van panel, and subsequent replanning |
| Result row | Scenario and method IDs, completed/partial/invalid status, whether the deadline was met, deficit at the deadline, kilometers, full completion time or an empty value, and reason | Comparison table and presentation |

Use different line styles for traveled and upcoming roads and mark a closed road with ×. Selecting a van shows its load, next stop, and actual event sequence. For a manual closure, save the edge ID and simulation minute. This allows both the baseline and improved plans to encounter the same incident during the defense.

For the evening demo, use **Next event** to show the final frame if the timeline stops at 44:59. In Chrome the range control's one-second step rounds the 45-minute endpoint down to 44.9833334233 minutes. The summary appears at the final event and shows 16.5 km, a deficit of 16 scooters and an empty completion time. This affects seeking in both the local and packaged dashboard.

The defense report includes actual stops, actions, roads, times, and reasons for deviations. Label predicted and observed values separately.

Use the [five-owner walkthrough](../references/integration.md#follow-one-dispatch-across-all-five-owners) for playback, closure replay, and equal-plan comparisons. Apply the [JavaScript conventions](../javascript-style/SKILL.md) when touching the dashboard or either transport. For a defense run, use the [demo instructions](../../README.md) and [defense criteria](../references/brief.md).
