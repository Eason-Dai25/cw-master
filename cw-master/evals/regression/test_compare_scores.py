"""Compare synthetic rubric versions through the public CLI."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


here = Path(__file__).resolve().parent
script = next(p / "scripts" / "compare_scores.py" for p in here.parents
              if (p / "scripts" / "check_scores.py").is_file())


def leaf(name, score, maximum=10, **options):
    return dict(name=name, score=score, max=maximum, **options)


def group(*children, name="CW", **options):
    return dict(name=name, children=list(children), **options)


class CompareScores(unittest.TestCase):
    def compare(self, before, after, status="ok", *flags):
        code = {"ok": 0, "review": 1, "incompatible": 1, "error": 2}[status]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inputs = {}
            for key, obj in (("before.json", before), ("after.json", after)):
                data = obj if isinstance(obj, bytes) else json.dumps(obj, ensure_ascii=False).encode()
                inputs[key] = data
                (root / key).write_bytes(data)
            run = subprocess.run([sys.executable, "-B", str(script), *inputs, *flags],
                                 cwd=root, capture_output=True, timeout=15)
            self.assertEqual({p.name: p.read_bytes() for p in root.iterdir()}, inputs)
            self.assertEqual(run.returncode, code, (run.stdout, run.stderr))
            result = json.loads(run.stdout or run.stderr)
            self.assertEqual(result["status"], status)
            return result

    def test_compact_stdin_and_small_values(self):
        line = json.dumps(leaf("Q1\u2028Evidence", 0.001, 0.01), ensure_ascii=False)
        data = (line + "\r\n" + line + "\r\n").encode("utf-8-sig")
        run = subprocess.run([sys.executable, "-B", str(script), "-", "--digits", "0"],
                             input=data, capture_output=True, timeout=15)
        self.assertEqual(run.returncode, 0, run.stdout)
        result = json.loads(run.stdout)
        self.assertEqual(result["before"]["total"], "0.001")
        self.assertEqual(result["before"]["earned"], "0.001")
        self.assertEqual(result["after"]["assessed_max"], "0.01")

    def test_gain_masks_regression(self):
        # A report gains structure marks but overstates a causal claim.
        old = group(leaf("结构", 2, 5), leaf("事实", 5, 5))
        new = group(leaf("事实", 4, 5), leaf("结构", 5, 5))
        result = self.compare(old, new, "review")
        self.assertEqual((result["before"]["total"], result["after"]["total"], result["delta"]),
                         ("7", "9", "2"))
        self.assertCountEqual([(r["path"], r["status"], r["before"], r["after"], r["delta"], r["max"])
                               for r in result["rows"]],
                              [(["CW", "结构"], "improved", "2", "5", "3", "5"),
                               (["CW", "事实"], "regressed", "5", "4", "-1", "5")])

    def test_paths_reordering_and_full_table(self):
        # Joining names with "/" would conflate two different paths here.
        a = group(leaf("Evidence", 4), name="A")
        b = group(leaf("Evidence", 5), name="B")
        old = group(a, b, leaf("A/Evidence", 6))
        new = group(leaf("A/Evidence", 6), b, group(leaf("Evidence", 7), name="A"))
        short = self.compare(old, new)
        full = self.compare(old, new, "ok", "--all")
        self.assertEqual([r["path"] for r in short["rows"]], [["CW", "A", "Evidence"]])
        self.assertCountEqual([r["path"] for r in full["rows"]],
                              [["CW", "A", "Evidence"], ["CW", "B", "Evidence"], ["CW", "A/Evidence"]])
        self.assertEqual(short["counts"], full["counts"])
        self.assertEqual(full["counts"], dict(improved=1, regressed=0, unchanged=2,
                                              unassessed=0, newly_assessed=0, lost_assessment=0))
        self.assertEqual(self.compare(old, old)["rows"], [])

    def test_nested_decimal_weights_round_once(self):
        def rubric(score):
            report = group(leaf("A", score, 3, weight=33.3), leaf("B", score, 3, weight=66.7),
                           name="Report", weight=60, max=75)
            return group(report, leaf("Demo", score, 3, weight=40))
        result = self.compare(rubric(1), rubric(2))
        self.assertEqual((result["before"]["total"], result["after"]["total"], result["delta"]),
                         ("33.33", "66.67", "33.33"))
        self.assertEqual([r["delta"] for r in result["rows"]], ["1"] * 3)
        revised = rubric(1)
        revised["children"][0]["children"][1]["score"] = 2
        # A one-point gain on B contributes 60 × 0.667 / 3 course points.
        self.assertEqual(self.compare(rubric(1), revised)["delta"], "13.34")

    def test_regression_smaller_than_display_precision(self):
        result = self.compare(leaf("A", 4.002), leaf("A", 4.001), "review")
        self.assertEqual(result["delta"], "-0.001")
        self.assertEqual(result["rows"][0]["status"], "regressed")
        self.assertEqual(result["rows"][0]["delta"], "-0.001")

    def test_zero_pending_and_missing_demo(self):
        old = group(leaf("Report", 4, 5), leaf("Demo", 4, 5))
        new = group(leaf("Report", 5, 5), leaf("Demo", None, 5))
        result = self.compare(old, new, "review")
        self.assertIsNone(result["delta"])
        self.assertEqual([result["after"][k] for k in ("total", "max", "assessed_max", "pending_max", "earned")],
                         [None, "10", "5", "5", "5"])
        demo = next(r for r in result["rows"] if r["path"] == ["CW", "Demo"])
        self.assertEqual((demo["status"], demo["after"], demo["delta"]), ("lost_assessment", None, None))
        pending = group(leaf("A", None), leaf("B", None))
        partial = group(leaf("A", 0), leaf("B", None))
        result = self.compare(pending, partial, "review")
        self.assertIsNone(result["before"]["earned"])
        self.assertEqual(result["after"]["earned"], "0")
        self.assertCountEqual([(r["status"], r["after"], r["delta"]) for r in result["rows"]],
                              [("newly_assessed", "0", None), ("unassessed", None, None)])
        self.assertIsNone(self.compare(leaf("A", None), leaf("A", 0), "review")["delta"])

    def test_incompatible_rubrics(self):
        a, b = leaf("A", 9), leaf("B", 5)
        old = group(a, b)
        weighted = group(dict(a, weight=60), dict(b, weight=40))
        for original, revised in [(old, group(a)), (old, group(a, b, leaf("C", 0))),
                                  (old, group(a, dict(b, name="C"))), (old, dict(old, name="Exam")),
                                  (old, group(dict(a, max=11), dict(b, max=9))),
                                  (weighted, dict(weighted, max=80)),
                                  (weighted, group(dict(a, weight=40), dict(b, weight=60)))]:
            with self.subTest(revised=revised):
                result = self.compare(original, revised, "incompatible", "--all")
                self.assertEqual(result["rows"], [])
                self.assertIsNone(result["delta"])

    def test_invalid_input_on_either_side(self):
        valid = leaf("A", 0)
        for bad in (b'{', b'{"name":"A","max":10,"score":5,"score":0}',
                    leaf("A", True), leaf("A", 11), group(valid, valid),
                    group(dict(valid, weight=90))):
            with self.subTest(bad=bad):
                self.compare(valid, bad, "error")
        self.compare(leaf("A", "0"), valid, "error")


if __name__ == "__main__":
    unittest.main()
