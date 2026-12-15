"""Synthetic decisions only. No simulation or communication."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from precision import evaluate, unique, ROUTES


class PrecisionTests(unittest.TestCase):
    def setUp(self):
        self.example = ROOT / "references/precision.example.json"
        self.data = json.loads(self.example.read_bytes())

    def test_scope_and_cost(self):
        result = evaluate(self.data)
        self.assertEqual(result["recommendation"], "screen")
        self.assertEqual([r["total"] for r in result["options"]], [16, 24, 58])
        self.assertIn("refine", result["options"][0]["reasons"])
        self.assertIn("unresolved_ranking", result["options"][0]["reasons"])
        self.data["options"][1]["overhead"] = 50
        self.assertEqual(evaluate(self.data)["recommendation"], "dense")

    def test_missing_or_unsafe(self):
        row = self.data["options"][1]
        for field, value, reason in [
            ("comparable", False, "comparable_failed"), ("branch_stable", False, "branch_stable_failed"),
            ("validated", None, "validated_unknown"), ("gap", 4, "unresolved_ranking"),
            ("gap", None, "unresolved_ranking"), ("level", "P0", "below_minimum"),
            ("cost_per_case", None, "unknown_cost"), ("error_bound", None, "calibration_needed"),
            ("evidence", "", "missing_evidence")]:
            with self.subTest(field=field):
                result = evaluate(dict(self.data, options=[dict(row, **{field: value})]))
                self.assertIsNone(result["recommendation"])
                self.assertIn(reason, result["options"][0]["reasons"])
                self.assertFalse(result["execution_authorized"] or result["scientific_acceptance"])

    def test_budget_and_level(self):
        for fields in [dict(tolerance=None), dict(budget=23), dict(minimum="P4")]:
            self.assertEqual(evaluate(dict(self.data, **fields))["status"], "hold_for_review")
        self.assertEqual(evaluate(dict(self.data, minimum="P3"))["recommendation"], "dense")

    def test_invalid(self):
        for key, value in [("metric_unit","eV"), ("cost_unit","seconds"), ("cost_per_case",-1),
                           ("cases",True), ("level","strict"), ("overhead",float("inf")),
                           ("gap",float("nan")), ("validated",1), ("execution_authorized",True)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                evaluate(dict(self.data, options=[dict(self.data["options"][0], **{key:value})]))
        with self.assertRaises(ValueError):
            evaluate(dict(self.data, options=self.data["options"] * 2))
        with self.assertRaises(ValueError):
            json.loads('{"budget": 8, "budget": 9}', object_pairs_hook=unique)

    def test_cli(self):
        cmd = [sys.executable, "-B", ROOT/"scripts/materials.py"]
        for route in list(ROUTES) + ["progress", "inputs"]:
            p = json.loads(subprocess.check_output(cmd + ["plan", "--route", route]))
            self.assertEqual("precision_review" in p, route in ROUTES)
            self.assertFalse(p["execution_authorized"])
        args = ["--precision", self.example]
        for invalid in [["catalog"], ["plan","--route","progress"], ["plan","--route","dynamics"]]:
            self.assertNotEqual(subprocess.run(cmd + invalid + args, capture_output=True).returncode, 0)
        p = json.loads(subprocess.check_output(cmd + ["plan","--route","electronic"] + args))
        self.assertEqual(p["precision"]["recommendation"], "screen")
        self.assertFalse(p["precision"]["execution_authorized"])
