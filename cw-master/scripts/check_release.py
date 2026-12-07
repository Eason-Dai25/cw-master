"""Read-only change and evidence audit for two isolated coursework directories."""
import argparse
from collections import defaultdict, deque
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
from check_files import checked_path, clean_path, collect, unique_object, verify_location

# Extension hints broaden discovery. They are not a parser for the contents.
INPUTS = set((".py .ipynb .java .kt .m .r .rmd .c .cpp .h .hpp .cs .sql .js .jsx .ts .tsx "
              ".go .rs .rb .php .scala .swift .sh .bat .cmd .ps1 .yaml .yml .toml .xml "
              ".csv .tsv .json .jsonl .parquet .xlsx .xls .ods .sav .dta .mat .db .txt .log "
              ".zip .jar .jl .cc .cxx .csproj .gradle .rkt .dart .kts").split())
OUTPUTS = set((".pdf .docx .doc .odt .md .tex .html .htm .ppt .pptx .odp .key .png .jpg .jpeg "
               ".webp .bmp .gif .svg .tif .tiff .mp4 .mov .webm .mkv .avi .m4v .zip .jar "
               ".xlsx .xls .ods .csv .tsv .log .txt .ipynb").split())
KINDS = ("change", "regression", "evidence")
OPS = ("added", "modified", "deleted")


def require(flag, message):
    if not flag:
        raise ValueError(message)


def rel(value):
    name = clean_path(value)
    require(name == value, "Use exact forward-slash paths")
    return name


def paths(xs):
    require(isinstance(xs, list) and xs, "Expected a nonempty path array")
    names = [rel(n) for n in xs]
    require(len(names) == len(set(names)), "Duplicate path")
    return names


def mapping(value, allowed):
    require(isinstance(value, dict) and set(value) <= set(allowed), "Unknown fields or invalid object")
    return value


def inputs(plan):
    mapping(plan, ("edits", "links", "checks", "version", "unrelated"))
    require(isinstance(plan.get("version", ""), str), "Invalid version")
    for field in ("edits", "links", "unrelated"):
        require(isinstance(plan.get(field, {}), dict), "Invalid " + field)
    edits = {rel(k): v for k, v in plan.get("edits", {}).items()}
    require(all(op in OPS for op in edits.values()), "Invalid edit operation")
    graph = defaultdict(set)
    for dest, sources in plan.get("links", {}).items():
        dest = rel(dest)
        for src in paths(sources):
            graph[src].add(dest)
    unrelated = {rel(k): v for k, v in plan.get("unrelated", {}).items()}
    require(all(isinstance(v, str) and v.strip() for v in unrelated.values()), "Explain exclusions")
    checks = plan.get("checks", [])
    require(isinstance(checks, list), "Expected checks array")
    seen = set()
    for row in checks:
        mapping(row, ("id", "kind", "status", "proof", "covers"))
        label = row.get("id")
        require(isinstance(label, str) and label.strip() and label not in seen, "Invalid or duplicate ID")
        seen.add(label)
        require(row.get("kind") in KINDS and row.get("status") in ("pass", "fail", "unknown"),
                "Invalid check kind or status")
        paths(row.get("covers"))
        require(isinstance(row.get("proof", ""), str), "Invalid proof")
    return edits, graph, unrelated, checks


def impact(graph, changed, all_files, unrelated):
    # Explicit edges take precedence over exclusions. Traverse cycles only once.
    seeds = set(changed)
    incoming = set().union(*graph.values())
    hints = set()
    if any(Path(n).suffix.lower() in INPUTS for n in seeds):
        hints = {n for n in all_files if Path(n).suffix.lower() in OUTPUTS
                 and n not in unrelated and (n not in seeds or n in incoming or
                 Path(n).suffix.lower() not in INPUTS)}
    # Also flag common standalone export chains without assuming identical stems.
    media = {".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v"}
    docs = {".pdf", ".docx", ".doc", ".html", ".ppt", ".pptx", ".odp", ".key"}
    exports = set()
    for n in seeds:
        ext = Path(n).suffix.lower()
        if ext in {".ppt", ".pptx", ".odp", ".key"}:
            exports.update(media | {".pdf"})
        if ext in {".docx", ".doc", ".odt", ".tex", ".md"}:
            exports.add(".pdf")
        if ext in {".png", ".jpg", ".jpeg", ".webp", ".svg", ".bmp"}:
            exports.update(docs | media)
    hints.update(n for n in all_files if Path(n).suffix.lower() in exports and n not in unrelated)
    impacted = set(hints)
    visited = seeds | hints
    todo = deque(sorted(visited))
    while todo:
        item = todo.popleft()
        for dest in sorted(graph.get(item, ())):
            impacted.add(dest)
            if dest not in visited:
                todo.append(dest)
                visited.add(dest)
    return impacted, hints


