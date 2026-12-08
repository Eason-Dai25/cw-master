"""Plan selective coursework rechecks. Never runs a project or awards a pass."""
import argparse
from graphlib import TopologicalSorter
import hashlib
import json
import secrets
import sys

sys.dont_write_bytecode = True
from check_files import checked_path, collect, unique_object, verify_location
from check_release import mapping, paths, require
from readiness import methods, scan_batch


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def text(x):
    return isinstance(x, str) and bool(x.strip())


def validate(plan):
    mapping(plan, ("task", "rules", "environment", "checks"))
    for key in ("task", "rules", "environment"):
        require(text(plan.get(key)), "Supply " + key)
    checks = plan.get("checks")
    require(isinstance(checks, dict) and checks, "Supply named checks")
    graph, tracked = {}, set()
    for label, item in checks.items():
        mapping(item, ("files", "needs", "test", "always", "requires"))
        if "requires" in item:
            methods(item["requires"])
        require(text(label) and label == label.strip() and text(item.get("test")),
                "Name each check and its test")
        require(type(item.get("always", False)) is bool, "Invalid always flag")
        tracked.update(paths(item.get("files")))
        deps = item.get("needs", [])
        require(isinstance(deps, list) and all(text(k) and k in checks for k in deps)
                and len(deps) == len(set(deps)), "Unknown or duplicate dependency")
        graph[label] = deps
    return list(TopologicalSorter(graph).static_order()), tracked


def outcomes(obj, version, checks):
    mapping(obj, ("version", "checks"))
    require(obj.get("version") == version, "Results do not match this version")
    rows = mapping(obj.get("checks"), checks)
    for k, row in rows.items():
        mapping(row, ("status", "proof", "observed"))
        needed = set(checks[k].get("requires", []))
        observed = methods(row["observed"]) if "observed" in row else set()
        require(not observed or needed, "Declare evidence kinds before recording them")
        if row.get("status") == "pass":
            require(needed <= observed, "Missing evidence for " + k)
        require(row.get("status") in ("pass", "fail", "unknown"), "Invalid result")
        require(isinstance(row.get("proof", ""), str), "Invalid proof")
    return rows


def schedule(files, plan, prior=None, results=None, full=False):
    order, tracked = validate(plan)
    checks = plan["checks"]
    version = digest([plan, files])
    missing = sorted(tracked - files.keys())
    extra = sorted(files.keys() - tracked)
    empty = sorted(k for k, v in files.items() if not v["size"])
    incomplete = bool(missing or extra or empty)
    if results is not None:
        require(not incomplete, "Map all files and resolve missing or empty inputs first")
        outcomes(results, version, checks)
        snap = dict(schema=1, files=files, plan=plan, results=results)
        return dict(snapshot=snap, checksum=digest(snap))

    common, old, previous, changes = [], {}, {}, {}
    if full:
        common.append("full_review")
    if incomplete:
        common.append("incomplete_scope")
    if prior is None:
        common.append("no_baseline")
    else:
        mapping(prior, ("snapshot", "checksum"))
        snap = mapping(prior.get("snapshot"), ("schema", "plan", "files", "results"))
        require(snap.get("schema") == 1 and digest(snap) == prior.get("checksum"), "Invalid snapshot")
        prior_plan = snap.get("plan")
        _, old_files = validate(prior_plan)
        before = snap.get("files")
        require(isinstance(before, dict) and old_files == before.keys(), "Incomplete baseline")
        old = prior_plan["checks"]
        previous = outcomes(snap.get("results"), digest([prior_plan, before]), old)
        changes = {
            f: "added" if f not in before else "deleted" if f not in files else "modified"
            for f in sorted(set(before) | set(files)) if before.get(f) != files.get(f)}
        for key in ("task", "rules", "environment"):
            if prior_plan[key] != plan[key]:
                common.append("changed_" + key)
        if old.keys() - checks.keys():
            common.append("removed_checks")

    rerun, reuse, versions = {}, {}, {}
    nonce = secrets.token_hex(16)
    context = [plan[k] for k in ("task", "rules", "environment")]
    for k in order:
        item = checks[k]
        if not incomplete:
            versions[k] = digest([context, k, item, {f: files[f] for f in item["files"]},
                                  {d: versions[d] for d in item.get("needs", [])}])
            if item.get("always"):
                # Older version-only clients must also invalidate this entire chain.
                versions[k] = digest([versions[k], nonce])
        why = list(common)
        if item.get("always"):
            why.append("always")
        if prior is not None:
            if old.get(k) != item:
                why.append("new_or_redefined")
            result = previous.get(k, {})
            if result.get("status") != "pass" or not text(result.get("proof")):
                why.append("no_verified_pass")
            why.extend("file:" + f for f in item["files"] if f in changes)
            why.extend("upstream:" + d for d in item.get("needs", []) if d in rerun)
        if why:
            rerun[k] = why
        else:
            reuse[k] = previous[k]["proof"]
    required = list(rerun)
    kinds = {k: c["requires"] for k, c in checks.items() if "requires" in c}
    gate = dict(batch=scan_batch(nonce, versions, required, kinds), versions=versions.copy(), rerun=required)
    if kinds:
        gate["requires"] = kinds
    return dict(status="review" if rerun else "candidates_only", version=version, versions=versions,
                gate=gate,
                changes=changes, missing=missing, unmapped=extra, empty=empty,
                removed_checks=sorted(old.keys()-checks.keys()), rerun=rerun, reuse_candidates=reuse)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", help="isolated directory with the exact files under review")
    p.add_argument("plan", help="external JSON dependency map")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--record", help="external JSON results bound to the scan version")
    group.add_argument("--prior", help="previous verified record for comparison")
    p.add_argument("--full", action="store_true", help="disable reuse")
    args = p.parse_args()
    try:
        root = checked_path(args.root)
        require(root.is_dir(), "Expected directory")
        def load(name):
            if name is None:
                return None
            path = checked_path(name)
            verify_location(root, path)
            return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)
        require(not (args.full and args.record), "Use --full for planning only")
        result = schedule(collect(root, False), load(args.plan), load(args.prior),
                          load(args.record), args.full)
    except (OSError, ValueError, RuntimeError, TypeError, KeyError) as exc:
        print(json.dumps(dict(status="error", error=str(exc))))
        return 2
    print(json.dumps(result, separators=(",", ":")))
    return int(bool(result.get("rerun")))


if __name__ == "__main__":
    sys.exit(main())
