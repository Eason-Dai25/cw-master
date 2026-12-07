"""Read-only checks for a submission directory and its ZIPs. Optional PDF parsing."""
import argparse
from io import BytesIO
import json
from pathlib import Path, PureWindowsPath
import re
import stat
import sys
import unicodedata
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile
import zlib

OFFICE = {".docx": "word/document.xml", ".xlsx": "xl/workbook.xml",
          ".pptx": "ppt/presentation.xml"}
MAX_EXPANDED = 512 * 1024**2
MAX_XML = 4 * 1024**2
MAX_BUFFERED_MEMBER = 32 * 1024**2
MAX_ENTRIES = 10000
COURSE_SOURCES = frozenset({"brief", "clarification", "rubric", "portal"})


def linked(p):
    info = p.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def local_path(value):
    path = Path(value)
    if (".." in path.parts or ":" in str(value)[len(path.drive):]
            or str(value).replace("/", "\\").startswith(("\\\\?\\", "\\\\.\\"))):
        raise ValueError("unsafe_input_path")
    path = path.absolute()
    if any(linked(p) for p in reversed([path, *path.parents])):
        raise ValueError("linked_input")
    return path.resolve(strict=True)


def portable(name):
    if not isinstance(name, str) or not name or PureWindowsPath(name).anchor:
        return False
    if re.search(r'[\\:*?"<>|\x00-\x1f]', name):
        return False
    return all(part and not part.endswith((" ", ".")) and not
               re.fullmatch(r"(?:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])",
                            part.split(".")[0].rstrip().lower())
               for part in name.split("/"))


def key(name):
    return unicodedata.normalize("NFC", name).casefold()


def no_duplicate(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate_manifest_key")
        out[k] = v
    return out


def manifest_basis(value):
    """Check the caller's description of the list, never certify its source."""
    if not isinstance(value, dict) or set(value) - {"source", "locator", "complete"}:
        raise ValueError("invalid_manifest_basis")
    source = value.get("source", "unknown")
    locator = value.get("locator", "")
    complete = value.get("complete", False)
    if (not isinstance(source, str) or source not in COURSE_SOURCES | {"directory", "unknown"}
            or not isinstance(locator, str) or type(complete) is not bool):
        raise ValueError("invalid_manifest_basis")
    located = bool(locator.strip())
    return dict(source=source, located=located, complete=complete,
                eligible=source in COURSE_SOURCES and located and complete)


def manifest(path, *, include_basis=False):
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=no_duplicate)
    if not isinstance(data, dict) or set(data) - {"required", "archives", "basis"}:
        raise ValueError("invalid_manifest")
    basis = manifest_basis(data.get("basis", {}))
    required, archives = data.get("required"), data.get("archives", {})
    if not isinstance(archives, dict):
        raise ValueError("invalid_archives")
    for names in (required, *archives.values()):
        if (not isinstance(names, list) or not names or not all(map(portable, names))
                or len(set(map(key, names))) != len(names)):
            raise ValueError("invalid_file_list")
    if any(k not in required or not k.lower().endswith(".zip") for k in archives):
        raise ValueError("archive_not_in_required")
    return (required, archives, basis) if include_basis else (required, archives)


def tags(z, name):
    entry = z.getinfo(name)
    if entry.file_size > MAX_XML:
        raise ValueError("xml_size_limit")
    xml = z.read(entry)
    if b"<!DOCTYPE" in xml.replace(b"\0", b"").upper():
        raise ValueError("xml_doctype")
    root = ET.fromstring(xml)
    return [(x.tag.split("}")[-1], x) for x in root.iter()]


def privacy(z, names):
    """Return categories only. Never display document text or property values."""
    flags = set()
    for name in names:
        low = name.lower()
        if not low.endswith(".xml"):
            continue
        if "comments" in low or low.startswith(("word/people.", "xl/persons/")):
            flags.add("comments_or_people")
        if low.startswith("ppt/notesslides/notes"):
            flags.add("speaker_notes")
        if not low.startswith(("docprops/", "word/", "xl/workbook.", "xl/worksheets/",
                               "ppt/slides/")):
            continue
        try:
            for tag, el in tags(z, name):
                if tag in ("creator", "lastModifiedBy", "Company", "Manager") and (el.text or "").strip():
                    flags.add("author_or_organization")
                if tag in ("ins", "del", "moveFrom", "moveTo", "commentRangeStart", "commentReference") or tag.endswith("PrChange"):
                    flags.add("revisions_or_comments")
                if (tag in ("vanish", "webHidden") or el.get("state") in ("hidden", "veryHidden")
                        or el.get("hidden") in ("1", "true") or el.get("show") in ("0", "false")):
                    flags.add("hidden_content")
        except (ET.ParseError, ValueError, LookupError):
            flags.add("privacy_scan_incomplete")
    return flags


