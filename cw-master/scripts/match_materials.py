"""Locate literal course-material candidates in supplied UTF-8 JSON. Never open source labels."""
import argparse
import json
from pathlib import Path
import sys


def unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("duplicate key")
    return data


def label(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("expected non-empty string")
    return value.strip()


def fields(row, required, optional=()):
    if not isinstance(row, dict) or not set(required) <= row.keys() or row.keys() - set(required) - set(optional):
        raise ValueError("invalid fields")
    for key in row.keys() & {"course", "term", "week", "source", "location"}:
        label(row[key])


def passages(item):
    meta = ("course", "term", "week")
    if isinstance(item, dict) and "cells" in item:
        fields(item, ("source", "cells"), meta)
        if not isinstance(item["cells"], list):
            raise ValueError("expected notebook cells")
        for i, cell in enumerate(item["cells"], 1):
            if not isinstance(cell, dict) or cell.get("cell_type") not in ("code", "markdown", "raw"):
                raise ValueError("invalid cell")
            if cell["cell_type"] == "raw":
                continue
            source = cell.get("source")
            if isinstance(source, list) and all(isinstance(s, str) for s in source):
                source = "".join(source)
            if not isinstance(source, str):
                raise ValueError("invalid cell source")
            yield f"cell {i}", source.casefold()
    else:
        fields(item, ("source", "location", "text"), meta)
        yield item["location"], label(item["text"]).casefold()


def match(data):
    fields(data, ("questions", "materials"), ("course", "term"))
    questions = data["questions"]
    if not isinstance(questions, dict) or not questions or not isinstance(data["materials"], list):
        raise ValueError("expected questions object and materials array")
    materials = [(m, list(passages(m))) for m in data["materials"]]
    results = {}
    for qid, q in questions.items():
        label(qid)
        fields(q, ("terms",), ("week",))
        if not isinstance(q["terms"], list) or not q["terms"]:
            raise ValueError("expected non-empty terms array")
        terms = [label(t) for t in q["terms"]]
        expected = {k: data.get(k) for k in ("course", "term")}
        if "week" in q:
            expected["week"] = q["week"]
        hits, excluded = [], []
        for index, (item, chunks) in enumerate(materials, 1):
            unknown = [k for k, v in expected.items() if not v or k not in item]
            different = [k for k, v in expected.items() if k not in unknown
                         and label(v).casefold() != label(item[k]).casefold()]
            for location, content in chunks:
                found = [t for t in terms if t.casefold() in content]
                if not found:
                    continue
                if different:
                    excluded.append(dict(index=index, mismatch=different))
                    break
                hits.append(dict(index=index, source=item["source"], location=location,
                                 terms=found, unknown=unknown))
        status = "unlocated" if not hits else "review"
        if len(hits) == 1 and not hits[0]["unknown"]:
            status = "candidate"
        results[qid] = dict(status=status, hits=hits, excluded=excluded)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="JSON file or - for stdin")
    path = parser.parse_args().input
    try:
        raw = sys.stdin.buffer.read() if path == "-" else Path(path).read_bytes()
        result = match(json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique))
    except (OSError, ValueError, RecursionError) as exc:
        print("Invalid input:", exc, file=sys.stderr)
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
