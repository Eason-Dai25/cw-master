"""Synthetic controls and explicit per-run scope changes. No real submissions."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile


SCRIPTS = next(p / "scripts" for p in Path(__file__).resolve().parents
               if (p / "scripts/track_issues.py").is_file())


def run(tool, *args, payload=None):
    proc = subprocess.run([sys.executable, "-B", SCRIPTS / tool, *args],
                          input=json.dumps(payload).encode(), capture_output=True, timeout=10)
    if proc.stderr:
        raise AssertionError(proc.stderr)
    return proc.returncode, json.loads(proc.stdout)


class FormProtection(unittest.TestCase):
    def check(self, first, second, expected=True, legacy=False):
        with tempfile.TemporaryDirectory() as folder:
            a, b, plan = [Path(folder) / x for x in ("a.docx", "b.docx", "plan.json")]
            plan.write_text(json.dumps({"edits": [{"id": "E1", "old": "shows", "new": "show"}]}),
                            encoding="utf8")
            for path, properties, verb in [(a, first, "shows"), (b, second, "show")]:
                if legacy:
                    form = ('<w:r><w:fldChar w:fldCharType="begin"><w:ffData>' + properties +
                            '</w:ffData></w:fldChar></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>')
                else:
                    form = ('<w:sdt><w:sdtPr>' + properties + '</w:sdtPr><w:sdtContent>'
                            '<w:r><w:t>☐ PrivateField</w:t></w:r></w:sdtContent></w:sdt>')
                with ZipFile(path, "w") as z:
                    z.writestr("word/document.xml",
                               '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
                               'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml">'
                               f'<w:body><w:p>{form}</w:p><w:p><w:r><w:t>Results {verb} improvement.</w:t>'
                               '</w:r></w:p></w:body></w:document>')
            code, out = run("verify_edits.py", a, b, plan)
            self.assertEqual(code, int(expected or legacy), out)
            self.assertTrue(out["matches_expected_body"])
            self.assertEqual("docx_form_controls_changed" in out["flags"], expected)
            self.assertNotIn("PrivateField", json.dumps(out))

    def test_stale_visible_checkbox(self):
        box = '<w14:checkbox><w14:checked w14:val="0"/></w14:checkbox>'
        self.check(box, box.replace('"0"', '"1"'))
        self.check(box, "")

    def test_ignore_regenerated_id_and_equivalent_boolean(self):
        box = '<w:id w:val="4"/><w14:checkbox><w14:checked w14:val="1"/></w14:checkbox>'
        self.check(box, box.replace('"4"', '"5"').replace('"1"', '"true"'), False)

    def test_legacy_checkbox_and_dropdown(self):
        for markup in ('<w:checkBox><w:checked w:val="0"/></w:checkBox>',
                       '<w:ddList><w:result w:val="0"/></w:ddList>'):
            self.check(markup, markup.replace('"0"', '"1"'), legacy=True)

    def test_data_binding_and_list(self):
        for markup in ('<w:dataBinding w:xpath="/a"/>',
                       '<w:dropDownList><w:listItem w:value="/a"/></w:dropDownList>'):
            self.check(markup, markup.replace('/a', '/b'))


class ReviewScope(unittest.TestCase):
    def setUp(self):
        self.old = dict(id="F01", requirement="AI form", cause="blank", state="open", proof="cover")
        self.pair = dict(before=dict(task=["S1", "EX", "1"], version="a", issues=[self.old]),
                         after=dict(task=["S1", "EX", "1"], version="b", issues=[]))

    def track(self, *ids):
        opts = [part for ident in ids for part in ("--exclude-id", ident)]
        code, result = run("track_issues.py", "-", *opts, payload=self.pair)
        return code, result["status"], result.get("counts")

    def test_exclusion_and_restore(self):
        self.assertEqual(self.track("F01"), (3, "scoped", {"excluded": 1}))
        self.assertEqual(self.track(), (1, "review", {"unknown": 1}))
        self.pair["after"]["issues"] = [dict(self.old, state="resolved", verified=True, proof="filled")]
        self.assertEqual(self.track(), (0, "no_pending", {"resolved": 1}))
        self.assertEqual(self.track("F01")[0], 2)

    def test_mixed_form(self):
        self.pair["before"]["issues"].append(dict(self.old, id="F02", requirement="contribution"))
        self.assertEqual(self.track("F01"), (1, "review", {"excluded": 1, "unknown": 1}))
        self.assertEqual(self.track("F01", "F02"), (3, "scoped", {"excluded": 2}))

    def test_reject_invalid_or_embedded_exclusion(self):
        for ids in [("F01", "F01"), ("F02",)]:
            self.assertEqual(self.track(*ids)[0], 2)
        self.pair["after"]["issues"] = [dict(self.old, state="excluded")]
        self.assertEqual(self.track()[0], 2)
        self.pair["after"]["issues"] = []
        self.pair["exclude_ids"] = ["F01"]
        self.assertEqual(self.track()[0], 2)


if __name__ == "__main__":
    unittest.main()
