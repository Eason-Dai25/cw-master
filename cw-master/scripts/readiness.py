"""Aggregate an already reviewed checklist. Reads UTF-8 JSON from stdin only."""
import argparse
from collections import Counter
import hashlib
import json
import re
import sys

sys.dont_write_bytecode = True
from check_submission import COURSE_SOURCES, manifest_basis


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


METHODS = frozenset(("archive", "inspect", "recompute", "run", "control",
                     "frames", "asr", "listen", "author"))


def methods(values):
    """Evidence kinds are independent. A reconstruction cannot stand in for a run."""
    if (not isinstance(values, list) or not values
            or not all(isinstance(v, str) and v in METHODS for v in values)
            or len(set(values)) != len(values)):
        raise ValueError("expected distinct evidence kinds")
    return set(values)


def scan_batch(nonce, versions, rerun, requires=None):
    """Bind the scan ID to its exact recheck list. Detect mix-ups, not forgery."""
    fields = [nonce, versions, rerun]
    if requires:
        fields.append(requires)
    raw = json.dumps(fields, sort_keys=True, separators=(",", ":"))
    return nonce + hashlib.sha256(raw.encode()).hexdigest()[:32]


def unpack_gate(gate):
    if not isinstance(gate, dict) or set(gate) - {"requires"} != {"batch", "versions", "rerun"}:
        raise ValueError("supply the unmodified scan gate")
    batch = fingerprint(gate["batch"])
    versions, rerun = gate["versions"], gate["rerun"]
    if (not isinstance(versions, dict) or not all(map(label, versions))
            or not isinstance(rerun, list) or not all(map(label, rerun))
            or len(rerun) != len(set(rerun)) or (versions and set(rerun) - versions.keys())):
        raise ValueError("invalid gate versions or rerun list")
    requires = gate.get("requires", {})
    if not isinstance(requires, dict) or requires.keys() - (versions.keys() | set(rerun)):
        raise ValueError("unknown evidence requirement")
    for kinds in requires.values():
        methods(kinds)
    if batch != scan_batch(batch[:32], versions, rerun, requires):
        raise ValueError("scan gate has changed")
    return batch, {k: fingerprint(v) for k, v in versions.items()}, set(rerun)


def scope_issues(review, required, scanned):
    """Check coverage of the declared brief, not authenticity of its contents."""
    if not isinstance(review, dict) or set(review) - {"basis", "areas"}:
        raise ValueError("invalid review scope")
    areas = review.get("areas", {})
    if not isinstance(areas, dict) or not all(label(k) and label(v) for k, v in areas.items()):
        raise ValueError("expected named requirements and review areas")
    issues = []
    basis = manifest_basis(review.get("basis", {}))
    if basis["source"] not in COURSE_SOURCES or not basis["located"]:
        issues.append("missing_requirement_source")
    if not basis["complete"]:
        issues.append("incomplete_requirement_list")
    for area in ("content", "delivery"):
        if area not in areas.values():
            issues.append("missing_" + area + "_review")
    if set(areas.values()) - {"content", "delivery", "support"}:
        raise ValueError("unknown review area")
    if areas.keys() != set(required) or set(required) != scanned:
        issues.append("scope_mismatch")
    return issues


def summarize(data, *, bound=False, fresh=False, formal=False):
    fields = {"complete", "required", "checks"}
    if not isinstance(data, dict) or set(data) - {"versions", "gate", "review"} != fields:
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
    formal = formal or "review" in data
    fresh = formal or fresh or "gate" in data or any(
        isinstance(row, dict) and "batch" in row for row in checks.values())
    batch, rerun, requires = None, set(), {}
    if "gate" in data:
        batch, current, rerun = unpack_gate(data["gate"])
        requires = data["gate"].get("requires", {})
        if requires.keys() - set(required):
            raise ValueError("evidence requirement omitted from checklist")
        if any(current.get(k) != v for k, v in versions.items()):
            raise ValueError("versions disagree with the scan gate")
        versions = current
    bound = fresh or bound or "versions" in data or any(
        isinstance(row, dict) and "version" in row for row in checks.values())
    status, depth = Counter(), Counter()
    fix, pending, issues, gaps = {}, {}, {}, {}
    for item in required:
        if item not in checks:
            status["unknown"] += 1
            depth["none"] += 1
            pending[("absent", item)] = [item]
            continue
        row = checks[item]
        keys = {"state", "depth", "basis"}
        if not isinstance(row, dict) or set(row) - {"version", "batch", "observed"} not in (keys, keys | {"cause"}):
            raise ValueError("invalid row fields")
        observed = methods(row["observed"]) if "observed" in row else set()
        if observed and item not in requires:
            raise ValueError("declare evidence kinds in the scan plan first")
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
            checked = fingerprint(row["batch"]) if "batch" in row else None
            if fresh and batch is None:
                issues[item] = "missing_gate"
            elif item not in versions:
                issues[item] = "missing_current_version"
            elif evidence is None:
                issues[item] = "missing_evidence_version"
            elif evidence != versions[item]:
                issues[item] = "stale_evidence"
            elif item in rerun and checked != batch:
                issues[item] = "missing_batch" if checked is None else "stale_batch"
            if item in issues:
                status["unknown"] += 1
                depth["none"] += 1
                pending[("binding", item)] = [item]
                continue
        if passed and item in requires and (lacking := set(requires[item]) - observed):
            gaps[item] = sorted(lacking)
            status["unknown"] += 1
            depth["none"] += 1
            pending[("evidence", item)] = [item]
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
    scope = scope_issues(data.get("review", {}), required, set(versions) | rerun) if formal else []
    incomplete = not complete or not required or bool(pending) or bool(scope)
    decision = "revise" if fix else ("incomplete" if incomplete else "ready")
    return {**({"evidence_gaps": gaps} if requires else {}),
            **({"binding_issues": issues} if bound else {}),
            **({"scope_issues": scope} if formal else {}),
            "decision": decision, "incomplete": incomplete, "required": len(required),
            "states": dict(status), "depths": dict(depth), "fix": groups_of(fix),
            "pending": groups_of(pending), "known_causes": len({k for k in (*fix, *pending)
                                                                if k[0] == "cause"})}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bound", action="store_true",
                        help="require matching current and evidence SHA-256s for each check")
    parser.add_argument("--fresh", action="store_true",
                        help="also require this scan's gate and batch on every mandatory recheck")
    parser.add_argument("--formal", action="store_true",
                        help="require a sourced content and delivery review plus fresh evidence")
    args = parser.parse_args()
    try:
        obj = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"), object_pairs_hook=unique)
        result = summarize(obj, bound=args.bound, fresh=args.fresh, formal=args.formal)
    except (ValueError, RecursionError, OSError) as exc:
        print("Invalid checklist:", exc, file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return int(result["decision"] != "ready")


if __name__ == "__main__":
    sys.exit(main())
