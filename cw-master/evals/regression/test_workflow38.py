"""Revision planning and package comparisons, using synthetic inputs only."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "scripts" / "prioritize.py").is_file())
sys.path.insert(0, str(ROOT / "scripts"))
from prioritize import plan
from rehearse import compare
from plan_recheck import schedule


class Versions(unittest.TestCase):
    def test_only_changed_chain_moves(self):
        checks = dict(code=dict(files=["a.py"], test="run"),
                      figure=dict(files=["a.png"], needs=["code"], test="read"),
                      report=dict(files=["a.pdf"], needs=["figure"], test="compare"),
                      guide=dict(files=["help"], test="instructions"))
        recipe = dict(task="CW", rules="scope A", environment="lab", checks=checks)
        files = {v["files"][0]: dict(size=5, sha256="a"*64) for v in checks.values()}
        def scan():
            return schedule(files, recipe)["versions"]
        old = scan()
        files["a.py"]["sha256"] = "b"*64
        new = scan()
        self.assertEqual({k for k in new if new[k] != old[k]}, {"code", "figure", "report"})
        recipe["rules"] = "scope B"
        self.assertTrue(all(scan()[k] != new[k] for k in checks))
        del files["help"]
        self.assertEqual(scan(), {})


def issue(**changes):
    return dict(dict(required=False, impact="medium", minutes=5, risk="low", words=0,
                     basis="Q2 requires a comparison"), **changes)


class Priorities(unittest.TestCase):
    def test_promote_prerequisite(self):
        result = plan(dict(minutes=10, items=dict(
            style=issue(impact="high"), fix=issue(required=True, needs=["input"]),
            input=issue(impact="low", risk="high"))))
        self.assertEqual(result["essential"], ["input", "fix"])
        self.assertEqual(result["deferred"], {"style": "time"})
        self.assertEqual(result["high_risk"], ["input"])

    def test_over_budget_does_not_hide_required(self):
        result = plan(dict(minutes=1, words_left=2, items={"A": issue(required=True, words=3)}))
        self.assertEqual((result["order"], result["status"], result["minutes_left"],
                          result["words_left"]), (["A"], "over_budget", -4, -1))

    def test_reduce_then_expand(self):
        result = plan(dict(words_left=0, items=dict(add=issue(words=40, impact="high"),
                                                    cut=issue(words=-40))))
        self.assertEqual(result["order"], ["cut", "add"])
        self.assertEqual(result["words_left"], 0)

    def test_order_and_deferral(self):
        result = plan(dict(words_left=1, items=dict(
            a=issue(risk="high"), b=issue(minutes=8), c=issue(words=2, impact="high"),
            d=issue(needs=["c"]), e=issue(minutes=2))))
        self.assertEqual(result["order"], ["e", "b", "a"])
        self.assertEqual(result["deferred"], {"c": "words", "d": "prerequisite"})

    def test_reject_unsupported_plan(self):
        for invalid in (issue(basis=" "), issue(needs=["A"]), issue(needs=["B"]),
                        issue(impact="guaranteed"), issue(minutes=True), issue(words=None)):
            with self.assertRaises(ValueError):
                plan({"items": {"A": invalid}})

    def test_duplicate_id(self):
        p = subprocess.run([sys.executable, "-B", ROOT / "scripts/prioritize.py"],
                           input=b'{"items":{"a":{},"a":{}}}', capture_output=True)
        self.assertEqual(p.returncode, 2)
        self.assertEqual(json.loads(p.stdout)["status"], "error")


class Package(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.base = Path(d.name) / "tested"
        self.base.mkdir()
        self.target = self.base.with_name("CW.zip")
        self.code = b"raise SystemExit('never run this file')"
        (self.base / "run.py").write_bytes(self.code)

    def pack(self, name="run.py", content=None):
        with ZipFile(self.target, "w") as z:
            z.writestr(name, self.code if content is None else content)
        return compare(self.base, self.target)

    def test_identical_zip(self):
        result = self.pack()
        self.assertEqual(result["status"], "matched")
        self.assertEqual(result["version"], hashlib.sha256(self.target.read_bytes()).hexdigest())
        self.assertFalse(result["executed"] or result["uploaded"])

    def test_same_size_wrong_version(self):
        result = self.pack(content=self.code[::-1])
        self.assertEqual(result["changed"], ["run.py"])
        self.assertFalse(result["bytes_match"])

    def test_wrong_path(self):
        for name in ("old/run.py", "../run.py", "RUN.py"):
            with self.subTest(name=name):
                result = self.pack(name)
                self.assertEqual(result["status"], "review")
                self.assertTrue(result["errors"])
                self.assertIsNone(result["bytes_match"])

    def test_directory(self):
        folder = self.base.with_name("final")
        folder.mkdir()
        (folder / "run.py").write_bytes(self.code)
        self.assertEqual(compare(self.base, folder)["status"], "matched")
        (folder / "old.py").write_bytes(self.code)
        self.assertEqual(compare(self.base, folder)["status"], "review")

    def test_no_self_reference(self):
        with self.assertRaises(ValueError):
            compare(self.base, self.base)
        with self.assertRaises(ValueError):
            compare(self.base, self.base.parent)

    def test_unreadable_zip(self):
        self.target.write_bytes(b"broken")
        self.assertEqual(compare(self.base, self.target)["status"], "review")


if __name__ == "__main__":
    unittest.main()
