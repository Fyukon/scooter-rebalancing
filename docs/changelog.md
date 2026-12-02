# Changelog

Add one entry per commit, in that same commit, under its date (newest first). Start with **the exact commit subject**, then state what this commit changed, in which module, and what changed for its consumers. List the checks actually run and any limits. If one task spans several commits, describe each increment separately. Add corrections as new entries; do not rewrite earlier ones. Record proposals and hypotheses in [solutions_potential.md](solutions_potential.md).

## 2026-12-02

- **Publish the reviewed local benchmark dashboard**. Captured the exact frontend files served by the local preview. Verified the six served files byte-for-byte, checked JavaScript syntax and passed 130 Python tests.

- **Document independent benchmark period playback**. Replaced the working-day autoplay proposal with manual period navigation and a requirement to stop playback at the selected case boundary. Checked the documentation diff.

- **Record benchmark navigation and defense review**. Captured the requested navigation removals and distinguished open route-sheet, day playback, final metrics and JSON decisions. Checked the documentation diff.


- **Record final controls and capabilities feedback**. Added requirements for the selector arrows, stock alignment, report cleanup and method capabilities. Checked the documentation diff.


- **Record approved route events and results views**. Added requirements and linked screenshot references for localized timed event groups and synchronized case and suite results. Checked the documentation diff.


- **Record method guide and case picker feedback**. Added requirements for the report export, wide comparison, individual diagrams and shared select styling with screenshot references. Kept results and bulk scoring discussion open. Checked the documentation diff.


- **Record dense map and scenario picker review notes**. Added requirements and screenshots for Hard maps, validated scenario controls, disclosures, contrast and algorithm documentation. Checked the documentation diff.


- **Record local benchmark preview review corrections**. Captured the compact map, scrollable sidebar, three comparison modes, flowchart navigation, fleet and station layout, and sequential daytime playback requirements with screenshot references. Checked the documentation diff.


- **Add dashboard design references and worked flowcharts**. Specified shared navigation and station inventory, added six references and three executable Mermaid diagrams for the handoff. Checked the documentation diff.


- **Document fleet overview and incident readability**. Added requirements for all-van status, page scrolling and incident wording with a screenshot reference. Checked the documentation diff.


- **Document collapsible benchmark algorithm guide**. Specified the mode-specific information links, worked flowcharts and timing objectives in the visualization handoff. Added four reference screenshots and checked the documentation diff.

- **Document benchmark walkthrough and map status references**. Added requirements for the algorithm walkthroughs, localized control hints, JSON export icon and under-map status. Linked the supplied screenshots. Checked the documentation diff.

- **Refine benchmark visualization acceptance criteria**. Specified three dashboard modes, paired suite verification and scenario-picker controls in the implementation handoff. Checked the documentation diff.

- **Document benchmark dashboard visualization follow-ups**. Added a documentation handoff for the working-day view, planning selector, and replay controls. Checked the current dashboard labels and exporter arguments against the proposal.

- **Compare four benchmark plans beside the replay map**. The case and suite table selects a recorded plan while retaining the van and elapsed time up to its finish. It shows fleet distance, last delivery and paired completion, with signed differences and a routing explanation. Incidents appear chronologically. The default case demonstrates a reassignment. Verified 130 Python tests, 23 Chromium tests, JavaScript syntax, the hosted build and desktop fullscreen. Scores are unchanged.

- **Bound forecast finish time and reassign pending trips at closures**. Both planning and live dispatch now guard forecast completion time. Only unstarted trips can change vans. Benchmark v2 preserves pre-departure stop plans and compares adaptive explicit routes to cde789e. Fixed catalogue cache compatibility and preserved stop scoring on forecast overflow. Verified 1,000 forecast ceilings, 4,000 complete evaluations, 130 Python tests, 22 Chromium tests, the JSON example, JavaScript syntax and the hosted build.

- **Run hill climbing by default and compare all 1,000 benchmark cases**. Shared dispatch now improves the greedy plan in both demos and Benchmark v2. Re-evaluated all four modes, preserved the baseline comparison and documented the distance and finish-time tradeoff. Checked 124 Python tests, 22 Chromium tests, the JSON example, JavaScript syntax, the hosted build and rendering of all 4,000 runs.

