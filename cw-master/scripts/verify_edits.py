"""Read-only check of anchored text edits on local DOCX, PDF, and UTF-8 TXT pairs."""
import argparse
import json
import logging
import os
from pathlib import Path
import re
import stat
import sys
import unicodedata
import warnings
from xml.etree import ElementTree as ET
from zipfile import ZipFile


def clean(s):
    return " ".join(unicodedata.normalize("NFC", s).split())


def require(test, code="invalid_plan"):
    if not test:
        raise ValueError(code)


def pairs(items):
    obj = {}
    for key, value in items:
        require(key not in obj, "duplicate_key")
        obj[key] = value
    return obj


def local(value):
    raw = os.fspath(value).replace("\\", "/")
    tail = raw[2:] if re.match(r"^[a-zA-Z]:/", raw) else raw
    require(":" not in tail and not raw.startswith(("//", "/??/")), "unsafe_path")
    p = Path(value)
    require(".." not in p.parts, "unsafe_path")
    p = p.absolute()
    for ancestor in reversed((p, *p.parents)):
        info = ancestor.lstat()
        require(not stat.S_ISLNK(info.st_mode) and not getattr(info, "st_file_attributes", 0) & 0x400,
                "linked_path")
    require(p.is_file(), "regular_files_required")
    return p.resolve(strict=True)


def parse_plan(path):
    require(path.stat().st_size <= 2_000_000, "plan_too_large")
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=pairs)
    require(type(data) is dict and not set(data) - {"edits", "protected"})
    edits = data.get("edits")
    require(type(edits) is list and 0 < len(edits) <= 500)
    ids = set()
    for e in edits:
        require(type(e) is dict and isinstance(e.get("id"), str) and
                re.fullmatch(r"[\w.-]{1,80}", e["id"]))
        require(e["id"] not in ids, "duplicate_id")
        ids.add(e["id"])
        if e.get("manual") is True:
            require(set(e) == {"id", "manual"})
            continue
        require(not set(e) - {"id", "old", "new", "context", "paragraph", "page"})
        for name in ("old", "new", "context"):
            if name == "context" and name not in e:
                continue
            require(isinstance(e.get(name), str))
            e[name] = clean(e[name])
            require(e[name] or name == "new")
        require(e["old"] != e["new"], "unchanged_instruction")
        require(not ("paragraph" in e and "page" in e))
        for k in ("paragraph", "page"):
            if k in e:
                require(type(e[k]) is int and e[k] > 0, "invalid_locator")
    protected = data.get("protected", [])
    require(type(protected) is list and len(protected) <= 500 and
            all(type(x) is str and clean(x) for x in protected))
    return edits, [clean(s) for s in protected]


def form_controls(body, ns):
    """Compare form semantics, not generated IDs, run styling or XML prefix choices."""
    names = {"checkbox", "checkBox", "checked", "checkedState", "uncheckedState",
             "default", "enabled", "name", "tag", "alias", "lock", "showingPlcHdr",
             "text", "textInput", "maxLength", "type", "format", "date", "dateFormat",
             "comboBox", "dropDownList", "listItem", "ddList", "listEntry", "result",
             "dataBinding", "picture", "richText"}
    for props in body.iter():
        if props.tag not in (ns + "sdtPr", ns + "ffData"):
            continue
        settings = []
        for node in props.iter():
            name = node.tag.rsplit("}", 1)[-1]
            if name not in names:
                continue
            attrs = dict(node.attrib)
            if name in ("checked", "enabled", "showingPlcHdr"):
                # On/off properties without a value mean true.
                key = node.tag[:-len(name)] + "val"
                value = attrs.get(key, "1")
                attrs[key] = {"true": "1", "on": "1", "false": "0", "off": "0"}.get(value, value)
            settings.append((node.tag, tuple(sorted(attrs.items()))))
        yield props.tag, tuple(settings)


