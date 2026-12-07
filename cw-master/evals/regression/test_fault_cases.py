"""Exercise the planner through the CLI with synthetic inputs only."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
SCRIPT = next(p / "scripts" / "fault_cases.py" for p in HERE.parents
              if (p / "scripts" / "fault_cases.py").is_file())


class FaultCases(unittest.TestCase):
    def call(self, *args, data=b"", code=0):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {}
            if args == ("plan.json",):
                files["plan.json"] = data
                (root / "plan.json").write_bytes(data)
            run = subprocess.run([sys.executable, "-B", str(SCRIPT), *args], cwd=root,
                                 input=data, capture_output=True, timeout=10)
            self.assertEqual({p.name: p.read_bytes() for p in root.iterdir()}, files)
        self.assertEqual(run.returncode, code, (run.stderr, run.stdout))
        result = json.loads(run.stdout)
        self.assertIs(result["executed"], False)
        self.assertEqual(result["status"], "error" if code else "planned")
        return result

    def test_decimal_and_empty_line(self):
        result = self.call("--min", "-0.1", "--max", "0.2", "--step", "0.1",
                           "--field", "rate", "--template", "{key}\n{value}\n")
        self.assertEqual(result["field"], "rate")
        self.assertEqual([c["steps"][0]["input"] for c in result["cases"]],
                         ["A\n" + v + "\n" for v in ("-0.2", "-0.1", "0.2", "0.3", "x", "")])

    def test_recovery_and_races(self):
        raw = json.dumps(dict(groups=["restart", "duplicate", "race"], key="K", other_key="L",
                              ref="R", original="old", replacement="new", value="甲", changed="乙",
                              template="{key}/{ref}/{value}"), ensure_ascii=False).encode("utf-8-sig")
        result = self.call("-", data=raw)
        self.assertEqual(result, self.call("plan.json", data=raw))
        cases = {c["id"]: c["steps"] for c in result["cases"]}
        self.assertEqual(len(cases), 5)
        self.assertEqual(cases["restart_missing"][4], dict(action="remove_reference", ref="R"))
        changed = cases["restart_changed"]
        self.assertEqual([s["value"] for s in changed if s["action"] == "set_reference"],
                         ["old", "new", "old"])
        self.assertEqual([s["input"] for s in cases["duplicate"][:3]], ["K/R/甲", "K/R/甲", "K/R/乙"])
        for name, second in [("race_same", "K/R/乙"), ("race_distinct", "L/R/甲")]:
            race = cases[name][0]
            self.assertTrue(race["join"] and race["barrier"])
            self.assertEqual([s["input"] for s in race["requests"]], ["K/R/甲", second])

    def test_observe_before_retry(self):
        cases = self.call("--groups", "failure")["cases"]
        self.assertEqual([c["steps"][0]["point"] for c in cases],
                         ["before_write", "after_commit_receipt", "after_commit_release"])
        for c in cases:
            self.assertEqual([s["action"] for s in c["steps"]],
                             ["inject_once", "submit", "inspect", "submit", "inspect",
                              "restart", "submit", "inspect"])
            self.assertIn("raw_count_per_key", c["observe"])
            self.assertTrue(c["expected"])

    def test_reject_unsafe_or_ambiguous_config(self):
        for raw in (b'{"groups":["race"],"command":"run"}', b'{"min":1,"min":2,"max":3}',
                    b'{"groups":["race"],"template":"{value.__class__}"}', b'{"groups":[[]]}',
                    b'{"min":0,"max":2,"step":0}', b'{"min":NaN,"max":3}', b'{"min":2,"max":1}'):
            with self.subTest(raw=raw):
                self.call("-", data=raw, code=2)


if __name__ == "__main__":
    unittest.main()
