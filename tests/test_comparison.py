import unittest

from backend.dispatch import run_demo


class ComparisonTests(unittest.TestCase):
    def test_search_is_blind_to_incidents(self):
        request = dict(preset="morning", compare=True)
        base = run_demo(request)
        request["events"] = [dict(id="extra", minute=0, edges=["AB"])]
        changed = run_demo(request)
        self.assertEqual(base["reference"]["trials"], 24)
        self.assertEqual(base["reference"]["order"], changed["reference"]["order"])
        self.assertEqual(base["reference"]["forecast"], changed["reference"]["forecast"])
        self.assertNotEqual(base["reference"]["result"], changed["reference"]["result"])
        self.assertEqual(changed["ours"]["result"], run_demo(dict(request, compare=False))["result"])

    def test_reference_and_import_use_same_evaluator(self):
        request = dict(preset="evening", compare=True)
        ref = run_demo(request)["reference"]
        self.assertEqual(ref["trials"], 720)
        self.assertEqual(ref["forecast"]["makespan_min"], 20)
        model = run_demo(dict(request, order=ref["order"]))["imported"]
        self.assertIsNone(model["planning_ms"])
        self.assertEqual(model["result"], ref["result"])
        for order in [[True, 2, 3, 4, 5, 6], [1] * 6, []]:
            with self.assertRaises(ValueError):
                run_demo(dict(request, order=order))
