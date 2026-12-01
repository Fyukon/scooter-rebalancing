---
name: debugging
description: Use when a run, test, or site build behaves unexpectedly.
---

# Find the first incorrect result

1. Keep the failing input: preset, method, event IDs, directed edges, simulation minute, and whether the failure was local or hosted. Record the observed value and the expected value from the [contract](../references/data-contracts.md). Keep a working control that differs in one respect, such as a run without the closure.
2. Reproduce at the reported entry point. For incorrect cargo on the dashboard, inspect the corresponding `result.frames` in the reply from [run_demo](../../backend/dispatch.py). If that frame is wrong, compare the [simulator](../../backend/simulator.py)'s path request and the [router](../../backend/providers/routing.py)'s response. If the frame is right, trace the same van and minute through `seek` and `renderSnapshot` in the [dashboard](../../frontend/app.js).
3. Test one explanation against the first disagreement. For the [detour fixture](../references/integration.md), a reroute at minute 1 would be early: `v1` is still on `AB`. At minute 2 it can enter `BD`. Compare the first affected event, not just the final distance. If the disagreement appears only in the hosted version, rebuild and compare its [worker](../../hosting/worker.js) response with the same local request. For a build failure, start with the first failing step in [build.py](../../hosting/build.py); distinguish missing bundled assets from Python execution in the browser.
4. Turn the reproduction into a [regression check](../testing/SKILL.md) before fixing the responsible module. Rerun the failing input at the original boundary and the passing control. At handoff, name the first bad value, its cause, and the evidence after the fix. If the failure cannot be reproduced, report the attempted inputs and missing evidence instead of changing several layers on a guess.
