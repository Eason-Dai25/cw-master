"""Synthetic fixtures for explicit section checks, without coursework data."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from docx import Document
from pypdf import PdfWriter
from test_edits import make_pdf

HERE = Path(__file__).resolve().parent
SCRIPT = next(p for p in HERE.parents if (p / "scripts/preflight.py").is_file()) / "scripts/preflight.py"


class SectionChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def plain(self, text, ext=".txt"):
        path = self.root / ("PrivateFile" + ext)
        path.write_text(text, "utf-8")
        return path

    def pdf(self, *pages):
        path = self.root / "PrivateFile.pdf"
        writer = PdfWriter()
        for i, lines in enumerate(pages):
            single = self.root / f"part{i}.pdf"
            make_pdf(single, ") Tj 0 -16 Td (".join(lines))
            writer.append(str(single))
        writer.write(str(path))
        return path

    def check(self, code, paths, *titles):
        args = [item for title in titles for item in ("--section", title)]
        before = [(p.read_bytes(), p.stat().st_mtime_ns) for p in paths]
        result = subprocess.run([sys.executable, "-B", SCRIPT, *args, *paths], capture_output=True)
        self.assertEqual(result.returncode, code, (result.stdout, result.stderr))
        self.assertNotIn(b"private", (result.stdout + result.stderr).lower())
        self.assertEqual(before, [(p.read_bytes(), p.stat().st_mtime_ns) for p in paths])
        if code == 2:
            return
        data = json.loads(result.stdout)
        self.assertFalse(data["submission_assessed"])
        return [[(f["where"], f["issue"], f.get("related")) for f in row["findings"]]
                for row in data["files"]]

    def test_opt_in_repeated_arguments_and_independent_files(self):
        a = self.plain("2.1   PrivateTitle\n2.2 Notes\nPrivateAnswer\n")
        b = self.plain("## 2.1 PrivateTitle\nPrivateAnswer", ".md")
        self.assertEqual(self.check(0, [a, b]), [[], []])
        self.assertEqual(self.check(1, [a, b], "2.1 privatetitle", "2.2 Notes"), [
            [("line:1", "check_section_text", "section:1")],
            [("file", "check_section_heading", "section:2")]])

    def test_exact_heading_and_numbered_boundary(self):
        path = self.plain("See 2.1 PrivateTitle\n2.1 PrivateTitle .... 8\n2.1 PrivateTitle\n"
                          "第 2 页\n2.2 Discussion\nPrivateAnswer")
        self.assertEqual(self.check(1, [path], "2.1 PrivateTitle"),
                         [[("line:3", "check_section_text", "section:1")]])

    def test_markdown_image_and_code_require_review(self):
        path = self.plain("## **说明**\n![PrivateCaption](plot.png)\n~~~\nPrivateCode\n~~~\n"
                          "## 其他\nPrivateAnswer", ".md")
        self.assertEqual(self.check(1, [path], "说明"), [[("line:1", "check_section_text", "section:1")]])

    def test_word_body_only_and_styled_boundary(self):
        doc = Document()
        doc.sections[0].header.paragraphs[0].text = "PrivateHeader"
        doc.sections[0].footer.paragraphs[0].text = "PrivateFooter"
        doc.add_paragraph("Private").add_run("Title")
        doc.add_page_break()
        doc.add_heading("Notes", level=2)
        doc.add_paragraph("PrivateAnswer")
        path = self.root / "PrivateFile.docx"
        doc.save(path)
        self.assertEqual(self.check(1, [path], "PrivateTitle", "PrivateHeader", "Notes"), [[
            ("document:p1", "check_section_text", "section:1"),
            ("file", "check_section_heading", "section:2")]])

    def test_pdf_running_edges_and_appendix(self):
        path = self.pdf(["PrivateHeader / 1", "2.1  PrivateTitle", "PrivateFooter", "Page 1 of 2"],
                        ["PrivateHeader / 2", "Appendix B. Records", "PrivateAnswer", "PrivateFooter", "2"])
        self.assertEqual(self.check(1, [path], "2.1 PrivateTitle"),
                         [[("page:1", "check_section_text", "section:1")]])

    def test_pdf_answer_can_start_on_next_page(self):
        path = self.pdf(["PrivateHeader / 1", "PrivateTitle", "1"],
                        ["PrivateHeader / 2", "PrivateAnswer", "Appendix B", "2"])
        self.assertEqual(self.check(0, [path], "PrivateTitle"), [[]])

    def test_pdf_running_title_is_not_a_body_heading(self):
        path = self.pdf(["PrivateTitle", "PrivateBodyA"], ["PrivateTitle", "PrivateBodyB"])
        self.assertEqual(self.check(1, [path], "PrivateTitle"),
                         [[("file", "check_section_heading", "section:1")]])

    def test_pdf_no_extractable_text(self):
        path = self.pdf([])
        self.assertEqual(self.check(1, [path], "PrivateTitle"), [[
            ("page:1", "no_readable_text", None), ("file", "check_section_heading", "section:1")]])

    def test_repeated_heading_does_not_hide_empty_last_occurrence(self):
        path = self.plain("PrivateTitle\nPrivateAnswer\nPrivateTitle\n")
        self.assertEqual(self.check(1, [path], "PrivateTitle"),
                         [[("line:3", "check_section_text", "section:1")]])

    def test_reject_blank_section_without_echo(self):
        self.check(2, [self.plain("PrivateAnswer")], "PrivateTitle", "  ")


if __name__ == "__main__":
    unittest.main()
