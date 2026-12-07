import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = next(p / "scripts" for p in Path(__file__).resolve().parents
               if (p / "scripts/materials.py").is_file())


def cli(name, *args, data=None):
    return subprocess.run([sys.executable, "-B", SCRIPTS / (name + ".py"), *args],
                          input=json.dumps(data).encode() if not isinstance(data, bytes) else data,
                          capture_output=True)


class MaterialTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)

    def hints(self, names):
        for k, v in names.items():
            (self.root / k).write_bytes(v.encode())
        return json.loads(cli("materials", *(self.root / k for k in names)).stdout)

    def test_private(self):
        out = self.hints({"private.md": "# 评分表\nsecret\nrun code"})
        self.assertEqual(out["files"][0]["candidates"], ["rubric"])
        self.assertNotIn("private", str(out))
        self.assertNotIn("secret", str(out))

    def test_versions(self):
        out = self.hints({"report_final.pdf": "x", "报告.pdf": "y", "report_v2.pdf": "x"})
        self.assertEqual(out["compare"], {"report": [1, 2]})
        self.assertEqual(out["files"][2]["same_bytes_as"], 1)

    def test_unknown(self):
        self.assertEqual(self.hints({"1.pdf": "?"})["files"][0]["candidates"], [])

    def test_many_roles(self):
        self.assertEqual(self.hints({"brief_rubric.pdf": "x"})["files"][0]["candidates"],
                         ["brief", "rubric"])

    def test_explicit_only(self):
        (self.root / "secret.md").write_bytes(b"report")
        self.assertEqual(len(self.hints({"app.java": "class"})["files"]), 1)
        self.assertNotEqual(cli("materials", self.root).returncode, 0)

    def test_traversal(self):
        self.assertNotEqual(cli("materials", self.root / ".." / "x").returncode, 0)


class CoverageTest(unittest.TestCase):
    def setUp(self):
        self.data = {"criteria": {"Q": "brief page 1"},
                     "before": {"Q": {"state": "met", "evidence": {"E": "p1"}}},
                     "after": {"Q": {"state": "met", "evidence": {"E": "p2"}}}}

    def check_result(self, code):
        result = cli("coverage", data=self.data)
        self.assertEqual(result.returncode, code, result.stderr)
        if code != 2:
            return json.loads(result.stdout)["matrix"][0]

    def test_moved(self):
        self.assertEqual(self.check_result(0)["lost"], [])

    def test_required(self):
        self.data["after"] = {}
        self.assertEqual(self.check_result(1)["after"], "unknown")

    def test_unsupported_claim(self):
        self.data["after"]["Q"]["evidence"] = {}
        self.check_result(2)

    def test_hidden_loss(self):
        self.data["after"]["Q"]["evidence"] = {"F": "p2"}
        self.assertEqual(self.check_result(1)["lost"], ["E"])

    def test_decline(self):
        self.data["after"]["Q"]["state"] = "partial"
        self.assertIn("regression", self.check_result(1)["flags"])

    def test_partial_protection(self):
        self.data["before"]["Q"].update(state="partial", protect=True)
        self.data["after"]["Q"]["evidence"] = {"F": "p2"}
        self.assertIn("check_replacement", self.check_result(1)["flags"])

    def test_stray(self):
        self.data["after"]["R"] = {"state": "missing"}
        self.check_result(2)

    def test_duplicate(self):
        self.data = b'{"criteria":{"Q":"p","Q":"p2"},"after":{}}'
        self.check_result(2)

    def test_no_baseline(self):
        del self.data["before"]
        self.assertEqual(self.check_result(0)["before"], "unknown")


if __name__ == "__main__":
    unittest.main()
