"""Run with python -B test_submission.py. No user files or external services."""
from io import BytesIO
from pathlib import Path
import json
import stat
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "check_submission.py"
if not SCRIPT.exists():
    SCRIPT = HERE.parent / "scripts" / "check_submission.py"


def archive(parts):
    out = BytesIO()
    with ZipFile(out, "w") as z:
        for name, text in parts.items():
            z.writestr(name, text)
    return out.getvalue()


def office(main, text, **parts):
    return archive({"[Content_Types].xml": "<Types/>", "_rels/.rels": "<Relationships/>",
                    main: text, **parts})


class SubmissionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "CW"
        self.root.mkdir()
        self.plan = self.root.parent / "plan.json"

    def run_check(self, required, status, anonymous=False, archives=None):
        data = {"required": required}
        if archives is not None:
            data["archives"] = archives
        self.plan.write_text(json.dumps(data), encoding="utf8")
        cmd = [sys.executable, "-B", str(SCRIPT), str(self.root), str(self.plan)]
        if anonymous:
            cmd.append("--anonymous")
        result = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        self.assertNotIn("SecretIdentity", result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_plan_exact_and_case(self):
        (self.root / "Memo.txt").write_bytes(b"one")
        self.run_check(["Memo.txt"], 0)
        result = self.run_check(["memo.txt", "other.pdf"], 1)
        self.assertEqual({e["issue"] for e in result["errors"]},
                         {"case_or_normalization_mismatch", "missing_file"})

    def test_empty_and_extra(self):
        (self.root / "empty").touch()
        (self.root / "old.txt").write_bytes(b"old")
        self.assertEqual(len(self.run_check(["empty"], 1)["errors"]), 2)

    def test_invalid_manifests(self):
        for names in ([], ["../draft.txt"], ["C:/report.pdf"], ["a", "A"], ["CON.dat"]):
            self.run_check(names, 2)
        self.plan = self.root / "bad.json"
        self.run_check(["a"], 2)

    def test_pdf(self):
        f = self.root / "paper.pdf"
        f.write_bytes(b"junk")
        self.run_check([f.name], 1)
        f.write_bytes(b"%PDF-1.5\n%%EOF\n")
        self.assertTrue(self.run_check([f.name], 0, True)["warnings"])

    def test_zip_inventory(self):
        f = self.root / "src.zip"
        f.write_bytes(archive({"src/main.py": "pass"}))
        self.run_check([f.name], 0, archives={f.name: ["src/main.py"]})
        self.run_check([f.name], 1, archives={f.name: ["main.py"]})
        f.write_bytes(b"broken")
        self.run_check([f.name], 1)

    def test_zip_paths_links_and_crc(self):
        f = self.root / "code.zip"
        link = ZipInfo("link")
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        for parts in ({"../outside": "x"}, {"a:b": "x"}, {"src/Main": "x", "src/main": "y"},
                      {"a": "x", "a/b": "y"}, {link: "../bad"}):
            f.write_bytes(archive(parts))
            self.run_check([f.name], 1)
        f.write_bytes(archive({"a": "goodABC"}).replace(b"goodABC", b"badZABC"))
        self.run_check([f.name], 1)

    def test_office_warnings_read_only(self):
        samples = {
            "a.docx": office("word/document.xml", "<doc><ins/><vanish/></doc>",
                             **{"docProps/core.xml": "<doc><creator>SecretIdentity</creator></doc>",
                                "word/comments.xml": "<comments/>"}),
            "b.xlsx": office("xl/workbook.xml", '<book><sheet state="veryHidden"/></book>'),
            "c.pptx": office("ppt/presentation.xml", "<p/>",
                              **{"ppt/notesSlides/notesSlide1.xml": "<n>SecretIdentity</n>"})}
        for name, buf in samples.items():
            (self.root / name).write_bytes(buf)
        self.assertEqual(self.run_check(list(samples), 0)["warnings"], [])
        self.assertEqual({w["issue"] for w in self.run_check(list(samples), 0, True)["warnings"]},
                         {"author_or_organization", "comments_or_people", "revisions_or_comments",
                          "hidden_content", "speaker_notes"})
        for name, buf in samples.items():
            self.assertEqual((self.root / name).read_bytes(), buf)

    def test_invalid_office(self):
        f = self.root / "bad.docx"
        for buf in (archive({"a": "x"}), office("word/document.xml", "<doc>")):
            f.write_bytes(buf)
            self.run_check([f.name], 1)

    def test_nested_privacy(self):
        f = self.root / "bundle.zip"
        f.write_bytes(archive({"a.docx": office("word/document.xml", "<doc><del/></doc>")}))
        result = self.run_check([f.name], 0, True)
        self.assertEqual(result["warnings"][0]["issue"], "revisions_or_comments")


if __name__ == "__main__":
    unittest.main()
