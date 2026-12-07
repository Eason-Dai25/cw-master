"""Read-only, literal comparison of transcribed screenshot rows and UTF-8 source.
Exit 0 = scoped transcript match, 1 = review, 2 = input error. Never runs source.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
from io import BytesIO
import json
import re
import sys

sys.dont_write_bytecode = True
from check_files import unique_object
from compare_demo import local


def require(ok, message):
    if not ok:
        raise ValueError(message)


def lines(spec):
    result = []
    for part in spec.split(","):
        m = re.fullmatch(r"([1-9][0-9]*)(?:-([1-9][0-9]*))?", part)
        require(m, "Expected positive line numbers, e.g. 5,9-12")
        a, b = int(m[1]), int(m[2] or m[1])
        require(a <= b and (not result or a > result[-1]), "Use ascending disjoint spans")
        require(len(result) + b - a < 10000, "Select at most 10000 lines per check")
        result.extend(range(a, b + 1))
    return result


def picture(path):
    from PIL import Image
    raw = path.read_bytes()
    try:
        with Image.open(BytesIO(raw), formats=["PNG", "JPEG", "BMP", "WEBP"]) as im:
            require(getattr(im, "n_frames", 1) == 1, "Use a still image")
            require(im.width * im.height <= 32000000, "Image exceeds 32 MP")
            pixels = im.convert("RGBA").tobytes()
            return dict(sha256=sha256(raw).hexdigest(), size=im.size,
                        rgba_sha256=sha256(pixels).hexdigest())
    except (Image.DecompressionBombError, SyntaxError, EOFError) as exc:
        raise ValueError("Invalid or oversized screenshot") from exc


def transcript(raw):
    obj = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_object)
    require(isinstance(obj, dict) and set(obj) == {"image_sha256", "method", "rows"},
            "Expected image_sha256, method and rows")
    require(isinstance(obj["image_sha256"], str) and re.fullmatch("[a-fA-F0-9]{64}", obj["image_sha256"]),
            "Expected image SHA-256")
    require(obj["method"] in ("visual", "manual", "ocr"), "Unknown transcription method")
    rows = obj["rows"]
    require(isinstance(rows, list) and 0 < len(rows) <= 10000, "Expected 1 to 10000 rows")
    for row in rows:
        require(isinstance(row, list) and len(row) == 2, "Expected [number, text]")
        n, value = row
        require(n is None or (type(n) is int and n > 0), "Invalid line number")
        require(value is None or (isinstance(value, str) and not re.search(r"[\r\n\0]", value)),
                "Expected one physical line or null")
    return obj


def compare(source, selected, rows, issues):
    # Keep each occurrence. A constant gutter shift helps alignment but stays reviewable.
    hits = defaultdict(list)
    for n, text in enumerate(source, 1):
        hits[text].append(n)
    numbers = [n for n, _ in rows]
    known = [n for n in numbers if n is not None]
    if len(set(known)) != len(known):
        issues.append("duplicate_number")
    if known != sorted(known):
        issues.append("out_of_order")
    if None in numbers:
        issues.append("unknown_number")
    deltas = {n - target for n, target in zip(numbers, selected) if n is not None}
    aligned = len(rows) == len(selected) and len(deltas) <= 1
    offset = next(iter(deltas), None) if aligned else None
    if offset:
        issues.append("number_offset")
    by_number = dict()
    extras = []
    scope = set(selected)
    for i, (n, value) in enumerate(rows, 1):
        key = selected[i-1] if aligned else n
        if key in scope and key not in by_number:
            by_number[key] = (i, n, value)
        else:
            extras.append(dict(row=i, number=n, text=value))
    if extras:
        issues.append("extra_or_unplaced")
    checks = []
    for n in selected:
        expected = source[n-1] if n <= len(source) else None
        i, shown, text = by_number.get(n, (None, None, None))
        if i is None:
            state = "missing_row"
        elif text is None:
            state = "unreadable"
        elif expected is None:
            state = "outside_source"
        elif expected == text:
            state = "equal"
        elif expected.lstrip(" \t") == text.lstrip(" \t"):
            state = "indentation"
        else:
            state = "different"
        entry = dict(line=n, row=i, number=shown, state=state)
        if state != "equal" or shown != n:
            entry.update(source=expected, observed=text)
            if text is not None:
                entry.update(candidate_count=len(hits[text]), candidates=hits[text][:8])
                if len(hits[text]) > 1:
                    entry["ambiguous_text"] = True
        if state != "equal" and state not in issues:
            issues.append(state)
        checks.append(entry)
    return dict(offset=offset, checks=checks, extras=extras,
                equal=sum(c["state"] == "equal" for c in checks))


def audit(args):
    selected = lines(args.lines)
    path = local(args.image)
    image = picture(path)
    data = local(args.source).read_bytes()
    code = data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    require("\0" not in code, "Expected UTF-8 source text")
    source = code.removesuffix("\n").split("\n") if code else []
    issues = []
    result = dict(image=image, source_sha256=sha256(data).hexdigest(), source_lines=len(source),
                  lines=args.lines, issues=issues, executed=False,
                  limit="Transcription and image comparisons only. No authentication or execution proof.")
    for key in ("reference", "previous"):
        if not getattr(args, key):
            continue
        other = local(getattr(args, key))
        require(not path.samefile(other), "Use a separate comparison image")
        ref = picture(other)
        ref["same_bytes"] = image["sha256"] == ref["sha256"]
        ref["same_pixels"] = image["size"] == ref["size"] and image["rgba_sha256"] == ref["rgba_sha256"]
        result[key] = ref
        if key == "reference" and not ref["same_pixels"]:
            issues.append("reference_differs")
        if key == "previous" and ref["same_pixels"]:
            issues.append("unchanged_image")
    if args.transcript:
        raw = sys.stdin.buffer.read() if args.transcript == "-" else local(args.transcript).read_bytes()
        obj = transcript(raw)
        result.update(method=obj["method"], transcript_sha256=sha256(raw).hexdigest())
        if obj["image_sha256"].lower() != image["sha256"]:
            issues.append("wrong_image_hash")
        else:
            if obj["method"] == "ocr":
                issues.append("confirm_ocr")
            if not any(text and text.strip() for _, text in obj["rows"]):
                issues.append("no_visible_code")
            result.update(compare(source, selected, obj["rows"], issues))
    else:
        issues.append("need_transcript")
    result["status"] = "review" if issues else "match"
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("image", help="local PNG, JPEG, BMP or WebP (Pillow)")
    p.add_argument("source", help="UTF-8 source, never imported or executed")
    p.add_argument("--lines", required=True, help="inclusive source spans, e.g. 3,9-12")
    p.add_argument("--transcript", help="UTF-8 JSON file or - for stdin. Omit to get image.sha256")
    p.add_argument("--reference", help="separate fresh render of these source lines")
    p.add_argument("--previous", help="previous screenshot to check for unchanged pixels")
    args = p.parse_args()
    try:
        result = audit(args)
    except (ValueError, OSError, RuntimeError, ImportError, OverflowError) as exc:
        print(json.dumps(dict(status="error", error=str(exc), executed=False)))
        return 2
    print(json.dumps(result, separators=(",", ":")))
    return int(result["status"] != "match")


if __name__ == "__main__":
    sys.exit(main())