- **Integrate the final hill climbing review into the benchmark release**. Included the two optimizer regressions from #9 and clarified the range rule. Kept the shared exception and price implementation used by both the optimizer and plan comparison. Ran all 123 Python and 21 Chromium tests and the hosted build.

- **Preserve feasible hill climbing results and evaluator prices**. The optimizer skips only candidate evaluations whose fleet distance exceeds the replay range, while errors from the baseline still reach the caller. Simulator results retain exact distances for ranking, and a custom evaluator can supply its own price. Both reported regressions failed before the fix. All 85 Python tests, the hosted build, and the diff whitespace check passed.

- **Keep benchmark cargo and incident markers in sync with the dashboard**. The benchmark map now uses the evaluator's 1e-9 minute tolerance. A Chromium regression checks the panel and painted cargo before and at the detour drop-off. Confirmed the regression failed before the fix. All 121 Python tests, 21 Chromium tests, JavaScript syntax checks and the site build passed. No scoring inputs or results changed.

- **Apply exact event-frame playback to the benchmark release**. On the interactive Innopolis page, seeking to the last instant before minute four shows eight scooters aboard and eight still needed. At minute four the van unloads all eight, the shortage falls to zero and playback completes. The scored Benchmark v2 data stays intact. The coordinator ran 121 Python tests, the JSON scenario CLI and `npm run build` on this combined version.

- **Replay and compare all 1,000 Benchmark v2 scenarios**. Reserved for the #17 merge into main. The benchmark dashboard lets users replay and compare 1,000 precomputed scenarios on their own road networks. The separate Innopolis page lets users close roads and step through the resulting replay.

- **Refresh benchmark routes after decimal A* ranking**. Re-evaluated all 3,000 runs. Nine additional explicit submissions changed, with zero unmet demand. Added a live HTTP regression for shards exported after server startup and checked the full Python suite.

- **Integrate dispatch, hill climbing and road-closure replay**. The greedy plan and its optional hill-climbing improvement use the same A* router and closure replay on the server and in the bundled worker. Eight scooters arrive at the inclusive 0.3-minute deadline over roads of 0.1 and 0.2 minutes. A positive leg too small to advance the clock receives no delivery credit. Checked 112 Python tests, 15 Chromium tests, the JSON CLI, four JavaScript entry points, the static build and all five presets with both methods on both transports.

- **Keep replay stock and cargo on the current event frame**. Playback now steps through distinct closure and arrival timestamps in either direction. The dashboard keeps eight scooters aboard until the drop-off frame, even when seeking to the preceding representable minute. The new Chromium regression failed before the fix and passed afterward; all 15 browser tests passed.

- **Compare A* travel times and distances as exact decimal costs**. The heuristic and path ranking share the same time units. Checked the 2 km alternative at 0.3 minutes, a strictly slower alternative, 500 small graphs and the Python suite. Includes the range handling from #16.

- **Skip out-of-range hill climbing candidates**. Keep the valid incumbent when an alternative exceeds the replay distance range. The attempt still counts against the budget. Checked unrelated evaluator errors and the full Python suite.

- **Keep valid reference orders when another exceeds the distance range**. Only out-of-range reference alternatives are skipped. Explicit imports still report the error. Checked the 4 km order and the full Python suite.

- **Update benchmark replay with the reviewed dispatch clock**. Integrated the reviewed planner and simulator, regenerated the benchmark records and updated the comparison figures. The local server can serve newly published immutable shards without a restart. Verified all 3,000 runs against the pinned evaluator. All 116 Python tests, 19 Chrome tests and the hosted build passed.

- **Integrate reviewed routing and replay with the shared clock**. Kept the decimal event clock and incorporated reviewed routing, optimizer memory and replay fixes. Checked 108 Python tests, 14 Chrome tests and the hosted build.

- **Carry replay review fixes into optimized dispatch**. Preserved the optimizer and price contract while incorporating the comparison, marker and fullscreen fixes from the map branch. Checked 92 Python tests, 14 Chrome tests and the hosted build.

- **Keep replay distances within the browser's numeric range**. Adopted #9's range guard and integer and fractional regressions in the simulator. Totals outside the finite browser range raise ValueError before JSON serialization. All 68 Python tests and the hosted build passed.

