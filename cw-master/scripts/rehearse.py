"""Compare an approved, tested directory with the exact submission ZIP or directory."""
import argparse
import hashlib
import json
import sys
from zipfile import ZipFile, BadZipFile
import zlib

sys.dont_write_bytecode = True
from check_files import checked_path, collect, digest
from check_submission import Audit, portable, key
from plan_recheck import digest as fingerprint


def archive_hashes(stream):
    result = {}
    with ZipFile(stream) as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue
            h = hashlib.sha256()
            with archive.open(member) as source:
                for block in iter(lambda: source.read(1024 * 1024), b""):
                    h.update(block)
            result[member.filename] = {"sha256": h.hexdigest(), "size": member.file_size}
    return result


def compare(tested, final, anonymous=False, inspect_pdf=False):
    base, target = checked_path(tested), checked_path(final)
    if (not base.is_dir() or base.samefile(target) or base in target.parents or target in base.parents
            or not (target.is_dir() or target.is_file() and target.suffix.lower() == ".zip")):
        raise ValueError("Use separate, non-nested inputs: tested directory and final ZIP or directory")
    reference = collect(base, False)
    if not reference or not all(map(portable, reference)) or len(set(map(key, reference))) != len(reference):
        raise ValueError("Use a non-empty tested directory with unique portable names")
    audit = Audit(anonymous, inspect_pdf)
    if target.is_dir():
        actual = collect(target, False)
        audit.run(target, sorted(reference), {})
        if actual != collect(target, False):
            raise ValueError("Final directory changed during comparison")
        version = fingerprint(actual)
    else:
        identity = digest(target)
        with target.open("rb") as stream:
            audit.package(stream, target.name, ".zip", sorted(reference))
            actual = None if audit.errors else archive_hashes(stream)
        if identity != digest(target):
            raise ValueError("Final ZIP changed during comparison")
        version = identity["sha256"]
    if reference != collect(base, False):
        raise ValueError("Tested directory changed during comparison")
    changes = None if actual is None else sorted(k for k in reference.keys() & actual.keys()
                                                 if reference[k] != actual[k])
    same = reference == actual if actual is not None else None
    clear = same and not audit.errors and not audit.warnings
    return dict(status="matched" if clear else "review", version=version,
                reference_version=fingerprint(reference), bytes_match=same, changed=changes,
                errors=audit.errors, warnings=audit.warnings, executed=False, uploaded=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tested")
    parser.add_argument("final")
    parser.add_argument("--anonymous", action="store_true")
    parser.add_argument("--inspect-pdf", action="store_true")
    args = parser.parse_args()
    try:
        result = compare(args.tested, args.final, args.anonymous, args.inspect_pdf)
    except (OSError, ValueError, RuntimeError, BadZipFile, EOFError, zlib.error):
        print(json.dumps(dict(status="error", issue="Check inputs, paths and file stability")))
        return 2
    print(json.dumps(result))
    return int(result["status"] != "matched")


if __name__ == "__main__":
    sys.exit(main())
