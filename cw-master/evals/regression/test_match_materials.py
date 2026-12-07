"""Exercise the locator with synthetic excerpts and inert notebook cells."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
SCRIPT = (HERE.parents[1] if HERE.name == "regression" else HERE.parent) / "scripts" / "match_materials.py"
BASE = dict(course="EX101", term="2026-S1", week="5", source="W5.pdf",
            location="p.8", text="样本标准差 n−1")


class Materials(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name)
        self.data = dict(course="EX101", term="2026-S1", materials=[BASE],
                         questions={"Q2": dict(week="5", terms=["样本标准差", "ddof"])})

    def call(self, code=0, raw=None, file=False):
        blob = raw or json.dumps(self.data, ensure_ascii=False).encode()
        if file:
            (self.cwd / "in.json").write_bytes(blob)
        proc = subprocess.run([sys.executable, "-B", SCRIPT, "in.json" if file else "-"],
                              cwd=self.cwd, input=None if file else blob, capture_output=True, timeout=10)
        self.assertEqual(proc.returncode, code, proc.stderr)
        if code == 0:
            return json.loads(proc.stdout)
        self.assertFalse(proc.stdout)

    def test_course_term_and_week_precede_name(self):
        self.data["materials"] = [dict(BASE, term="2025-S1"), dict(BASE, course="XX101"),
                                  dict(BASE, week="6"), BASE]
        self.data["questions"]["Q3"] = dict(terms=["variance"])
        result = self.call(file=True)
        self.assertEqual(result["Q3"]["status"], "unlocated")
        q = result["Q2"]
        self.assertEqual((q["status"], q["hits"][0]["index"], q["hits"][0]["location"]),
                         ("candidate", 4, "p.8"))
        self.assertEqual([x["mismatch"] for x in q["excluded"]], [["term"], ["course"], ["week"]])
        self.data["materials"].pop()
        self.assertEqual(self.call()["Q2"]["status"], "unlocated")

    def test_ambiguity_is_preserved(self):
        self.data["materials"] += [dict(BASE, text="样本标准差 n"), dict(BASE, source="other.pdf")]
        q = self.call()["Q2"]
        self.assertEqual((q["status"], len(q["hits"])), ("review", 3))
        self.data["materials"] = [dict(BASE)]
        del self.data["materials"][0]["term"]
        del self.data["course"]
        q = self.call()["Q2"]
        self.assertEqual(q["status"], "review")
        self.assertEqual(q["hits"][0]["unknown"], ["course", "term"])

    def test_cell_order_no_outputs_execution_or_path_following(self):
        (self.cwd / "other.txt").write_text("secret", encoding="utf-8")
        cells = [dict(cell_type="raw", source="ddof"), dict(cell_type="markdown", source="Intro"),
                 dict(cell_type="code", execution_count=90, outputs=[{"text": "secret"}],
                      source=["open('sentinel','w')\n", "x.std(DDOF=1)"])]
        self.data["materials"] = [dict(course="EX101", term="2026-S1", week="5",
                                       source="other.txt", cells=cells)]
        self.data["questions"]["Q3"] = dict(terms=["secret"])
        result = self.call()
        self.assertEqual(result["Q3"]["hits"], [])
        self.assertEqual([h["location"] for h in result["Q2"]["hits"]], ["cell 3"])
        self.assertEqual(list(self.cwd.iterdir()), [self.cwd / "other.txt"])

    def test_reject_ambiguous_input(self):
        self.call(2, b'{"questions":{"Q2":{},"Q2":{}},"materials":[]}')
        self.data["materials"] = [dict(BASE, path="other.txt")]
        self.call(2)
        self.data["materials"] = []
        self.data["questions"]["Q2"]["terms"] = [" "]
        self.call(2)
