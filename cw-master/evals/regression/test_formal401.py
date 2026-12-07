"""A clean scan is not a coursework review."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

SCRIPTS = next(p / "scripts" for p in Path(__file__).resolve().parents
               if (p / "scripts/readiness.py").is_file())
sys.path.insert(0, str(SCRIPTS))
from readiness import scan_batch, summarize


class FormalReview(unittest.TestCase):
    def setUp(self):
        versions = {"mean": "a" * 64, "files": "b" * 64}
        ids = list(versions)
        batch = scan_batch("c" * 32, versions, ids)
        gate = dict(versions=versions, rerun=ids, batch=batch)
        rows = {k: dict(state="met", depth="verified", basis=k + " checked",
                        version=v, batch=batch) for k, v in versions.items()}
        review = dict(basis=dict(source="brief", locator="p2", complete=True),
                      areas=dict(mean="content", files="delivery"))
        self.data = dict(gate=gate, complete=True, required=ids.copy(),
                         checks=rows, review=review)

    def test_complete(self):
        self.assertEqual(summarize(self.data)["decision"], "ready")

    def test_unattributed(self):
        self.data["review"]["basis"]["source"] = "directory"
        self.assertEqual(summarize(self.data)["decision"], "incomplete")

    def test_incomplete_list(self):
        self.data["review"]["basis"]["complete"] = False
        self.assertIn("incomplete_requirement_list", summarize(self.data)["scope_issues"])

    def test_only_tools(self):
        self.data["review"]["areas"]["mean"] = "support"
        self.assertIn("missing_content_review", summarize(self.data)["scope_issues"])

    def test_content_only(self):
        self.data["review"]["areas"]["files"] = "content"
        self.assertIn("missing_delivery_review", summarize(self.data)["scope_issues"])

    def test_omitted_check(self):
        gate = self.data["gate"]
        gate["versions"]["video"] = "d" * 64
        gate["batch"] = scan_batch("c" * 32, gate["versions"], gate["rerun"])
        for row in self.data["checks"].values():
            row["batch"] = gate["batch"]
        result = summarize(self.data)
        self.assertEqual(result["decision"], "incomplete")
        self.assertEqual(result["scope_issues"], ["scope_mismatch"])

    def test_missing_scan(self):
        del self.data["gate"]
        self.assertEqual(summarize(self.data)["decision"], "incomplete")

    def test_confirmed_problem_survives(self):
        self.data["checks"]["mean"].update(state="conflict", cause="arithmetic")
        del self.data["review"]["basis"]
        out = summarize(self.data)
        self.assertEqual(out["decision"], "revise")
        self.assertTrue(out["incomplete"])

    def test_cli_requires_scope(self):
        del self.data["review"]
        p = subprocess.run([sys.executable, "-B", SCRIPTS / "readiness.py", "--formal"],
                           input=json.dumps(self.data).encode(), capture_output=True)
        self.assertEqual(p.returncode, 1, p.stderr)
        self.assertEqual(json.loads(p.stdout)["decision"], "incomplete")


if __name__ == "__main__":
    unittest.main()