- **Fix comparison ranking and fullscreen replay feedback**. Brought the shared exact fleet distance, explicit null validation, phase outcomes and cached playback controls from #16 into the map branch. The optimizer remains a stub here. Moved retry controls into the fullscreen panel, refreshed the projection on fullscreen changes, retained expanded captions for the same frame and reserved space for closed-road markers. Verified 66 Python tests, 12 Chrome replay tests, JavaScript syntax, the hosted build and the staged diff. The phone marker and unchanged-size fullscreen regressions failed before the fixes.

- **Merge the JSON scenario loader and balances into map replay**. Retained both changelog histories while integrating main through #15. The shared planner now uses scenario-provider balances and the JSON demo runs alongside the map. All 64 Python tests passed.

- **Show each station balance at shared map nodes**. Group stations by road node and draw a labeled line per zone. Opposite balances remain visible regardless of input order. Checked 11 Chrome regressions including two stations sharing one junction.

- **Keep exact route prices through evaluator wrappers**. The simulator attaches the exact fractional fleet total to its numeric price. Hill climbing and the trip reference use that sum directly. Custom price replacements take precedence and JSON still exposes a number. The new wrapped evaluator regression failed before the fix. All 92 Python tests passed afterwards. Checked strict JSON for both methods in all five presets, a deep copy of a fractional price and the staged whitespace diff.

- **Integrate bounded hill climbing and finite replay distances**. Merged #9 at 425941d. Neighbor streams release candidate copies between turns. Simulation rejects a fleet distance outside the browser's finite range. Preserved the comparison and custom evaluator behavior from #16. All 91 Python tests and the staged whitespace check passed.

- **Bound hill climbing candidate memory**. The optimizer opens relocation streams as needed and releases consumed plan copies while preserving round-robin order and the 256-evaluation limit. Simulation rejects fleet distances outside the finite range supported by browser replay; exact integer totals within that range retain their precision in Python. All 83 Python tests, the hosted build, and the diff whitespace check passed. All five presets serialized with strict JSON for both methods. A 14-candidate fixture produced the same sequence before and after the change.

- **Use the replay clock when pricing scooter transfers**. The greedy planner now uses the simulator's clock for each road, pickup and drop-off, and tries a smaller load if its departure time cannot be represented. Eight scooters arrive exactly at 0.3 minutes after two roads of 0.1 and 0.2 minutes; an earlier deadline rules out that trip. A positive duration that rounds back to its start no longer counts as free travel or service: replay reports the failed operation without moving the van or its cargo. All 105 Python tests and 10 Chromium tests passed without skips. The hosted build and scenario CLI passed, and both planning methods matched across all five presets on HTTP and bundled Pyodide.

- **Integrate fractional event timing and closure replay with dispatch**. Dispatch accepts an equivalent repeat of a road closure once and rejects a conflicting reuse of its ID. Replay reports only newly closed roads, in the order first requested. Travel and service use the same decimal clock: unloading at 7.8 meets a 7.8-minute deadline, and an unrepresentable road exit leaves the van and its cargo at the junction. This commit preserves the earlier integration plan as a dated snapshot. All 100 Python tests and 10 Chromium tests passed, as did the hosted build. The local HTTP and bundled Pyodide versions agreed on both planning methods across all five presets.

- **Verify benchmark contents and publish independent scores safely**. Validate the manifest, evaluator, cases and saved greedy plans across repacks. Preserve the stops submission when explicit replay fails. Use immutable filenames for changed shards and replace the catalogue last. Checked 97 Python tests, a local repack of 1,000 cases and the official partial result on an unreachable leg. The alternate distributed ZIP was unavailable.

- **Localize both maps and stabilize van movement**. Added in-place English and Russian switching, larger symbols, stable station captions and a selected van's current task. Benchmark vans stay on the recorded road. Innopolis cargo tags interpolate between frame positions and leave closure indicators visible. Suite results remain available when a case ID is unknown. Checked 92 Python tests, 15 Chrome regressions, the hosted build and mobile and desktop screenshots. Sampled 33,234 benchmark frames before and after. Dense views omit floating cargo labels. The scored data is unchanged.

- **Replay and compare all Benchmark v2 cases on their own road networks**. Added an adapter for the baseline planner and A*, a pinned offline evaluator export, and a dashboard for 1,000 recorded scenarios. Moved interactive Innopolis to its own page. Full-route verification and paired stops-only comparisons are separate. All 3,000 scored runs completed. Checked 92 Python tests, 12 Chrome regressions, the hosted build, midpoint rendering of all runs, and desktop and phone screenshots. See [Benchmark v2](benchmark-v2.md) for regeneration and limits.

