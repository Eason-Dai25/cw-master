"""Aggregate an already reviewed checklist. Reads UTF-8 JSON from stdin only."""
import argparse
from collections import Counter
import json
import re
import sys


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate key")
    return obj


def label(value):
    return isinstance(value, str) and value == value.strip() and bool(value)


def fingerprint(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", value):
        raise ValueError("expected a SHA-256 fingerprint")
    return value.lower()


def summarize(data, *, bound=False):
    fields = {"complete", "required", "checks"}
    if not isinstance(data, dict) or set(data) not in (fields, fields | {"versions"}):
        raise ValueError("supply complete, required, checks")
    complete, required, checks = data["complete"], data["required"], data["checks"]
    if type(complete) is not bool or not isinstance(required, list) or not isinstance(checks, dict):
        raise ValueError("expected boolean, list and object")
    if not all(map(label, required)) or len(set(required)) != len(required) or checks.keys() - set(required):
        raise ValueError("invalid, duplicate or unexpected requirement")
    versions = data.get("versions", {})
    if not isinstance(versions, dict) or versions.keys() - set(required):
        raise ValueError("supply current versions by requirement ID")
    versions = {k: fingerprint(v) for k, v in versions.items()}
    bound = bound or "versions" in data or any(
        isinstance(row, dict) and "version" in row for row in checks.values())
    status, depth = Counter(), Counter()
    fix, pending, issues = {}, {}, {}
    for item in required:
        if item not in checks:
            status["unknown"] += 1
            depth["none"] += 1
            pending[("absent", item)] = [item]
            continue
        row = checks[item]
        keys = {"state", "depth", "basis"}
        if not isinstance(row, dict) or set(row) - {"version"} not in (keys, keys | {"cause"}):
            raise ValueError("invalid row fields")
        state, level = row["state"], row["depth"]
        if state not in ("met", "partial", "missing", "conflict", "unknown"):
            raise ValueError("invalid state")
        if level not in ("verified", "read", "none") or not label(row["basis"]):
            raise ValueError("give verification depth and evidence or limitation")
        passed = state == "met" and level == "verified"
        if passed and "cause" in row:
            raise ValueError("unexpected cause on a verified pass")
        if not passed and not label(row.get("cause")):
            raise ValueError("give a cause for every unresolved item")
        if bound:
            evidence = fingerprint(row["version"]) if "version" in row else None
            if item not in versions:
                issues[item] = "missing_current_version"
            elif evidence is None:
                issues[item] = "missing_evidence_version"
            elif evidence != versions[item]:
                issues[item] = "stale_evidence"
            if item in issues:
                status["unknown"] += 1
                depth["none"] += 1
                pending[("binding", item)] = [item]
                continue
        status[state] += 1
        depth[level] += 1
        if passed:
            continue
        # A reported defect without supporting evidence still needs verification.
        groups = fix if level == "verified" and state != "unknown" else pending
        groups.setdefault(("cause", row["cause"]), []).append(item)
    def groups_of(table):
        return [{"cause": name if kind == "cause" else None, "items": ids}
                for (kind, name), ids in table.items()]
    incomplete = not complete or not required or bool(pending)
    decision = "revise" if fix else ("incomplete" if incomplete else "ready")
    return {**({"binding_issues": issues} if bound else {}),
            "decision": decision, "incomplete": incomplete, "required": len(required),
            "states": dict(status), "depths": dict(depth), "fix": groups_of(fix),
            "pending": groups_of(pending), "known_causes": len({k for k in (*fix, *pending)
                                                                if k[0] == "cause"})}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bound", action="store_true",
                        help="require matching current and evidence SHA-256s for each check")
    args = parser.parse_args()
    try:
        obj = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"), object_pairs_hook=unique)
        result = summarize(obj, bound=args.bound)
    except (ValueError, RecursionError, OSError) as exc:
        print("Invalid checklist:", exc, file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return int(result["decision"] != "ready")


if __name__ == "__main__":
    sys.exit(main())
