"""Synthetic English and Chinese decision checks. Never read user files."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from docx import Document
from test_edits import make_pdf

HERE = Path(__file__).resolve().parent
SCRIPTS = next(p/"scripts" for p in HERE.parents if (p/"scripts/semantic_math.py").is_file())
sys.path.insert(0, str(SCRIPTS))
import preflight
from check_joint import check


class TextMath(unittest.TestCase):
    def read(self, text):
        hits = []
        c = preflight.Claims()
        preflight.check_plain(text, True, lambda *args: hits.append(args), c)
        return c.math.summary(), hits

    def test_binary(self):
        for s in ("The model fails the joint test in 20 of 100 draws. Its success rate is 90%.",
                  "20 out of 100 attempts failed, a success rate of 90%.",
                  "In 100 trials, 20 failed. The success rate was 90%.",
                  "The system failed 20 times in 100 tests. Its pass rate was 90%.",
                  "The 100 follow-up calls had 20 failures, so the success rate was 90%.",
                  "100 次中失败 20 次，成功率 90%。", "共100次试验，其中20次失败，成功率为90%。"):
            with self.subTest(s=s):
                self.assertEqual(self.read(s)[1], [("line:1","check_arithmetic_rate")])
                result, flags = self.read(s.replace("90%","80%"))
                self.assertFalse(flags)
                self.assertEqual(result["by_kind"], {"rate":1})

    def test_direct_and_rounded(self):
        text = "1 of 3 trials failed. The failure rate is 33.3%.\n16 次中成功 1 次，成功率 6.3％。"
        result, hits = self.read(text)
        self.assertEqual((result["checked"], hits), (2, []))
        self.assertTrue(self.read(text.replace("6.3", "6.2"))[1])

    def test_zero_out_of_range_and_other_outcomes(self):
        for text in ("0次中成功0次，成功率0%。","12次中13次失败，成功率0%。",
                     "还有待定。10次中3次失败，成功率70%。","About 20 of 100 runs failed. Its success rate is 70%."):
            result,hits = self.read(text)
            self.assertEqual((result["checked"],result["unverified"]),(0,1))
            self.assertEqual(hits[0][1], "check_arithmetic_context")

    def test_relative_change_and_points(self):
        result,hits = self.read("From 40% to 50%, an increase of 10 percentage points.\n"
                                "从40%升至50%，增长25%。\nFrom 50% to 40%, a decrease of 20%.")
        self.assertEqual((result["by_kind"],hits),({"change":3},[]))
        self.assertEqual(self.read("从40%升至50%，增长10%。")[1][0][1],"check_arithmetic_change")
        self.assertTrue(self.read("从40%降至50%，增长25%。")[1])
        self.assertTrue(self.read("From 50% to 40%, a rise of 10 pp.")[1])

    def test_zero_base(self):
        self.assertEqual(self.read("From 0% to 5%, a rise of 5%.")[0]["unverified"],1)
        self.assertEqual(self.read("从0%到5%，提高5个百分点。")[0]["checked"],1)

    def test_boundary_and_inclusive(self):
        result,hits = self.read("85% 高于 85%。\n85% 不低于 85%。\n85% is at least 85%.\n"
                                "85% exceeds the threshold of 85%.\n79% is below 80%.")
        self.assertEqual(result["checked"],5)
        self.assertEqual([r[0] for r in hits],["line:1","line:4"])

    def test_unrelated_and_markdown_code(self):
        self.assertEqual(self.read("20 of 100 runs failed.\nThe success rate is 90%.\n"
                                   "Group A failed 2 of 10 trials. Group B's success rate was 96%.\n"
                                   "~~~\n85% 高于 85%。\n~~~\nReported 90% with a 95% interval.")[0]["checked"],0)

    def test_safety_limits(self):
        self.assertEqual(self.read("A" * 16385+"80%")[1][0][1],"arithmetic_text_limit")
        self.assertEqual(self.read("From 0.00000001% to 999999999999%, an increase of 0.00000001%.")[0]["checked"],1)

    def test_office_pdf_and_privacy(self):
        with tempfile.TemporaryDirectory(dir=HERE) as t:
            d=Document()
            d.add_paragraph("PrivateText 100次中20次失败，成功率90%。")
            f=Path(t)/"private.docx"
            d.save(f)
            g=Path(t)/"private.pdf"
            make_pdf(g,"1 of 4 runs failed. Its success rate was 80%.")
            p=subprocess.run([sys.executable,"-B",SCRIPTS/"preflight.py",f,g], capture_output=True)
            self.assertEqual(p.returncode,1)
            self.assertNotIn(b"private", (p.stdout+p.stderr).lower())
            data=json.loads(p.stdout)
            self.assertEqual([row["arithmetic"]["checked"] for row in data["files"]],[1,1])
            self.assertEqual([row["findings"][0]["where"] for row in data["files"]],["document:p1","page:1"])
            self.assertFalse(data["submission_assessed"])


class Joint(unittest.TestCase):
    def setUp(self):
        self.base=dict(total=100,wins=[90,90],minimum_percent=85)

    def test_bounds_and_overlap(self):
        result=check(self.base)
        self.assertEqual((result["lower"],result["upper"],result["decision"]),(80,90,"undetermined"))
        for counts, expected in (({"11":80,"10":10,"01":10},"not_met"),({"11":90,"00":10},"met")):
            self.assertEqual(check(dict(self.base,patterns=counts))["decision"],expected)

    def test_boundaries(self):
        for threshold, strict, decision in ((80,False,"met"),(80,True,"undetermined"),
                                            (90,True,"not_met"),(Decimal("90.01"),False,"not_met")):
            self.assertEqual(check(dict(self.base, minimum_percent=threshold,strict=strict))["decision"],decision)

    def test_three_conditions(self):
        r=check(dict(total=10,wins=[8,9,9],minimum_percent=60))
        self.assertEqual((r["lower"],r["upper"],r["decision"]),(6,8,"met"))
        self.assertTrue(check(dict(self.base,wins=[90,0]))["exact"])

    def test_bad_counts(self):
        for opts in ({"patterns":{"11":89,"00":11}},{"patterns":{"10":10}},{"patterns":{"21":100}},
                     {"wins":[-1,1]}, {"total":0},{"strict":1},{"wins":[True,False]},{"minimum_percent":101}):
            with self.assertRaises(ValueError):
                check(dict(self.base,**opts))

    def test_cli(self):
        for raw,rc in ((json.dumps(self.base),1),('{"total":1,"total":2}',2),
                       (json.dumps(dict(self.base,minimum_percent=95)),0)):
            p=subprocess.run([sys.executable,"-B",SCRIPTS/"check_joint.py"],input=raw.encode(),capture_output=True)
            self.assertEqual(p.returncode,rc)
            json.loads(p.stdout)


if __name__ == "__main__":
    unittest.main()
