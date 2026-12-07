"""Replay this fixed, synthetic exercise. Run only copies of the bundled programs."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1] / "cw-master" / "scripts"
FILES = ["memo.txt", "forecast.py", "analysis.xlsx"]

# Input values from brief.md. The reference calculation does not use either submission.
SERVED = [100, 120, 110]
FORECAST = {"A": [99, 121, 109], "B": [98, 121, 110]}
FEES = {"A": (48, 15), "B": (49, 10)}


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def write_json(path, obj):
    path.write_text(json.dumps(obj), encoding="utf-8")
    return path


def tool(name, *args):
    run = subprocess.run([sys.executable, "-B", TOOLS / name, *args],
                         capture_output=True, text=True, timeout=30)
    require(run.returncode in (0, 1), run.stdout + run.stderr)
    return json.loads(run.stdout)


def errors(plan):
    return [abs(p - actual) for p, actual in zip(FORECAST[plan], SERVED)]


def compare(folder, data, work, cells=False):
    claims = []
    for key, label, unit, cell in [
        ("mae_a", "A mean absolute error:", "lunches", "F9"),
        ("mae_b", "B mean absolute error:", "lunches", "G9"),
        ("cost_a", "A first month:", "GBP", "E14"),
        ("cost_b", "B first month:", "GBP", "E15"),
    ]:
        output = {"sheet": "Results", "cell": cell} if cells else {"path": [key]}
        claims.append({"id": key, "report": {"label": label, "unit": unit},
                       "output": dict(output, unit=unit)})
    plan = write_json(work / "plan.json", {"claims": claims})
    rows = tool("verify_results.py", folder / "memo.txt", data, plan)["claims"]
    print("  Memo vs", data.name, {r["id"]: r["status"] for r in rows})
    return [r["status"] for r in rows]


def exercise(folder, work):
    script = work / "forecast.py"
    shutil.copyfile(folder / script.name, script)
    passed = []
    for values in (errors("A"), errors("B"), [0, 0, 0], [1, 3, 5]):
        result = subprocess.run([sys.executable, "-I", "-B", script, *map(str, values)],
                                cwd=work, capture_output=True, text=True, timeout=5)
        expected = sum(values) / len(values)
        observed = result.stdout.strip() if result.returncode == 0 else "error"
        try:
            passed.append(float(observed) == expected)
        except ValueError:
            passed.append(False)
        print(f"  {values} -> {observed} (expected {expected})")
    return passed


def main(work):
    manifest = write_json(work / "required.json", {"required": FILES})
    reference = {}
    for plan in FORECAST:
        reference["mae_" + plan.lower()] = sum(errors(plan)) / len(SERVED)
        reference["cost_" + plan.lower()] = sum(FEES[plan])
    data = write_json(work / "reference.json", reference)
    for version in ("before", "after"):
        folder = HERE / version
        revised = version == "after"
        print(version)
        check = tool("check_submission.py", folder, manifest)
        missing = [] if revised else [{"file": "analysis.xlsx", "issue": "missing_file"}]
        require(check["errors"] == missing and not check["warnings"], str(check))
        matched = compare(folder, data, work)
        expected = ["matched"] * 4 if revised else ["matched"] + ["mismatch"] * 3
        require(matched == expected, "Unexpected memo results")
        passed = exercise(folder, work)
        require(passed == [True, revised, revised, True], "Unexpected program results")
        print(f"  Files {check['file_count']}/3 | Memo {matched.count('matched')}/4 | Python {sum(passed)}/4")
        if revised:
            workbook = folder / "analysis.xlsx"
            require(compare(folder, workbook, work, cells=True) == expected, "Check workbook caches")
            from openpyxl import load_workbook
            book = load_workbook(workbook, read_only=True, keep_links=False)
            try:
                sheet = book["Results"]
                for col, values in zip("CDE", (SERVED, FORECAST["A"], FORECAST["B"])):
                    require([sheet[f"{col}{r}"].value for r in range(6, 9)] == values, "Check demand data")
                for row, plan in [(14, "A"), (15, "B")]:
                    require(tuple(sheet[f"{col}{row}"].value for col in "CD") == FEES[plan], "Check fees")
                for cell in [f"{c}{r}" for r in range(6, 10) for c in "FG"] + ["E14", "E15"]:
                    require(sheet[cell].data_type == "f", f"Missing formula in {cell}")
            finally:
                book.close()
            package = work / "hand-in.zip"
            for stale in (True, False):
                with ZipFile(package, "w") as z:
                    for name in FILES:
                        source = HERE / "before" if stale and name == "forecast.py" else folder
                        z.write(source / name, name)
                result = tool("rehearse.py", folder, package)
                require(result["changed"] == (["forecast.py"] if stale else []), "Wrong ZIP change list")
                require(result["status"] == ("review" if stale else "matched"), "Wrong ZIP status")
                print("  ZIP:", result["status"], result["changed"])
            # Read only the three known members written by this example.
            replay = work / "replay"
            replay.mkdir()
            with ZipFile(package) as z:
                for name in FILES:
                    (replay / name).write_bytes(z.read(name))
            require(all(exercise(replay, work)), "The packaged code failed")
            require(compare(replay, replay / "analysis.xlsx", work, cells=True) == expected,
                    "Packaged workbook and memo differ")
    print("Expected differences reproduced. Assess the reasoning separately against brief.md.")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        main(Path(tmp).resolve())