def docx_units(p, flags):
    with ZipFile(p) as z:
        entries = z.infolist()
        require(len(entries) <= 20000 and len({e.filename for e in entries}) == len(entries),
                "invalid_docx_package")
        require(z.getinfo("word/document.xml").file_size <= 32 * 1024**2, "docx_body_too_large")
        xml = z.read("word/document.xml")
        require(b"<!DOCTYPE" not in xml.replace(b"\0", b"").upper(), "unsafe_xml")
        root = ET.fromstring(xml)
        # A CRC difference flags a component for review, never a visual verdict.
        parts = {e.filename: (e.file_size, e.CRC) for e in entries if
                 e.filename.startswith(("word/header", "word/footer", "word/media/", "word/embeddings/",
                                        "word/charts/", "word/endnotes.", "word/footnotes.", "word/comments",
                                        "word/_rels/document.xml.rels"))}
    ns = root.tag.partition("}")[0] + "}"
    require(root.tag == ns + "document", "invalid_docx_body")
    body = root.find(ns + "body")
    require(body is not None, "invalid_docx_body")
    # The state stored in a control can change while its displayed glyph stays the same.
    parts["form_controls"] = tuple(form_controls(body, ns))
    # Skip nested paragraphs embedded in drawings. Flag rather than counting them twice.
    tags = {e.tag.rsplit("}", 1)[-1] for e in body.iter()}
    if tags & {"del", "ins", "moveFrom", "moveTo", "txbxContent", "oMath", "altChunk",
               "fldSimple", "fldChar", "vanish", "AlternateContent", "sym"}:
        flags.add("docx_complex_content")
    def blocks(el):
        if el.tag == ns + "p":
            yield el
        else:
            for child in el:
                yield from blocks(child)
    rows = []
    for para in blocks(body):
        parts_text = []
        for e in para.iter():
            if e.tag == ns + "t":
                parts_text.append(e.text or "")
            elif e.tag in (ns + "tab", ns + "br", ns + "cr"):
                parts_text.append(" ")
        rows.append(clean("".join(parts_text)))
    return rows, parts


def pdf_units(p, flags):
    try:
        from pypdf import PdfReader
    except ImportError:
        raise ValueError("pypdf_required") from None
    previous = logging.root.manager.disable
    try:
        logging.disable(logging.CRITICAL)
        with warnings.catch_warnings(), p.open("rb") as stream:
            warnings.simplefilter("ignore")
            doc = PdfReader(stream)
            require(not doc.is_encrypted, "encrypted_pdf")
            rows = [clean(page.extract_text() or "") for page in doc.pages]
            if not all(rows):
                flags.add("pdf_blank_or_unreadable_page")
            return rows, {}
    finally:
        logging.disable(previous)


def units(p, flags):
    ext = p.suffix.lower()
    if ext == ".txt":
        rows, extra = [clean(s) for s in p.read_text(encoding="utf-8-sig").splitlines()], {}
    elif ext == ".docx":
        rows, extra = docx_units(p, flags)
    else:
        rows, extra = pdf_units(p, flags)
    if not any(rows):
        flags.add("no_readable_body")
    return rows, extra


def locate(before, edit, kind):
    invalid = "paragraph" if kind == "page" else "page"
    if invalid in edit:
        return None, "wrong_locator_type"
    old = edit["old"]
    found = None
    for n, row in enumerate(before, 1):
        if kind in edit and edit[kind] != n:
            continue
        if "context" in edit and edit["context"] not in row:
            continue
        start = row.find(old)
        if start >= 0:
            if found is not None or row.find(old, start + 1) >= 0:
                return None, "ambiguous_baseline"
            found = (n - 1, start, start + len(old))
    return (found, None) if found else (None, "target_not_found")


