"""Synthetic fixtures for the read-only final-text check."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from test_edits import make_pdf

HERE = Path(__file__).resolve().parent
SCRIPT = next(p for p in HERE.parents if (p / "scripts/preflight.py").is_file()) / "scripts/preflight.py"


class TestPreflight(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def plain(self, text, name="PrivateToken.txt"):
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        return path

    def check(self, rc, *paths, no_site=False):
        def snapshot():
            return {p.name: (p.read_bytes(), p.stat().st_mtime_ns)
                    for p in self.root.iterdir() if p.is_file()}
        before = snapshot()
        cmd = [sys.executable, "-B"] + (["-S"] if no_site else [])
        proc = subprocess.run([*cmd, SCRIPT, *paths], capture_output=True)
        self.assertEqual(rc, proc.returncode, (proc.stdout, proc.stderr))
        self.assertEqual(before, snapshot())
        self.assertNotIn(b"PrivateToken", proc.stdout + proc.stderr)
        result = json.loads(proc.stdout)
        self.assertIn("images", result["manual"])
        self.assertEqual([row["index"] for row in result["files"]], list(range(1, len(paths) + 1)))
        return [{(f["where"], f["issue"]) for f in row.get("findings", [])} for row in result["files"]]

    def test_multiple_languages_and_private_output(self):
        a = self.plain("PrivateToken\n[Insert figure here]\n错误！未找到引用源。")
        b = self.plain("XXX is a variable\n姓名：【请填写姓名】", "other.txt")
        self.assertEqual(self.check(1, a, b), [
            {("line:2", "placeholder"), ("line:3", "broken_reference")},
            {("line:2", "placeholder")}])

    def test_markdown_examples(self):
        path = self.plain("# TODO lists\nUse \x60[TODO]\x60 for examples.\n~~~txt\n"
                          "TODO: PrivateToken\n[link](#missing)\n~~~\n    [TBD]\n", "a.md")
        self.check(0, path)

    def test_forward_and_missing_links(self):
        path = self.plain("[A](#分析-b)\n[B](#gone)\n# 分析 B\n<a id=\"ok\"></a>\n[C](#ok)", "a.md")
        self.assertEqual(self.check(1, path), [{("line:2", "check_internal_anchor")}])

    def test_docx_split_runs_footer_comments_and_track_changes(self):
        doc = Document()
        p = doc.add_paragraph("Error! Reference ")
        p.add_run("source not found.")
        p._p.append(OxmlElement("w:commentReference"))
        p._p.append(OxmlElement("w:del"))
        doc.sections[0].footer.paragraphs[0].text = "[待补充]"
        path = self.root / "a.docx"
        doc.save(path)
        self.assertEqual(self.check(1, path), [{("document:p1", issue) for issue in
                         ("broken_reference", "comment", "tracked_change")} | {("footer1:p1", "placeholder")}])

    def test_docx_bookmarks(self):
        doc = Document()
        for value, tag, attr in ((" REF good ", "fldSimple", "instr"),
                                 ("good", "bookmarkStart", "name"),
                                 ("missing", "hyperlink", "anchor")):
            el = OxmlElement("w:" + tag)
            el.set(qn("w:" + attr), value)
            doc.add_paragraph("PrivateToken")._p.append(el)
        path = self.root / "a.docx"
        doc.save(path)
        self.assertEqual(self.check(1, path), [{("document:p3", "check_internal_anchor")}])

    def test_untrusted_xml(self):
        path = self.root / "a.docx"
        with ZipFile(path, "w") as z:
            z.writestr("word/document.xml", '<!DOCTYPE document><document><body/></document>')
        self.check(2, path)

    def test_pdf_text_and_image_only(self):
        a, b = self.root / "a.pdf", self.root / "b.pdf"
        make_pdf(a, "PrivateToken Error! Bookmark not defined.")
        make_pdf(b, "")
        self.assertEqual(self.check(1, a, b), [{("page:1", "broken_reference")},
                                             {("page:1", "no_readable_text")}])

    def test_missing_pdf_reader(self):
        a = self.root / "a.pdf"
        make_pdf(a, "PrivateToken")
        self.assertEqual(self.check(1, a, no_site=True), [{("file", "pdf_reader_unavailable")}])

    def test_unsupported_path_and_partial_result(self):
        other = self.plain("[TODO]", "a.csv")
        bad = self.plain("PrivateToken", "a.docx")
        self.assertEqual(self.check(2, self.root, other, bad, self.plain("TBD"))[-1],
                         {("line:1", "placeholder")})

    def test_limit_warnings(self):
        flags = self.check(1, self.plain("[TODO]\n" * 101))[0]
        self.assertEqual(len(flags), 101)
        self.assertIn(("file", "more_findings_possible"), flags)


if __name__ == "__main__":
    unittest.main()
