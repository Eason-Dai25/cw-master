"""Exercise the screenshot CLI with synthetic pixels, never executing the source."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image


SCRIPT = next(p / "scripts/check_code_shot.py" for p in Path(__file__).resolve().parents
              if (p / "scripts/check_code_shot.py").is_file())


class CodeShot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        im = Image.new("RGBA", (40, 30), (10, 20, 30, 255))
        im.save(self.root / "shot.png", compress_level=0)
        im.save(self.root / "same.png", compress_level=0)
        im.save(self.root / "reencoded.png", compress_level=9)
        im.putpixel((39, 29), (10, 20, 30, 254))
        im.save(self.root / "diff.png")
        self.sha = sha256((self.root / "shot.png").read_bytes()).hexdigest()
        self.code = ["raise SystemExit(90)", "    x += 1", "", "    x += 1", "print('甲  乙')"]
        (self.root / "a.py").write_bytes(("\r\n".join(self.code) + "\r\n").encode("utf-8-sig"))

    def check(self, lines, rows, *extra, code=1, method="visual", digest=None, file=False):
        args = [sys.executable, "-B", str(SCRIPT), "shot.png", "a.py", "--lines", lines, *extra]
        raw = b""
        if rows is not None:
            raw = rows if isinstance(rows, bytes) else json.dumps(
                dict(image_sha256=digest or self.sha, method=method, rows=rows),
                ensure_ascii=False).encode("utf-8-sig")
            args.extend(["--transcript", "t.json" if file else "-"])
            if file:
                (self.root / "t.json").write_bytes(raw)
        def snapshot():
            return {p.name: p.read_bytes() for p in self.root.iterdir()}
        before = snapshot()
        run = subprocess.run(args, cwd=self.root, input=raw, capture_output=True, timeout=10)
        self.assertEqual(before, snapshot())
        self.assertEqual(run.returncode, code, (run.stdout, run.stderr))
        result = json.loads(run.stdout)
        self.assertIs(result["executed"], False)
        self.assertEqual(result["status"], ("match", "review", "error")[code])
        return result

    def test_disjoint_rows_and_duplicate_text(self):
        rows = [[n, self.code[n-1]] for n in (2, 4, 5)]
        r = self.check("2,4-5", rows, "--reference", "same.png", code=0, file=True)
        self.assertEqual(r["equal"], 3)
        self.assertTrue(r["reference"]["same_bytes"])
        self.assertEqual(self.check("1-5", list(enumerate(self.code, 1)), code=0)["equal"], 5)

    def test_sensitive(self):
        for n, text, state in [(2, "\tx += 1", "indentation"), (2, "    x -= 1", "different"),
                               (2, "    x += 10", "different"), (5, "print('甲 乙')", "different"),
                               (5, "print('甲  乙') ", "different"), (2, None, "unreadable")]:
            with self.subTest(text=text):
                self.assertEqual(self.check(str(n), [[n, text]])["checks"][0]["state"], state)

    def test_alignment(self):
        r = self.check("2-3", [[10, self.code[1]], [11, ""]])
        self.assertEqual((r["offset"], r["equal"]), (8, 2))
        self.assertIn("number_offset", r["issues"])
        r = self.check("2", [[None, self.code[1]]])
        self.assertTrue(r["checks"][0]["ambiguous_text"])
        self.assertEqual(r["checks"][0]["candidates"], [2, 4])
        self.assertIn("outside_source", self.check("6", [[6, ""]])["issues"])
        self.assertIn("no_visible_code", self.check("3", [[3, ""]])["issues"])

    def test_no_dedup_or_reordering(self):
        a, b = [2, self.code[1]], [4, self.code[3]]
        r = self.check("2-4", [a, b])
        self.assertEqual([c["state"] for c in r["checks"]], ["equal", "missing_row", "equal"])
        self.assertIn("duplicate_number", self.check("2,4", [a, a, b])["issues"])
        self.assertIn("out_of_order", self.check("2,4", [b, a])["issues"])
        self.assertEqual(self.check("2", [a, b])["extras"][0]["number"], 4)

    def test_pixels_and_hash_binding(self):
        a = [[2, self.code[1]]]
        r = self.check("2", a, "--reference", "reencoded.png", code=0)
        self.assertTrue(r["reference"]["same_pixels"])
        self.assertFalse(r["reference"]["same_bytes"])
        self.assertIn("reference_differs", self.check("2", a, "--reference", "diff.png")["issues"])
        self.assertIn("unchanged_image", self.check("2", a, "--previous", "same.png")["issues"])
        self.assertIn("confirm_ocr", self.check("2", a, method="ocr")["issues"])
        self.assertEqual(self.check("2", None)["image"]["sha256"], self.sha)
        r = self.check("2", a, digest="0" * 64)
        self.assertIn("wrong_image_hash", r["issues"])
        self.assertNotIn("checks", r)

    def test_bad_inputs(self):
        for rows in ([], [[True, "x"]], [[1, "a\nb"]], [[1, 2]], b'{"rows":[],"rows":[]}'):
            self.check("1", rows, code=2)
        for spec in ("1-2,2", "0", "3-1", "1-999999999"):
            self.check(spec, None, code=2)
        self.check("1", None, "--reference", "shot.png", code=2)
        (self.root / "shot.png").write_bytes(b"not an image")
        self.check("1", None, code=2)


if __name__ == "__main__":
    unittest.main()
