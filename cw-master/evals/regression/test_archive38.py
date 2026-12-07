"""Read-only submission checks on synthetic in-memory archive members."""
from io import BytesIO
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

from pypdf import PdfWriter

SCRIPTS = next(p / "scripts" for p in Path(__file__).resolve().parents
               if (p / "scripts/check_submission.py").is_file())
sys.path.insert(0, str(SCRIPTS))
import check_submission as checks


def package(files):
    buf = BytesIO()
    with ZipFile(buf, "w", compression=ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


def office(part, content=b"<root/>"):
    return package({"[Content_Types].xml": b"<Types/>", "_rels/.rels": b"<Relationships/>",
                    part: content})


def pdf():
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=150)
    writer.add_metadata({"/Author": "PrivateAuthor38"})
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


class Archive38(unittest.TestCase):
    def audit(self, files, *, manifest=True, anonymous=False, inspect=False, budget=None):
        data = package(files)
        source = BytesIO(data)
        audit = checks.Audit(anonymous, inspect)
        if budget is not None:
            audit.budget = budget
        audit.package(source, "CW.zip", ".zip", list(files) if manifest else None)
        self.assertEqual(source.getvalue(), data)
        self.assertNotIn("PrivateAuthor38", repr(audit.errors + audit.warnings))
        return audit

    def test_corrupt_documents_with_valid_container_crc(self):
        files = {"docs/report." + ext: b"not a document" for ext in ("docx", "XLSX", "pptx", "PDF")}
        for declared in (False, True):
            result = self.audit(files, manifest=declared)
            self.assertEqual({e["file"] for e in result.errors}, {"CW.zip/" + n for n in files})

    def test_valid_direct_members_and_privacy(self):
        files = {"a" + ext: office(part) for ext, part in checks.OFFICE.items()}
        files["figures/Summary.pdf"] = pdf()
        result = self.audit(files, inspect=True)
        self.assertFalse(result.errors + result.warnings)
        result = self.audit(files, anonymous=True, inspect=True)
        self.assertFalse(result.errors)
        self.assertIn({"file": "CW.zip/figures/Summary.pdf", "issue": "pdf_descriptive_metadata"},
                      result.warnings)

    def test_markers_are_not_a_page_tree(self):
        files = {"memo.pdf": b"%PDF-1.7\n" + b"a" * 5000 + b"\n%%EOF\n"}
        self.assertFalse(self.audit(files).errors)
        self.assertTrue(self.audit(files, inspect=True).errors)
        self.assertTrue(self.audit({"bad.pdf": files["memo.pdf"] + b"x" * 3000}).errors)

    def test_inner_structure_and_unsafe_xml(self):
        files = {"a.docx": office("word/document.xml", b"<invalid>"),
                 "b.xlsx": office("xl/workbook.xml", b"<!DOCTYPE a><a/>"),
                 "c.pptx": package({"notes.xml": "<a/>"})}
        self.assertEqual({e["issue"] for e in self.audit(files).errors},
                         {"bad_office_xml", "office_xml_scan_incomplete", "missing_office_structure"})

    def test_size_and_cumulative_expansion_limits(self):
        doc = office("word/document.xml")
        files = {"a.docx": doc, "b.pdf": pdf()}
        with patch.object(checks, "MAX_BUFFERED_MEMBER", 16):
            self.assertEqual(len(self.audit(files, inspect=True).errors), 2)
            self.assertFalse(self.audit({"b.pdf": files["b.pdf"]}).errors)
        result = self.audit({"a.docx": doc}, budget=len(doc))
        self.assertEqual(result.errors, [{"file": "CW.zip/a.docx",
                                          "issue": "expanded_size_limit_unverified"}])

    def test_no_recursive_descent_or_code_execution(self):
        files = {"src.py": b"raise RuntimeError()", "inner.zip": package({"invalid.pdf": b"x"})}
        result = self.audit(files)
        self.assertFalse(result.errors)
        self.assertEqual(result.warnings, [{"file": "CW.zip/inner.zip",
                                            "issue": "nested_archive_manual_review"}])

    def test_requested_pdf_parser_absent_is_not_a_pass(self):
        files = {"paper.pdf": pdf()}
        with patch.dict(sys.modules, {"pypdf": None}):
            result = self.audit(files, inspect=True)
        self.assertEqual(result.errors[0]["issue"], "pypdf_unavailable_manual_open_required")


if __name__ == "__main__":
    unittest.main()
