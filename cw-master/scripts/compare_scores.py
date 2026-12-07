"""Read two check_scores.py input trees and flag local regressions without modifying files."""
import argparse
from decimal import InvalidOperation
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
from check_scores import calculate, decimal_text

CATEGORIES = ("regressed", "lost_assessment", "unassessed",
              "newly_assessed", "improved", "unchanged")


def display(value, digits):
    if value is None:
        return None
    text = decimal_text(abs(value), digits)
    # Do not display a genuinely non-zero loss as "-0".
    if value and text == "0":
        text = decimal_text(abs(value), 10)
        if text == "0":
            text = str(abs(value))
    return ("-" if value < 0 else "") + text


def read_tree(text, digits, context=None):
    nodes = {}
    name = calculate(text, digits, nodes=nodes, context=context)["name"]
    _, maximum, _, total, earned, covered = nodes[(name,)]
    summary = dict(name=name, earned=display(earned, digits) if covered else None,
                   max=display(maximum, digits), total=display(total, digits),
                   assessed_max=display(covered, digits),
                   pending_max=display(maximum - covered, digits))
    return nodes, summary


def compare_raters(left, right, out, show_all, digits):
    """Compare independent judgments of the same version without inventing a verdict."""
    counts = out["counts"]
    for path, (mode, maximum, _, first, _, _) in left.items():
        if mode != "leaf":
            continue
        second = right[path][3]
        gap = None if first is None or second is None else abs(first - second)
        state = "pending" if gap is None else "disputed" if gap else "agreed"
        counts[state] += 1
        if show_all or state != "agreed":
            out["rows"].append(dict(path=list(path), status=state, max=display(maximum, digits),
                                    left=display(first, digits), right=display(second, digits),
                                    gap=display(gap, digits)))
    out["status"] = "review" if counts["disputed"] or counts["pending"] else "ok"
    return out


def compare(before, after, show_all=False, digits=2, *, raters=False, bound=False):
    previous, current = {}, {}
    left, a = read_tree(before, digits, previous)
    right, b = read_tree(after, digits, current)
    if raters:
        counts = dict(agreed=0, disputed=0, pending=0)
        out = dict(status="incompatible", left=a, right=b, rows=[], counts=counts)
    else:
        counts = dict.fromkeys(CATEGORIES, 0)
        out = dict(status="incompatible", before=a, after=b, delta=None, rows=[], counts=counts)
    differences = []
    if bound or previous or current:
        if not previous or not current:
            differences.append(dict(path=[], changed=["missing_context"]))
        else:
            keys = ("rules", "scope", "version") if raters else ("rules", "scope")
            changed = [key for key in keys if previous[key] != current[key]]
            if changed:
                differences.append(dict(path=[], changed=changed))
    for path in sorted(left.keys() | right.keys()):
        if path not in left or path not in right:
            reasons = ["added" if path in right else "removed"]
        else:
            reasons = [k for i, k in enumerate(("mode", "max", "weight"))
                       if left[path][i] != right[path][i]]
        if reasons:
            differences.append(dict(path=list(path), changed=reasons))
    if differences:
        out["differences"] = differences
        return out

    if raters:
        return compare_raters(left, right, out, show_all, digits)

    root = (a["name"],)
    old, new = left[root][3], right[root][3]
    if old is not None and new is not None:
        out["delta"] = display(new - old, digits)
    for path, (mode, maximum, _, old, _, _) in left.items():
        if mode != "leaf":
            continue
        new = right[path][3]
        delta = None
        if old is None:
            state = "unassessed" if new is None else "newly_assessed"
        elif new is None:
            state = "lost_assessment"
        else:
            delta = new - old
            state = "regressed" if delta < 0 else "improved" if delta > 0 else "unchanged"
        counts[state] += 1
        if show_all or state != "unchanged":
            out["rows"].append(dict(path=list(path), status=state, max=display(maximum, digits),
                                    before=display(old, digits), after=display(new, digits),
                                    delta=display(delta, digits)))
    out["status"] = "review" if any(counts[k] for k in CATEGORIES[:4]) else "ok"
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", help="UTF-8 JSON file, or - for two compact JSON lines on stdin")
    parser.add_argument("after", nargs="?", help="second UTF-8 JSON file")
    parser.add_argument("--raters", action="store_true",
                        help="compare two judgments on the same work, flag disagreements without grading")
    parser.add_argument("--bound", action="store_true",
                        help="require context fingerprints on both rubric trees")
    parser.add_argument("--all", action="store_true", help="also include unchanged leaves")
    parser.add_argument("--digits", type=int, default=2, help="display precision (0 to 10)")
    args = parser.parse_args()
    try:
        if args.before == "-" and args.after is None:
            pair = sys.stdin.buffer.read().decode("utf-8-sig").removesuffix("\n").split("\n")
            if len(pair) != 2:
                raise ValueError("Pass one rubric per line, before then after.")
        elif args.before != "-" and args.after not in (None, "-"):
            pair = [Path(name).read_text(encoding="utf-8-sig") for name in (args.before, args.after)]
        else:
            raise ValueError("Pass two files or a single - for standard input.")
        result = compare(*pair, show_all=args.all, digits=args.digits, raters=args.raters,
                         bound=args.bound)
    except (InvalidOperation, OSError, RecursionError, ValueError) as exc:
        print(json.dumps(dict(status="error", error=str(exc))))
        return 2
    print(json.dumps(result, separators=(",", ":")))
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