- **Respect custom evaluator prices when ranking tied trips**. Hill climbing now uses the distance reported by a custom evaluator for every candidate, even when it also returns replay frames. At the same price of 0.7, the 3-minute van beats the 5-minute van. The built-in evaluator and reference still rank by exact road distance. All 89 Python tests and 10 Chromium tests passed. The hosted build passed, and both methods produced matching results across all five presets on HTTP and Pyodide.

- **Integrate the latest hill-climbing fixes with plan comparison**. Combined the updated #9 regressions and data contract with the replay branch. The simulator, optimizer and reference comparison now share the same exact fleet-distance calculation. The optimizer still creates neighbor streams on demand. All 88 Python tests, 10 Chromium tests and the hosted build passed. Both transports ran all five presets with both methods, including closure, stock, cargo and playback checks.

- **Rank trips by declared distance and explain replay outcomes**. Hill climbing and plan comparison distinguish genuine distance gains from decimal ties; the optimizer produces neighbors one at a time. The comparison names the method, separates forecast from replay, explains incomplete runs, and keeps Play and Pause in sync. An explicitly null trip order is rejected. All 84 Python tests and 10 Chromium tests passed. Both methods were checked on all five presets over local HTTP and in the built Pyodide site, including manual closures and restoring the original plan after comparison.

- **Fix hill climbing review findings and sync main**. Integrated the Innopolis JSON demo from main and preserved both changelog histories. The optimizer generates one candidate at a time in the existing round-robin order and skips pair enumeration for all-identical routes. The simulator preserves exact integer totals, and the optimizer compares exact decimal road sums before using makespan. Added regressions for candidate copies, identical trips, fractional ties, genuine fractional improvements, and large integers. Morning and Evening both reject an identity optimizer through dispatch. All 81 Python tests, the hosted build, and the diff whitespace check passed.

- **Connect plan comparison to the integration replay**. Combined the dispatch comparison, map and route sheets from #13 with the hill-climbing planner. The reference keeps each van's trip count fixed and replays the same closures. Retained both changelog histories. All 79 Python tests, eight Chromium replay tests and the hosted build passed.

- **Bring hill climbing into the dispatch integration branch**. Combined the current scenario loader and CLI with the optimizer from #9. Dispatch can now improve the greedy plan before simulating closures. Preserved the changelog entries from both parents. All 77 Python tests and the hosted build passed.

- **Clarify deadline outcomes in the scenario demo**: Include the simulator's deadline flag and reason in the JSON summary, and document the fixed BC closure in command help. Make examples a regular Python package to avoid import ambiguity. Added a regression whose 7-minute detour finishes after a 5-minute deadline. All 62 Python tests passed, and the help text was checked.

- **Report invalid scenario demos as CLI errors**: The example command now surfaces the simulator's reason and the input path with a nonzero status when a replay is invalid. Added command-level tests for the renamed BC road and the checked-in detour's route, distance, makespan and deadline deficit. The invalid replay test reproduced the old zero exit code before the fix. All 61 Python tests passed.

- **Add an Innopolis JSON scenario demo**: Added a three-zone JSON fixture and a command to print initial balances and replay the BC closure with the shared planner, router and simulator. The scenario-balance regression now reads that checked-in file. All 59 Python tests passed. The documented command reported surplus 14, deficit 8, and a 4 km detour taking 7 minutes with zero deadline deficit. A temporary copy with an unknown endpoint returned a field-specific error.
- **Stabilize hill climbing distance ties and sync main**. Integrated the scenario loader and zone balances from main and retained both changelog histories. The simulator sums completed road distances with compensated summation, so equal mileage lets the optimizer prefer the faster plan. Added the fractional-distance regression and required a strict offline distance gain in Morning. All 74 Python tests, five Chromium replay tests, and the hosted build passed. Substituting an identity optimizer failed the Morning assertion.

- **Sync hill climbing with the merged A-star router**. Preserved both changelog histories after PR #11 merged. All five preset metrics matched the published comparison. All 60 Python tests, five Chromium replay tests, and the hosted build passed.