def audit(left, right, plan):
    edits, graph, unrelated, checks = inputs(plan)
    version = hashlib.sha256(json.dumps([left, right], sort_keys=True,
                             separators=(",", ":")).encode()).hexdigest()
    names = left.keys() | right.keys()
    changes = {n: ("added" if n not in left else "deleted" if n not in right else "modified")
               for n in sorted(names) if left.get(n) != right.get(n)}
    impacted, hints = impact(graph, changes, names, unrelated)
    issues = []
    def flag(code, items):
        if items:
            issues.append(dict(reason=code, items=sorted(items)))

    if not left or not right:
        issues.append(dict(reason="empty_tree"))
    if not changes:
        issues.append(dict(reason="no_change"))
    flag("unexpected_change", {n for n in changes if edits.get(n) != changes[n]})
    flag("expected_edit_not_met", {n for n in edits if changes.get(n) != edits[n]})
    nodes = set(graph) | set().union(*graph.values())
    flag("unknown_reference", (nodes | set(unrelated)) - names)
    flag("exclusion_conflict", set(unrelated) & (impacted | set(changes)))
    flag("missing_evidence", impacted - right.keys())
    flag("empty_artifact", {n for n in (impacted | set(changes)) & right.keys() if not right[n]["size"]})
    bound = plan.get("version") == version
    if not bound:
        issues.append(dict(reason="version_mismatch" if "version" in plan else "unbound"))
    required = {"change": set(changes) | set(edits), "regression": set(changes) | set(edits),
                "evidence": impacted}
    verified = {k: set() for k in KINDS}
    blockers = {k: [] for k in KINDS}
    for check in checks:
        kind = check["kind"]
        covered = set(check["covers"])
        flag("unknown_coverage", covered - names)
        if check["status"] != "pass" or not check.get("proof", "").strip():
            blockers[kind].append(check["id"])
        elif bound:
            verified[kind].update(covered)
    gates = {}
    for kind in KINDS:
        missing = required[kind] - verified[kind]
        gate = dict(unverified=sorted(missing), blocked=blockers[kind])
        gate["status"] = "review" if missing or blockers[kind] else (
            "recorded" if required[kind] else "not_listed")
        gates[kind] = gate
    review = bool(issues or any(g["status"] == "review" for g in gates.values()))
    return dict(status="review" if review else "ok", version=version, changed=changes,
                impacted=sorted(impacted), inferred=sorted(hints), excluded=sorted(unrelated),
                unchanged_evidence=sorted(impacted - changes.keys()), issues=issues, gates=gates)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before", help="immutable baseline copy")
    p.add_argument("after", help="separate candidate copy")
    p.add_argument("--plan", help="external UTF-8 JSON file or - for stdin")
    args = p.parse_args()
    try:
        roots = [checked_path(x) for x in (args.before, args.after)]
        a, b = roots
        require(a.is_dir() and b.is_dir() and not a.samefile(b) and
                a not in b.parents and b not in a.parents, "Use separate, non-nested directories")
        plan = {}
        if args.plan:
            if args.plan == "-":
                data = sys.stdin.buffer.read()
            else:
                path = checked_path(args.plan)
                for root in roots:
                    verify_location(root, path)
                require(path.is_file(), "Expected external plan file")
                data = path.read_bytes()
            plan = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_object)
        result = audit(collect(a, False), collect(b, False), plan)
    except (ValueError, OSError, RecursionError, RuntimeError) as exc:
        print(json.dumps(dict(status="error", error=str(exc))))
        return 2
    print(json.dumps(result, separators=(",", ":")))
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
