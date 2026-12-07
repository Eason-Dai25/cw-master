"""Compare two reviewed issue lists. Read-only, no coursework inspection or submission verdict."""
import argparse
from collections import Counter
import json
import sys

sys.dont_write_bytecode = True
from check_files import checked_path, unique_object
from check_release import mapping, require


def label(value):
    return isinstance(value, str) and value and value == value.strip()


def review(data, baseline):
    mapping(data, ("task", "version", "issues"))
    task = data.get("task")
    require(isinstance(task, list) and len(task) == 3 and all(map(label, task)),
            "Supply task as [term, course, assignment]")
    require(label(data.get("version")), "Supply the reviewed version")
    require(isinstance(data.get("issues"), list), "Supply an issues array")
    index, ids = {}, set()
    for item in data["issues"]:
        mapping(item, ("id", "requirement", "cause", "state", "proof", "verified"))
        key = item.get("requirement"), item.get("cause")
        require(all(map(label, key)), "Supply stable requirement and cause labels")
        require(key not in index, "Combine duplicate locations for one requirement and cause")
        if baseline or "id" in item:
            name = item.get("id")
            require(label(name) and name not in ids, "Missing or duplicate issue ID")
            ids.add(name)
        state = item.get("state")
        require(state in ("open", "partial", "resolved", "unknown", "unmatched", "not_applicable"),
                "Invalid issue state")
        require(label(item.get("proof")), "Give evidence and location, or a specific limitation")
        if state in ("resolved", "not_applicable"):
            require(item.get("verified") is True, "Verify the fix or rule change before closing")
        else:
            require("verified" not in item, "Use verified only for a fix or rule change")
        index[key] = item
    return index, ids


def outcome(old, current):
    if current is None:
        return "unknown"
    state = current["state"]
    if old is None:
        require(state in ("open", "partial", "unknown"), "Cannot close or unmatch an untracked issue")
        return "unknown" if state == "unknown" else "new"
    if old["state"] == "resolved":
        if state in ("open", "partial"):
            return "regressed"
        if state == "resolved":
            return "still_resolved"
    return state


def compare(data, exclude_ids=()):
    mapping(data, ("before", "after"))
    before, after = data.get("before"), data.get("after")
    old, prior_ids = review(before, True)
    current, current_ids = review(after, False)
    require(before["task"] == after["task"], "Different assignments cannot be compared")
    excluded = set(exclude_ids)
    require(len(excluded) == len(exclude_ids) and excluded <= prior_ids,
            "Each excluded ID must name a distinct baseline issue")
    reserved = prior_ids | current_ids
    rows, counts, seq = [], Counter(), 1
    for key in dict.fromkeys([*old, *current]):
        prev, now = old.get(key), current.get(key)
        name = now.get("id") if now else None
        if prev:
            require(name is None or name == prev["id"], "Keep the original ID for a matched issue")
            name = prev["id"]
        elif name:
            require(name not in prior_ids, "Cannot reassign an old ID to a different issue")
        else:
            while f"I{seq:03d}" in reserved:
                seq += 1
            name = f"I{seq:03d}"
            seq += 1
        if name in excluded:
            require(now is None, "Do not supply a current assessment for an excluded issue")
            result = "excluded"
        else:
            result = outcome(prev, now)
        counts[result] += 1
        rows.append(dict(id=name, requirement=key[0], cause=key[1], outcome=result,
                         before=prev and prev["state"], before_proof=prev and prev["proof"],
                         after=now and now["state"], after_proof=now and now["proof"]))
    pending = set(counts) - {"resolved", "still_resolved", "not_applicable", "excluded"}
    status = "review" if pending else ("scoped" if excluded else "no_pending")
    return dict(status=status, task=before["task"],
                before=before["version"], after=after["version"], counts=counts, rows=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", default="-",
                        help="UTF-8 JSON with before and after reviews, or - for stdin (default)")
    parser.add_argument("--exclude-id", action="append", default=[], metavar="ID",
                        help="omit a baseline issue explicitly excluded by the user this round (repeatable)")
    args = parser.parse_args()
    try:
        if args.input == "-":
            raw = sys.stdin.buffer.read()
        else:
            path = checked_path(args.input)
            require(path.is_file(), "Expected a regular JSON file")
            raw = path.read_bytes()
        result = compare(json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_object), args.exclude_id)
    except (OSError, ValueError, RuntimeError) as exc:
        print(json.dumps(dict(status="error", error=str(exc))))
        return 2
    print(json.dumps(result, separators=(",", ":")))
    return {"review": 1, "scoped": 3, "no_pending": 0}[result["status"]]


if __name__ == "__main__":
    sys.exit(main())
