"""Compare two specific coursework files. Optionally save a private version record."""
import argparse
import datetime as dt
import difflib
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import uuid
import zipfile


def local(value, directory=False):
    raw = os.fspath(value).replace("\\", "/")
    if raw.startswith(("//", "/??/")) or ":" in (raw[2:] if len(raw) > 2 and raw[1:3] == ":/" else raw):
        raise ValueError("Use an ordinary local path. Network/device paths and named streams are unsupported.")
    p = Path(value)
    if ".." in p.parts or (p.drive and not p.is_absolute()):
        raise ValueError("Use an absolute path or a simple relative path.")
    p = p.absolute()
    for ancestor in reversed((p, *p.parents)):
        info = ancestor.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError("Use regular local files without links or reparse points.")
    if not (p.is_dir() if directory else p.is_file()):
        raise ValueError("Expected a private directory." if directory else "Expected an ordinary file.")
    return p.resolve(strict=True)


def fingerprint(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return {"file": p.name, "bytes": p.stat().st_size, "sha256": h.hexdigest()}


def identity(p):
    s = p.stat()
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def components(p):
    with zipfile.ZipFile(p) as z:
        items = z.infolist()
        if len(items) > 20000 or len({i.filename for i in items}) != len(items):
            raise ValueError("Too many or duplicate archive entries.")
        return {i.filename: (i.CRC, i.file_size) for i in items if not i.is_dir()}


def inspect_diff(a, b):
    kind = a.suffix.lower()
    if kind != b.suffix.lower():
        return {"mode": "binary"}
    if kind in {".docx", ".xlsx", ".pptx", ".zip", ".odt", ".ods", ".odp"}:
        old, new = components(a), components(b)
        paths = sorted(n for n in old.keys() | new.keys() if old.get(n) != new.get(n))
        return {"mode": "archive_crc_size", "count": len(paths), "parts": paths[:100]}
    if kind in {".txt", ".md", ".py", ".csv", ".java", ".tex", ".json", ".sql", ".r", ".cpp", ".js", ".tsv"}:
        if max(a.stat().st_size, b.stat().st_size) <= 2_000_000:
            try:
                x, y = (p.read_bytes().decode("utf-8").splitlines(keepends=True) for p in (a, b))
            except UnicodeError:
                return {"mode": "binary"}
            if max(len(x), len(y)) <= 30000:
                changes = [{"op": op, "old": [i, j], "new": [k, l]}
                           for op, i, j, k, l in difflib.SequenceMatcher(None, x, y).get_opcodes()
                           if op != "equal"]
                return {"mode": "lines_zero_based_half_open", "count": len(changes), "ranges": changes[:100]}
    return {"mode": "binary"}


def compare(args):
    a, b = local(args.before), local(args.after)
    if a.samefile(b):
        raise ValueError("Baseline and result must be separate files.")
    log = None
    if args.record:
        log = local(args.record, directory=True)
        if not args.reason.strip():
            raise ValueError("Recording needs --reason.")
        if any(folder.samefile(b.parent) for folder in (log, *log.parents)):
            raise ValueError("Keep records outside the final file directory.")
    before = identity(a), identity(b)
    x, y = fingerprint(a), fingerprint(b)
    diff = inspect_diff(a, b)
    if before != (identity(a), identity(b)):
        raise ValueError("File changed during comparison. Retry with stable copies.")
    flags = []
    if not y["bytes"]:
        flags.append("empty_result")
    if x["bytes"] >= 4096 and y["bytes"] * 10 < x["bytes"]:
        flags.append("size_drop_over_90_percent")
    result = {"schema": 2, "utc": dt.datetime.now(dt.timezone.utc).isoformat(),
              "before": x, "after": y, "changed": x["sha256"] != y["sha256"], "difference": diff,
              "flags": flags, "reason": args.reason, "decisions": args.decision,
              "teacher_updates": args.teacher, "checks": args.check, "open_items": args.pending,
              "scores": args.score}
    if log:
        name = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex + ".json"
        result["record"] = name
        with (log / name).open("x", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
    return int(bool(flags)), result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before")
    parser.add_argument("after")
    parser.add_argument("--record", metavar="PRIVATE_DIR", help="Existing private log directory outside submission.")
    parser.add_argument("--reason", default="")
    for key in ("decision", "teacher", "check", "pending", "score"):
        parser.add_argument("--" + key, action="append", default=[], help="Short factual entry. Repeat as needed.")
    try:
        code, data = compare(parser.parse_args())
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile, NotImplementedError) as exc:
        code, data = 2, {"error": str(exc)}
    print(json.dumps(data, ensure_ascii=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
