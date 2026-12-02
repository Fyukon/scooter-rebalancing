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
        self.page = self.browser.new_page(reduced_motion="reduce")
        self.addCleanup(self.page.close)
        self.page.clock.install(time="2026-01-01T00:00:00Z")
        self.page.clock.pause_at("2026-01-01T00:01:00Z")
        self.page.goto(self.url)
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

    def test_zoom_and_captions_follow_the_replay(self):
        self.page.set_viewport_size({"width": 390, "height": 844})
        self.select("morning")
        self.seek(4.5)
        rows = self.el("#map-events li")
        expect(rows.first).to_contain_text("Detour")
        expect(rows).to_have_count(5)
        self.el("#map-count").click()
        expect(self.el("#map-count")).to_have_attribute("aria-expanded", "true")
        self.el("#map-zoom").select_option("2")
        self.assertGreater(self.el("#map-window").evaluate("el => el.scrollLeft"), 0)
        self.seek(4)
        expect(rows.first).to_contain_text("Closed")
        expect(self.el("#map-count")).to_have_attribute("aria-expanded", "false")
        self.select("detour")
        expect(self.el("#map-zoom")).to_have_value("1")
        self.seek(7)
        expect(self.el("#map-events")).to_contain_text("Delivered 8 to Popov Technopark")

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
