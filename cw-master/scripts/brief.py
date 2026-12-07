"""Optional console summary. Run the same checker directly for every success row.

Usage: python -B scripts/brief.py CHECKER.py [original arguments ...]
Only the four listed sibling scripts are supported. check_files.py requires compare.
"""
from collections import Counter
import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys


MIN_BYTES = 2048
MAX_BYTES = 8 * 1024**2  # Larger streams pass through in full without JSON buffering.


def require(ok):
    if not ok:
        raise ValueError("unrecognized output")


def unique(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs))
    return data


def fields(obj, names):
    require(isinstance(obj, dict) and set(obj) == set(names.split()))


def results(data, code):
    fields(data, "mode counts claims")
    fields(data["counts"], "matched mismatch unverified")
    require(data["mode"] == "existing_outputs_only" and isinstance(data["claims"], list))
    seen, groups, keep = Counter(), Counter(), []
    for row in data["claims"]:
        status = row["status"]
        require(status in data["counts"])
        seen[status] += 1
        base = "id unit declared_context status"
        if status == "unverified":
            fields(row, base + " reason")
        else:
            rule = "tolerance" if "tolerance" in row else "rounded_output"
            fields(row, base + " reported output_in_report_unit absolute_difference " + rule)
        if status == "matched":
            context = row["declared_context"]
            require(context in ([], ["dataset"], ["environment"], ["dataset", "environment"]))
            groups[row["unit"], tuple(context), rule] += 1
        else:
            keep.append(row)
    require(all(v == seen[k] for k, v in data["counts"].items()) and code == bool(keep))
    data["claims"] = keep
    return {"claims": seen["matched"]}, {"matched_groups": [
        dict(unit=u, declared_context=c, comparison=r, count=n) for (u, c, r), n in groups.items()]}


def edits(data, code):
    fields(data, "status scope layout_verified edits protected baseline_units final_units "
                 "body_changed matches_expected_body flags")
    require(data["scope"] == "normalized_body_text_only" and data["layout_verified"] is False
            and data["status"] == ("review" if code else "text_checks_passed"))
    omitted = {}
    for key, success in (("edits", "text_matched"), ("protected", "count_matched")):
        rows, keep = data[key], []
        require(isinstance(rows, list))
        for row in rows:
            status = row["status"]
            if key == "protected":
                fields(row, "index status")
                require(status in ("count_matched", "review"))
            else:
                require(status in ("text_matched", "local_text_matched", "review"))
                locator = (" baseline_page" if "baseline_page" in row else
                           " baseline_paragraph" if "baseline_paragraph" in row else "")
                require(locator or status == "review")
                fields(row, "id status" + locator + (" reason" if status == "review" else ""))
            if status != success:  # Local matches still need review.
                keep.append(row)
        omitted[key] = len(rows) - len(keep)
        data[key] = keep
    require(code == bool(data["flags"] or data["edits"] or data["protected"]))
    return omitted, {}


def slides(data, code):
    fields(data, "status physical counted han words english_wpm chinese_cpm extra_seconds "
                 "estimated_seconds limit_seconds incomplete issues warnings slides")
    require(data["status"] == ("review" if code else "checked") and code == bool(data["issues"])
            and isinstance(data["slides"], list) and data["physical"] == len(data["slides"]))
    flagged = {int(s.split(":")[1]) for s in data["issues"] + data["warnings"] if ":" in s}
    keep, scripts = [], Counter()
    for i, row in enumerate(data["slides"], 1):
        fields(row, "slide hidden counted has_notes han words seconds script")
        require(row["slide"] == i and row["script"] in ("match", "different", "not_checked"))
        scripts[row["script"]] += 1
        if (i in flagged or row["hidden"] or not row["counted"] or not row["has_notes"]
                or row["script"] == "different"):
            keep.append(row)
    # For partially aligned scripts, retain every unchecked slide's location.
    if scripts["not_checked"] and scripts["not_checked"] != data["physical"]:
        kept = {r["slide"] for r in keep}
        keep = [r for r in data["slides"] if r["slide"] in kept or r["script"] == "not_checked"]
    data["slides"] = keep
    return {"slides": data["physical"] - len(keep)}, {"script_counts": scripts}


def files(data, code):
    fields(data, "status file_count expected_changes unexpected_changes expected_but_unchanged "
                 "size_alerts unchanged_empty_files")
    require(data["status"] == ("review" if code else "passed")
            and code == bool(data["unexpected_changes"] or data["expected_but_unchanged"] or data["size_alerts"]))
    changes = data["expected_changes"]
    counts = Counter(changes.values())
    require(set(counts) <= {"modified", "added", "deleted"})
    keep = {name: action for name, action in changes.items() if name in data["size_alerts"]}
    data["expected_changes"] = keep
    return {"expected_changes": len(changes) - len(keep)}, {"expected_counts": counts}


CHECKERS = {"verify_results.py": results, "verify_edits.py": edits,
            "check_presentation.py": slides, "check_files.py": files}


def compact(name, raw, code):
    if code not in (0, 1) or not MIN_BYTES <= len(raw) <= MAX_BYTES:
        return raw
    try:
        data = json.loads(raw, object_pairs_hook=unique)
        omitted, summary = CHECKERS[name](data, code)
        if not any(omitted.values()):
            return raw
        data["brief"] = dict(omitted=omitted, **summary)
        out = json.dumps(data, allow_nan=False, separators=(",", ":")).encode("ascii") + b"\n"
        return out if len(out) < len(raw) else raw
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError):
        return raw


def main(args):
    if args in (["-h"], ["--help"]):
        print(__doc__, ", ".join(CHECKERS), sep="\n")
        return 0
    if (not args or args[0] not in CHECKERS or
            (args[0] == "check_files.py" and args[1:2] != ["compare"])):
        print("Expected a supported checker and read-only mode. See --help.", file=sys.stderr)
        return 2
    for arg in args[1:]:
        value = arg.partition("=")[2] if arg.startswith("--") and "=" in arg else arg
        if value.replace("\\", "/").startswith(("//", "/??/")):
            print("Use ordinary local input paths.", file=sys.stderr)
            return 2
    name = args[0]
    script = Path(__file__).resolve().with_name(name)
    try:
        info = script.lstat()
        if not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise OSError("Expected an ordinary sibling script")
        # Ignore PYTHONPATH and interpreter flags from the environment, keep user dependencies.
        cmd = [sys.executable, "-E", "-B", str(script), *args[1:]]
        with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:  # stderr inherited verbatim
            raw = proc.stdout.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                sys.stdout.buffer.write(raw)
                shutil.copyfileobj(proc.stdout, sys.stdout.buffer)
            else:
                sys.stdout.buffer.write(compact(name, raw, proc.wait()))
            return proc.wait()
    except OSError as exc:
        print("brief.py:", exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
