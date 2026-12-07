"""Read a private JSON course index. Summarize progress and matched estimates only."""
import argparse
from collections import defaultdict, Counter
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
import sys


def unique(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError("duplicate key")
        obj[k] = v
    return obj


def keys(obj, required, optional=()):
    if not isinstance(obj, dict) or set(obj) - set(required) - set(optional) or set(required) - set(obj):
        raise ValueError("missing or unexpected fields, see semester.md")


def word(x):
    if not isinstance(x, str) or not x.strip() or x != x.strip() or len(x) > 512:
        raise ValueError("expected a short nonempty text field")
    return x


def num(x):
    if type(x) not in (int, Decimal) or not Decimal(x).is_finite():
        raise ValueError("use finite JSON numbers")
    x = Decimal(x)
    if abs(x) > 1000000 or abs(x.as_tuple().exponent)>12:
        raise ValueError("invalid grade scale or precision")
    return x


def display(x):
    return format(x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def summarize(data, term=None, course=None):
    keys(data, ["assignments"])
    if not isinstance(data["assignments"], list):
        raise ValueError("assignments must be an array")
    seen, rows, groups, status, skipped = set(), [], defaultdict(list), Counter(), Counter()
    for record in data["assignments"]:
        keys(record, ["term", "course", "task", "status"],
             ["due", "final", "rubric", "marker", "kind", "feedback", "grades", "next", "receipt"])
        for k, v in record.items():
            if k not in ("feedback", "grades"):
                word(v)
        t, c, name = (record[k] for k in ("term", "course", "task"))
        ident = t, c, name
        if ident in seen:
            raise ValueError("duplicate assignment: update it instead of counting multiple revisions")
        seen.add(ident)
        if (term and t != term) or (course and c != course):
            continue
        if record["status"] not in {"planned","draft","review","ready","submitted","graded"}:
            raise ValueError("unknown status")
        status[record["status"]] += 1
        row = {k:record[k] for k in ("term","course","task","status","due","final","next") if k in record}
        row["submission_evidence_listed"] = bool(record.get("receipt"))
        issues, labels = [], set()
        feedback = record.get("feedback", [])
        grades = record.get("grades", [])
        if not isinstance(feedback, list) or not isinstance(grades, list):
            raise ValueError("grades and feedback must be arrays")
        for f in feedback:
            keys(f, ["id", "state"], ["point", "location", "proof", "reason"])
            for v in f.values():
                word(v)
            if f["id"] in labels or f["state"] not in {"open","pending","verified","already","na","declined"}:
                raise ValueError("duplicate feedback id or invalid state")
            labels.add(f["id"])
            if f["state"] in ("verified","already") and (not f.get("proof") or not f.get("location")):
                raise ValueError("resolved feedback needs location and proof")
            if f["state"] in ("na","declined") and not f.get("reason"):
                raise ValueError("declined or inapplicable feedback needs reason")
            if f["state"] in ("open","pending"):
                issues.append(f["id"])
        row["unresolved_feedback"] = issues
        row["paired_criteria"] = 0
        rows.append(row)
        analyzed = set()
        for g in grades:
            keys(g, ["item","max","estimate","actual"], ["estimate_version","actual_version","source","notes","comparable"])
            item = word(g["item"])
            if item in analyzed:
                raise ValueError("duplicate criterion in one assignment")
            analyzed.add(item)
            for k in ("estimate_version","actual_version","source","notes"):
                if k in g:
                    word(g[k])
            if type(g.get("comparable", False)) is not bool:
                raise ValueError("comparable must be a boolean")
            full = num(g["max"])
            if full <= 0:
                raise ValueError("nonpositive grade scale")
            values = [None if g[k] is None else num(g[k]) for k in ("estimate","actual")]
            if any(x is not None and not 0 <= x <= full for x in values):
                raise ValueError("out of range")
            if None in values:
                skipped["unpaired"] += 1
            elif not all(record.get(k) for k in ("rubric","marker","kind")):
                skipped["unknown_context"] += 1
            elif not g.get("source") or not g.get("comparable"):
                skipped["unconfirmed_basis"] += 1
            elif not g.get("estimate_version") or g["estimate_version"] != g.get("actual_version"):
                skipped["different_or_unknown_version"] += 1
            else:
                key = (t,c,record["marker"],record["rubric"],record["kind"],item,full)
                groups[key].append((name,(values[0]-values[1])*100/full))
                row["paired_criteria"] += 1
    summary = []
    for key, pairs in sorted(groups.items()):
        t,c,m,r,k,item,full = key
        diffs = [d for _,d in pairs]
        summary.append({"term":t,"course":c,"marker":m,"rubric":r,"kind":k,"item":item,"max":str(full),
                        "n":len(pairs), "mean_bias_pp":display(sum(diffs)/len(diffs)),
                        "mean_absolute_error_pp":display(sum(map(abs,diffs))/len(diffs)),
                        "differences_pp":{task:display(d) for task,d in pairs}})
    return {"assignments":rows,"by_status":dict(status),"comparisons":summary,
            "excluded_grade_pairs":dict(skipped),"scope":"descriptive_only_no_grade_adjustment"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("index", help="local JSON or - for stdin")
    p.add_argument("--term")
    p.add_argument("--course")
    a = p.parse_args()
    try:
        raw = sys.stdin.buffer.read() if a.index == "-" else Path(a.index).read_bytes()
        doc = json.loads(raw.decode("utf-8-sig"), parse_float=Decimal, parse_constant=Decimal, object_pairs_hook=unique)
        report = summarize(doc,a.term,a.course)
    except (OSError, ValueError, RecursionError, ArithmeticError) as exc:
        print(json.dumps({"error":str(exc)}))
        return 2
    print(json.dumps(report,ensure_ascii=True,indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
