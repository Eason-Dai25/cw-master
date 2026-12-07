"""Compare synthetic coursework reviews without scanning or changing submissions."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

script = next(p / "scripts/track_issues.py" for p in Path(__file__).resolve().parents
              if (p / "scripts/track_issues.py").is_file())


class Tracking(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.old = dict(id="F01", requirement="Q2", cause="缺反方回应", state="open",
                        proof="正文第 2 页只列异议")
        self.now = dict(requirement="Q2", cause="缺反方回应", state="open",
                        proof="附录 A 仍只列异议")
        self.before = dict(task=["26-S1", "EX101", "CW2"], version="r1", issues=[self.old])
        self.after = dict(task=["26-S1", "EX101", "CW2"], version="r2", issues=[self.now])

    def cli(self, rc=1, raw=None, file=False):
        if raw is None:
            raw = json.dumps(dict(before=self.before, after=self.after), ensure_ascii=False)
        payload = raw.encode("utf-8-sig")
        if file:
            (self.root / "pair.json").write_bytes(payload)
        p = subprocess.run([sys.executable, "-B", script, "pair.json" if file else "-"],
                           cwd=self.root, input=None if file else payload, capture_output=True, timeout=10)
        self.assertEqual(p.returncode, rc, (p.stdout, p.stderr))
        self.assertFalse(p.stderr)
        data = json.loads(p.stdout)
        self.assertEqual(data["status"], {0: "no_pending", 1: "review", 2: "error"}[rc])
        return data

    def test_moved_to_appendix(self):
        data = self.cli()
        self.assertEqual(data["counts"], {"open": 1})
        row, = data["rows"]
        self.assertEqual((row["id"], row["before_proof"], row["after_proof"]),
                         ("F01", self.old["proof"], self.now["proof"]))
        self.assertEqual(list(self.root.iterdir()), [])
        self.now.update(state="resolved", verified=True, proof="题面允许附录，A 第 2 段已反驳异议")
        self.assertEqual(self.cli(0)["counts"], {"resolved": 1})

    def test_fixed_and_new(self):
        self.old.update(requirement="Q3", cause="缺实施时间", proof="表 2 仅比较费用")
        self.now.update(requirement="Q3", cause="缺实施时间", proof="表 2 已核两方案工期及口径",
                        state="resolved", verified=True)
        self.after["issues"].insert(0, dict(requirement="Q3", cause="结论缺来源",
                                            state="open", proof="第 4 页新增节省 30% 无出处"))
        data = self.cli()
        self.assertEqual(data["counts"], {"resolved": 1, "new": 1})
        self.assertEqual([r["id"] for r in data["rows"]], ["F01", "I001"])

    def test_missing_is_unknown_and_rewrite_is_unmatched(self):
        self.after["issues"] = []
        row, = self.cli()["rows"]
        self.assertEqual((row["outcome"], row["after"]), ("unknown", None))
        self.after["issues"] = [dict(self.now, state="unmatched", proof="改写后无法定位原论点")]
        self.assertEqual(self.cli()["counts"], {"unmatched": 1})
        self.now.update(state="unknown", proof="未提供附录")
        self.after["issues"] = [self.now]
        self.assertEqual(self.cli()["counts"], {"unknown": 1})

    def test_partial_regression_and_still_resolved(self):
        self.now.update(state="partial", proof="附录只回应异议之一")
        self.assertEqual(self.cli()["counts"], {"partial": 1})
        self.old.update(state="resolved", verified=True, proof="正文已逐项回应两处异议")
        self.assertEqual(self.cli()["counts"], {"regressed": 1})
        self.now.update(state="open", proof="附录删掉了两处回应")
        self.assertEqual(self.cli()["counts"], {"regressed": 1})
        self.now.update(state="resolved", verified=True, proof="附录两处回应均核过且可计入")
        self.assertEqual(self.cli(0)["counts"], {"still_resolved": 1})
        self.after["issues"] = []
        self.assertEqual(self.cli()["counts"], {"unknown": 1})

    def test_no_unverified_closure(self):
        for state in ("resolved", "not_applicable"):
            self.now.update(state=state)
            self.cli(2)
            self.now.update(verified=1)
            self.cli(2)
            self.now.update(verified=True, proof=" ")
            self.cli(2)
            self.now.pop("verified")
            self.now["proof"] = "新版要求取消反驳段"
        self.now.update(verified=True)
        self.assertEqual(self.cli(0)["counts"], {"not_applicable": 1})
        self.before["issues"] = []
        self.cli(2)

    def test_no_cross_assignment_comparison(self):
        for n in range(3):
            self.after["task"] = self.before["task"].copy()
            self.after["task"][n] += "-other"
            self.cli(2)

    def test_reject_duplicates_and_id_reassignment(self):
        self.after["issues"].append(dict(self.now, proof="正文第 4 页再次出现"))
        self.cli(2)
        self.after["issues"].pop()
        self.now["id"] = "F02"
        self.cli(2)
        self.now.update(id="F01", requirement="Q1")
        self.cli(2)
        self.now.pop("id")
        self.before["issues"].append(dict(self.old, cause="缺例证"))
        self.cli(2)

    def test_same_cause_different_requirement_and_reserved_ids(self):
        self.old.update(id="I001")
        self.after["issues"].extend([dict(self.now, requirement="Q4"),
                                     dict(self.now, requirement="Q5", id="I002")])
        data = self.cli()
        self.assertEqual(data["counts"], {"open": 1, "new": 2})
        self.assertEqual([r["id"] for r in data["rows"]], ["I001", "I003", "I002"])

    def test_fail_closed_on_malformed_input(self):
        self.cli(2, raw='{"before":{},"before":{},"after":{}}')
        self.cli(2, raw="null")
        self.now.update(state="pass")
        self.cli(2)
        self.now.update(state="open", cause=[])
        self.cli(2)
        self.now.update(cause="缺反方回应", extra="invalid")
        self.cli(2)

    def test_read_only_file_and_no_sibling_execution(self):
        (self.root / "submission.py").write_text("open('ran', 'w')", encoding="utf-8")
        self.cli(file=True)
        self.assertEqual({p.name for p in self.root.iterdir()}, {"pair.json", "submission.py"})
        expected = json.dumps(dict(before=self.before, after=self.after), ensure_ascii=False)
        self.assertEqual((self.root / "pair.json").read_bytes(), expected.encode("utf-8-sig"))