- **Integrate hill climbing with the merged greedy planner**. Merged main after PR #8, kept both changelog histories, and combined the fixture replay and optimizer dispatch tests. Regenerated the preset comparisons and city route sheets with the greedy planner and documented the closure replay trade-offs. All 58 Python tests, five Chromium replay tests, and the hosted build passed.

- **Interleave relocations by recipient van**. The optimizer rotates through relocation candidates for each source and recipient within the existing evaluation budget. A three-van regression now finds a 93 km plan that completes at minute 45 with no unmet demand. All 38 Python tests passed.

- **Merge main replay updates into hill climbing**. Integrated the updated dispatch replay from PR #6 and resolved the changelog conflict by retaining both histories. All 37 Python tests passed. Browser playback was not exercised.

- **Verify zone balances are independent across calls**: The JSON scenario test now updates the first surplus and deficit dictionaries and verifies that a second call's results and the scenario remain intact. All 59 Python tests passed. A test double that reuses the same dictionaries triggered the new assertion.

- **Expose initial zone balances from the scenario provider**: Moved the existing balance calculation to the scenario provider so preset and JSON callers can obtain the same surplus and deficit maps used by the planner. Added coverage for distinct zone and graph node IDs, an on-target zone and an unchanged input snapshot. All 59 Python tests and the hosted build passed. A Chrome check of the loaded scenario showed surplus 14, deficit 8 and the third zone on target.

- **Sync scenario loader with the greedy planner and router**: Integrated main at `670d114` and preserved both changelog histories. The service clock regression now passes an explicit eight-scooter plan to the simulator so deadline filtering in the greedy planner cannot bypass the overflow guard. It still checks strict JSON and the retained cargo. Clarified the custom file example's entry point. All 58 Python tests, five Chrome replay tests, the hosted build and the diff whitespace check passed.

- **Guard against service clock overflow**: The simulator rejects a stop whose accumulated completion time is non-finite before recording a service event or reserving stock. Added a JSON-loaded detour regression where each service duration is finite but the second would overflow the common clock. The invalid replay retains the collected scooters and serializes with `allow_nan=False`. All 40 Python tests and five Chrome replay tests passed.

- **Sync scenario loader branch with main**: Integrated the public routing contract tests from main and preserved both changelog histories. All 39 Python tests passed with `python3 -m unittest`, and the diff whitespace check passed.

- **Fix scenario loader review findings**: Duplicate keys and out-of-range JSON numbers now report the full field path. The loader also rejects a service rate whose duration at the largest van capacity would be non-finite. Documented and tested running a custom file with explicit van and zone IDs through the simulator. All 35 tests passed with `python3 -m unittest`, and the documented example completed in 7 minutes over 4 km.

- **Load and validate JSON scenarios**: Added a Python file entry point for the existing Scenario shape. It preserves map data for the Innopolis dashboard and reports invalid values and unknown nodes with the relevant field path. Named presets and closure commands keep their existing dispatch path. All 32 tests passed with `python3 -m unittest -v`. A local Chrome smoke test replayed the JSON-loaded detour and showed the station label from the file, 4 km, 7 minutes and zero deficit.
- **Compare fixed trips and preserve map proportions**. Added an optional comparison request to dispatch and a dashboard replay selector. Adapted the “Exact check for small instances” proposal to enumerate up to six paired trips with fixed slot counts per van. Score on open roads and replay the same incidents. Validate imported trip orders without calling a model. Use uniform projection, a pixel budget and live stock bars in desktop fullscreen. Checked 48 Python tests, eight Chrome regressions, the hosted build and phone and widescreen screenshots. No model timing or global optimum is claimed.

- **Showed station balances and van cargo in full-screen replay**. Replaced zoom with full-screen controls, persistent scooter counts, transfer feedback and stranded-van markers. Reset collapsed captions and covered expansion during playback. Checked 46 Python tests, seven Chrome regressions, the hosted build and desktop and phone screenshots.

- **Synced map replay with the upstream A* router**. Retained both sets of changelog entries. Rebuilt and checked the standard suite and Chrome replay regressions with the merged router.

- **Expanded the Innopolis map and captioned replay events**. Spaced out nodes and directed lanes, added zoom and pan, and placed timestamped frame events inside the map. Incident descriptions appear first. Opening a crowded frame pauses playback. Checked 44 Python tests, six Chrome replay tests, the hosted build and visual captures at 390 and 1320 px.

