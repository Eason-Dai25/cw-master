"""A matching file fingerprint alone cannot satisfy a mandatory recheck."""
import json
from pathlib import Path
import subprocess
import sys
import unittest


SCRIPTS = next(p / "scripts" for p in Path(__file__).resolve().parents
               if (p / "scripts" / "readiness.py").is_file())
sys.path.insert(0, str(SCRIPTS))
from plan_recheck import schedule
from readiness import summarize


def evidence(scan):
    return {k: dict(state="met", depth="verified", basis="fixture " + k,
                    version=v, batch=scan["gate"]["batch"]) for k, v in scan["versions"].items()}


class Freshness(unittest.TestCase):
    def setup_scan(self, always=False, failed=False):
        self.plan = dict(task="example", rules="brief", environment="lab", checks=dict(
            run=dict(files=["app"], test="test", always=always),
            image=dict(files=["shot"], test="compare", needs=["run"]),
            report=dict(files=["text"], test="link", needs=["image"]),
            guide=dict(files=["help"], test="read")))
        self.files = {k: dict(size=1, sha256="a"*64) for k in ("app", "shot", "text", "help")}
        self.old = schedule(self.files, self.plan)
        results = dict(version=self.old["version"], checks={
            k: dict(status="pass", proof="fixture") for k in self.plan["checks"]})
        if failed:
            results["checks"]["run"]["status"] = "fail"
        self.baseline = schedule(self.files, self.plan, results=results)
        self.scan = schedule(self.files, self.plan, prior=self.baseline)
        self.data = dict(complete=True, required=list(self.plan["checks"]),
                         checks=evidence(self.old), gate=self.scan["gate"])

    def test_always_rotates_only_its_chain(self):
        self.setup_scan(always=True)
        result = summarize(self.data, fresh=True)
        self.assertEqual(set(result["binding_issues"]), {"run", "image", "report"})
        for k in self.scan["rerun"]:
            self.data["checks"][k] = evidence(self.scan)[k]
        self.assertEqual(summarize(self.data, fresh=True)["decision"], "ready")

    def test_full_review_rejects_matching_versions(self):
        self.setup_scan()
        full = schedule(self.files, self.plan, prior=self.baseline, full=True)
        self.assertEqual(full["versions"], self.old["versions"])
        self.data["gate"] = full["gate"]
        self.assertEqual(summarize(self.data)["binding_issues"],
                         {k: "stale_batch" for k in self.plan["checks"]})
        self.data["checks"] = evidence(full)
        self.assertEqual(summarize(self.data, fresh=True)["decision"], "ready")

    def test_prior_failure_reaches_indirect_dependent(self):
        self.setup_scan(failed=True)
        self.data.update(required=["report", "guide"],
                         checks={k: self.data["checks"][k] for k in ("report", "guide")})
        self.assertEqual(summarize(self.data)["binding_issues"], dict(report="stale_batch"))
        del self.data["checks"]["report"]["batch"]
        self.assertEqual(summarize(self.data)["binding_issues"], dict(report="missing_batch"))

    def test_first_scan_and_missing_files(self):
        self.setup_scan()
        self.data["gate"] = schedule(self.files, self.plan)["gate"]
        self.assertEqual(summarize(self.data)["states"], dict(unknown=4))
        missing = {k: v for k, v in self.files.items() if k != "help"}
        self.data["gate"] = schedule(missing, self.plan, prior=self.baseline)["gate"]
        self.assertEqual(set(summarize(self.data)["binding_issues"].values()), {"missing_current_version"})

    def test_legacy_reuse_when_no_recheck(self):
        self.setup_scan()
        for row in self.data["checks"].values():
            del row["batch"]
        self.assertEqual(summarize(self.data, fresh=True)["decision"], "ready")
        del self.data["gate"]
        self.data["versions"] = self.scan["versions"]
        self.assertEqual(summarize(self.data, bound=True)["decision"], "ready")
        self.assertEqual(set(summarize(self.data, fresh=True)["binding_issues"].values()), {"missing_gate"})

    def test_mixed_or_truncated_gate_rejected(self):
        self.setup_scan(failed=True)
        for fields in (dict(rerun=[]), dict(rerun=["run", "run"]), dict(batch="a"*64),
                       dict(versions={}), dict(extra=True)):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                summarize(dict(self.data, gate=dict(self.scan["gate"], **fields)))
        with self.assertRaises(ValueError):
            summarize(dict(self.data, versions=dict(guide="b"*64)))

    def test_old_defect_does_not_demand_repair(self):
        self.setup_scan(failed=True)
        self.data["checks"]["run"].update(state="missing", cause="old")
        result = summarize(self.data)
        self.assertEqual((result["decision"], result["fix"]), ("incomplete", []))

    def test_cli_fresh(self):
        self.setup_scan()
        for expected in (0, 1):
            p = subprocess.run([sys.executable, "-B", SCRIPTS / "readiness.py", "--fresh"],
                               input=json.dumps(self.data).encode(), capture_output=True, timeout=10)
            self.assertEqual(p.returncode, expected, (p.stdout, p.stderr))
            self.data.pop("gate", None)


if __name__ == "__main__":
    unittest.main()
