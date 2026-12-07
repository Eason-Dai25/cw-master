import json
from pathlib import Path
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent
SCRIPT = (HERE.parents[1] if HERE.name == "regression" else HERE.parent) / "scripts" / "readiness.py"


def row(state="met", level="verified", cause=None):
    rec = dict(state=state, depth=level, basis="p. 3")
    if cause is not None:
        rec["cause"] = cause
    return rec


class Readiness(unittest.TestCase):
    def check(self, checks, code=1, required=None, complete=True):
        data = dict(complete=complete, required=list(checks) if required is None else required, checks=checks)
        p = subprocess.run([sys.executable, "-B", SCRIPT], input=json.dumps(data).encode(),
                           capture_output=True, timeout=10)
        self.assertEqual(p.returncode, code, p.stderr)
        if code != 2:
            return json.loads(p.stdout)

    def test_all_verified(self):
        self.assertEqual(self.check({"q": row()}, 0)["decision"], "ready")

    def test_no_vacuous_pass(self):
        self.assertTrue(self.check({})["incomplete"])
        self.assertTrue(self.check({"q": row()}, complete=False)["incomplete"])
        self.assertEqual(self.check({"q": row()}, required=["q", "r"])["states"]["unknown"], 1)

    def test_summary_separates_roots_and_criteria(self):
        checks = {str(i): row() if i < 4 else row("unknown", "read", "image") for i in range(7)}
        r = self.check(checks)
        self.assertEqual(r["states"], {"met": 4, "unknown": 3})
        self.assertEqual((r["known_causes"], len(r["pending"][0]["items"])), (1, 3))

    def test_confirmed_and_pending_together(self):
        r = self.check({"a": row("conflict", "verified", "mae"), "b": row("unknown", "none", "mae")})
        self.assertEqual((r["decision"], r["incomplete"], r["known_causes"]), ("revise", True, 1))
        self.assertEqual(r["fix"][0]["items"], ["a"])
        self.assertEqual(r["pending"][0]["items"], ["b"])

    def test_review_is_not_proof(self):
        for state in ("missing", "met"):
            self.assertEqual(self.check({"x": row(state, "read", "scan")})["decision"], "incomplete")

    def test_invalid_data(self):
        self.check({"x": row()}, 2, ["x", "x"])
        self.check({"x": row()}, 2, ["y"])
        self.check({"x": row("unknown")}, 2)
        self.check({"x": row()}, 2, complete="true")
        self.check({"x": dict(row(), basis="  ")}, 2)
        self.check({"x": row("ok")}, 2)

    def test_reject_duplicate_check(self):
        p = subprocess.run([sys.executable, "-B", SCRIPT], input=b'{"complete":false,"complete":true,'
                           b'"required":["x"],"checks":{"x":{"state":"met","depth":"verified","basis":"p1"}}}',
                           capture_output=True, timeout=10)
        self.assertEqual(p.returncode, 2)
