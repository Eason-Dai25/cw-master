"""A favorable result still needs evidence for the particular claim."""
from pathlib import Path
import sys
import unittest

SCRIPTS = next(p / "scripts" for p in Path(__file__).resolve().parents
               if (p / "scripts/readiness.py").is_file())
sys.path.insert(0, str(SCRIPTS))
from plan_recheck import schedule
from readiness import summarize


class EvidenceKinds(unittest.TestCase):
    def setUp(self):
        self.files = {"a": dict(size=1, sha256="a"*64)}
        self.plan = dict(task="review", rules="brief", environment="local",
                         checks={"work": dict(files=["a"], test="check", requires=["run"]),
                                 "files": dict(files=["a"], test="names")})

    def scan(self, needs):
        self.plan["checks"]["work"]["requires"] = needs
        self.schedule = schedule(self.files, self.plan)
        g = self.schedule["gate"]
        rows = {k: dict(state="met", depth="verified", basis="log",
                        version=v, batch=g["batch"]) for k, v in g["versions"].items()}
        self.row = rows["work"]
        self.data = dict(required=list(rows), complete=True, checks=rows, gate=g,
                         review=dict(basis=dict(source="brief", locator="p2", complete=True),
                                     areas=dict(work="content", files="delivery")))

    def test_rebuilt_numbers_do_not_certify_pipeline(self):
        self.scan(["run"])
        self.row["observed"] = ["archive", "recompute", "control"]
        result = summarize(self.data)
        self.assertEqual(result["decision"], "incomplete")
        self.assertEqual(result["evidence_gaps"], {"work": ["run"]})
        self.assertEqual(result["states"], {"unknown": 1, "met": 1})

    def test_recompute_is_enough_if_that_was_the_task(self):
        self.scan(["recompute"])
        self.row["observed"] = ["recompute"]
        self.assertEqual(summarize(self.data)["decision"], "ready")

    def test_picture_and_asr_are_not_listening(self):
        self.scan(["frames", "listen"])
        self.row["observed"] = ["frames", "asr"]
        self.assertEqual(summarize(self.data)["evidence_gaps"]["work"], ["listen"])
        self.row["observed"].append("listen")
        self.assertEqual(summarize(self.data)["decision"], "ready")

    def test_empty_author_section_is_still_a_known_issue(self):
        self.scan(["author"])
        self.row.update(state="missing", cause="reserved", observed=["inspect"])
        self.assertEqual(summarize(self.data)["decision"], "revise")

    def test_missing_evidence_not_inferred(self):
        self.scan(["author"])
        self.assertEqual(summarize(self.data)["decision"], "incomplete")

    def test_dropping_evidence_rule_breaks_scan_binding(self):
        self.scan(["run"])
        self.data["gate"].pop("requires")
        with self.assertRaises(ValueError):
            summarize(self.data)

    def test_cannot_record_an_unverified_pass(self):
        self.scan(["run"])
        row = dict(status="pass", proof="old log", observed=["archive"])
        results = dict(version=self.schedule["version"], checks={"work": row})
        with self.assertRaises(ValueError):
            schedule(self.files, self.plan, results=results)
        row["observed"] = ["run"]
        snapshot = schedule(self.files, self.plan, results=results)
        self.assertIn("work", schedule(self.files, self.plan, prior=snapshot)["reuse_candidates"])

    def test_invalid_evidence(self):
        for wrong in ([], "run", ["run","run"], ["invented"], [[]]):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                self.scan(wrong)


if __name__ == "__main__":
    unittest.main()