- **Sync A* with the baseline planner**. Resolved the changelog conflict and kept the routing and planner entries. The combined branch passed all 46 Python unit tests and the diff whitespace check.

- **Prune roads that cannot reach the routing goal**. Mark the junctions that can reach the goal via open directed roads before running A*. Dispatch receives the same route results. The regression covers a route with an isolated branch and a fully blocked destination. All 30 Python unit tests passed. A 14-node unreachable case now returns before A* removes any queue entries.

- **Sync A* with the merged routing contract tests**. Kept the changelog entries from both branches and ran all 29 Python unit tests together. The junction detour integration test passed separately with the new router.

- **Sync the A* branch with the Innopolis replay**. Kept both changelog histories and combined the updated Innopolis road example with the open-exit routing estimate. All 25 Python unit tests and the diff whitespace check passed.

- **Focus the routing documentation on behavior**. Updated the README and routing skill to describe path selection and the remaining-time estimate. Restored the course-materials guide to its version before the branch. Verified documentation scope with Git diffs and checked whitespace.

- **Route with A* using the cheapest open exit**. Estimate remaining minutes from the fastest open exit at each junction. Preserve shorter alternatives when rounding on a shared road can create a time tie. Updated the routing notes and provider tests. All 25 branch tests passed, plus the four routing contract tests from PR #10.

- **Try smaller loads when the loaded leg is unreachable**: Addresses the PR 8 review of `_price_transfer` in `backend/providers/planner.py`. With service time, a smaller load departs earlier, so a loaded leg that is unreachable at the full load's departure may still be open for it. The planner now rejects a transfer at once only when the empty leg to the source is unreachable or there is no service time, and otherwise tries smaller loads until one is reachable and on time. The `Plan` contract and the morning and evening results are unchanged; with the fixed-period router an unreachable loaded leg stays unreachable for every load. Added `test_smaller_load_is_tried_when_the_loaded_leg_closes_later`: a two-minute road open only to departures before minute 4 now yields three scooters delivered at minute 8, which the previous code left unplanned. Updated the planning guide. All 44 tests passed; with the PR 9 optimizer applied, all 57 passed. Planning stayed valid on 300 random brief-scale cities with fractional times, and planned deliveries matched those counted by the evaluator in every case. Chromium and the hosted build were not run.

- **Restore planner changelog entries after merging main**: Restored this branch's changelog entries below the two PR 10 entries from `main`, so both sides are kept, as requested in the review. No code changed. All 43 tests passed, including the four new routing contract tests from PR 10.

- **Merge branch 'main' into feature/baseline-planner**: Brought in PR 10, which adds route-selection tests to `tests/test_providers.py` and two changelog entries. No conflicts remained because the previous commit had set this changelog to its `main` version. This entry was recorded in the following commit.

- **Use main's changelog before merging**: Set this changelog to its `main` version so the merge with PR 10 could complete without conflicts. The following commit restored this branch's entries alongside the PR 10 entries. This entry was recorded in the following commit.

- **Sync routing contract tests with main**. Resolved the changelog conflict and kept the entries from both branches. All 28 Python unit tests and the diff whitespace check passed.

- **Test the public routing contract**. Added direct provider tests for time-first route selection, distance ties, closures, improved routes to an intermediate node, and the unreachable result used by routing clients. All 28 unit tests passed. The new cases also detected six in-memory faults in route selection, closure handling and result fields.

- **Replay the evening fixture in the badge expiry test**: Addresses the PR 8 review of `tests/browser_replay.py`. `test_evening_stock_badge_expires_without_a_new_frame` relied on the hand-written evening plan, whose last drop-off (+4) lands at minute 19 with the next frame at 45. The greedy planner moves that delivery to minute 6, so the test now serves a fixed replay of `city_plan("evening")` with the preset closures through `page.route`, as the unknown-destination test already does, and keeps both expiry assertions. No runtime code changed. Checked that the served run is `partial` with a deficit of 16, has its last frames at minutes 19 and 45, serializes as strict JSON, and that the file compiles. All 39 standard-library tests passed. Chromium was not run in this commit.

