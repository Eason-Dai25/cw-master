"""Synthetic checks for explicit table claims. No student files."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from docx import Document
from test_edits import make_pdf

HERE = Path(__file__).resolve().parent
SCRIPT = next(p for p in HERE.parents if (p / "scripts/preflight.py").is_file()) / "scripts/preflight.py"


class NumericClues(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def text(self, value, name="private.txt"):
        f = self.root / name
        f.write_text(value, "utf-8")
        return f

    def check(self, code, *files):
        p = subprocess.run([sys.executable, "-B", SCRIPT, *files], capture_output=True)
        self.assertEqual(p.returncode, code, p.stdout)
        self.assertNotIn(b"private", p.stdout + p.stderr)
        self.assertNotIn(b"12345", p.stdout + p.stderr)
        data = json.loads(p.stdout)
        self.assertFalse(data["submission_assessed"])
        self.assertIn("numeric_accuracy", data["manual"])
        return data["files"]

    def test_original_sentence(self):
        row, = self.check(1, self.text("Table 1: mean = 12. The mean in Table 1 was 21."))
        self.assertEqual(row["numeric_pairs_checked"], 1)
        self.assertEqual(row["findings"], [
            dict(where="line:1", related="line:1", issue="check_numeric_claim")])

    def test_chinese_locations(self):
        row, = self.check(1, self.text("表 2：平均值为 12345。\nprivate\n表2中的均值是 13。"))
        self.assertEqual(row["findings"], [
            dict(where="line:3", related="line:1", issue="check_numeric_claim")])

    def test_formats(self):
        row, = self.check(0, self.text("Table 1: MAE = 1,000.00. The MAE in Table 1 is 1000.\n"
                                      "表1：准确率为 80％。表1的准确率是80.0%。"))
        self.assertEqual(row["numeric_pairs_checked"], 2)

    def test_different_dimensions(self):
        row, = self.check(0, self.text("Table 1: mean = 12 kg. The mean in Table 1 was 12000 g.\n"
                                      "Table 1: median = 8 kg. Table 2: mean = 13 kg.\n"
                                      "Table 2: mean = 13%. Table 2: mean = 0.13."))
        self.assertEqual(row["numeric_pairs_checked"], 0)

    def test_context(self):
        row, = self.check(0, self.text("Group A\nTable 1: mean = 12.\nGroup B\nTable 1: mean = 21.\n"
                                      "Table 1: mean = 5 for 2024. In 2025 the mean in Table 1 was 6.\n"
                                      "表2：均值为7。\n第二季度\n表2：均值为8。"))
        self.assertEqual(row["numeric_pairs_checked"], 0)

    def test_separate_documents(self):
        rows = self.check(0, self.text("Table 1: mean = 12."), self.text("Table 1: mean = 21.", "b.txt"))
        self.assertEqual([r["numeric_pairs_checked"] for r in rows], [0, 0])

    def test_skip_code_and_unlabelled_values(self):
        row, = self.check(0, self.text("Table 1: mean = 12.\n~~~\nTable 1: mean = 21.\n~~~\n"
                                      "The mean was 16.\nIn 2025, sales were 21.", "a.md"))
        self.assertEqual(row["numeric_pairs_checked"], 0)

    def test_docx_split_runs(self):
        doc = Document()
        doc.add_paragraph("Table 1: RM").add_run("SE = 12.5.")
        doc.add_paragraph("The RMSE in Table 1 was 12.8.")
        path = self.root / "private.docx"
        doc.save(path)
        row, = self.check(1, path)
        self.assertEqual(row["findings"], [
            dict(where="document:p2", related="document:p1", issue="check_numeric_claim")])

    def test_pdf(self):
        path = self.root / "private.pdf"
        make_pdf(path, "Table 1: mean = 12. The mean in Table 1 was 21.")
        row, = self.check(1, path)
        self.assertEqual(row["findings"], [
            dict(where="page:1", related="page:1", issue="check_numeric_claim")])


if __name__ == "__main__":
    unittest.main()
