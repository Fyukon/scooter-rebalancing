"""Chromium playback regressions. Run separately from the standard-library suite (see README)."""

import unittest
from http.server import ThreadingHTTPServer
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from backend.dispatch import run_demo
from backend.providers.city_examples import city_plan
from backend.providers.routing import find_path
from backend.simulator import simulate
from server import Handler


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.addClassCleanup(server.server_close)
        Thread(target=server.serve_forever, daemon=True).start()
        cls.addClassCleanup(server.shutdown)
        cls.url = f"http://127.0.0.1:{server.server_port}"
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch()
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page(reduced_motion="reduce", locale="en-US")
        self.addCleanup(self.page.close)
        self.page.clock.install(time="2026-01-01T00:00:00Z")
        self.page.clock.pause_at("2026-01-01T00:01:00Z")
        self.page.goto(self.url + "/innopolis.html")
        self.el = self.page.locator
        expect(self.el("#play")).to_be_enabled()
        self.canvas = self.el("#road-map")

    def select(self, preset):
        self.el("#scenario").select_option(preset)
        expect(self.el("#play")).to_be_enabled()

    def seek(self, minute):
        self.el("#timeline").evaluate("(el, minute) => { el.value = minute; el.dispatchEvent(new Event('input')); }", minute)

    def close_road(self, road):
        self.el("#road-select").select_option(road)
        self.el("#close-road").click()
        expect(self.el(f"#road-select option[value={road}]")).to_be_disabled()

    def test_morning_methods_replay_van_one_assignments_and_roads(self):
        expect(self.el("[data-method=improved]")).to_have_attribute("aria-pressed", "true")
        self.select("morning")
        expect(self.el("#route-van")).to_have_text("Van 1")
        for method, quantities, times, roads, km, finish in [
            ("Baseline", [10], ["02:30", "14:00"], "AB BE EF FC", 15, 25),
            ("Improved", [10], ["02:30", "14:00"], "AB BE EF FC", 15, 25),
        ]:
            with self.subTest(method=method):
                button = self.el(f'[data-method="{method.lower()}"]')
                expect(button).to_have_text(method)
                button.click()
                expect(self.el("#play")).to_be_enabled()
                expect(button).to_have_attribute("aria-pressed", "true")
                self.seek(finish)
                stops, legs = self.el("#route-content table").first, self.el("#route-content table").last
                actions = [action for n in quantities for action in (f"Pick up {n}", f"Drop off {n}")]
                expect(stops.locator("tbody td:first-child")).to_have_text(["Campus 5", "Robotics Center"] * len(quantities))
                expect(stops.locator("tbody td:nth-child(2)")).to_have_text(actions)
                expect(stops.locator("tbody td:last-child")).to_have_text(times)
                traveled = legs.locator("tbody td:first-child").all_text_contents()
                self.assertEqual([road.rsplit(" · ", 1)[-1] for road in traveled], roads.split())
                expect(self.el("#distance")).to_have_text(f"{km} km")
                expect(self.el("#makespan")).to_have_text(f"{finish} min")

    def test_replay_does_not_show_the_next_representable_frame_early(self):
        # Close an unused road just before the van arrives at B on Normal.
        self.page.evaluate('''() => loadRun({preset: "normal", events: [
            {id: "near-arrival", minute: 1.9999999999999998, edges: ["BD"]}
        ]})''')
        self.el("#next").click()
        expect(self.el("#map-events")).to_contain_text("Closed")
        self.el("#next").click()
        expect(self.el("#map-events")).to_contain_text("Arrived at University")
        self.el("#previous").click()
        expect(self.el("#map-events")).to_contain_text("Closed")
        self.page.evaluate("seek(3.9999999999999996)")
        expect(self.el("#fleet-delivered")).to_have_text("0")
        expect(self.el("#fleet-onboard")).to_have_text("8")
        expect(self.el("#fleet-shortage")).to_have_text("8")
        expect(self.el("#run-state")).to_have_text("Paused")
        expect(self.el("#next")).to_be_enabled()
        self.el("#next").click()
        expect(self.el("#fleet-delivered")).to_have_text("8")
        expect(self.el("#fleet-onboard")).to_have_text("0")
        expect(self.el("#fleet-shortage")).to_have_text("0")
        expect(self.el("#run-state")).to_have_text("Completed")

    def test_fullscreen_and_captions_follow_the_replay(self):
        self.page.set_viewport_size({"width": 390, "height": 844})
        self.el("[data-method=baseline]").click()
        self.select("morning")
        self.seek(4.5)
        rows = self.el("#map-events li")
        expect(rows.first).to_contain_text("Detour")
        expect(rows).to_have_count(5)
        self.el("#play").click()
        expect(self.el("#play")).to_have_text("Pause")
        self.el("#map-count").click()
        expect(self.el("#play")).to_have_text("Play")
        expect(self.el("#map-count")).to_have_attribute("aria-expanded", "true")
        button = self.el("#full-map")
        button.click()
        expect(button).to_have_attribute("aria-pressed", "true")
        expect(self.el("#map-task")).to_contain_text("10 scooters aboard")
        self.el("[data-van=v2]").click()
        expect(self.el("#map-task")).to_contain_text("Van 2")
        expect(self.el("#map-count")).to_have_attribute("aria-expanded", "true")
        self.seek(4)
        expect(rows.first).to_contain_text("Closed")
        expect(self.el("#map-count")).to_have_attribute("aria-expanded", "false")
        button.click()
        expect(button).to_have_attribute("aria-pressed", "false")
        self.select("detour")
        self.seek(7)
        expect(self.el("#map-events")).to_contain_text("Delivered 8 to Popov Technopark")

    def test_map_balances_and_load_follow_service_completion(self):
        self.el("[data-method=baseline]").click()
        self.select("morning")
        # Capture the text painted on the map, including the cargo and station tags.
        self.canvas.evaluate("""canvas => {
            const ctx = canvas.getContext('2d');
            const paint = ctx.fillText.bind(ctx);
            ctx.fillText = (text, ...args) => {
                canvas.labels.push(text);
                paint(text, ...args);
            };
            canvas.labels = [];
        }""")
        for minute, extra, aboard in [(1, 18, 0), (2.5, 8, 10), (1, 18, 0)]:
            self.canvas.evaluate("canvas => canvas.labels = []")
            self.seek(minute)
            labels = self.canvas.evaluate("canvas => canvas.labels")
            self.assertIn(f"Extra {extra}", labels)
            self.assertIn("Needs 18", labels)
            self.assertIn(str(aboard), labels)
            expect(self.el("#map-task")).to_contain_text(f"{aboard} scooters aboard")
        self.select("unreachable")
        self.seek(2)
        self.assertIn("Van 1 · Blocked", self.canvas.evaluate("canvas => canvas.labels"))
        expect(self.el("#map-task")).to_contain_text("8 scooters aboard")

    def test_mobile_closure_marker_is_unobstructed(self):
        self.page.set_viewport_size({"width": 360, "height": 850})
        self.select("morning")
        self.seek(4.5)
        color = self.canvas.evaluate("""c => {
            const bc = layout.segments.find(s => s.id === "BC");
            const p = bc.marker ?? pointOn(bc, .55);
            const pixel = c.getContext("2d").getImageData(
                p.x * c.width / layout.width, p.y * c.height / layout.height, 1, 1);
            return Array.from(pixel.data);
        }""")
        self.assertEqual(color, [255, 145, 126, 255])

    def test_fullscreen_uses_chart_inset_even_at_constant_canvas_size(self):
        self.canvas.evaluate("c => { c.style.width = '500px'; c.style.height = '500px'; drawMap(); }")
        self.page.evaluate("document.querySelector('.network').requestFullscreen = undefined")
        normal = self.page.evaluate("layout.top")
        self.el("#full-map").click()
        self.assertLess(self.page.evaluate("layout.top"), normal)
        self.el("#full-map").click()
        self.assertEqual(self.page.evaluate("layout.top"), normal)

    def test_road_closure_error_can_be_retried_in_fullscreen(self):
        self.select("normal")
        self.el("#full-map").click()
        self.page.route("**/api/run", lambda r: r.fulfill(status=503, json={"error": "Unavailable"}), times=1)
        self.el("#road-select").select_option("BC")
        self.el("#close-road").click()
        expect(self.el(".network #notice")).to_contain_text("Unavailable")
        self.el(".network #retry").click()
        expect(self.el("#road-select option[value=BC]")).to_be_disabled()
        expect(self.el("#notice")).to_be_hidden()
        expect(self.el("#full-map")).to_have_attribute("aria-pressed", "true")

    def test_pause_between_frames_matches_scrubbing_to_the_stopped_clock(self):
        for preset in ("normal", "morning"):  # Mid-edge and mid-service, respectively.
            with self.subTest(preset=preset):
                self.select(preset)
                self.seek(0.5)
                middle = self.canvas.evaluate("c => c.toDataURL()")
                self.seek(0)
                start = self.canvas.evaluate("c => c.toDataURL()")
                self.assertTrue(start != middle, "The van or service arc must advance at the scrubbed time")
                self.el("#play").dispatch_event("click")
                self.page.clock.fast_forward(700)
                expect(self.el("#clock")).to_have_text("00:30")
                self.assertTrue(self.canvas.evaluate("c => c.toDataURL()") == start, "Reduced motion should step while playing")
                self.el("#play").dispatch_event("click")
                self.assertTrue(self.canvas.evaluate("c => c.toDataURL()") == middle, "Pause must paint the stopped time")

    def test_closures_at_arrival_show_the_detour_then_the_stranded_load(self):
        self.select("normal")
        self.seek(2)
        self.close_road("BC")
        title, detail = self.el("#update-title"), self.el("#update-detail")
        with self.subTest(outcome="detour"):
            self.assertIn("Detour", title.inner_text())
            self.assertIn("University → Sports Complex → Popov Technopark", detail.inner_text())
            self.assertIn("University → Popov Technopark", detail.inner_text())
        self.close_road("BD")
        with self.subTest(outcome="unreachable"):
            self.assertIn("No route", title.inner_text())
            for text in ("8 scooters onboard", "University → Popov Technopark", "University → Sports Complex"):
                self.assertIn(text, detail.inner_text())
        self.el("[data-method=improved]").click()
        expect(self.el("[data-method=improved]")).to_have_attribute("aria-pressed", "true")
        expect(self.el("#fleet-onboard")).to_have_text("8")
        self.el("#compare").click()
        comparison = self.el("#compare-table")
        expect(comparison.get_by_role("columnheader", name="Ours (Improved)")).to_be_visible()
        for label, value in [("Open roads · status", "completed"), ("Replay · status", "partial"),
                             ("Replay · reason", "Van v1 cannot reach zone C from B.")]:
            row = comparison.get_by_role("row").filter(has=self.page.get_by_text(label, exact=True))
            expect(row.get_by_role("cell")).to_have_text([label, value, value])
        expect(comparison.get_by_text("Incomplete", exact=True)).to_have_count(2)

    def test_unknown_first_destination_preserves_the_simulator_diagnosis(self):
        destination_label = [255, 228, 168]
        self.assertTrue(self.map_has_color(destination_label), "A known next stop should have a marker")
        run: dict = run_demo({"preset": "normal"})
        run["plan"]["routes"][0]["stops"][0]["zone_id"] = "missing"
        run["result"] = simulate(run["scenario"], run["plan"], find_path)
        self.page.route("**/api/run", lambda route: route.fulfill(json=run))
        self.select("normal")
        self.assertTrue(self.el("#notice").is_hidden(), self.el("#notice").text_content())
        self.assertIn("unknown zone 'missing'", self.el("#update-detail").inner_text())
        self.assertFalse(self.map_has_color(destination_label), "An unknown destination has no map marker")
        self.seek(10)
        self.assertEqual(self.el("#outcome-hint").inner_text(), run["result"]["reason"])

    def map_has_color(self, rgb):
        return self.canvas.evaluate("""(c, [r, g, b]) => {
            const { data } = c.getContext('2d').getImageData(0, 0, c.width, c.height);
            for (let i = 0; i < data.length; i += 4) {
                if (data[i] === r && data[i + 1] === g && data[i + 2] === b && data[i + 3] === 255) return true;
            }
            return false;
        }""", rgb)

    def test_evening_stock_badge_expires_without_a_new_frame(self):
        # Replay the hand-written evening fixture: its last drop-off (+4) is at minute 19 and the next frame is at 45.
        run: dict = run_demo({"preset": "evening"})
        run["plan"] = city_plan("evening")
        run["result"] = simulate(run["scenario"], run["plan"], find_path, run["events"])
        self.page.route("**/api/run", lambda route: route.fulfill(json=run))
        self.select("evening")
        self.seek(19)
        self.el("#play").dispatch_event("click")
        self.page.clock.fast_forward(1120)
        badge = [185, 237, 183]  # Positive stock badge background.
        self.assertTrue(self.map_has_color(badge), "The +4 delivery badge should still be visible at 19:48")
        self.page.clock.fast_forward(280)
        expect(self.el("#clock")).to_have_text("20:00")
        self.assertFalse(self.map_has_color(badge), "The +4 delivery badge must expire before the next frame at 45:00")

    def test_repeated_closure_does_not_restart_the_incident_ring(self):
        self.page.emulate_media(reduced_motion="no-preference")
        self.select("detour")
        self.close_road("BC")
        incident_ring = [255, 178, 148]
        self.assertTrue(self.map_has_color(incident_ring), "The first closure at 00:00 must flash")
        self.el("#next").click()
        expect(self.el("#clock")).to_have_text("01:00")
        expect(self.el("#road-select option[value=BC]")).to_be_disabled()
        self.assertFalse(self.map_has_color(incident_ring), "BC was already closed at 00:00")

    def test_cached_comparison_pauses_playback_controls(self):
        self.select("normal")
        self.el("#compare").click()
        expect(self.el("#compare-status")).to_contain_text("One transfer")
        close = self.el("#comparison").get_by_role("button", name="Close", exact=True)
        close.click()
        self.el("#play").click()
        expect(self.el("#run-state")).to_have_text("Playing")
        self.el("#compare").click()
        close.click()
        expect(self.el("#play")).to_have_text("Play")
        expect(self.el("#run-state")).to_have_text("Paused")
        stopped = self.el("#clock").inner_text()
        self.page.clock.fast_forward(1400)
        expect(self.el("#clock")).to_have_text(stopped)

    def test_fullscreen_comparison_and_import(self):
        self.el("[data-method=baseline]").click()
        self.select("morning")
        self.el("#full-map").click()
        expect(self.el("#bars")).to_be_visible()
        self.el("#compare").click()
        expect(self.el("#compare-status")).to_contain_text("24 orders")
        expect(self.el("#compare-table").get_by_role("columnheader", name="Ours (Baseline)")).to_be_visible()
        self.el("#comparison summary").last.click()
        self.el("#order").fill("[1,1,1,1]")
        self.el("#import").click()
        expect(self.el("#import-status")).to_contain_text("exactly once")
        self.el("#order").fill("[2,1,3,4]")
        self.el("#import").click()
        self.page.get_by_text("Replay imported", exact=True).click()
        expect(self.el("#road-select")).to_be_disabled()
        self.el("#restore").click()
        expect(self.el("#road-select")).to_be_enabled()
        self.assertAlmostEqual(self.page.evaluate("""() => {
            const { A, C } = layout.points;
            const { A: a, C: c } = view.data.scenario.graph.nodes;
            return (A.x - C.x) / (a.x - c.x) / ((A.y - C.y) / (a.y - c.y));
        }"""), 1)

    def test_hill_climbing_and_baseline_use_separate_replays(self):
        # The old unversioned URL can still be cached without baseline metrics.
        self.page.route("**/benchmarks/index.json", lambda route: route.fulfill(json=[
            {"id": "easy_morning_s11", "metrics": {"team": {}, "stops": {}, "greedy": {}}}
        ]))
        self.page.goto(self.url + "/?case=easy_morning_s11")
        expect(self.el("#method")).to_have_value("team")
        expect(self.el("#totals")).to_have_text("13.40 km · 21.16 min")
        expect(self.el(".reassignment")).to_contain_text("reassigned")
        self.el("[data-run=baseline]").click()
        expect(self.el(".reassignment")).to_have_count(0)
        expect(self.el("#paired")).to_contain_text("15.05")
        expect(self.el("#totals")).to_have_text("19.39 km · 27.83 min")

    def test_map_is_preserved_when_switching_views(self):
        self.page.goto(self.url + "/?case=easy_morning_s11")
        expect(self.el("#run-table button[data-run]")).to_have_count(3)
        self.el("#time").fill("2")
        self.el("#vans button").last.click()
        self.el("#historical-results summary").click()
        self.el("#opponent").select_option("greedy")
        self.el("[data-view=compare]").click()
        expect(self.el("#desk")).to_be_hidden()
        expect(self.el("#report")).to_be_hidden()
        self.el("[data-view=race]").click()
        self.el("#race-time").fill("28")
        self.el("[data-view=map]").click()
        expect(self.el("#duel")).to_be_hidden()
        expect(self.el("#clock")).to_have_text("2.00 min")
        expect(self.el("#vans button").last).to_have_attribute("aria-pressed","true")
        expect(self.el("#opponent")).to_be_visible()
        expect(self.el("#opponent")).to_have_value("greedy")
        expect(self.el("#download")).to_be_enabled()
        expect(self.el("#algorithm-guide")).to_be_visible()

    def test_duel_means_and_shared_clock(self):
        self.page.goto(self.url + "/?view=compare&lang=ru")
        expect(self.el("#stats")).to_contain_text("23,66%")
        self.el("#scope").select_option("hard")
        expect(self.el("#pair-caption")).to_contain_text("330 / 330")
        expect(self.el("#stats")).to_contain_text("25,65%")
        self.el("#scope").select_option("case")
        expect(self.el("#stats")).to_contain_text("15,05")
        self.el("[data-view=race]").click()
        self.el("#race-time").fill("28")
        expect(self.el("#tracks strong").first).to_contain_text("26,78")
        expect(self.el("#tracks strong").last).to_contain_text("17 / 22")
        self.el("#swap").click()
        expect(self.el("#tracks strong").last).to_contain_text("26,78")
        self.el("#side-a").select_option("team")
        expect(self.el("#side-b")).to_have_value("previous")
        self.el("#race-time").fill("23")
        expect(self.el("#tracks strong").first).to_contain_text("21,16")
        self.el("#language").select_option("en")
        expect(self.el("#race-clock")).to_have_text("23.00 min")
        self.el("#race-time").fill("0")
        self.el("#race-play").click()
        self.page.clock.run_for(500)
        self.assertGreater(float(self.el("#race-time").input_value()), 0)

    def test_tied_empty_race(self):
        self.page.goto(self.url + "/?view=race&case=edge_balanced")
        expect(self.el("#race-play")).to_be_disabled()
        expect(self.el("#tracks strong")).to_have_count(2)
        expect(self.el("#tracks .first")).to_have_count(0)

    def test_benchmark_detour_replay_and_routing_modes(self):
        self.page.goto(self.url + "/?case=edge_closure_detour")
        expect(self.el("#totals")).to_have_text("4.90 km · 8.00 min")
        expect(self.el("#aboard")).to_have_text("12")
        self.el("#next").click()
        expect(self.el("#feed")).to_contain_text("Road closed")
        self.el("#incidents .decision").click()
        expect(self.el("#feed")).to_contain_text("Relay reroute at X")
        self.el("#time").fill("8")
        expect(self.el("#missing")).to_have_text("0")
        expect(self.el("#aboard")).to_have_text("0")
        self.el("#time").fill("0")
        expect(self.el("#missing")).to_have_text("12")
        self.el("[data-run=baseline]").click()
        self.el("#incidents .decision").click()
        expect(self.el("#feed")).to_contain_text("Evaluator reroute at X")

    def test_benchmark_cargo_matches_the_panel_at_dropoff(self):
        self.page.goto(self.url + "/?case=edge_closure_detour")
        expect(self.el("#case-id")).to_have_text("edge_closure_detour")
        for minute, load in [(8 - 5e-9, 6), (8, 0)]:
            labels = self.page.evaluate("""minute => {
                const ctx = document.querySelector('#graph').getContext('2d');
                const paint = ctx.fillText, labels = [];
                ctx.fillText = function(text, ...args) {
                    labels.push(text);
                    paint.call(this, text, ...args);
                };
                seek(minute);
                ctx.fillText = paint;
                return labels;
            }""", minute)
            expect(self.el(".fleet-row.selected")).to_contain_text(f"v0 · {load}/10")
            self.assertIn(f"{load}/10", labels)

    def test_benchmark_catalogue_balanced_and_dense_replay(self):
        self.page.goto(self.url + "/?case=edge_balanced")
        expect(self.el("#case-id")).to_have_text("edge_balanced")
        expect(self.el("#play")).to_be_disabled()
        self.el("#inline-group").select_option("hard")
        expect(self.el("#case-id")).to_have_text("hard_morning_s11")
        expect(self.el("#vans button")).to_have_count(5)
        self.el("[data-run=greedy]").click()
        expect(self.el("#totals")).to_have_text("152.80 km · 101.44 min")
        self.el("#time").fill("2.04")
        expect(self.el("#station-inventory")).to_contain_text("s039")
        expect(self.el("#fleet-overview")).to_contain_text("3/10")

    def test_language_switch_keeps_replay_position_and_selection(self):
        self.page.goto(self.url + "/?case=edge_closure_detour&lang=ru")
        expect(self.el("#mission")).to_contain_text("Везёт 6")
        self.el("#time").fill("2")
        self.el("details:has(#station-inventory) summary").click()
        self.el("#station-inventory button").last.click()
        self.el("#language").select_option("en")
        expect(self.el("#feed")).to_contain_text("Relay reroute at X")
        expect(self.el("#clock")).to_have_text("2.00 min")
        self.el("#language").select_option("ru")
        expect(self.el("#station-inventory [aria-pressed=true]")).to_contain_text("d")
        expect(self.el("#clock")).to_have_text("2,00 мин")
        self.page.get_by_role("link", name="Иннополис", exact=True).first.click()
        expect(self.el("#language")).to_have_value("ru")
        expect(self.el("#play")).to_be_enabled()
        self.select("detour")
        self.seek(2)
        self.el("#language").select_option("en")
        expect(self.el("#scenario")).to_have_value("detour")
        expect(self.el("#clock")).to_have_text("02:00")

    def test_benchmark_van_moves_continuously_through_junctions(self):
        self.page.set_viewport_size({"width": 390, "height": 840})
        self.page.goto(self.url + "/?case=edge_closure_detour")
        expect(self.el("#case-id")).to_have_text("edge_closure_detour")
        # The last translated symbol is the selected van, drawn above all other vans.
        largest_step = self.page.evaluate("""() => {
            const ctx = document.querySelector('#graph').getContext('2d');
            const translate = ctx.translate;
            let previous, point, largest = 0;
            ctx.translate = function(x, y) {
                point = {x, y};
                translate.call(this, x, y);
            };
            for (let frame = 0; frame <= 400; frame++) {
                seek(frame / 50);
                if (previous) largest = Math.max(largest, Math.hypot(point.x - previous.x, point.y - previous.y));
                previous = point;
            }
            ctx.translate = translate;
            return largest;
        }""")
        self.assertGreater(largest_step, 0)
        self.assertLess(largest_step, 4)

    def test_unknown_benchmark_id_still_shows_suite_results(self):
        self.page.goto(self.url + "/?case=unknown")
        expect(self.el("#message")).to_contain_text("Scenario unavailable")
        self.el("[data-view=compare]").click()
        expect(self.el("#pair-caption")).to_contain_text("1000 / 1000")
        expect(self.el("#download")).to_be_hidden()

    def test_shared_station_balances_do_not_cancel(self):
        self.select("normal")
        results = self.canvas.evaluate("""canvas => {
            const ctx = canvas.getContext('2d');
            const draw = ctx.fillText.bind(ctx);
            let labels;
            ctx.fillText = (text, ...args) => { labels.push(text); draw(text, ...args); };
            const scenario = view.data.scenario;
            scenario.zones.other = {node_id: 'C', target: 10, stock: 18};
            currentFrame().stocks.other = 18;
            const inspect = () => {
                labels = [];
                drawMap();
                return labels.filter(s => s.startsWith('C ·') || s.startsWith('other ·'));
            };
            const first = inspect();
            scenario.zones = Object.fromEntries(Object.entries(scenario.zones).reverse());
            return [first, inspect()];
        }""")
        self.assertEqual(results, [["C · Needs 8", "other · Extra 8"]] * 2)