def diff(before, after, edits, protected, kind, flags):
    results, matched = [], {}
    for edit in edits:
        row = {"id": edit["id"], "status": "review"}
        results.append(row)
        if edit.get("manual"):
            row["reason"] = "manual_evidence_needed"
            continue
        loc, problem = locate(before, edit, kind)
        if problem:
            row["reason"] = problem
            continue
        n, i, j = loc
        row["baseline_" + kind] = n + 1
        matched.setdefault(n, []).append((i, j, edit, row))

    expected = list(before)
    for n, spans in matched.items():
        spans.sort(key=lambda x: x[:2])
        if any(left[1] > right[0] for left, right in zip(spans, spans[1:])):
            for _, _, _, row in spans:
                row["reason"] = "overlapping_instructions"
            continue
        s = before[n]
        for i, j, edit, _ in reversed(spans):
            s = s[:i] + edit["new"] + s[j:]
        expected[n] = clean(s)
    def visible(seq):
        return seq if kind == "page" else [s for s in seq if s]
    same = visible(before) == visible(after)
    full = visible(expected) == visible(after)
    if not full:
        flags.add("unexpected_or_missing_text_change")
    if same and matched:
        flags.add("no_body_text_change")
    for n, spans in matched.items():
        for _, _, edit, row in spans:
            if "reason" in row:
                continue
            if same or expected[n] == before[n]:
                row["reason"] = "no_effective_change"
            elif full:
                row["status"] = "text_matched"
            elif (n < len(after) and after[n] and after[n] == expected[n]
                  and after[n] != before[n]):
                row["status"] = "local_text_matched"
            else:
                row["reason"] = "verify_location_or_text"
    protected_results = []
    for i, phrase in enumerate(protected, 1):
        occurrences = lambda seq: sum(s.count(phrase) for s in seq)
        count = occurrences(before)
        ok = bool(count) and occurrences(after) == count and occurrences(expected) == count
        protected_results.append({"index": i, "status": "count_matched" if ok else "review"})
        if not ok:
            flags.add("protected_text_missing_or_changed")
    return results, protected_results, full, same


def audit(a, b, plan):
    a, b, plan = (local(x) for x in (a, b, plan))
    require(not a.samefile(b) and not a.samefile(plan) and not b.samefile(plan), "separate_files_required")
    ext = a.suffix.lower()
    require(ext in (".pdf", ".docx", ".txt") and ext == b.suffix.lower(), "same_supported_format_required")
    def stamp(p):
        r = p.stat()
        return r.st_dev, r.st_ino, r.st_mtime_ns, r.st_ctime_ns, r.st_size
    paths = [a, b, plan]
    stamps = [stamp(p) for p in paths]
    edits, protected = parse_plan(plan)
    flags = set()
    kind = "page" if ext == ".pdf" else "paragraph"
    before, parts_a = units(a, flags)
    after, parts_b = units(b, flags)
    if parts_a.pop("form_controls", ()) != parts_b.pop("form_controls", ()):
        flags.add("docx_form_controls_changed")
    if parts_a != parts_b:
        flags.add("docx_related_parts_changed")
    results, checks, full, same = diff(before, after, edits, protected, kind, flags)
    require(stamps == [stamp(p) for p in paths], "inputs_changed_during_check")
    failed = bool(flags or any(r["status"] != "text_matched" for r in results))
    return int(failed), {"status": "review" if failed else "text_checks_passed",
                         "scope": "normalized_body_text_only", "layout_verified": False,
                         "edits": results, "protected": checks, "baseline_units": len(before),
                         "final_units": len(after), "body_changed": not same,
                         "matches_expected_body": full, "flags": sorted(flags)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("before", "after", "plan"):
        cli.add_argument(name)
    args = cli.parse_args()
    try:
        status, out = audit(args.before, args.after, args.plan)
    except Exception as exc:
        code = str(exc) if type(exc) is ValueError and re.fullmatch("[a-z0-9_]{1,60}", str(exc)) else "read_or_parse_error"
        status, out = 2, {"status": "error", "issue": code}
    print(json.dumps(out, ensure_ascii=True))
    return status


if __name__ == "__main__":
    sys.exit(main())