- **Align planner timing with the simulator clock**: Addresses the review of `build_plan` in `backend/providers/planner.py`. Planned finish times now add each road in order from the departure minute, add `rate * quantity` for service and compare with the deadline without a tolerance, as the simulator does. A planned dropoff is therefore counted by the evaluator at the deadline. When the full load would be late, each smaller load is priced again from its own departure after loading, so departure-dependent travel times cannot make a reduced load late. The `Plan` contract is unchanged, and the morning and evening results are the same as before. Added regressions for fractional deadlines (a 10.0000000005-minute road against a 10-minute deadline, and service rounding to 4.300000000000001 against 4.3) and for a departure-dependent road, plus an evening `run_demo` check of preset closures (`partial`, deficit 8). Removed the two assertions that expected `improve_plan` to return the baseline unchanged, which no longer holds once the hill-climbing optimizer from PR 9 lands. Updated the README for the Innopolis landmark names, and updated the planning guide and data contracts on top of `main`. All 39 tests passed, including the course-reference tests. Together with the PR 9 optimizer at `927facf`, all 52 tests passed. Planning stayed valid on 300 random brief-scale cities with fractional road times and deadlines, and planned deliveries matched those counted by the evaluator in every case. The slowest plan took 0.54 s. The hosted build and browser replay were not run.

- **Merge branch 'main' into feature/baseline-planner**: Brought in the course audit, the Innopolis replay and the browser regressions. No conflicts remained because the previous commit had aligned the shared documents with `main`. This entry was recorded in the following commit.

- **Use main's shared documents before merging**: Set the README, this changelog, the planning guide and the data contracts to their `main` versions so the merge could complete without conflicts. The following commit restored this branch's edits on top of `main`. This entry was recorded in the following commit.

- **Integrated the course audit with Innopolis replay**. Kept both sets of changelog entries and updated the UI guide for the reachable evening endpoint. Rebuilt and checked Python and Chrome replay tests.

- **Mapped the replay to Innopolis landmarks**. Added an offline OpenStreetMap backdrop, projected city locations and local names across both preset families and the route sheet. The demo uses synthetic directed links and costs. Checked 24 Python tests, five Chrome regressions and desktop and phone screenshots.

- **Cover dispatch replay regressions in Chromium**. Added browser tests for reduced-motion pause during travel and service, dispatch updates at a junction closure, unknown destination markers, stock badge expiry between frames and repeat closure flashes. Documented how to run them against the local server. The five tests reproduced all five defects on `011b85f` and passed on `5577c29`; all 24 standard-library tests, JavaScript syntax checks and the hosted build passed. No simulator or dashboard code changed in this commit.

- **Corrected incident and pause feedback in replay**. Show grouped closures alongside the selected van’s outcome, skip unknown destination markers, redraw on pause, expire stock badges by replay time and flash only the first closure. Checked the five cases in Chrome with local and packaged transports, rebuilt the site and ran all 24 Python tests.

- **Merge main course audit into hill climbing**. Preserved the course audit, the implemented optimizer walkthrough and both changelog histories. All 37 tests passed after resolving conflicts, and all five dispatch preset metrics matched the published report. The isolated PR #8 preview passed 50 tests with the two obsolete identity assertions removed in that copy, and its route metrics matched the previous preview.

- **Interleave optimizer moves within the evaluation budget**. Candidate generation alternates between trip swaps and relocations across source vans. It skips equivalent relocations involving adjacent equal trips. The 24-trip deadline regression now completes at 46 km within the unchanged 256-evaluation limit. All 37 tests passed.

- **Skip identical trip swaps**. The optimizer skips equivalent swaps before copying a plan or spending an evaluation. A regression with 24 identical trips now relocates work to an idle van and reduces 47 km to 46 km within the deadline. The results report includes the review measurements for the distance and makespan trade-off. All 35 tests passed. An isolated preview with PR #8 passed all 48 tests after removing its two identity-optimizer assertions locally.

- **Document optimizer results and handoff**. Updated the optimization, plan and integration guides to match the implemented Hill Climbing provider. Recorded paired dispatch runs, city route sheets, the production evaluation limit check, and an isolated preview with the greedy planner from PR #8. All 34 tests passed and the hosted bundle built in an isolated snapshot. The external archive and browser playback were not exercised.

- **Repeat hill climbing within an evaluation budget**. The optimizer starts a new round from the best strict improvement and stops when no move improves the score or 256 simulations have been used, including the baseline. A truncated round keeps its best evaluated plan. All 34 tests passed, including repeated improvements, ties, determinism and budget exhaustion. Ten optimizer runs per built-in preset used 1 to 69 evaluations, with median local runtimes below 14 ms per preset.

