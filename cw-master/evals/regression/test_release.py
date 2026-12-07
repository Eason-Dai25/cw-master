"""Exercise the release gate through its CLI using synthetic, inert files."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


here = Path(__file__).resolve().parent
script = next(p / "scripts" / "check_release.py" for p in here.parents
              if (p / "scripts" / "check_scores.py").is_file())
SOURCE = "src/x.java"


class Release(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.before, self.after = self.root / "before", self.root / "after"
        for folder, value in ((self.before, b"1"), (self.after, b"2")):
            (folder / "src").mkdir(parents=True)
            (folder / SOURCE).write_bytes(b"class X { int n = " + value + b"; }")

    def unchanged(self, *paths):
        for folder in (self.before, self.after):
            for path in paths:
                (folder / path).write_bytes(path.encode())

    def snapshot(self):
        return {p.relative_to(self.root): (p.read_bytes(), p.stat().st_mtime_ns)
                if p.is_file() else None for p in self.root.rglob("*")}

    def cli(self, status="review", plan=None, *, stdin=False, roots=None):
        args = [sys.executable, "-B", script, *(roots or (self.before, self.after))]
        data = b""
        if plan is not None:
            data = plan if isinstance(plan, bytes) else json.dumps(plan, ensure_ascii=False).encode()
            args.extend(["--plan", "-" if stdin else "plan.json"])
            if not stdin:
                (self.root / "plan.json").write_bytes(data)
                data = b""
        original = self.snapshot()
        run = subprocess.run(args, cwd=self.root, input=data, capture_output=True, timeout=15)
        self.assertEqual(self.snapshot(), original)
        self.assertEqual(run.returncode, {"ok": 0, "review": 1, "error": 2}[status],
                         (run.stdout, run.stderr))
        result = json.loads(run.stdout or run.stderr)
        self.assertEqual(result["status"], status)
        return result

    def plan(self):
        return dict(version=self.cli()["version"], edits={SOURCE: "modified"}, checks=[
            dict(id="f1", kind="change", status="pass", proof="X.n 初值为 2", covers=[SOURCE]),
            dict(id="r1", kind="regression", status="pass", proof="原有构造测试 3/3 通过",
                 covers=[SOURCE])])

    def linked_plan(self):
        self.unchanged("run.png", "report.pdf")
        plan = self.plan()
        plan["links"] = {"report.pdf": ["run.png"], "run.png": [SOURCE]}
        plan["checks"].append(dict(id="e1", kind="evidence", status="pass",
                                   proof="报告第 2 页和运行截图均显示 2",
                                   covers=["run.png", "report.pdf"]))
        return plan

    def test_discovery_and_implicit_evidence(self):
        evidence = ["报告.pdf", "截图.png", "幻灯.pptx", "视频.mp4"]
        self.unchanged(*evidence)
        discovery = self.cli()
        self.assertRegex(discovery["version"], r"^[a-fA-F0-9]{64}$")
        self.assertIsInstance(discovery["impacted"], list)
        self.assertTrue(set(evidence).issubset(discovery["impacted"]))
        plan = self.plan()
        self.assertEqual(plan["version"], discovery["version"])
        self.cli("review", plan)
        plan["checks"].append(dict(id="e1", kind="evidence", status="pass",
                                   proof="截图、视频第 5 秒、报告及幻灯第 2 页均显示 2",
                                   covers=evidence))
        self.cli("ok", plan)

    def test_no_downstream_file_and_required_checks(self):
        plan = self.plan()
        self.cli("ok", plan, stdin=True)
        for checks in ([], plan["checks"][:1], plan["checks"][1:]):
            with self.subTest(checks=checks):
                self.cli("review", dict(plan, checks=checks))

    def test_transitive_evidence_and_cycles(self):
        # Unusual extensions prevent automatic hints from masking a broken graph walk.
        self.unchanged("run.capture", "report.dat")
        plan = self.plan()
        plan["links"] = {"report.dat": ["run.capture"], "run.capture": [SOURCE]}
        plan["checks"].append(dict(id="e1", kind="evidence", status="pass",
                                   proof="运行记录与导出数据的 n 值均为 2",
                                   covers=["run.capture", "report.dat"]))
        result = self.cli("ok", plan)
        self.assertTrue({"run.capture", "report.dat"}.issubset(result["impacted"]))
        plan["checks"][-1]["covers"] = ["run.capture"]
        self.cli("review", plan)
        plan["links"]["run.capture"].append("report.dat")
        self.cli("review", plan)
        plan["checks"][-1]["covers"].append("report.dat")
        self.cli("ok", plan, stdin=True)

    def test_partial_graph_and_exclusions(self):
        self.unchanged("intro.mp4")
        plan = self.linked_plan()
        self.assertIn("intro.mp4", self.cli("review", plan)["impacted"])
        plan["unrelated"] = {"intro.mp4": "仅含片头标题，未出现程序输出"}
        self.cli("ok", plan)
        plan["unrelated"]["intro.mp4"] = "  "
        self.cli("error", plan)
        plan["unrelated"] = {"report.pdf": "图中已记录该文件", "intro.mp4": "仅含片头标题"}
        self.cli("review", plan)

    def test_inconclusive_or_missing_proof(self):
        plan = self.linked_plan()
        for i, change in enumerate([{"status": "fail"}, {"status": "unknown"},
                                    {"proof": " \t "}, {"proof": ""}, None]):
            with self.subTest(change=change):
                candidate = deepcopy(plan)
                check = candidate["checks"][i % 3]
                if change is None:
                    del check["proof"]
                else:
                    check.update(change)
                self.cli("review", candidate)
        # A passing check on the same file cannot cancel a recorded failure.
        plan["checks"].append(dict(plan["checks"][1], id="r2", status="fail",
                                   proof="空输入测试失败"))
        self.cli("review", plan)

    def test_coverage_is_per_file_and_kind(self):
        other = "src/y.java"
        self.unchanged(other)
        (self.after / other).write_bytes(b"class Y {}")
        plan = self.plan()
        plan["edits"][other] = "modified"
        for i in (0, 1):
            candidate = deepcopy(plan)
            candidate["checks"][i]["covers"].append(other)
            self.cli("review", candidate)
        for check in plan["checks"]:
            check["covers"].append(other)
        self.cli("ok", plan)

    def test_scope_and_expected_change_are_independent_of_version(self):
        other = "src/y.java"
        self.unchanged(other)
        plan = self.plan()
        plan["edits"][other] = "modified"
        for check in plan["checks"]:
            check["covers"].append(other)
        self.cli("review", plan)
        (self.after / other).write_bytes(b"class Y {}")
        plan["version"] = self.cli()["version"]
        del plan["edits"][other]
        self.cli("review", plan)

    def test_missing_linked_evidence_even_with_fresh_version(self):
        plan = self.linked_plan()
        (self.after / "run.png").unlink()
        plan["version"] = self.cli()["version"]
        # Authorize and cover the deletion so only the broken dependency blocks release.
        plan["edits"]["run.png"] = "deleted"
        for check in plan["checks"][:2]:
            check["covers"].append("run.png")
        self.cli("review", plan)

    def test_version_binds_both_trees_including_unchanged_evidence(self):
        plan = self.linked_plan()
        for folder, name in ((self.before, SOURCE), (self.after, SOURCE),
                             (self.before, "report.pdf")):
            with self.subTest(folder=folder, name=name):
                files = [folder / name] if name == SOURCE else [self.before / name, self.after / name]
                old = files[0].read_bytes()
                for file in files:
                    file.write_bytes(old[:-1] + b"!")
                self.assertNotEqual(self.cli()["version"], plan["version"])
                self.cli("review", plan)
                for file in files:
                    file.write_bytes(old)
        self.cli("ok", plan)

    def test_bad_plan_and_duplicate_keys(self):
        plan = self.plan()
        raw = json.dumps(plan).encode()
        for bad in (b"{", [], dict(plan, edits=[]), dict(plan, checks={}),
                    raw.replace(b'"modified"', b'"modified", "src/x.java": "modified"'),
                    raw.replace(b'"pass"', b'"fail", "status": "pass"', 1)):
            with self.subTest(bad=bad):
                self.cli("error", bad, stdin=True)

    def test_traversal_in_every_path_field(self):
        plan = self.linked_plan()
        for bad in ("../before/src/x.java", r"..\before\src\x.java"):
            for field in ("edits", "target", "dependency", "covers"):
                with self.subTest(path=bad, field=field):
                    candidate = deepcopy(plan)
                    if field == "edits":
                        candidate["edits"][bad] = "modified"
                    elif field == "target":
                        candidate["links"][bad] = [SOURCE]
                    elif field == "dependency":
                        candidate["links"]["run.png"].append(bad)
                    else:
                        candidate["checks"][0]["covers"].append(bad)
                    self.cli("error", candidate)

    def test_distinct_non_overlapping_directories(self):
        for pair in ((self.before, self.before), (self.before, self.before / "src"),
                     (self.after / "src", self.after)):
            with self.subTest(pair=pair):
                self.cli("error", roots=pair)


if __name__ == "__main__":
    unittest.main()
