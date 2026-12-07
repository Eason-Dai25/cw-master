"""CLI-only generation and execution with synthetic, disposable projects."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
SCRIPT = next(p / "scripts" / "project_tests.py" for p in HERE.parents
              if (p / "scripts" / "project_tests.py").is_file())
PROGRAM = """import argparse, csv
from pathlib import Path
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--src")
    args = parser.parse_args()
    rows = list(csv.DictReader(Path(args.src).open()))
    Path("out.txt").write_text(rows[0]["v"] + rows[-1]["v"])
    print("rows", len(rows))
"""


class ProjectTests(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.root = Path(sandbox.name)
        self.project = self.root / "sample"
        self.project.mkdir()
        self.entry = self.project / "tool.py"
        self.entry.write_text(PROGRAM, encoding="utf-8")
        self.out = self.root / "check.py"
        self.spec = self.root / "spec.json"
        self.case = dict(id="control", args=["--src", "in.csv"],
                         csv=dict(name="in.csv", row={"v": "v{i}"}, repeat=3, first={"v": "top"}),
                         expect=dict(exit=0, stdout="rows 3", unchanged=["in.csv"], absent=["other.txt"],
                                     contains={"out.txt": "topv2"}, prefix_hex={"out.txt": "746f70"}))

    def call(self, *args, code=0):
        p = subprocess.run([sys.executable, "-I", "-B", *args], cwd=self.root,
                           capture_output=True, timeout=15)
        self.assertEqual(p.returncode, code, (p.stdout, p.stderr))
        return json.loads(p.stdout)

    def generate(self, code=0):
        self.spec.write_text(json.dumps(dict(cases=[self.case])), encoding="utf-8")
        return self.call(SCRIPT, self.project, "--spec", self.spec, "--out", self.out, code=code)

    def test_no_import_preview_and_binding(self):
        self.entry.write_text('raise RuntimeError("must not execute")\n' + PROGRAM, encoding="utf-8")
        info = self.call(SCRIPT, self.project)
        self.assertEqual(info["arguments"], ["--src"])
        self.assertTrue(info["main_guards"])
        self.assertFalse(self.generate()["executed"])
        self.assertFalse(self.call(self.out, self.project)["executed"])
        self.assertFalse(self.generate(code=2)["executed"])
        self.entry.write_text(PROGRAM, encoding="utf-8")
        self.assertIn("changed", self.call(self.out, self.project, "--run", code=2)["error"])

    def test_fresh_csv_and_changed_files(self):
        self.generate()
        result = self.call(self.out, self.project, "--run")["results"][0]
        self.assertTrue(result["passed"])
        self.assertEqual(result["changed"], ["out.txt"])
        self.assertEqual(list(self.project.iterdir()), [self.entry])
        self.assertEqual(self.entry.read_text(encoding="utf-8"), PROGRAM)

    def test_catches_unexpected_write_and_stale_output(self):
        self.case["files"] = {"out.txt": "topv2"}
        self.entry.write_text(PROGRAM + '\nPath(args.src).write_text("changed")\n', encoding="utf-8")
        self.generate()
        checks = self.call(self.out, self.project, "--run", code=1)["results"][0]["checks"]
        for key in ("unchanged:in.csv", "only_expected_writes", "contains:out.txt"):
            self.assertFalse(checks[key])

    def test_boundary_from_planner(self):
        self.entry.write_text('v = input()\nprint("OK" if v in ("1", "2") else "BAD")\n', encoding="utf-8")
        plan = self.call(SCRIPT.with_name("fault_cases.py"), "--min", "1", "--max", "2", "--template", "{value}\n")
        (self.root / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        self.spec.write_text(json.dumps(dict(boundary=dict(accept=dict(exit=0, stdout="OK"),
                                                           reject=dict(exit=0, stdout="BAD")))), encoding="utf-8")
        self.call(SCRIPT, self.project, "--spec", self.spec, "--plan", "plan.json", "--out", self.out)
        trials = self.call(self.out, self.project, "--run")["results"]
        self.assertEqual([r["id"] for r in trials], [c["id"] for c in plan["cases"]])
        self.assertTrue(all(r["passed"] for r in trials))

    def test_reject_bad_requests(self):
        original = self.case
        for change in (dict(args=["--missing"]), dict(args=["../escape"]), dict(args=["C:/outside"]),
                       dict(args=["/tmp/input"]), dict(files={"nul.txt": ""}), dict(links={"x": "private"}),
                       dict(files={"x.py": "print(0)"}), dict(command="anything"), dict(expect=dict(exit=0)),
                       dict(csv=dict(name="x.csv", row={"x": 1}, repeat=10001))):
            with self.subTest(change=change):
                self.case = original | change
                self.assertFalse(self.generate(code=2)["executed"])
                self.assertFalse(self.out.exists())
        self.case = original
        self.out = self.project / "check.py"
        self.generate(code=2)
        self.assertFalse(self.out.exists())

    def test_unsafe_source_and_extra_module(self):
        for code in ("import socket", 'open("../private", "w")', 'eval("1")'):
            self.entry.write_text(code + "\n" + PROGRAM, encoding="utf-8")
            self.assertTrue(self.call(SCRIPT, self.project)["blocked"])
            self.generate(code=2)
        self.entry.write_text(PROGRAM, encoding="utf-8")
        (self.project / "extra.py").write_bytes(b"")
        self.assertFalse(self.generate(code=2)["executed"])

    def test_literal_stdin_and_timeout(self):
        payload = """'");raise ValueError();#"""
        self.entry.write_text("print(input())\nimport time\nif input() == 'wait': time.sleep(10)\n", encoding="utf-8")
        cases = [dict(id=s, stdin=payload+"\n"+s+"\n", expect=dict(exit=0, stdout=payload)) for s in ("ok", "wait")]
        self.spec.write_text(json.dumps(dict(cases=cases)), encoding="utf-8")
        self.call(SCRIPT, self.project, "--spec", self.spec, "--out", self.out)
        a, b = self.call(self.out, self.project, "--run", "--timeout", "1", code=1)["results"]
        self.assertTrue(a["passed"])
        self.assertIn("timed out", b["error"])


if __name__ == "__main__":
    unittest.main()
