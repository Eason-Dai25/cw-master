"""Check scope and basis handling using only synthetic submission files."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = next(p / "scripts/check_submission.py" for p in Path(__file__).resolve().parents
              if (p / "scripts/check_submission.py").is_file())


class ManifestBasis(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name) / "submission"
        self.root.mkdir()
        (self.root / "report.txt").write_bytes(b"report")
        self.plan = self.root.parent / "manifest.json"
        self.basis = dict(source="brief", locator="PrivateLocator p4", complete=True)
        self.data = dict(required=["report.txt"], basis=self.basis)

    def check(self, code, formal=True):
        self.plan.write_bytes(json.dumps(self.data).encode())
        cmd = [sys.executable, "-B", SCRIPT, self.root, self.plan]
        if formal:
            cmd.append("--formal")
        run = subprocess.run(cmd, capture_output=True)
        self.assertEqual(run.returncode, code, (run.stdout, run.stderr))
        self.assertNotIn(b"PrivateLocator", run.stdout + run.stderr)
        return json.loads(run.stdout)

    def test_unattributed_manifest_is_structural(self):
        del self.data["basis"]
        result = self.check(0, formal=False)
        self.assertEqual(result["scope"], "structure_only")
        self.assertFalse(result["basis"]["eligible"])
        self.assertEqual(self.check(1)["status"], "review")

    def test_directory_inventory_cannot_confirm_coverage(self):
        for source in ("directory", "unknown"):
            self.basis["source"] = source
            result = self.check(1)
            self.assertEqual(result["scope"], "structure_only")
            self.assertFalse(result["basis"]["eligible"])

    def test_formal_source_types(self):
        for source in ("brief", "clarification", "rubric", "portal"):
            self.basis["source"] = source
            result = self.check(0)
            self.assertEqual(result["scope"], "declared_file_list_and_structure")
            self.assertEqual(result["basis"], dict(source=source, complete=True,
                                                   located=True, eligible=True))

    def test_basic_mode_never_claims_completeness(self):
        self.assertEqual(self.check(0, formal=False)["scope"], "structure_only")

    def test_blank_source_location(self):
        self.basis["locator"] = "  "
        self.assertFalse(self.check(1)["basis"]["located"])

    def test_partial_list_keeps_structural_findings(self):
        self.basis["complete"] = False
        (self.root / "report.txt").write_bytes(b"")
        result = self.check(1)
        self.assertEqual({x["issue"] for x in result["errors"]},
                         {"empty_file", "manifest_basis_incomplete"})

    def test_complete_list_detects_missing_deliverable(self):
        self.data["required"].append("workbook.xlsx")
        result = self.check(1)
        self.assertEqual(result["errors"], [{"file": "workbook.xlsx", "issue": "missing_file"}])

    def test_malformed_basis(self):
        for bad in (None, {"source": []}, {"locator": 1}, {"complete": "true"},
                    {"complete": 1}, {"eligible": True}):
            self.data["basis"] = bad
            self.assertEqual(self.check(2)["issue"], "invalid_manifest_basis")


if __name__ == "__main__":
    unittest.main()
