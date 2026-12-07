"""Temporary local fixtures, no real coursework. Run with python -B test_edits.py."""
import hashlib
from importlib.util import find_spec
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "verify_edits.py"
if not SCRIPT.exists():
    SCRIPT = HERE.parent / "scripts" / "verify_edits.py"


def make_pdf(path, text):
    stream = ("BT /F1 12 Tf 40 240 Td (" + text + ") Tj ET").encode()
    objects = [b"<</Type /Catalog /Pages 2 0 R>>",
               b"<</Type /Pages /Kids [3 0 R] /Count 1>>",
               b"<</Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] /Resources <</Font <</F1 4 0 R>>>> /Contents 5 0 R>>",
               b"<</Type /Font /Subtype /Type1 /BaseFont /Helvetica>>",
               b"<</Length %d>>\nstream\n" % len(stream) + stream + b"\nendstream"]
    data = b"%PDF-1.4\n"
    offsets = []
    for index, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data += b"%d 0 obj\n" % index + obj + b"\nendobj\n"
    position = len(data)
    data += b"xref\n0 6\n0000000000 65535 f \n"
    for off in offsets:
        data += b"%010d 00000 n \n" % off
    data += b"trailer\n<</Size 6 /Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % position
    path.write_bytes(data)


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.a, self.b, self.plan = [self.root / s for s in ("a.txt", "b.txt", "plan.json")]
        self.edit = {"id": "F1", "old": "68%", "new": "69%"}
        self.original = "SensitiveWord\nValidation 68%\nFinal 68%\nHoldout sealed"
        self.final = self.original.replace("Validation 68%", "Validation 69%")
        self.a.write_text(self.original, encoding="utf8")
        self.b.write_text(self.final, encoding="utf8")

    def run_check(self, rc, edits, **kw):
        raw = edits if isinstance(edits, str) else json.dumps(dict(edits=edits, **kw))
        self.plan.write_text(raw, encoding="utf8")
        files = self.a, self.b, self.plan
        snapshot = lambda: [hashlib.sha256(p.read_bytes()).digest() for p in files]
        initial = snapshot()
        p = subprocess.run([sys.executable, "-B", SCRIPT, *files], capture_output=True)
        self.assertEqual(p.returncode, rc, (p.stdout, p.stderr))
        self.assertNotIn(b"SensitiveWord", p.stdout + p.stderr)
        self.assertEqual(initial, snapshot())
        return json.loads(p.stdout)

    def test_position_and_context(self):
        self.run_check(0, [dict(self.edit, paragraph=2)], protected=["Holdout sealed"])
        self.run_check(0, [dict(self.edit, context="Validation")])
        self.run_check(1, [dict(self.edit, paragraph=3)])
        self.run_check(1, [dict(self.edit, page=1)])
        self.assertEqual(self.run_check(1, [self.edit])["edits"][0]["reason"], "ambiguous_baseline")

    def test_protected(self):
        data = self.run_check(1, [dict(self.edit, paragraph=2)], protected=["68%"])
        self.assertEqual(data["protected"][0]["status"], "review")

    def test_other_changes_and_manual(self):
        self.b.write_text(self.final + " wrong", encoding="utf8")
        other = self.run_check(1, [dict(self.edit, paragraph=2), {"id": "R", "manual": True}])
        self.assertEqual([e['status'] for e in other['edits']], ["local_text_matched", "review"])
        self.assertFalse(other["matches_expected_body"])

    def test_no_change_and_movement(self):
        self.b.write_text(self.original + "\n", encoding="utf8")
        self.assertFalse(self.run_check(1, [dict(self.edit, paragraph=2)])["body_changed"])
        self.b.write_text("NEW\n" + self.original + "\n69%", encoding="utf8")
        self.run_check(1, [dict(self.edit, paragraph=2)])

    def test_delete_and_replace(self):
        self.b.write_text(self.final.replace("Final 68%\n",""), encoding="utf8")
        self.run_check(0, [dict(self.edit, paragraph=2), {"id":"remove","old":"Final 68%","new":""}])

    def test_overlapping(self):
        self.run_check(1, [dict(self.edit, paragraph=2), {"id":"X","old":"Validation 68%","new":"Test 69%"}])

    def test_invalid_plan(self):
        for plan in ('{"edits":[],"edits":[]}', [self.edit, self.edit], [], [dict(self.edit, old="")],
                     [dict(self.edit, paragraph=True)], [dict(self.edit, old="69%")]):
            self.run_check(2, plan)

    @unittest.skipUnless(find_spec("docx"), "requires python-docx for test fixtures")
    def test_docx_body_table_and_footer(self):
        from docx import Document
        self.a, self.b = self.a.with_suffix(".docx"), self.b.with_suffix(".docx")
        doc = Document()
        doc.add_paragraph("SensitiveWord")
        cell = doc.add_table(rows=1, cols=1).cell(0, 0)
        cell.text = "Validation 68%"
        doc.save(self.a)
        doc.core_properties.title = "Changed file only"
        doc.save(self.b)
        self.run_check(1, [self.edit])
        cell.text = "Validation 69%"
        doc.save(self.b)
        self.run_check(0, [dict(self.edit, paragraph=2)])
        doc.sections[0].footer.paragraphs[0].text = "Unexpected"
        doc.save(self.b)
        self.assertIn("docx_related_parts_changed", self.run_check(1, [self.edit])["flags"])

    @unittest.skipUnless(find_spec("pypdf"), "requires pypdf")
    def test_pdf_and_blank_scan(self):
        self.a, self.b = self.a.with_suffix(".pdf"), self.b.with_suffix(".pdf")
        make_pdf(self.a, "SensitiveWord 68%")
        make_pdf(self.b, "SensitiveWord 69%")
        self.run_check(0, [dict(self.edit, page=1)])
        self.run_check(1, [dict(self.edit, page=2)])
        make_pdf(self.b, "")
        self.assertIn("pdf_blank_or_unreadable_page", self.run_check(1, [self.edit])["flags"])


if __name__ == "__main__":
    unittest.main()
