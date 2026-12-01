import importlib.util
import unittest
from pathlib import Path


class CourseReferenceTests(unittest.TestCase):
    def test_exact_distance_uses_each_calls_normal_and_active_blocked_cells(self):
        path = (Path(__file__).resolve().parents[1] / "reference" / "course_algorithms"
                / "07_bfs_and_benchmark_harness_hw1.py")
        spec = importlib.util.spec_from_file_location("course_bfs", path)
        bfs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bfs)

        checkpoints = (1, 0), (2, 0), (3, 0)
        self.assertEqual(bfs.exact_distance(set(), set(), *checkpoints), 3)
        self.assertEqual(bfs.exact_distance({(3, 0)}, set(), *checkpoints), 3)
        self.assertEqual(bfs.exact_distance(set(), {(3, 0)}, *checkpoints), 5)
        self.assertEqual(bfs.exact_distance({(3, 0)}, {(3, 0)}, *checkpoints), -1)
