import copy
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

from main import analyze

ROOT = pathlib.Path(__file__).parent
DEMO = json.loads((ROOT / "demo.json").read_text())


class Tests(unittest.TestCase):
    def sample(self):
        a = copy.deepcopy(DEMO)
        a["snapshots"] = a["snapshots"][:2]
        return a

    def test_demo(self):
        out = analyze(DEMO)
        self.assertEqual(out["status"], "HOLD")
        self.assertEqual(out["complete_snapshots"], 2)
        self.assertEqual(out["sampled_peak_pss_kib"], 150 * 1024)
        self.assertEqual(out["sum_independent_process_maxima_kib"], 205 * 1024)
        self.assertEqual(out["snapshots"][2]["missing"], ["worker-b@1"])
        self.assertIsNone(out["snapshots"][2]["total_pss_kib"])

    def test_within_budget(self):
        self.assertEqual(analyze(self.sample())["status"], "SAMPLED_WITHIN_BUDGET")

    def test_boundary(self):
        a = self.sample()
        a["budget_kib"] = 150 * 1024
        self.assertEqual(analyze(a)["status"], "SAMPLED_WITHIN_BUDGET")
        a["budget_kib"] -= 1
        self.assertEqual(analyze(a)["status"], "OVER_BUDGET")

    def test_incomplete_with_peak_over_budget(self):
        a = copy.deepcopy(DEMO)
        a["budget_kib"] = 0
        out = analyze(a)
        self.assertEqual(out["status"], "HOLD")
        self.assertTrue(out["sampled_budget_exceeded"])

    def test_no_complete(self):
        a = copy.deepcopy(DEMO)
        a["snapshots"] = a["snapshots"][2:]
        out = analyze(a)
        self.assertIsNone(out["sampled_peak_pss_kib"])
        self.assertIsNone(out["sampled_budget_exceeded"])
        self.assertIsNone(out["sum_independent_process_maxima_kib"])

    def test_empty_roster(self):
        a = {"budget_kib": 0, "snapshots": [{"tick": 0, "expected_processes": [], "samples": []}]}
        self.assertEqual(analyze(a)["sampled_peak_pss_kib"], 0)
        self.assertEqual(analyze(a)["status"], "SAMPLED_WITHIN_BUDGET")

    def test_unexpected_process(self):
        a = self.sample()
        a["snapshots"][0]["samples"].append({"process_id": "unknown", "pss_kib": 0})
        self.assertEqual(analyze(a)["snapshots"][0]["unexpected"], ["unknown"])
        self.assertEqual(analyze(a)["status"], "HOLD")

    def test_duplicate_and_conflicting(self):
        a = self.sample()
        sample = a["snapshots"][0]["samples"][0]
        a["snapshots"][0]["samples"].append(dict(sample))
        self.assertEqual(analyze(a)["snapshots"][0]["duplicate_observations"], 1)
        a["snapshots"][0]["samples"].append(dict(sample, pss_kib=0))
        with self.assertRaises(ValueError):
            analyze(a)

    def test_invalid_value(self):
        for val in (True, -1, 2.5, "123"):
            a = self.sample()
            a["snapshots"][0]["samples"][0]["pss_kib"] = val
            with self.assertRaises(ValueError):
                analyze(a)

    def test_duplicate_tick_and_roster(self):
        a = self.sample()
        a["snapshots"][1]["tick"] = 1
        with self.assertRaises(ValueError):
            analyze(a)
        a = self.sample()
        a["snapshots"][0]["expected_processes"].append("daemon@1")
        with self.assertRaises(ValueError):
            analyze(a)

    def cli(self, raw):
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "input.json"
            p.write_text(raw)
            return subprocess.run([sys.executable, str(ROOT / "main.py"), str(p)], capture_output=True, text=True)

    def test_cli_valid(self):
        self.assertEqual(self.cli(json.dumps(self.sample())).returncode, 0)
        out = self.cli(json.dumps(DEMO))
        self.assertEqual(out.returncode, 1)
        self.assertEqual(json.loads(out.stdout)["status"], "HOLD")

    def test_cli_invalid(self):
        for raw in ("{", '{"foo":1,"foo":2}', "[" * 2500 + "]" * 2500):
            out = self.cli(raw)
            self.assertEqual(out.returncode, 2)
            self.assertEqual(out.stdout, "")
            self.assertNotIn("Traceback", out.stderr)


if __name__ == "__main__":
    unittest.main()
