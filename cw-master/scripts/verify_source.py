"""只读核对 ZIP 单个成员与指定实测副本的原始字节，可另比对归档与旧版或画面摘录的同号行。"""
import argparse
from hashlib import sha256
import io
import json
import stat
import sys
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
import zlib

sys.dont_write_bytecode = True
from check_code_shot import lines
from check_submission import key, portable, MAX_ENTRIES, MAX_EXPANDED
from compare_demo import local


LIMIT = 2 * 1024**2


class Invalid(ValueError):
    """Only fixed issue codes, never file contents or exception text."""


def bounded(stream):
    data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise Invalid("size_limit")
    return data


def read_file(name):
    with local(name).open("rb") as stream:
        return bounded(stream)


class ZipReader(io.BufferedReader):
    # ZipFile reads the entire central directory before infolist() can be checked.
    def read(self, size=-1):
        if size > LIMIT + 65536:
            raise Invalid("zip_read_limit")
        return bounded(super()) if size < 0 else super().read(size)


def member_data(path, name):
    path = local(path)
    before = path.stat()
    if not portable(name) or before.st_size > MAX_EXPANDED:
        raise Invalid("unsafe_name_or_zip_size")
    with ZipReader(path.open("rb", buffering=0)) as stream, ZipFile(stream) as z:
        if len(z.infolist()) > MAX_ENTRIES:
            raise Invalid("entry_limit")
        seen, files = set(), set()
        for entry in z.infolist():
            raw = entry.orig_filename.removesuffix("/")
            kind = stat.S_IFMT(entry.external_attr >> 16)
            if (len(raw) > 1024 or raw.count("/") > 64 or not portable(raw)
                    or kind not in (0, stat.S_IFDIR if entry.is_dir() else stat.S_IFREG)
                    or entry.external_attr & 0x400 or key(raw) in seen):
                raise Invalid("unsafe_or_duplicate_member")
            canonical = key(raw)
            seen.add(canonical)
            if not entry.is_dir():
                files.add(canonical)
        for canonical in seen:
            while "/" in canonical:
                canonical = canonical.rsplit("/", 1)[0]
                if canonical in files:
                    raise Invalid("file_directory_conflict")
        if name not in z.namelist():
            raise Invalid("missing_member")
        item = z.getinfo(name)
        if (item.flag_bits & 1 or item.compress_type not in (ZIP_STORED, ZIP_DEFLATED)
                or max(item.file_size, item.compress_size) > LIMIT or not item.file_size):
            raise Invalid("unsupported_or_oversized_member")
        with z.open(item) as source:
            data = bounded(source)
        if len(data) != item.file_size:
            raise Invalid("truncated_member")
    after = path.stat()
    if (before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_ino, after.st_size, after.st_mtime_ns):
        raise Invalid("archive_changed")
    return data


def select(data, numbers):
    if b"\0" in data:
        raise Invalid("expected_utf8_text")
    with io.TextIOWrapper(io.BytesIO(data), encoding="utf-8-sig") as src:
        return {n: row.removesuffix("\n") for n, row in enumerate(src, 1) if n in numbers}


def excerpt_rows(data, numbers):
    rows = json.loads(data.decode("utf-8-sig"))
    if not isinstance(rows, list) or not rows or len(rows) > len(numbers):
        raise Invalid("invalid_rows")
    observed = {}
    last = 0
    for row in rows:
        if not isinstance(row, list) or len(row) != 2:
            raise Invalid("invalid_row")
        n, value = row
        if (type(n) is not int or n <= last or n not in numbers or
                value is not None and (not isinstance(value, str) or
                                       any(c in value for c in "\r\n\0"))):
            raise Invalid("invalid_number_or_text")
        observed[n] = value
        last = n
    return observed


def verify(args):
    if "" in (args.lines, args.previous, args.excerpt) or bool(args.lines) != bool(args.previous or args.excerpt):
        raise Invalid("need_lines_and_comparison")
    member = member_data(args.archive, args.member)
    tested = read_file(args.tested)
    result = dict(bytes_match=member == tested, member_sha256=sha256(member).hexdigest(),
                  tested_sha256=sha256(tested).hexdigest(), executed=False,
                  provenance="unverified", run="unverified", live="unverified")
    review = not result["bytes_match"]
    if args.lines:
        selected = lines(args.lines)
        scope = set(selected)
        current = select(member, scope)
        result["lines"] = args.lines
        result["outside_member"] = sorted(scope - current.keys())
        review |= bool(result["outside_member"])
        if args.previous:
            data = read_file(args.previous)
            old = select(data, scope)
            result["previous_sha256"] = sha256(data).hexdigest()
            result["outside_previous"] = sorted(scope - old.keys())
            result["previous_diff"] = sorted(n for n in current.keys() & old.keys()
                                             if current[n] != old[n])
            review |= bool(result["outside_previous"] or
                           (result["previous_diff"] and not args.excerpt))
        if args.excerpt:
            data = bounded(sys.stdin.buffer) if args.excerpt == "-" else read_file(args.excerpt)
            shown = excerpt_rows(data, scope)
            result["excerpt_sha256"] = sha256(data).hexdigest()
            result["unreadable_or_missing"] = [n for n in selected if shown.get(n) is None]
            known = [n for n in selected if n in current and shown.get(n) is not None]
            result["excerpt_equal"] = [n for n in known if shown[n] == current[n]]
            diff = result["excerpt_diff"] = [n for n in known if shown[n] != current[n]]
            if args.previous:
                result["old_only"] = [n for n in diff if shown[n] == old.get(n)]
            result["no_visible_code"] = not any(shown[n].strip() for n in known)
            review |= bool(diff or result["unreadable_or_missing"] or result["no_visible_code"])
    result["status"] = "review" if review else "match"
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__, epilog="0 匹配，1 待核，2 输入错误。不能证明运行、画面来源或本人现场操作。")
    p.add_argument("archive", help="本地 ZIP")
    p.add_argument("member", help="区分大小写的完整成员名，用正斜杠")
    p.add_argument("tested", help="测试时保留的源文件")
    p.add_argument("--lines", help="升序同号行，如 8-12,17")
    p.add_argument("--previous", help="已知旧版 UTF-8 源文件")
    p.add_argument("--excerpt", help="已核画面摘录，UTF-8 JSON 数组 [[行号,文本或null],...]，- 读标准输入")
    args = p.parse_args()
    try:
        result = verify(args)
    except (OSError, ValueError, RuntimeError, BadZipFile, EOFError, zlib.error, OverflowError) as exc:
        issue = str(exc) if isinstance(exc, Invalid) else "invalid_input_or_archive"
        print(json.dumps(dict(status="error", issue=issue, executed=False)))
        return 2
    print(json.dumps(result))
    return int(result["status"] != "match")


if __name__ == "__main__":
    sys.exit(main())