class Audit:
    def __init__(self, anonymous, inspect_pdf=False):
        self.anonymous = anonymous
        self.inspect_pdf = inspect_pdf
        self.errors, self.warnings = [], []
        self.budget = MAX_EXPANDED

    def error(self, where, code):
        self.errors.append({"file": where, "issue": code})

    def warn(self, where, code):
        self.warnings.append({"file": where, "issue": code})

    def pdf(self, stream, label):
        # Optional for trusted local PDFs. Never print the parser's text or metadata.
        import logging
        import warnings
        try:
            from pypdf import PdfReader
        except ImportError:
            self.error(label, "pypdf_unavailable_manual_open_required")
            return
        previous = logging.root.manager.disable
        try:
            logging.disable(logging.CRITICAL)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                stream.seek(0)
                reader = PdfReader(stream, strict=False)
                if reader.is_encrypted:
                    self.error(label, "encrypted_pdf_not_verified")
                    return
                if not len(reader.pages):
                    self.error(label, "no_pdf_pages")
                    return
                annotated = False
                for page in reader.pages:
                    if not (float(page.mediabox.width) > 0 and float(page.mediabox.height) > 0):
                        self.error(label, "invalid_pdf_page_size")
                    if self.anonymous and not annotated and "/Annots" in page:
                        self.warn(label, "pdf_annotations_or_links")
                        annotated = True
                if self.anonymous:
                    meta = reader.metadata or {}
                    catalog = reader.trailer["/Root"]
                    if any(str(meta.get(k) or "").strip() for k in ("/Author", "/Subject", "/Title", "/Keywords")):
                        self.warn(label, "pdf_descriptive_metadata")
                    if "/Metadata" in catalog:
                        self.warn(label, "pdf_xmp_metadata")
                    if ("/Names" in catalog and "/EmbeddedFiles" in catalog["/Names"]) or "/AF" in catalog:
                        self.warn(label, "pdf_attachments")
        except Exception:
            self.error(label, "pdf_parser_check_incomplete")
        finally:
            logging.disable(previous)

    def check_pdf(self, stream, label, size, *, archived=False):
        head = stream.read(1024)
        stream.seek(max(0, size - 2048))
        if not re.search(rb"%PDF-\d\.\d", head) or b"%%EOF" not in stream.read(2048):
            self.error(label, "bad_pdf_markers")
        elif self.inspect_pdf:
            if archived and size > MAX_BUFFERED_MEMBER:
                self.error(label, "archive_member_size_limit_unverified")
            elif archived:
                # Random access on a compressed stream can repeatedly decompress the file.
                stream.seek(0)
                self.pdf(BytesIO(stream.read(size)), label)
            else:
                self.pdf(stream, label)
        if self.anonymous:
            self.warn(label, "manual_pdf_privacy_check")

    def documents(self, z, label, names):
        # Only direct members, including members within folders. Never execute or extract.
        for name in sorted(names):
            member = label + "/" + name
            ext = Path(name).suffix.lower()
            size = z.getinfo(name).file_size
            if ext in OFFICE:
                if size > MAX_BUFFERED_MEMBER:
                    self.error(member, "archive_member_size_limit_unverified")
                else:
                    self.package(BytesIO(z.read(name)), member, ext)
            elif ext == ".pdf":
                with z.open(name) as stream:
                    self.check_pdf(stream, member, size, archived=True)
            elif ext == ".zip":
                self.warn(member, "nested_archive_manual_review")
            elif self.anonymous and ext in (".doc", ".xls", ".ppt", ".xlsm", ".docm", ".pptm"):
                self.warn(member, "manual_privacy_check")

    def inventory(self, prefix, expected, actual):
        by_key = {key(n): n for n in expected}
        actual_set = set(actual)
        for name in sorted(actual_set - set(expected)):
            if key(name) in by_key:
                self.error(prefix + name, "case_or_normalization_mismatch")
            else:
                self.error(prefix + name, "unexpected_file")
        found = set(map(key, actual_set))
        for name in expected:
            if key(name) not in found:
                self.error(prefix + name, "missing_file")

    def package(self, source, label, suffix, expected=None):
        try:
            with ZipFile(source) as z:
                entries = z.infolist()
                names, seen, folders = set(), set(), set()
                total = sum(e.file_size for e in entries)
                if len(entries) > MAX_ENTRIES:
                    self.error(label, "too_many_entries_to_verify")
                    return
                for e in entries:
                    raw = e.orig_filename
                    name = raw[:-1] if raw.endswith("/") else raw
                    kind = stat.S_IFMT(e.external_attr >> 16)
                    if (not portable(name) or kind not in (0, stat.S_IFREG, stat.S_IFDIR)
                            or e.external_attr & 0x400 or (kind == stat.S_IFDIR and not e.is_dir())):
                        self.error(label, "unsafe_archive_path_or_type")
                        return
                    if key(name) in seen:
                        self.error(label, "duplicate_archive_path")
                        return
                    seen.add(key(name))
                    if e.flag_bits & 1:
                        self.error(label, "encrypted_archive")
                        return
                    if not e.is_dir():
                        names.add(name)
                        if not e.file_size and suffix == ".zip":
                            if expected and name in expected:
                                self.error(label + "/" + name, "empty_required_member")
                            else:
                                self.warn(label + "/" + name, "empty_archive_member")
                    parts = name.split("/")
                    for i in range(1, len(parts)):
                        folders.add(key("/".join(parts[:i])))
                if folders.intersection(map(key, names)):
                    self.error(label, "archive_file_directory_conflict")
                    return
                if not names:
                    self.error(label, "empty_package")
                    return
                if expected is not None:
                    self.inventory(label + "/", expected, names)
                if total > self.budget:
                    self.error(label, "expanded_size_limit_unverified")
                    return
                self.budget -= total
                if z.testzip() is not None:
                    self.error(label, "bad_crc")
                    return
                if suffix in OFFICE:
                    for essential in ("[Content_Types].xml", "_rels/.rels", OFFICE[suffix]):
                        if essential not in names or not z.getinfo(essential).file_size:
                            self.error(label, "missing_office_structure")
                            return
                        try:
                            tags(z, essential)
                        except ValueError:
                            self.error(label, "office_xml_scan_incomplete")
                        except (ET.ParseError, LookupError):
                            self.error(label, "bad_office_xml")
                    if self.anonymous:
                        for flag in sorted(privacy(z, names)):
                            self.warn(label, flag)
                else:
                    self.documents(z, label, names)
        except (BadZipFile, OSError, RuntimeError, ValueError, EOFError, zlib.error, NotImplementedError):
            self.error(label, "unreadable_or_unsupported_zip")

    def run(self, root, required, archives):
        actual, stack = {}, [root]
        while stack:
            directory = stack.pop()
            for p in sorted(directory.iterdir()):
                name = p.relative_to(root).as_posix()
                if linked(p) or not portable(name):
                    self.error(name, "linked_or_unsafe_path")
                elif p.is_dir():
                    stack.append(p)
                elif stat.S_ISREG(p.lstat().st_mode):
                    actual[name] = p
                else:
                    self.error(name, "special_file")
        self.inventory("", required, actual)
        for label in required:
            if label not in actual:
                continue
            p = actual[label]
            size, ext = p.stat().st_size, p.suffix.lower()
            if size == 0:
                self.error(label, "empty_file")
                continue
            with p.open("rb") as stream:
                if ext == ".pdf":
                    self.check_pdf(stream, label, size)
                elif ext in OFFICE or ext == ".zip":
                    self.package(stream, label, ext, archives.get(label))
                else:
                    stream.read(1024)
                    if self.anonymous:
                        self.warn(label, "manual_privacy_check")
        return {"status": "review" if self.errors else "basic_checks_passed",
                "file_count": len(actual), "errors": self.errors, "warnings": self.warnings}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory")
    parser.add_argument("manifest")
    parser.add_argument("--formal", action="store_true",
                        help="Require a complete list with a course source and locator.")
    parser.add_argument("--anonymous", action="store_true")
    parser.add_argument("--inspect-pdf", action="store_true", help="Use optional pypdf for trusted local PDFs.")
    args = parser.parse_args()
    try:
        root, plan = local_path(args.directory), local_path(args.manifest)
        if not root.is_dir() or not plan.is_file() or any(root.samefile(p) for p in plan.parents):
            raise ValueError("use_separate_root_and_manifest")
        required, archives, basis = manifest(plan, include_basis=True)
        result = Audit(args.anonymous, args.inspect_pdf).run(root, required, archives)
        result["basis"] = basis
        result["scope"] = "structure_only"
        if args.formal:
            if basis["eligible"]:
                result["scope"] = "declared_file_list_and_structure"
            else:
                result["status"] = "review"
                result["errors"].append({"file": "", "issue": "manifest_basis_incomplete"})
        print(json.dumps(result, ensure_ascii=True))
        return int(bool(result["errors"]))
    except (OSError, RuntimeError, ValueError, OverflowError, RecursionError) as exc:
        code = str(exc) if type(exc) is ValueError and re.fullmatch("[a-z_]+", str(exc)) else "input_or_read_error"
        print(json.dumps({"status": "error", "issue": code}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
