import importlib.util
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch


class CourseReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = (Path(__file__).resolve().parents[1] / "reference" / "course_algorithms"
                / "07_bfs_and_benchmark_harness_hw1.py")
        spec = importlib.util.spec_from_file_location("course_bfs", path)
        bfs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bfs)
        cls.bfs = bfs

    def test_exact_distance_uses_each_calls_normal_and_active_blocked_cells(self):
        bfs = self.bfs
        checkpoints = (1, 0), (2, 0), (3, 0)
        self.assertEqual(bfs.exact_distance(set(), set(), *checkpoints), 3)
        self.assertEqual(bfs.exact_distance({(3, 0)}, set(), *checkpoints), 3)
        self.assertEqual(bfs.exact_distance(set(), {(3, 0)}, *checkpoints), 5)
        self.assertEqual(bfs.exact_distance({(3, 0)}, {(3, 0)}, *checkpoints), -1)

    def test_benchmark_rejects_correct_length_before_gate_arrival(self):
        bfs = self.bfs
        checkpoints = (1, 0), (2, 0), (3, 0)

        def stop_one_move_early():
            print("m 1 0", flush=True)
            print("m 2 0", flush=True)
            sys.stdin.replies.clear()
            print("e 3", flush=True)
            return 3

        with tempfile.TemporaryDirectory() as output, patch.object(bfs, "ROOT", Path(output)):
            with patch.object(bfs, "make_maps", return_value=[(*checkpoints, {})]):
                with patch.object(bfs.solution, "run", stop_one_move_early), redirect_stdout(io.StringIO()):
                    with self.assertRaisesRegex(AssertionError, "did not reach the gate"):
                        bfs.main()
            self.assertFalse((Path(output) / "report_data" / "raw_results.csv").exists())

    def test_benchmark_counts_correct_unsolvable_answers_as_verified(self):
        bfs = self.bfs
        blocked_start = (4, 0), (0, 4), (4, 4), {(2, 1): "D", (1, 2): "D"}
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as folder, patch.object(bfs, "ROOT", Path(folder)):
            with patch.object(bfs, "make_maps", return_value=[blocked_start]), redirect_stdout(output):
                bfs.main()

        summary = output.getvalue().splitlines()
        for variant in (1, 2):
            self.assertIn(f"{variant} {{'solved': 0, 'unsolvable': 1}}", summary[variant])
            self.assertIn("verified_answers 1", summary[variant])
            self.assertNotIn("failures", summary[variant])
