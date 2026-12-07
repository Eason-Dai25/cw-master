"""CW file guard v2. Python 3.8+. Compares ordinary file bytes, not document meaning."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import sys


def clean_path(value):
    """Exact, portable root-relative file name. No globs, ADS or traversal."""
    if not isinstance(value, str):
        raise ValueError("Expected a relative file name.")
    name = value.replace("\\", "/")
    if (PureWindowsPath(name).anchor or ":" in name or "\0" in name
            or any(p in ("", ".", "..") for p in name.split("/"))):
        raise ValueError("Use a relative file name without '.' or '..'.")
    return name


def check_link(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise ValueError("Links, junctions and reparse points are unsupported.")


def checked_path(value):
    # Inspect raw names before calling resolve, lstat or open on Windows.
    raw = os.fspath(value).replace("\\", "/")
    tail = raw[2:] if re.match(r"^[A-Za-z]:/", raw) else raw
    if (not raw or "\0" in raw or ":" in tail
            or re.match(r"^/+(?:\?{1,2}|\.)(?:/|$)", raw)):
        raise ValueError("Invalid path, device namespace or alternate data stream.")
    path = Path(value)
    if ".." in path.parts:
        raise ValueError("Do not use '..' in target or manifest paths.")
    path = path.absolute()
    for part in reversed((path, *path.parents)):
        if os.name == "nt" and part.name:
            stem = part.name.split(".", 1)[0].rstrip().upper()
            if (part.name.endswith((" ", ".")) or any(c in part.name for c in '*?"<>|:')
                    or re.fullmatch(r"CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[0-9¹²³]", stem)):
                raise ValueError("Ambiguous or reserved Windows file name.")
        check_link(part)
    return path.resolve(strict=False)


def verify_location(root, manifest):
    if not manifest.parent.is_dir():
        raise ValueError("Create the manifest's parent directory first.")
    if (manifest == root or root in manifest.parents or
            (root.exists() and (any(root.samefile(p) for p in manifest.parents)
                                or (manifest.exists() and root.samefile(manifest))))):
        raise ValueError("Manifest must be outside the target.")
    if manifest.exists() and not manifest.is_file():
        raise ValueError("Manifest must be a regular file.")


def root_hash(root):
    normalized = os.path.normcase(str(root))
    return hashlib.sha256(os.fsencode(normalized)).hexdigest()


def digest(path):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError("Only ordinary files can be hashed.")
    h = hashlib.sha256()
    with path.open("rb") as stream:
        if not os.path.samestat(before, os.fstat(stream.fileno())):
            raise ValueError("File changed while opening. Retry.")
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    after = path.lstat()
    if (not os.path.samestat(before, after) or before.st_mtime_ns != after.st_mtime_ns
            or before.st_size != after.st_size):
        raise ValueError("File changed while hashing. Retry.")
    return {"sha256": h.hexdigest(), "size": before.st_size}


def collect(root, single):
    check_link(root)
    if single:
        try:
            root.lstat()
        except FileNotFoundError:
            return {}
        return {clean_path(root.name): digest(root)}
    if not root.is_dir():
        raise ValueError("Expected an existing directory.")
    files = {}
    stack = [root]
    while stack:
        folder = stack.pop()
        check_link(folder)
        for path in sorted(folder.iterdir()):
            check_link(path)
            if root not in path.resolve(strict=True).parents:
                raise ValueError("Entry outside target directory.")
            if path.is_dir():
                stack.append(path)
            else:
                name = path.relative_to(root).as_posix()
                if clean_path(name) != name:
                    raise ValueError("Non-portable filename in directory.")
                files[name] = digest(path)
    return files


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key in manifest.")
        result[key] = value
    return result


def read_snapshot(root, manifest):
    with manifest.open("r", encoding="utf-8") as src:
        data = json.load(src, object_pairs_hook=unique_object)
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 2:
        raise ValueError("Unsupported manifest. Rebuild from the untouched baseline with v2.")
    if (set(data) != {"version", "kind", "root_sha256", "files"}
            or data["kind"] not in ("file", "directory") or not isinstance(data["files"], dict)):
        raise ValueError("Invalid v2 manifest format.")
    if data["root_sha256"] != root_hash(root):
        raise ValueError("Wrong target. Use the original snapshot path.")
    single = data["kind"] == "file"
    files = data["files"]
    for name, record in files.items():
        if (clean_path(name) != name or not isinstance(record, dict)
                or set(record) != {"size", "sha256"} or type(record["size"]) is not int
                or record["size"] < 0 or not isinstance(record["sha256"], str)
                or not re.fullmatch("[0-9a-f]{64}", record["sha256"])):
            raise ValueError("Invalid file record in manifest.")
    if single and set(files) != {root.name}:
        raise ValueError("Single-file name differs from snapshot.")
    return single, files


def compare(old, new, expected):
    changed = {name: "added" if name not in old else "deleted" if name not in new else "modified"
               for name in sorted(old.keys() | new.keys()) if old.get(name) != new.get(name)}
    unexpected = {k: v for k, v in changed.items() if expected.get(k) != v}
    missing = sorted(expected.keys() - changed.keys())
    alerts = {}
    for name, kind in changed.items():
        if kind == "deleted":
            continue
        size = new[name]["size"]
        if not size:
            alerts[name] = "empty_file"
        elif kind == "modified":
            previous = old[name]["size"]
            if previous >= 4096 and size * 10 < previous:
                alerts[name] = "size_reduced_by_over_90_percent"
    failed = bool(unexpected or missing or alerts)
    return int(failed), {
        "status": "review" if failed else "passed", "file_count": len(new),
        "expected_changes": {k: v for k, v in changed.items() if expected.get(k) == v},
        "unexpected_changes": unexpected, "expected_but_unchanged": missing,
        "size_alerts": alerts,
        "unchanged_empty_files": sorted(k for k in new if not new[k]["size"] and k not in changed)}


def main():
    parser = argparse.ArgumentParser(
        description="Check ordinary file bytes, not document meaning. No target is edited.",
        epilog="Exit 0: snapshot saved or scope matched. 1: review changes. 2: input/I/O error.")
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("snapshot", "compare"):
        sub = commands.add_parser(action, help="Create a v2 manifest." if action == "snapshot"
                                  else "Check changes against a v2 manifest at the original path.")
        sub.add_argument("target", help="Local directory or individual file.")
        sub.add_argument("manifest", help="JSON outside target. Snapshot requires a new file.")
        if action == "compare":
            for flag, verb in (("allow", "modified"), ("add", "added"), ("delete", "deleted")):
                sub.add_argument("--" + flag, action="append", default=[], metavar="RELPATH",
                                 help="File expected to be " + verb + ". Exact relative name. "
                                 "Repeat for more. Does not perform the operation.")
    args = parser.parse_args()
    root, manifest = checked_path(args.target), checked_path(args.manifest)
    verify_location(root, manifest)
    if args.action == "snapshot":
        if not root.exists():
            raise ValueError("Snapshot target does not exist.")
        single = not root.is_dir()
        files = collect(root, single)
        if checked_path(args.manifest) != manifest or checked_path(args.target) != root:
            raise ValueError("Target or manifest path changed. Retry.")
        verify_location(root, manifest)
        with manifest.open("x", encoding="utf-8") as dest:
            json.dump({"version": 2, "kind": "file" if single else "directory",
                       "root_sha256": root_hash(root), "files": files},
                      dest, indent=2, sort_keys=True)
        return 0, {"status": "saved", "file_count": len(files),
                   "empty_files": sorted(k for k in files if not files[k]["size"])}
    single, old = read_snapshot(root, manifest)
    expected = {}
    for names, verb in ((args.allow, "modified"), (args.add, "added"), (args.delete, "deleted")):
        for value in names:
            name = clean_path(value)
            if name in expected:
                raise ValueError("Use only one expectation per file.")
            expected[name] = verb
    return compare(old, collect(root, single), expected)


if __name__ == "__main__":
    try:
        code, result = main()
    except (OSError, ValueError, RuntimeError) as exc:
        code, result = 2, {"status": "error", "error": getattr(exc, "strerror", None) or str(exc)}
    print(json.dumps(result, sort_keys=True))
    sys.exit(code)