- **Relocate whole trips between vans**. The optimizer evaluates moving a pickup and its matching dropoff to each trip boundary in another van’s paired route, including idle vans without a route. The shared simulator rejects moves that exceed capacity or pick up unavailable stock. The two-van test reaches 2 km and completes in 1 minute. The city tests retain fixed baseline expectations and independently verify that dispatch replays the improved plan with the same closures. All 31 tests passed.

- **Evaluate and swap trips within one van**. The optimizer uses the shared simulator to choose the best single swap of complete pickup and dropoff pairs. It rejects invalid plans, preserves on-time completion, and compares distance before makespan. For late and partial plans, deadline and final deficits take priority. The baseline stays independent. All 26 unit tests passed, including the 7 km to 3 km fixture. Direct dispatch runs in both modes matched on the five built-in presets.

- **Add first hill climbing regression test**. Added a four-zone fixture that verifies the shared evaluator measures 7 km for the baseline and 3 km for the reordered trips, both within the deadline. The test checks that the optimizer preserves the input plan. All 24 existing tests passed. The new test reaches its expected 7 km versus 3 km failure with the current optimizer stub.

- **Pin the verified benchmark archive digest**: Recorded the SHA-256 of the team copy in the benchmark guide. Recounted all 1,000 scenario JSON files and verified the 128-scooter gap in all 83 hard/daytime cases. No archive contents were added to the repository.

- **Correct the audit’s sources, transfer legs and completion reporting**: Restored the revised Week 14 slide numbers and identified how to find the deck and request the reviewed benchmark ZIP. The archive digest is unverified. Corrected the original audit entry’s bold subject. The planning guide now prices the loaded trip from pickup after loading; the defense brief reports no makespan while demand remains unmet. Checked the directed two-minute transfer and a two-stop partial run (2 km, one scooter short), all 24 unit tests, the hosted build and the audit’s relative Markdown links. No runtime code changed.

- **Merge main A* routing into the evidence audit**: Kept the audit’s allocation and closure examples and both branches’ changelog entries. The course walkthrough now follows the implemented reverse-BFS time bound and the router’s frontier order, including the elapsed-time and distance tie-breaks. All 24 unit tests passed; `npm ci` and `npm run build` succeeded.

## 2026-12-01

- **Align planner documentation and test shared stock**: The data contracts, integration walkthrough and testing guide no longer describe `build_plan` as a fixed fixture. They now point fleet planning checks to `tests/test_planner.py` and note that `tests/test_city_examples.py` replays the hand-written fixtures. Added the planner check requested by the integration guide: two empty vans share one surplus without overdrawing it, and neither JSON route order nor an isolated idle van changes deliveries or metrics. No runtime code or data contract changed. All 37 tests passed with `python3 -m unittest`, including the course-reference tests. The integration walkthrough in `skills/references/integration.md` ran unchanged, and every preset returned valid JSON through `run_demo` under both methods, with and without a manual closure. The hosted build was not run.

- **Add greedy earliest-finish baseline planner**: `build_plan` in `backend/providers/planner.py` now computes the plan instead of returning hand-written transfers. `compute_balances` splits zones into surpluses and deficits; each step prices every (van, surplus zone, deficit zone) pair with the shared `find_path` and the scenario's service time at both ends, then commits the transfer that finishes first, breaking ties by IDs. Loads are capped by remaining surplus, remaining deficit and free capacity; when service time would miss the deadline the planner keeps the largest load that still fits. Unreachable or late candidates are skipped and the plan may be partial. The `Plan` contract is unchanged, so dispatch, the simulator and the optimizer stub consume it as before. The reference scenario yields the same eight-scooter A→C plan. With the preset closures, the morning case completes in 25 minutes over 15 km (fixture: 31 minutes, 14 km) and the evening case ends with a deficit of 8 (fixture: 16); on open roads the evening plan is slower than the fixture (24 versus 19 minutes). `tests/test_city_examples.py` now replays the hand-written fixture directly so its simulator regressions keep their meaning; added `tests/test_planner.py`. Updated README, the planning guide and this entry. Ran 33 tests locally (simulator, providers, city fixture, planner); the three course-reference tests and the hosted build were not run.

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
