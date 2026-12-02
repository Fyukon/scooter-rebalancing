from contextlib import redirect_stdout
from gzip import decompress
from hashlib import sha256
from http.server import ThreadingHTTPServer
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.request import urlopen
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from server import Handler
from scripts import export_benchmark_v2 as export
from tests.test_benchmark_v2 import _case


_EVALUATOR = b"""
def validate_case(case):
    pass

def parse_routes(solution, trucks, stations):
    pass

def evaluate(case, solution):
    count = sum(len(route["stops"]) for route in solution["routes"])
    return {
        "complete": False, "unmet_target": 6, "distance_km": count, "makespan_minutes": 2,
        "submitted_routes": solution["routes"],
    }
"""

_MANIFEST = "manifest.json"
_CASE = "cases/test_replay.json"
_GREEDY = "results/solutions/test_replay.greedy.json"


class BenchmarkExportTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root / "output"
        case = _case([("A", "B", 2), ("B", "D", 2)], [(1, ["BD"])])
        case["difficulty"] = "edge"
        case_data = json.dumps(case).encode()
        manifest = {"version": 2, "total_cases": 1, "cases": [{
            "id": case["id"], "period": case["period"], "difficulty": case["difficulty"],
            "file": _CASE, "sha256": sha256(case_data).hexdigest(),
        }]}
        self.members = {
            _MANIFEST: json.dumps(manifest).encode(),
            "benchmark.py": _EVALUATOR,
            _CASE: case_data,
            _GREEDY: b'{"routes":[]}',
        }
        self.original = self._archive("benchmarks_v2")

    def _archive(self, prefix, changed=None):
        path = self.root / (prefix + ".zip")
        with ZipFile(path, "w") as archive:
            for name, data in self.members.items():
                archive.writestr(prefix + "/" + name, data if name != changed else data + b"\n")
        return path

    def _export(self, archive):
        pins = {
            "MANIFEST_SHA256": sha256(self.members[_MANIFEST]).hexdigest(),
            "EVALUATOR_SHA256": sha256(_EVALUATOR).hexdigest(),
            "GREEDY_SOLUTIONS_SHA256": sha256(sha256(self.members[_GREEDY]).digest()).hexdigest(),
        }
        args = ["export", str(archive), "--output", str(self.output)]
        with patch.multiple(export, **pins), patch("sys.argv", args), redirect_stdout(StringIO()):
            export.main()

    def _row(self):
        row, = json.loads((self.output / "index.json").read_bytes())
        return row

    def _record(self, row):
        return json.loads(decompress((self.output / row["shard"]).read_bytes()))[row["id"]]

    def test_overflow_in_initial_forecast_keeps_independent_stop_scores(self):
        case = json.loads(self.members[_CASE])
        for edge in case["edges"]:
            edge["distance_km"] = 1e308
        self.members[_CASE] = json.dumps(case).encode()
        manifest = json.loads(self.members[_MANIFEST])
        manifest["cases"][0]["sha256"] = sha256(self.members[_CASE]).hexdigest()
        self.members[_MANIFEST] = json.dumps(manifest).encode()
        self._export(self._archive("overflow"))
        scores = self._row()["metrics"]
        self.assertIn("Fleet distance exceeds", scores["team"]["error"])
        self.assertEqual(scores["stops"], scores["baseline"])
        self.assertEqual(scores["stops"]["distance_km"], 2)

    def test_explicit_replay_error_still_submits_the_original_stops(self):
        self._export(self.original)
        row = self._row()
        record = self._record(row)
        self.assertIn("could not reach every planned stop", row["metrics"]["team"]["error"])
        self.assertIsNone(record["solution"])
        self.assertEqual(row["metrics"]["stops"], {
            "complete": False, "unmet_target": 6, "distance_km": 2, "makespan_minutes": 2,
        })
        self.assertEqual(record["stops"]["submitted_routes"], [{"truck_id": "v0", "stops": [
            {"station_id": "supply", "pickup": 6}, {"station_id": "demand", "drop": 6},
        ]}])

    def test_running_server_serves_a_newly_published_shard(self):
        self.output = self.root / "benchmarks"
        with patch("server.STATIC", self.root), ThreadingHTTPServer(("127.0.0.1", 0), Handler) as http:
            Thread(target=http.serve_forever, daemon=True).start()
            try:
                self._export(self.original)
                name = self._row()["shard"]
                with urlopen(f"http://127.0.0.1:{http.server_port}/benchmarks/{name}", timeout=5) as response:
                    self.assertEqual(response.read(), (self.output / name).read_bytes())
            finally:
                http.shutdown()

    def test_interrupted_publication_preserves_previous_index_and_shard(self):
        empty = {"routes": []}
        with patch("backend.benchmark_v2.solve", return_value=(empty, empty, [])):
            self._export(self.original)
        old_row = self._row()
        old_record = self._record(old_row)
        replace = Path.replace

        def interrupted(path, target):
            if path.name == "index.json":
                raise InterruptedError("simulated failure before index replacement")
            return replace(path, target)

        with patch.object(Path, "replace", interrupted), self.assertRaises(InterruptedError):
            self._export(self.original)
        self.assertEqual(self._row(), old_row)
        self.assertEqual(self._record(old_row), old_record)

        self._export(self.original)
        new_row = self._row()
        self.assertNotEqual(new_row["shard"], old_row["shard"])
        self.assertNotEqual(new_row["metrics"], old_row["metrics"])
        self.assertEqual(self._record(old_row), old_record)

    def test_accepts_the_same_contents_under_both_archive_prefixes(self):
        self._export(self.original)
        original = self._row()
        self._export(self._archive("benchmarks_v2 2"))
        self.assertEqual(self._row(), original)

    def test_reuses_an_unchanged_legacy_shard(self):
        self._export(self.original)
        row = self._row()
        legacy = self.output / "edge-01.bin"
        (self.output / row["shard"]).replace(legacy)
        row["shard"] = legacy.name
        (self.output / "index.json").write_text(json.dumps([row]))
        original = legacy.read_bytes()

        self._export(self.original)
        self.assertEqual(self._row(), row)
        self.assertEqual(legacy.read_bytes(), original)
        self.assertEqual(list(self.output.glob("*.bin")), [legacy])

    def test_rejects_repacked_altered_inputs_before_publication(self):
        labels = {
            _MANIFEST: _MANIFEST,
            "benchmark.py": "benchmark.py",
            _CASE: _CASE,
            _GREEDY: "Archived greedy solution set",
        }
        for member, label in labels.items():
            with self.subTest(member=member):
                with self.assertRaisesRegex(ValueError, "SHA-256") as error:
                    self._export(self._archive("benchmarks_v2 2", changed=member))
                self.assertIn(label, str(error.exception))
                self.assertFalse(self.output.exists())
