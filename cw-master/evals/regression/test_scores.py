"""Run directly beside check_scores.py, or from the package's tests directory."""
from pathlib import Path
import json
import subprocess
import sys
import unittest

here = Path(__file__).resolve().parent
scripts = here if (here / "check_scores.py").is_file() else here.parent / "scripts"
sys.path.insert(0, str(scripts))
from check_scores import calculate


def leaf(name, score, maximum=10, **options):
    return dict(name=name, score=score, max=maximum, **options)


def group(*children, **options):
    return dict(name="Root", children=list(children), **options)


def run(doc, digits=2):
    return calculate(json.dumps(doc), digits)


class Tests(unittest.TestCase):
    def test_points(self):
        self.assertEqual(run(group(leaf("A", 32, 40), leaf("B", 48, 60)))["total"], "80")

    def test_three_levels(self):
        report = group(leaf("A", 32, 40), leaf("B", 48, 60), weight=75)
        cw = group(report, leaf("Demo", None, 25, weight=25), weight=40)
        result = run(group(cw, leaf("Exam", None, 100, weight=60)))
        self.assertEqual([result[k] for k in ("earned", "assessed_max", "pending_max", "total")],
                         ["24", "30", "70", None])
        row = result["children"][0]
        self.assertEqual([row[k] for k in ("earned", "assessed_max", "pending_max", "total")],
                         ["60", "75", "25", None])
        self.assertIsNone(result["children"][1]["earned_in_parent"])

    def test_zero_vs_unknown(self):
        self.assertIsNone(run(leaf("A", None))["earned"])
        self.assertEqual(run(leaf("A", 0))["total"], "0")
        self.assertIsNone(run(group(leaf("A", 0), leaf("B", None)))["total"])

    def test_round_only_once(self):
        doc = group(leaf("A", 1, 3, weight=50), leaf("B", 1, 3, weight=50))
        self.assertEqual(run(doc)["total"], "33.33")
        self.assertEqual(run(leaf("A", 1.005))["total"], "1.01")
        self.assertEqual(run(leaf("A", 2.5), 0)["total"], "3")

    def test_scaled_weighted_group(self):
        doc = group(leaf("A", 8, weight=30), leaf("B", 0, weight=70), max=60)
        self.assertEqual(run(doc)["total"], "14.4")
        self.assertEqual(run(group(doc, leaf("Exam", 20, 40)))["max"], "100")

    def test_decimal_weights(self):
        doc = group(leaf("A", 10, weight=33.3), leaf("B", 10, weight=33.3),
                    leaf("C", 10, weight=33.4))
        self.assertEqual(run(doc)["total"], "100")

    def test_bad_weights(self):
        for pair in [(30, 60), (60, 60), (110, -10), (100, 0), (100, None), (0.5, 0.5)]:
            with self.assertRaises(ValueError):
                run(group(leaf("A", 3, weight=pair[0]), leaf("B", 1, weight=pair[1])))
        with self.assertRaises(ValueError):
            run(group(leaf("A", 1), leaf("B", 1, weight=100)))

    def test_bad_values_and_schema(self):
        for bad in [leaf("A", True), leaf("A", "1"), leaf("A", float("inf")),
                    leaf("A", float("nan")), leaf("A", -0.1), leaf("A", 11),
                    leaf("A", 0, 0), leaf("A", None, penalty=5), leaf("A", 0, weight=100),
                    group(), group(leaf("A", None), max=11), group(leaf("A", 1), leaf(" A", 2)),
                    group(leaf("A", 2), score=2), {"name": "A", "max": 1}]:
            with self.subTest(doc=bad), self.assertRaises(ValueError):
                run(bad)
        with self.assertRaises(ValueError):
            calculate('{"name":"A","max":10,"score":10,"score":9}')

    def test_cli(self):
        for content, code in [(b'{"name":"A","max":1,"score":0}', 0), (b'{}', 2)]:
            p = subprocess.run([sys.executable, str(scripts / "check_scores.py"), "-"],
                               input=content, capture_output=True)
            self.assertEqual(p.returncode, code)
            self.assertIsInstance(json.loads(p.stdout if code == 0 else p.stderr), dict)


if __name__ == "__main__":
    unittest.main()
