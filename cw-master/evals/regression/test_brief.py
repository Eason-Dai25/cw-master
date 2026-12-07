"""Synthetic subprocess tests for the optional console summary."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
SCRIPTS = next(d for d in (HERE, HERE.parent / "scripts", HERE.parents[1] / "scripts")
               if (d / "brief.py").is_file() and (d / "verify_edits.py").is_file())


class TestBrief(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.base = Path(work.name)

    def put(self, name, value):
        text = value if isinstance(value, str) else json.dumps(value)
        (self.base / name).write_text(text, encoding="utf-8")
        return name

    def call(self, *args, folder=SCRIPTS):
        return subprocess.run([sys.executable, "-B", str(folder / args[0]), *args[1:]],
                              cwd=self.base, capture_output=True)

    def compare(self, rc, *args, same=False):
        original = self.call(*args)
        before = {p: p.read_bytes() for p in self.base.rglob("*") if p.is_file()}
        brief = self.call("brief.py", *args)
        self.assertEqual(before, {p: p.read_bytes() for p in self.base.rglob("*") if p.is_file()})
        self.assertEqual(original.returncode, rc, original.stdout)
        self.assertEqual((brief.returncode, brief.stderr), (rc, original.stderr))
        if same:
            self.assertEqual(brief.stdout, original.stdout)
            return
        self.assertLess(len(brief.stdout), len(original.stdout) * 0.5)
        return json.loads(original.stdout), json.loads(brief.stdout)

    def test_results(self):
        self.put("report.txt", "Score 4")
        self.put("data.json", {"x": 4, "y": 5})
        claims = [dict(id=str(i), report=dict(label="Score", unit="score"),
                       output=dict(path=[key], unit="score"))
                  for i, key in enumerate(["x"] * 100 + ["y", "z"])]
        args = ("verify_results.py", "report.txt", "data.json", "plan.json")
        self.put("plan.json", dict(claims=claims))
        full, brief = self.compare(1, *args)
        self.assertEqual(brief["claims"], full["claims"][-2:])
        self.assertEqual(brief["counts"], full["counts"])
        self.assertEqual(brief["brief"]["omitted"], {"claims": 100})
        self.assertEqual(brief["brief"]["matched_groups"][0]["declared_context"], [])
        self.put("plan.json", dict(claims=claims[:1]))
        self.compare(0, *args, same=True)
        self.compare(2, "verify_results.py", "missing", "data.json", "plan.json", same=True)
        self.compare(2, "verify_results.py", same=True)

    def test_edits(self):
        self.put("a.txt", "old\n" * 80)
        self.put("b.txt", "new\n" * 80)
        changes = [dict(id=str(i), paragraph=i, old="old", new="new") for i in range(1, 81)]
        args = ("verify_edits.py", "a.txt", "b.txt", "edits.json")
        self.put("edits.json", dict(edits=changes))
        _, out = self.compare(0, *args)
        self.assertFalse(out["layout_verified"])
        self.assertEqual(out["brief"]["omitted"]["edits"], 80)
        self.put("edits.json", dict(edits=changes + [dict(id="fig", manual=True)], protected=["absent"]))
        full, out = self.compare(1, *args)
        self.assertEqual(out["flags"], full["flags"])
        self.assertEqual(out["edits"], full["edits"][-1:])
        self.assertEqual(out["protected"], full["protected"])
        self.put("b.txt", "new\n" * 80 + "extra")
        self.compare(1, *args, same=True)  # Only local matches. None may be omitted.

    def test_slides(self):
        ids = range(1, 51)
        with ZipFile(self.base / "deck.pptx", "w") as z:
            z.writestr("[Content_Types].xml", "<Types/>")
            z.writestr("ppt/presentation.xml", '<presentation xmlns:r="x/relationships"><sldIdLst>' +
                       "".join(f'<sldId r:id="r{i}"/>' for i in ids) + "</sldIdLst></presentation>")
            z.writestr("ppt/_rels/presentation.xml.rels", "<Relationships>" +
                       "".join(f'<Relationship Id="r{i}" Type="slide" Target="s{i}.xml"/>' for i in ids) +
                       "</Relationships>")
            for i in ids:
                z.writestr(f"ppt/s{i}.xml", '<sld show="0"/>' if i == 49 else "<sld/>")
                if i != 50:
                    z.writestr(f"ppt/_rels/s{i}.xml.rels", '<Relationships><Relationship Id="n" '
                               'Type="notesSlide" Target="notes.xml"/></Relationships>')
            z.writestr("ppt/notes.xml", '<notes><sp><ph type="body"/><p><r><t>test</t></r></p></sp></notes>')
        full, out = self.compare(0, "check_presentation.py", "deck.pptx")
        self.assertEqual(out["warnings"], ["missing_notes:50"])
        self.assertEqual(out["slides"], full["slides"][-2:])
        self.assertEqual(out["brief"]["script_counts"], {"not_checked": 50})
        self.put("text.json", ["test"] * 46 + [None, "different", "test", ""])
        full, out = self.compare(1, "check_presentation.py", "deck.pptx", "--script-json", "text.json")
        self.assertEqual(out["slides"], full["slides"][-4:])
        self.assertEqual(out["issues"], full["issues"])

    def test_compare_only(self):
        (self.base / "input").mkdir()
        args = ["check_files.py", "compare", "input", "files.json"]
        self.assertEqual(self.call(args[0], "snapshot", *args[2:]).returncode, 0)
        for i in range(90):
            name = f"expected_{i}.txt"
            self.put("input/" + name, "x" if i else "")
            args += ["--add", name]
        self.put("input/unexpected.txt", "extra")
        full, out = self.compare(1, *args, "--delete", "absent")
        for key in ("unexpected_changes", "size_alerts", "expected_but_unchanged"):
            self.assertEqual(out[key], full[key])
        self.assertEqual(out["expected_changes"], {"expected_0.txt": "added"})
        self.assertEqual(out["brief"]["expected_counts"], {"added": 90})

    def test_dispatch(self):
        self.put("verify_edits.py", "raise SystemExit(19)")
        for name in ("./verify_edits.py", "../verify_edits.py", "course_review.py", "-c", "brief.py",
                     str(self.base / "verify_edits.py"), "check_files.py"):
            self.assertEqual(self.call("brief.py", name, "snapshot", ".", "bad.json").returncode, 2)
        self.assertFalse((self.base / "bad.json").exists())
        denied = self.call("brief.py", "check_files.py", "compare", "//host/share", "bad.json")
        self.assertEqual((denied.returncode, denied.stdout), (2, b""))
        self.assertIn(b"local input", denied.stderr)
        self.compare(2, "verify_edits.py", "a", "b", "c", same=True)

    def test_passthrough(self):
        # Simulate a newer version in an isolated copy. Never patch an installed checker.
        shutil.copyfile(SCRIPTS / "brief.py", self.base / "brief.py")
        self.put("verify_results.py", "import sys\nfrom pathlib import Path\n"
                 "sys.stdout.buffer.write(Path('raw').read_bytes())\n"
                 "sys.stderr.buffer.write(b'warning')\nsys.exit(int(sys.argv[1]))")
        for rc, payload in [(1, b"invalid" * 500), (0, b'{"future":true}' + b" " * 3000),
                            (7, b"fatal" * 800), (0, b"x" * (8 * 1024**2 + 777))]:
            (self.base / "raw").write_bytes(payload)
            run = self.call("brief.py", "verify_results.py", str(rc), folder=self.base)
            self.assertEqual((run.returncode, run.stderr), (rc, b"warning"))
            self.assertEqual(run.stdout, payload)


if __name__ == "__main__":
    unittest.main()
