"""Run with python -B test_results.py. All data is synthetic."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "verify_results.py"
if not SCRIPT.exists():
    SCRIPT = HERE.parent / "scripts" / "verify_results.py"


def claim(key="x", label="MAE:", ru="points", ou="points", **settings):
    return dict(id=key, report=dict(label=label, unit=ru), output=dict(path=[key], unit=ou), **settings)


class Audit(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.report = self.base / "论文.txt"
        self.data = self.base / "metrics.json"
        self.plan = self.base / "plan.json"
        self.report.write_text("MAE: 71.59\nCoverage: 88% of days.\n", encoding="utf8")
        self.data.write_text('{"x":71.585,"y":0.88}', encoding="utf8")

    def check(self, code, *entries):
        self.plan.write_text(json.dumps(dict(claims=entries)), encoding="utf8")
        files = [self.report, self.data, self.plan]
        old = [f.read_bytes() for f in files]
        proc = subprocess.run([sys.executable, "-B", str(SCRIPT), *files], capture_output=True)
        self.assertEqual(code, proc.returncode, (proc.stdout, proc.stderr))
        self.assertEqual(old, [f.read_bytes() for f in files])
        return json.loads(proc.stdout)

    def test_rounding_percent_and_missing(self):
        cov = claim("y", "Coverage:", "percent", "fraction")
        cov["report"]["before"] = " of days"
        result = self.check(0, claim(places=2), cov)
        self.assertEqual(result["counts"]["matched"], 2)
        self.assertEqual(result["mode"], "existing_outputs_only")
        self.assertEqual(self.check(1, claim("n"))["claims"][0]["reason"], "missing_key")

    def test_default_exact_and_tolerance(self):
        self.assertEqual(self.check(1, claim())["counts"]["mismatch"], 1)
        self.check(0, claim(abs_tol=0.005))
        self.check(0, claim(rel_tol=0.001))
        self.check(1, claim(abs_tol=0.004))

    def test_context_and_unit(self):
        a = claim(places=2)
        a["report"]["dataset"] = "test"
        a["output"]["dataset"] = "train"
        b = claim("y", "Coverage:", "pp", "fraction")
        c = claim("z")
        c["output"]["environment"] = "Linux"
        result = self.check(1, a, b, c)
        self.assertEqual(result["counts"]["unverified"], 3)
        self.assertEqual(result["claims"][1]["reason"], "incompatible_units")

    def test_duplicates_and_bad_locator(self):
        self.report.write_text("MAE: 71.59\nMAE: 68.54", encoding="utf8")
        self.assertEqual(self.check(1, claim())["counts"]["unverified"], 1)
        a = claim(places=2)
        a["report"]["paragraph"] = 1
        self.check(0, a)
        a["report"]["paragraph"] = 3
        self.assertEqual(self.check(1, a)["counts"]["unverified"], 1)

    def test_config(self):
        for c in (claim(places=2, abs_tol=1), claim(places=-2), claim(rel_tol=-1), claim(typo=True)):
            self.check(2, c)
        self.check(2, claim(), claim())
        self.data.write_text('{"x":3,"x":4}', encoding="utf8")
        self.check(2, claim())

    def test_csv(self):
        self.data = self.base / "score.csv"
        self.data.write_text("model,mae\na,71.59\nb,87\nb,120\n", encoding="utf8")
        a = claim()
        a["output"] = {"where": {"model":"a"}, "column":"mae", "unit":"points"}
        self.check(0, a)
        a["output"]["where"]["model"] = "b"
        self.assertEqual(self.check(1, a)["counts"]["unverified"], 1)
        del a["output"]["where"]
        a["output"]["row"] = 1
        self.check(0, a)

    def test_misleading_format(self):
        for t in ("MAE: 71,585", "MAE: 71.585%", "MAE: 71.585-98", "RMAE: 71.585", "MAE: NA"):
            self.report.write_text(t, encoding="utf8")
            self.assertEqual(self.check(1, claim())["counts"]["unverified"], 1)

    def test_office_body_table_and_formula(self):
        import docx, openpyxl
        self.report = self.base / "paper.docx"
        self.data = self.base / "outputs.xlsx"
        d = docx.Document()
        d.add_paragraph("MAE: 71.59")
        d.add_table(rows=1, cols=1).cell(0,0).text = "88%"
        d.save(self.report)
        w = openpyxl.Workbook()
        w.active.title = "Data"
        w.active["A1"], w.active["B1"], w.active["C1"] = 71.587, 0.88, "=B1*100"
        w.save(self.data)
        a = claim(places=2)
        a["output"] = {"sheet":"Data", "cell":"A1", "unit":"points"}
        b = {"id":"b", "report":{"table":1,"row":1,"column":1,"unit":"percent"},
             "output":{"sheet":"Data", "cell":"B1","unit":"fraction"}}
        self.check(0, a, b)
        b["output"]["cell"] = "C1"
        self.assertEqual(self.check(1, b)["counts"]["unverified"], 1)

    def test_pdf(self):
        from pypdf import PdfWriter
        from pypdf.generic import NameObject, DictionaryObject, DecodedStreamObject
        self.report = self.base / "paper.pdf"
        writer = PdfWriter()
        writer.add_blank_page(width=400, height=500)
        page = writer.add_blank_page(width=400, height=500)
        n = NameObject
        font = DictionaryObject({n("/Type"): n("/Font"), n("/Subtype"): n("/Type1"), n("/BaseFont"): n("/Helvetica")})
        page[n("/Resources")] = DictionaryObject({n("/Font"): DictionaryObject({n("/F1"):font})})
        st = DecodedStreamObject()
        st.set_data(b"BT /F1 12 Tf 20 400 Td (MAE: 71.59) Tj ET")
        page[n("/Contents")] = writer._add_object(st)
        writer.write(str(self.report))
        a = claim(places=2)
        a["report"]["page"] = 2
        self.check(0, a)
        a["report"]["page"] = 1
        self.assertEqual(self.check(1, a)["counts"]["unverified"], 1)


if __name__ == "__main__":
    unittest.main()
