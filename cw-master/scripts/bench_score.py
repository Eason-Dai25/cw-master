"""Compare human or blind-review verdicts. No model calls or hidden trigger simulation."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

LEVEL = {"pass": 2, "partial": 1, "fail": 0}
ROOT = Path(__file__).resolve().parents[1]


def unique(pairs):
    result = {}
    for k,v in pairs:
        if k in result:
            raise ValueError("duplicate key")
        result[k]=v
    return result


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"),object_pairs_hook=unique)


def score(records, key):
    if type(records) is not dict or set(records)!={"old","new"}:
        raise ValueError("supply old and new groups")
    result = {}
    for group, r in records.items():
        if type(r) is not dict or set(r)!={"cases","triggers"}:
            raise ValueError("each group requires cases and triggers")
        for kind in ("cases","triggers"):
            if type(r[kind]) is not dict or set(r[kind])-set(key[kind]):
                raise ValueError("invalid or unknown case ids")
            if r[kind].keys() != records["old"][kind].keys():
                raise ValueError("only compare identical sets of cases")
        if not all(type(x) is str and x in LEVEL for x in r["cases"].values()):
            raise ValueError("use pass/partial/fail")
        if not all(type(b) is bool for b in r["triggers"].values()):
            raise ValueError("trigger decisions must be boolean")
        tp = {i: b for i,b in r["triggers"].items() if b != key["triggers"][i]}
        result[group]={"cases":dict(Counter(r["cases"].values())),
                       "false_positive":[i for i,b in tp.items() if b],
                       "false_negative":[i for i,b in tp.items() if not b],
                       "correct_triggers":len(r["triggers"])-len(tp)}
    diff = {"improved":[],"unchanged":[],"regressed":[]}
    for ident, v in records["old"]["cases"].items():
        delta = LEVEL[records["new"]["cases"][ident]] - LEVEL[v]
        diff["improved" if delta>0 else "regressed" if delta<0 else "unchanged"].append(ident)
    result["paired_cases"]=diff
    result["tested"]={k:len(v) for k,v in records["old"].items()}
    if not any(result["tested"].values()):
        raise ValueError("empty test")
    result["not_tested"]={k:sorted(set(key[k])-set(v)) for k,v in records["old"].items()}
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("judgments",type=Path)
    args=p.parse_args()
    try:
        report=score(load(args.judgments), load(ROOT/"evals"/"key.json"))
    except (ValueError, OSError, TypeError, KeyError, RecursionError) as exc:
        print(json.dumps({"error":str(exc)}))
        return 2
    print(json.dumps(report,sort_keys=True,indent=2))
    return 0


if __name__=="__main__":
    sys.exit(main())
