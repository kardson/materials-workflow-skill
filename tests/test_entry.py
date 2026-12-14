import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

def run(*args):
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, HOME=home, USERPROFILE=home, PYTHONUTF8="1")
        data = subprocess.check_output([sys.executable, "-B", ROOT / "scripts/materials.py", *args],
                                       cwd=home, env=env)
        return json.loads(data)

class EntryTests(unittest.TestCase):
    def test_search(self):
        simple = run("resources", "--need", "paper-basic")
        self.assertFalse(simple["skills"] or simple["profiles"])
        for name, provider in {"discover":"scansci-pdf", "search":"sciverse", "triage":"scansci-sort",
                               "access":"scansci-pdf", "batch":"scansci-pdf", "read":"mineru"}.items():
            item = run("resources", "--need", "paper-" + name)
            self.assertEqual(set(item["skills"]), {provider})
            if name == "discover":
                self.assertIn("paper-basic", item["methods"])

    def test_routes(self):
        routes = run("catalog")["routes"]
        self.assertTrue({"compare", "review", "electronic", "dynamics"} <= set(routes))
        for route in routes:
            plan = run("plan", "--route", route)
            self.assertFalse(plan["execution_authorized"])
            if route in ("compare", "review"):
                self.assertEqual(plan["link"], "unavailable")
