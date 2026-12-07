"""Cross-version reuse decisions on inert files."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

script = next(p / "scripts/plan_recheck.py" for p in Path(__file__).resolve().parents
              if (p / "scripts/plan_recheck.py").is_file())


class Recheck(unittest.TestCase):
    def put(self, name, data):
        (self.dir/name).write_text(json.dumps(data), encoding="utf-8")

    def cli(self, *args, rc=1):
        self.put("plan", self.plan)
        p = subprocess.run([sys.executable, "-B", script, "files", "plan", *args],
                           cwd=self.dir, text=True, capture_output=True, timeout=15)
        self.assertEqual(p.returncode, rc, (p.stdout, p.stderr))
        return json.loads(p.stdout)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.root = self.dir/"files"
        self.root.mkdir()
        self.plan = dict(task="A", rules="r1", environment="v1", checks={
            "test":dict(files=["app.py"], test="boundary"),
            "capture":dict(files=["pic.png"], needs=["test"], test="check visible lines"),
            "text":dict(files=["r.md"], needs=["capture"], test="cross-references"),
            "guide":dict(files=["help.md"], test="usage"),
            "package":dict(files=["deliver.zip"], needs=["guide", "test"], test="members")})
        for v in self.plan["checks"].values():
            (self.root/v["files"][0]).write_bytes(b"fixture")
        self.r = dict(version=self.cli()["version"], checks={
            k:dict(status="pass", proof="checked " + k) for k in self.plan["checks"]})
        self.save()

    def save(self):
        self.put("results", self.r)
        self.snap = self.cli("--record", "results", rc=0)
        self.put("record", self.snap)

    def runplan(self, *args, rc=1):
        return self.cli("--prior", "record", *args, rc=rc)

    def test_local_change(self):
        self.assertEqual(len(self.runplan(rc=0)["reuse_candidates"]),5)
        (self.root/"help.md").write_bytes(b"revised")
        change = self.runplan()
        self.assertEqual(set(change["rerun"]), {"guide","package"})
        self.assertEqual(change["reuse_candidates"]["test"],"checked test")
        self.assertFalse((self.root/"__pycache__").exists())

    def test_transitive_and_full(self):
        (self.root/"app.py").write_bytes(b"revised")
        self.assertEqual(set(self.runplan()["reuse_candidates"]), {"guide"})
        self.assertFalse(self.runplan("--full")["reuse_candidates"])
        self.cli("--record","results",rc=2)

    def test_not_verified(self):
        self.r["checks"]["test"]["status"]="fail"
        self.r["checks"]["guide"]["proof"]=" "
        del self.r["checks"]["capture"]
        self.save()
        self.assertFalse(self.runplan()["reuse_candidates"])

    def test_unmapped_missing_empty(self):
        x=self.root/"new.txt"
        x.write_bytes(b"added")
        self.assertFalse(self.runplan()["reuse_candidates"])
        x.unlink()
        (self.root/"pic.png").write_bytes(b"")
        self.assertFalse(self.runplan()["reuse_candidates"])
        (self.root/"pic.png").unlink()
        self.assertIn("pic.png",self.runplan()["missing"])
        self.cli("--record","results",rc=2)

    def test_changes_in_rules_and_dependency(self):
        for key in ("task","rules","environment"):
            val=self.plan[key]
            self.plan[key]="other"
            self.assertFalse(self.runplan()["reuse_candidates"])
            self.plan[key]=val
        self.plan["checks"]["capture"]["test"]="include whitespace"
        self.assertEqual(set(self.runplan()["rerun"]),{"capture","text"})
        self.plan["checks"]["guide"]["always"]=True
        self.assertIn("package",self.runplan()["rerun"])

    def test_removed_check_and_cycle(self):
        self.plan["checks"]["test"]["needs"]=["text"]
        self.runplan(rc=2)
        del self.plan["checks"]["test"]["needs"]
        del self.plan["checks"]["text"]
        (self.root/"r.md").unlink()
        self.assertEqual(self.runplan()["removed_checks"],["text"])
        self.assertFalse(self.runplan()["reuse_candidates"])

    def test_bad_record_and_invalid_paths(self):
        self.snap["snapshot"]["results"]["checks"]["test"]["proof"]="edited"
        self.put("record",self.snap)
        self.runplan(rc=2)
        self.plan["checks"]["test"]["files"]=["../data"]
        self.cli(rc=2)
        self.cli("--record","files/app.py",rc=2)

