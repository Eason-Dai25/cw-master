"""Compare rubric coverage and evidence identity. Read JSON from stdin."""
import json
import sys

LEVEL = {"missing": 0, "partial": 1, "met": 2}


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate key")
    return obj


def label(value):
    return isinstance(value, str) and value and value.strip() == value


def validate(rows, targets):
    if not isinstance(rows, dict) or rows.keys() - targets.keys():
        raise ValueError("Unknown criterion")
    for row in rows.values():
        if not isinstance(row, dict) or row.keys() - {"state", "evidence", "protect"}:
            raise ValueError("Invalid row")
        state = row.get("state")
        evidence = row.get("evidence", {})
        if (state not in (*LEVEL, "unknown") or type(row.get("protect", False)) is not bool
                or not isinstance(evidence, dict)
                or not all(label(k) and label(v) for k, v in evidence.items())
                or (state in ("partial", "met") and not evidence)
                or (state == "missing" and evidence)):
            raise ValueError("Invalid state or evidence")


def compare(data):
    if not isinstance(data, dict) or data.keys() - {"criteria", "before", "after"}:
        raise ValueError("Invalid input")
    targets = data.get("criteria")
    if not isinstance(targets, dict) or not targets or not all(
            label(k) and label(v) for k, v in targets.items()):
        raise ValueError("Expected criterion IDs and source locations")
    old, new = data.get("before", {}), data.get("after")
    validate(old, targets)
    validate(new, targets)
    matrix, review = [], []
    for key, source in targets.items():
        a, b = old.get(key, {}), new.get(key, {})
        prev, state = a.get("state", "unknown"), b.get("state", "unknown")
        evidence = b.get("evidence", {})
        flags = []
        if state != "met":
            flags.append(state)
        if prev in LEVEL and state in LEVEL and LEVEL[state] < LEVEL[prev]:
            flags.append("regression")
        lost = []
        if prev == "met" or a.get("protect"):
            lost = sorted(a.get("evidence", {}).keys() - evidence.keys())
            if lost:
                flags.append("check_replacement")
        if flags:
            review.append(key)
        matrix.append(dict(id=key, source=source, before=prev, after=state,
                           evidence=evidence, lost=lost, flags=flags))
    return dict(matrix=matrix, review=review)


if __name__ == "__main__":
    try:
        result = compare(json.load(sys.stdin.buffer, object_pairs_hook=unique))
        print(json.dumps(result))
        sys.exit(int(bool(result["review"])))
    except (ValueError, TypeError, RecursionError):
        sys.exit(2)
