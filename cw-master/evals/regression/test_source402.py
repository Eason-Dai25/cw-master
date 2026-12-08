"""Exercise the read-only CLI on synthetic archives, transcripts and old copies."""
from hashlib import sha256
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
import warnings
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


SCRIPT = next(p / "scripts/verify_source.py" for p in Path(__file__).resolve().parents
              if (p / "scripts/verify_source.py").is_file())
MEMBER = "src/example.py"
CODE = ["raise SystemExit('private_marker')", "limit = 11", "    return limit"]
RAW = ("\r\n".join(CODE) + "\r\n").encode("utf-8-sig")


class SourceProof(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "tested.py").write_bytes(RAW)
        (self.root / "old.py").write_bytes(RAW.replace(b"11", b"10"))
        self.package((MEMBER, RAW))

    def package(self, *entries):
        with warnings.catch_warnings(), ZipFile(self.root / "final.zip", "w", ZIP_DEFLATED) as z:
            warnings.filterwarnings("ignore", message="Duplicate name")
            for name, data in entries:
                z.writestr(name, data)

    def check(self, *extra, code=0, member=MEMBER, rows=None):
        def snapshot():
            return {p.relative_to(self.root): p.read_bytes() if p.is_file() else None
                    for p in self.root.rglob("*")}
        before = snapshot()
        cmd = [sys.executable, "-B", SCRIPT, "final.zip", member, "tested.py", *extra]
        if rows is not None:
            cmd.extend(["--excerpt", "-"])
        run = subprocess.run(cmd, cwd=self.root, input=json.dumps(rows).encode(),
                             capture_output=True, timeout=10)
        self.assertEqual(snapshot(), before)
        self.assertNotIn(b"private_marker", run.stdout + run.stderr)
        self.assertEqual(run.returncode, code, (run.stdout, run.stderr))
        result = json.loads(run.stdout)
        self.assertEqual(result["status"], ("match", "review", "error")[code])
        self.assertIs(result["executed"], False)
        return result

    def test_hash_is_exact_and_does_not_certify_a_run(self):
        r = self.check()
        self.assertEqual(r["member_sha256"], sha256(RAW).hexdigest())
        self.assertTrue(r["bytes_match"])
        for k in ("provenance", "run", "live"):
            self.assertEqual(r[k], "unverified")
        (self.root / "tested.py").write_bytes(RAW.replace(b"\r\n", b"\n"))
        r = self.check("--lines", "1", rows=[[1, CODE[0]]], code=1)
        self.assertFalse(r["bytes_match"])
        self.assertNotEqual(r["member_sha256"], r["tested_sha256"])
        self.assertEqual(r["excerpt_equal"], [1])

    def test_single_stale_line_between_current_neighbors(self):
        options = ("--lines", "1-3", "--previous", "old.py")
        rows = list(enumerate(CODE, 1))
        current = self.check(*options, rows=rows)
        self.assertEqual(current["previous_diff"], [2])
        self.assertEqual(current["old_only"], [])
        rows[1] = [2, "limit = 10"]
        r = self.check(*options, rows=rows, code=1)
        self.assertEqual(r["excerpt_equal"], [1, 3])
        self.assertEqual(r["excerpt_diff"], [2])
        self.assertEqual(r["old_only"], [2])
        rows[1] = [2, "limit = 111"]
        self.assertEqual(self.check(*options, rows=rows, code=1)["old_only"], [])

    def test_previous_alone_does_not_infer_a_frame(self):
        r = self.check("--lines", "1-3", "--previous", "old.py", code=1)
        self.assertEqual(r["previous_diff"], [2])
        self.assertNotIn("excerpt_equal", r)
        self.assertNotIn("old_only", r)
        self.check("--lines", "1,3", "--previous", "old.py")

    def test_unknown_and_outside_are_never_equal(self):
        r = self.check("--lines", "1-4", rows=[[1, None], [3, CODE[2]], [4, "x"]], code=1)
        self.assertEqual(r["unreadable_or_missing"], [1, 2])
        self.assertEqual(r["outside_member"], [4])
        self.assertEqual(r["excerpt_equal"], [3])
        self.assertEqual(r["excerpt_diff"], [])
        (self.root / "old.py").write_bytes(b"\n")
        r = self.check("--lines", "2", "--previous", "old.py", code=1)
        self.assertEqual(r["outside_previous"], [2])

    def test_bad_rows_or_scope(self):
        for bad in ([[True, "x"]], [[1, "x"], [1, "y"]], [[2, "y"], [1, "x"]],
                    [[1, "x\nz"]], [[1, 3]], [[3, "x"]], []):
            self.check("--lines", "1-2", rows=bad, code=2)
        self.check("--lines", "1-10001", "--previous", "old.py", code=2)
        self.check("--lines", "1", code=2)
        self.check("--previous", "old.py", code=2)

    def test_unsafe_ambiguous_and_missing(self):
        link = ZipInfo("link")
        link.external_attr = stat.S_IFLNK << 16
        for other in ("../out", "C:/alias", MEMBER, MEMBER.upper(),
                      "src", MEMBER + "/inside", link):
            with self.subTest(other=other):
                self.package((MEMBER, RAW), (other, b"x"))
                self.check(code=2)
        # Windows normalizes backslashes on ZIP creation. Set the raw name directly.
        self.package((MEMBER, RAW), ("src/file", b"x"))
        archive = self.root / "final.zip"
        archive.write_bytes(archive.read_bytes().replace(b"src/file", b"src\\file"))
        self.check(code=2)
        self.package((MEMBER, RAW), ("caf\u00e9", b"x"), ("cafe\u0301", b"y"))
        self.check(code=2)
        self.package((MEMBER, RAW))
        for name in ("EXAMPLE.py", MEMBER.upper(), "../" + MEMBER):
            self.check(member=name, code=2)

    def test_size_and_corruption(self):
        large = b"x" * (2 * 1024**2 + 1)
        self.package((MEMBER, large))
        self.check(code=2)
        self.package((MEMBER, RAW))
        (self.root / "tested.py").write_bytes(large)
        self.check(code=2)
        (self.root / "tested.py").write_bytes(RAW)
        (self.root / "final.zip").write_bytes(b"private_marker")
        self.check(code=2)


if __name__ == "__main__":
    unittest.main()
