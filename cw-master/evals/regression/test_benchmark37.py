"""Check the paired inputs and scoring pipeline, without grading model prose."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = next(p for p in Path(__file__).resolve().parents
            if (p / "scripts" / "bench_score.py").is_file())
IDS = [f"C{i}" for i in range(61, 73)]


class Benchmark37(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bank = json.loads((ROOT / "evals" / "cases.json").read_text(encoding="utf-8"))
        cls.rows = [row for row in bank["cases"] if row["id"] in IDS]
        cls.key = json.loads((ROOT / "evals" / "key.json").read_text(encoding="utf-8"))

    def test_new_cases_have_separate_prompts_and_criteria(self):
        self.assertCountEqual([row["id"] for row in self.rows], IDS)
        for row in self.rows:
            with self.subTest(case=row["id"]):
                self.assertEqual(set(row), {"id", "prompt"})
                prompt, criterion = row["prompt"], self.key["cases"][row["id"]]
                self.assertTrue(prompt.strip() and criterion.strip())
                self.assertNotIn(criterion, prompt)

    def test_same_material_different_requests(self):
        prompts = {row["id"]: row["prompt"] for row in self.rows}
        material, short_request = prompts["C61"].split("\n\n")
        other, full_request = prompts["C62"].split("\n\n")
        self.assertTrue(material.strip() and short_request.strip() and full_request.strip())
        self.assertEqual(material, other)
        self.assertNotEqual(short_request.strip(), full_request.strip())

    def test_paired_cli_keeps_unobserved_cases_out_of_totals(self):
        # Synthetic verdicts exercise all three transitions, not skill quality.
        def group(levels):
            return {"cases": dict(zip(IDS, levels * 4)), "triggers": {}}

        data = {"old": group(["partial", "fail", "pass"]),
                "new": group(["pass", "fail", "partial"])}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "judgments.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            run = subprocess.run([sys.executable, "-B", ROOT / "scripts" / "bench_score.py", path],
                                 cwd=tmp, capture_output=True, timeout=15)
            self.assertEqual(run.returncode, 0, (run.stdout, run.stderr))
            result = json.loads(run.stdout)
        self.assertEqual(result["tested"], {"cases": len(IDS), "triggers": 0})
        for offset, state in enumerate(("improved", "unchanged", "regressed")):
            self.assertCountEqual(result["paired_cases"][state], IDS[offset::3])
        self.assertCountEqual(result["not_tested"]["cases"], set(self.key["cases"]) - set(IDS))
        self.assertCountEqual(result["not_tested"]["triggers"], self.key["triggers"].keys())


if __name__ == "__main__":
    unittest.main()
