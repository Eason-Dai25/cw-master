"""Isolated CLI regression tests. Run next to check_files.py or pass its path."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "check_files.py"
if not SCRIPT.is_file():
    SCRIPT = HERE.parent / "scripts" / "check_files.py"
if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1].endswith(".py"):
    SCRIPT = Path(sys.argv.pop(1)).resolve()


class Guard(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "CW 课程"
        self.root.mkdir()
        self.memo = self.root / "memo.txt"
        self.memo.write_bytes(b"draft")
        self.other = self.root / "data.txt"
        self.other.write_bytes(b"12,23")
        self.manifest = self.base / "baseline.json"

    def call(self, rc, op="compare", *flags, target=None, dest=None):
        run = subprocess.run([sys.executable, SCRIPT, op, target or self.root,
                              dest or self.manifest, *flags], capture_output=True, text=True)
        self.assertEqual(run.returncode, rc, (op, flags, run.stdout, run.stderr))
        return json.loads(run.stdout)

    def test_normal_and_collateral(self):
        self.call(0, "snapshot")
        self.call(0)
        self.call(1, "compare", "--allow", "memo.txt")
        self.memo.write_bytes(b"final")
        self.call(0, "compare", "--allow", "memo.txt")
        self.other.write_bytes(b"9,9")
        result = self.call(1, "compare", "--allow", "memo.txt")
        self.assertEqual(result["unexpected_changes"], {"data.txt": "modified"})
        self.call(0, "compare", "--allow", "memo.txt", "--allow", "data.txt")
        self.call(2, "compare", "--allow", "memo.txt", "--delete", "memo.txt")

    def test_deleted(self):
        self.call(0, "snapshot")
        self.memo.rename(self.base / "held")
        result = self.call(1, "compare", "--allow", "memo.txt")
        self.assertEqual(result["unexpected_changes"], {"memo.txt": "deleted"})
        self.call(1)
        self.call(0, "compare", "--delete", "memo.txt")

    def test_add(self):
        self.call(0, "snapshot")
        (self.root / "sub").mkdir()
        added = self.root / "sub" / "new.txt"
        added.write_bytes(b"")
        self.call(1, "compare", "--add", "sub/new.txt")
        added.write_bytes(b"ready")
        self.call(1, "compare", "--allow", "sub/new.txt")
        self.call(0, "compare", "--add", "sub/new.txt")

    def test_empty_and_shrink(self):
        self.memo.write_bytes(b"A" * 5000)
        self.call(0, "snapshot")
        for size in (0, 499):
            self.memo.write_bytes(b"A" * size)
            result = self.call(1, "compare", "--allow", "memo.txt")
            self.assertIn("memo.txt", result["size_alerts"])
        self.memo.write_bytes(b"A" * 500)
        self.call(0, "compare", "--allow", "memo.txt")

    def test_wrong_root(self):
        self.call(0, "snapshot")
        twin = self.base / "another"
        twin.mkdir()
        (twin / "memo.txt").write_bytes(b"alternate")
        (twin / "data.txt").write_bytes(self.other.read_bytes())
        self.call(2, "compare", "--allow", "memo.txt", target=twin)

    def test_single(self):
        self.call(0, "snapshot", target=self.memo)
        self.memo.write_bytes(b"changed")
        self.call(0, "compare", "--allow", "memo.txt", target=self.memo)
        held = self.base / "memo.txt"
        self.memo.rename(held)
        self.call(2, "compare", "--allow", "memo.txt", target=held)
        self.call(1, "compare", "--allow", "memo.txt", target=self.memo)
        self.call(0, "compare", "--delete", "memo.txt", target=self.memo)

    def test_bad_manifest(self):
        self.call(0, "snapshot")
        data = self.manifest.read_text(encoding="utf8")
        self.assertNotIn("CW ", data)
        self.call(2, "snapshot")
        self.assertEqual(self.manifest.read_text(encoding="utf8"), data)
        self.manifest.write_text(data.replace('"files":', '"files": {}, "files":'), encoding="utf8")
        self.assertIn("Duplicate", self.call(2)["error"])
        self.manifest.write_text(data.replace('"size":', '"size": 0, "size":'), encoding="utf8")
        self.assertIn("Duplicate", self.call(2)["error"])
        self.manifest.write_text('{"version":1}', encoding="utf8")
        self.assertIn("Rebuild", self.call(2)["error"])

    def test_forbidden_paths(self):
        self.call(2, "snapshot", dest=self.root / "bad.json")
        self.call(2, "snapshot", dest=self.memo)
        self.call(2, "snapshot", dest=str(self.root) + ":test.json")
        self.call(2, "snapshot", target=self.memo, dest=str(self.memo) + ":test.json")
        self.call(2, "snapshot", target=str(self.memo) + ":bad")
        for prefix in ("\\\\?\\", "\\\\.\\", "//?/", "//./"):
            self.call(2, "snapshot", dest=prefix + str(self.root / "bad.json"))
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["data.txt", "memo.txt"])

    def test_escape_via_link(self):
        link = self.root / "outside"
        try:
            link.symlink_to(self.base, target_is_directory=True)
        except (OSError, NotImplementedError):
            if os.name != "nt":
                self.skipTest("Cannot create test links")
            # A normal, temporary Windows junction works without developer mode.
            subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                            "New-Item -ItemType Junction -Path $env:CW_LINK -Target $env:CW_DEST | Out-Null"],
                           check=True, env=dict(os.environ, CW_LINK=str(link), CW_DEST=str(self.base)))
        try:
            self.call(2, "snapshot")
            self.call(2, "snapshot", target=self.memo, dest=link / "bad.json")
            self.assertFalse((self.base / "bad.json").exists())
        finally:
            if link.is_symlink():
                link.unlink()
            else:
                link.rmdir()


if __name__ == "__main__":
    unittest.main()
