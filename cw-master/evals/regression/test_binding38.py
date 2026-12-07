"""Synthetic final-check evidence and rubric-context regression cases."""
import json
from pathlib import Path
import subprocess
import sys
import unittest


SCRIPTS = next(p / "scripts" for p in Path(__file__).resolve().parents
               if (p / "scripts" / "readiness.py").is_file())
sys.path.insert(0, str(SCRIPTS))
from plan_recheck import schedule


A, B = "a" * 64, "b" * 64


def record(**options):
    return dict(dict(state="met", depth="verified", basis="Table 1"), **options)


def grade(score=9, **changes):
    context = dict(dict(rules=A, scope=A, version=A), **changes)
    return dict(context=context, rubric=dict(name="Report", max=10, score=score))


class Binding(unittest.TestCase):
    def cli(self, tool, args, inputs, code):
        raw = "\n".join(x if isinstance(x, str) else json.dumps(x) for x in inputs)
        p = subprocess.run([sys.executable, "-B", SCRIPTS / tool, *args],
                           input=raw.encode(), capture_output=True, timeout=10)
        self.assertEqual(p.returncode, code, (p.stdout, p.stderr))
        return json.loads(p.stdout) if p.stdout else {}

    def audit(self, data, code, *args):
        return self.cli("readiness.py", args, [data], code)

    def compare(self, left, right, code, *args):
        return self.cli("compare_scores.py", ["-", *args], [left, right], code)

    def test_final_check_requires_both_fingerprints(self):
        data = dict(complete=True, required=["x"], checks={"x": record()})
        self.assertEqual(self.audit(data, 1, "--bound")["decision"], "incomplete")
        data["versions"] = {"x": A}
        self.assertEqual(self.audit(data, 1)["binding_issues"]["x"], "missing_evidence_version")
        data["checks"]["x"]["version"] = A.upper()
        self.assertEqual(self.audit(data, 0, "--bound")["decision"], "ready")
        del data["versions"]
        self.assertEqual(self.audit(data, 1)["binding_issues"]["x"], "missing_current_version")

    def test_changed_upstream_invalidates_only_dependent_evidence(self):
        checks = dict(code=dict(files=["main.py"], test="run"),
                      report=dict(files=["report.pdf"], needs=["code"], test="results"),
                      guide=dict(files=["guide.txt"], test="format"))
        plan = dict(task="CW", rules="brief", environment="runtime", checks=checks)
        files = {row["files"][0]: dict(size=1, sha256=A) for row in checks.values()}
        old = schedule(files, plan)["versions"]
        files["main.py"]["sha256"] = B
        versions = schedule(files, plan)["versions"]
        data = dict(complete=True, required=list(checks), versions=versions,
                    checks={k: record(version=v) for k, v in old.items()})
        out = self.audit(data, 1, "--bound")
        self.assertEqual(out["states"], {"met": 1, "unknown": 2})
        self.assertEqual(out["binding_issues"], dict(code="stale_evidence", report="stale_evidence"))
        self.assertEqual(out["depths"], {"verified": 1, "none": 2})
        plan["rules"] = "new brief"
        data["versions"] = schedule(files, plan)["versions"]
        self.assertEqual(self.audit(data, 1)["states"], {"unknown": 3})

    def test_stale_defect_and_fresh_blocker(self):
        stale = record(state="missing", cause="old", version=A)
        fresh = record(state="conflict", cause="new", version=B)
        data = dict(complete=True, required=["a", "b"], checks={"a": stale, "b": fresh},
                    versions=dict(a=B, b=B))
        result = self.audit(data, 1)
        self.assertEqual(result["decision"], "revise")
        self.assertEqual(result["fix"], [dict(cause="new", items=["b"])])
        self.assertTrue(result["incomplete"])

    def test_invalid_fingerprints_never_pass(self):
        data = dict(complete=True, required=["x"], checks={"x": record(version=A)})
        for versions in ({"x": "old"}, {"y": A}, {"x": None}, []):
            self.audit(dict(data, versions=versions), 2)
        data["checks"]["x"]["version"] = "x" * 64
        self.audit(dict(data, versions={"x": A}), 2)
        self.compare(grade(), grade(scope="scope"), 2)
        self.compare(grade(), dict(grade(), context={}), 2)

    def test_rule_and_scope_drift_block_deltas(self):
        for key in ("rules", "scope"):
            out = self.compare(grade(), grade(10, **{key: B}), 1)
            self.assertEqual(out["status"], "incompatible")
            self.assertEqual(out["differences"], [dict(path=[], changed=[key])])
            self.assertIsNone(out["delta"])
            self.assertEqual(out["rows"], [])

    def test_distinct_versions_valid_only_for_revision_comparison(self):
        updated = grade(10, version=B)
        self.assertEqual(self.compare(grade(), updated, 0, "--bound")["delta"], "1")
        out = self.compare(grade(), updated, 1, "--bound", "--raters")
        self.assertEqual(out["differences"][0]["changed"], ["version"])
        self.assertEqual(out["rows"], [])
        self.assertEqual(self.compare(grade(), grade(), 0, "--raters")["counts"]["agreed"], 1)

    def test_no_silent_downgrade_to_unbound(self):
        bare = grade()["rubric"]
        for left, right, args in [(bare, bare, ["--bound"]), (bare, grade(), []), (grade(), bare, [])]:
            out = self.compare(left, right, 1, *args)
            self.assertEqual(out["differences"][0]["changed"], ["missing_context"])
            self.assertIsNone(out["delta"])

    def test_bound_metadata_preserves_exact_scoring(self):
        raw = json.dumps(grade())
        tiny = raw.replace('"score": 9', '"score": 9.000000000000000001')
        self.assertEqual(self.compare(raw, tiny, 0, "--bound")["delta"], "1/1000000000000000000")
        duplicate = raw.replace('"rules":', '"rules": "' + A + '", "rules":')
        self.compare(duplicate, raw, 2)
