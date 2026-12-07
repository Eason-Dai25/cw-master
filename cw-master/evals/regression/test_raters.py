"""Independent assessments of one submission, exercised through the public CLI."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


here = Path(__file__).resolve().parent
script = next(p / "scripts" / "compare_scores.py" for p in here.parents
              if (p / "scripts" / "check_scores.py").is_file())


def leaf(name, score, **options):
    return dict(name=name, score=score, max=10, **options)


def group(*children, name="CW"):
    return dict(name=name, children=list(children))


class Raters(unittest.TestCase):
    def compare(self, left, right, status, *flags, files=False, raters=True):
        args = [sys.executable, "-B", str(script)]
        if raters:
            args.append("--raters")
        pair = [json.dumps(tree, ensure_ascii=False).encode() for tree in (left, right)]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inputs = {}
            if files:
                inputs = dict(zip(("left.json", "right.json"), pair))
                for name, data in inputs.items():
                    (root / name).write_bytes(data)
                args.extend(inputs)
                stdin = b""
            else:
                args.append("-")
                stdin = b"\xef\xbb\xbf" + b"\r\n".join(pair) + b"\r\n"
            run = subprocess.run([*args, *flags], cwd=root, input=stdin,
                                 capture_output=True, timeout=15)
            self.assertEqual({p.name: p.read_bytes() for p in root.iterdir()}, inputs)
        code = {"ok": 0, "review": 1, "incompatible": 1, "error": 2}[status]
        self.assertEqual(run.returncode, code, (run.stdout, run.stderr))
        result = json.loads(run.stdout or run.stderr)
        self.assertEqual(result["status"], status)
        if raters and status != "error":
            self.assertTrue({"left", "right", "counts", "rows"} <= result.keys())
            self.assertFalse({"before", "after", "delta", "gap", "verdict", "total", "average"}
                             & result.keys())
            self.assertEqual(set(result["counts"]), {"agreed", "disputed", "pending"})
            for row in result["rows"]:
                self.assertEqual(set(row), {"path", "left", "right", "max", "gap", "status"})
        return result

    def test_equal_totals_opposite_disagreements_and_reordered_names(self):
        def question(name, score):
            return group(leaf("证据", score), name=name)
        same = leaf("Q1/证据", 7)
        a = group(question("Q1", 9), question("Q2", 5), same)
        b = group(same, question("Q2", 8), question("Q1", 6))
        short = self.compare(a, b, "review", files=True)
        self.assertEqual([short[k]["total"] for k in ("left", "right")], ["21", "21"])
        self.assertEqual(short["counts"], dict(agreed=1, disputed=2, pending=0))
        self.assertCountEqual(short["rows"], [
            dict(path=["CW", "Q1", "证据"], left="9", right="6", max="10", gap="3", status="disputed"),
            dict(path=["CW", "Q2", "证据"], left="5", right="8", max="10", gap="3", status="disputed"),
        ])
        full = self.compare(a, b, "review", "--all")
        self.assertEqual(full["counts"], short["counts"])
        self.assertCountEqual(full["rows"], short["rows"] + [
            dict(path=["CW", "Q1/证据"], left="7", right="7", max="10", gap="0", status="agreed")
        ])

    def test_zero_and_unassessed_in_both_directions(self):
        a = group(leaf("A", 0), leaf("B", None), leaf("C", None), leaf("D", 0))
        b = group(leaf("A", None), leaf("B", 0), leaf("C", None), leaf("D", 0))
        result = self.compare(a, b, "review")
        self.assertEqual(result["counts"], dict(agreed=1, disputed=0, pending=3))
        for side in ("left", "right"):
            self.assertEqual([result[side][k] for k in ("total", "earned", "assessed_max", "pending_max")],
                             [None, "0", "20", "20"])
        self.assertCountEqual([(r["path"], r["left"], r["right"], r["status"], r["gap"])
                               for r in result["rows"]], [
            (["CW", "A"], "0", None, "pending", None),
            (["CW", "B"], None, "0", "pending", None),
            (["CW", "C"], None, None, "pending", None),
        ])
        self.assertEqual(self.compare(leaf("A", 0), leaf("A", 0), "ok")["rows"], [])

    def test_weighted_totals_and_raw_leaf_gap(self):
        def rubric(score, weight):
            return group(leaf("A", score, weight=weight), leaf("B", 5, weight=100 - weight))
        left = rubric(8, 60)
        result = self.compare(left, rubric(6, 60), "review")
        self.assertEqual([result[k]["total"] for k in ("left", "right")], ["68", "56"])
        self.assertEqual(result["rows"][0]["gap"], "2")
        changed = self.compare(left, rubric(6, 40), "incompatible", "--all")
        self.assertEqual(changed["rows"], [])
        self.assertEqual(changed["counts"], dict(agreed=0, disputed=0, pending=0))

    def test_subprecision_gap_is_symmetric_and_nonzero(self):
        a, b = leaf("A", 4.001), leaf("A", 4.002)
        for left, right in ((a, b), (b, a)):
            result = self.compare(left, right, "review", "--digits", "0")
            self.assertEqual(result["counts"], dict(agreed=0, disputed=1, pending=0))
            self.assertEqual(result["rows"][0]["gap"], "0.001")
            self.assertEqual(result["rows"][0]["status"], "disputed")

    def test_invalid_input_is_not_pending_or_incompatible(self):
        good = leaf("A", 0)
        self.compare(dict(name="A", max=10), good, "error")
        self.compare(good, leaf("A", 11), "error", files=True)

    def test_default_mode_still_reports_directional_changes(self):
        a, b = leaf("A", 1), leaf("A", 3)
        for left, right, status, delta, change in ((a, b, "ok", "2", "improved"),
                                                   (b, a, "review", "-2", "regressed")):
            result = self.compare(left, right, status, raters=False)
            self.assertEqual(result["delta"], delta)
            self.assertEqual(result["rows"][0]["status"], change)
            self.assertEqual(result["rows"][0]["delta"], delta)
            self.assertNotIn("disputed", result["counts"])


if __name__ == "__main__":
    unittest.main()
