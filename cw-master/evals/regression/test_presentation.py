"""Isolated presentation audit tests, using only the Python standard library."""
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZipFile
import json
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "check_presentation.py"
if not SCRIPT.exists():
    SCRIPT = HERE.parent / "scripts" / "check_presentation.py"

P = "http://schemas.openxmlformats.org/presentationml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS = f'xmlns:p="{P}" xmlns:a="{A}" xmlns:r="{R}"'


def rel(*links):
    return '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + ''.join(
        f'<Relationship Id="{i}" Type="{R}/{typ}" Target="{path}"/>' for i, typ, path in links) + '</Relationships>'


def notes(body, kind="body"):
    def shape(ph, text):
        field = f'<p:ph type="{ph}"/>' if ph else ""
        return (f'<p:sp><p:nvSpPr><p:nvPr>{field}</p:nvPr></p:nvSpPr><p:txBody><a:p>'
                f'<a:r><a:t>{escape(text)}</a:t></a:r></a:p></p:txBody></p:sp>')
    return (f'<p:notes {NS}><p:cSld><p:spTree>' + shape("sldNum", "SecretStudent 457")
            + shape("ftr", "SecretStudent") + shape(kind, body) + '</p:spTree></p:cSld></p:notes>')


def deck():
    return {
        "[Content_Types].xml": '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>',
        "_rels/.rels": rel(("r", "officeDocument", "ppt/presentation.xml")),
        "ppt/presentation.xml": f'<p:presentation {NS}><p:sldIdLst><p:sldId id="256" r:id="r7"/><p:sldId id="257" r:id="r9"/></p:sldIdLst></p:presentation>',
        "ppt/_rels/presentation.xml.rels": rel(("r9", "slide", "/ppt/slides/slide9.xml"), ("r7", "slide", "slides/slide7.xml")),
        "ppt/slides/slide7.xml": f'<p:sld {NS}/>',
        "ppt/slides/slide9.xml": f'<p:sld {NS} show="0"/>',
        "ppt/slides/_rels/slide7.xml.rels": rel(("r1", "notesSlide", "../notesSlides/notesSlide2.xml")),
        "ppt/slides/_rels/slide9.xml.rels": rel(("r2", "notesSlide", "/ppt/notesSlides/notesSlide4.xml")),
        "ppt/notesSlides/notesSlide2.xml": notes("SecretStudent test 你好"),
        "ppt/notesSlides/notesSlide4.xml": notes("Extra hidden words"),
    }


class TestDeck(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.file = self.base / "课程展示.pptx"
        self.parts = deck()

    def check(self, rc, *args, script=None):
        with ZipFile(self.file, "w") as z:
            for name, xml in self.parts.items():
                z.writestr(name, xml.encode("utf8"))
        before = self.file.read_bytes()
        cmd = [sys.executable, "-B", str(SCRIPT), str(self.file), *args]
        if script is not None:
            p = self.base / "script.json"
            p.write_text(json.dumps(script), encoding="utf8")
            cmd += ["--script-json", str(p)]
        run = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(run.returncode, rc, (run.stdout, run.stderr))
        self.assertNotIn("SecretStudent", run.stdout + run.stderr)
        self.assertNotIn("Extra hidden words", run.stdout + run.stderr)
        self.assertEqual(before, self.file.read_bytes())
        return json.loads(run.stdout)

    def test_order_hidden_body_and_time(self):
        result = self.check(0, "--expected-slides", "2", "--english-wpm", "120", "--chinese-cpm", "240",
                            "--extra-seconds", "10", "--limit-seconds", "11.5",
                            script=["SecretStudent   test 你好", "Extra hidden words"])
        self.assertEqual([result[k] for k in ("physical", "counted", "words", "han", "estimated_seconds")],
                         [2, 1, 2, 2, 11.5])
        self.assertEqual([row["script"] for row in result["slides"]], ["match", "match"])
        self.assertFalse(result["incomplete"])

    def test_include_hidden_limit(self):
        r = self.check(1, "--include-hidden", "--limit-seconds", "1", "--expected-slides", "1")
        self.assertEqual(r["words"], 5)
        self.assertEqual(r["issues"], ["slide_count_mismatch", "estimate_above_limit"])

    def test_external_script(self):
        self.assertIn("script_diff:1", self.check(1, script=["Wrong", None])["issues"])
        self.assertIn("script_count_mismatch_no_alignment", self.check(1, script=["A"])["issues"])
        self.check(2, script=[0, 1])

    def test_missing_and_placeholder(self):
        self.parts["ppt/notesSlides/notesSlide2.xml"] = notes("Click to add notes")
        self.assertIn("missing_notes:1", self.check(1, "--require-notes")["issues"])
        del self.parts["ppt/slides/_rels/slide7.xml.rels"]
        self.assertIn("timing_incomplete", self.check(1, "--limit-seconds", "999")["issues"])
        self.assertTrue(self.check(0)["incomplete"])

    def test_invalid_and_special_notes(self):
        self.parts["ppt/notesSlides/notesSlide2.xml"] = notes("Custom text", "")
        self.assertIn("nonstandard_notes_review:1", self.check(0)["warnings"])
        self.parts["ppt/notesSlides/notesSlide2.xml"] = notes("é")
        self.assertIn("other_language_or_symbols:1", self.check(0)["warnings"])
        self.check(2, "--english-wpm", "0")
        self.check(2, "--limit-seconds", "nan")
        self.check(2, "--extra-seconds", "-1")

    def test_split_runs(self):
        key = "ppt/notesSlides/notesSlide2.xml"
        self.parts[key] = self.parts[key].replace("SecretStudent test 你好", "Secret</a:t></a:r><a:r><a:t>Student test 你好")
        self.assertEqual(self.check(0, script=["SecretStudent test 你好", None])["words"], 2)

    def test_unsafe_archive_xml(self):
        self.parts["../escape"] = "bad"
        self.check(2)
        self.assertFalse((self.base.parent / "escape").exists())
        del self.parts["../escape"]
        self.parts["ppt/notesSlides/notesSlide2.xml"] = "<!DOCTYPE root><root/>"
        self.assertEqual(self.check(2)["issue"], "xml_doctype")

    def test_bad_targets(self):
        key = "ppt/slides/_rels/slide7.xml.rels"
        for target in ("https://example.com/notes.xml", "../../../bad.xml", "../notesSlides/missing.xml"):
            self.parts[key] = rel(("rel", "notesSlide", target))
            self.check(2)
        self.parts[key] = rel(("foo", "notesSlide", "../notesSlides/notesSlide2.xml"),
                              ("bar", "notesSlide", "../notesSlides/notesSlide4.xml"))
        self.assertEqual(self.check(2)["issue"], "ambiguous_notes")

    def test_all_hidden(self):
        self.parts["ppt/slides/slide7.xml"] = f'<p:sld {NS} show="false"/>'
        self.assertIn("no_counted_slides", self.check(1)["issues"])


if __name__ == "__main__":
    unittest.main()
