"""Read-only final text checks for explicitly named local coursework files."""
import argparse
from io import BytesIO
import json
import logging
import os
import re
import stat
import sys
import unicodedata
from urllib.parse import unquote
import warnings
from zipfile import ZipFile

sys.dont_write_bytecode = True
from check_files import checked_path
from check_submission import MAX_ENTRIES, tags


PLACEHOLDER = re.compile(
    r"^\s*(?:TODO|FIXME|TBD|待补充|待填写|待完善|待修改|待插入)(?:\s*[:：]|[.!。！]?\s*$)"
    r"|[\[【<{]\s*(?:TODO|TBD|FIXME|待填|待补|待插入|请填写|请插入|在此输入|占位符"
    r"|insert\b|enter\b|add citation|citation needed|your (?:name|id|text)|placeholder)"
    r"[^\]】>}\n]{0,100}[\]】>}]"
    r"|(?:click or tap here to enter text|单击或点击此处输入文字|单击此处输入文本)"
    r"|(?:^|[:：]\s*)(?:TBD|TODO|待补充|待填写)\s*[。.]?$", re.I)
BROKEN = re.compile(
    r"error\s*!\s*(?:reference source not found|bookmark not defined|no text of specified style)"
    r"|错误\s*[!！]\s*(?:未找到引用源|未定义书签|找不到引用源|文档中没有指定样式的文字)", re.I)
FIELD = re.compile(r'^\s*(?:REF|PAGEREF|NOTEREF)\s+(?:"([^"]+)"|([^\s\\]+))', re.I)
MAX_FILE = 64 * 1024**2
MAX_FLAGS = 100


def check_text(text, where, flag):
    text = unicodedata.normalize("NFKC", text).replace("\u200b", "")
    if PLACEHOLDER.search(text):
        flag(where, "placeholder")
    if BROKEN.search(text):
        flag(where, "broken_reference")


def check_plain(text, md, flag):
    anchors, refs, fence = set(), [], None
    if not text.strip():
        flag("file", "no_readable_text")
    for i, line in enumerate(text.splitlines(), 1):
        where = "line:" + str(i)
        if md:
            if fence:
                if line.strip().rstrip(fence[0]) == "" and len(line.strip()) >= len(fence):
                    fence = None
                continue
            marker = re.match(r"^ {0,3}(\x60{3,}|~{3,})", line)
            if marker:
                fence = marker[1]
                continue
            if line.startswith(("    ", "\t")):
                continue
            line = re.sub(r"\x60[^\x60]*\x60", "", line)
            heading = re.match(r"^ {0,3}#{1,6}\s+(.+)", line)
            if heading:
                slug = re.sub(r"[^\w -]", "", heading[1].strip().lower()).strip().replace(" ", "-")
                anchors.add(slug)
            anchors.update(re.findall(r'<(?:a|h[1-6])\s+(?:id|name)=["\']([^"\']+)["\']', line, re.I))
            for target in re.findall(r"\]\(#([^\s)]+)\)", line):
                refs.append((where, unquote(target)))
        check_text(line, where, flag)
    if fence:
        flag("file", "unclosed_code_fence")
    for where, target in refs:
        if target not in anchors:
            flag(where, "check_internal_anchor")


def check_word(stream, flag):
    bookmarks, refs, visible = set(), [], False
    with ZipFile(stream) as doc:
        names = doc.namelist()
        if len(names) > MAX_ENTRIES or len(set(names)) != len(names) or "word/document.xml" not in names:
            raise ValueError
        total = 0
        for part in names:
            match = re.fullmatch(r"word/(document|header\d*|footer\d*|footnotes|endnotes|comments)\.xml", part)
            if not match:
                continue
            total += doc.getinfo(part).file_size
            if total > 32 * 1024**2:
                raise ValueError
            nodes = tags(doc, part)
            if not nodes or nodes[0][0] != re.sub(r"\d+$", "", match[1]).replace("header", "hdr").replace("footer", "ftr"):
                raise ValueError
            ns = nodes[0][1].tag.rpartition("}")[0] + "}"
            if part == "word/document.xml" and nodes[0][1].find(ns + "body") is None:
                raise ValueError
            # Paragraph indices include table cells. Use a single pass over XML order.
            n, text, instructions = 0, [], []
            where = match[1]
            for tag, el in nodes:
                if tag == "p":
                    if text:
                        check_text("".join(text), where, flag)
                    n += 1
                    where = match[1] + ":p" + str(n)
                    text = []
                elif tag == "t" and el.text and match[1] != "comments":
                    text.append(el.text)
                    if match[1] == "document" and el.text.strip():
                        visible = True
                elif tag in ("tab", "br", "cr"):
                    text.append(" ")
                elif tag == "bookmarkStart":
                    bookmarks.add(el.get(ns + "name"))
                elif tag == "hyperlink" and el.get(ns + "anchor"):
                    refs.append((where, el.get(ns + "anchor")))
                elif tag == "fldChar" and el.get(ns + "fldCharType") == "begin":
                    instructions.append([])
                elif tag == "instrText" and instructions:
                    instructions[-1].append(el.text or "")
                elif tag == "fldSimple" or (tag == "fldChar" and instructions and el.get(ns + "fldCharType") == "end"):
                    code = el.get(ns + "instr", "") if tag == "fldSimple" else "".join(instructions.pop())
                    field = FIELD.match(code)
                    if field:
                        refs.append((where, field[1] or field[2]))
                elif tag in ("comment", "commentReference", "commentRangeStart"):
                    flag(where, "comment")
                elif tag in ("ins", "del", "moveFrom", "moveTo") or tag.endswith("PrChange"):
                    flag(where, "tracked_change")
                elif tag == "showingPlcHdr" and el.get(ns + "val", "1") not in ("0", "false", "off"):
                    flag(where, "placeholder")
            if text:
                check_text("".join(text), where, flag)
            if instructions:
                flag(match[1], "incomplete_field")
    if not visible:
        flag("document", "no_readable_text")
    for where, target in refs:
        if target not in bookmarks:
            flag(where, "check_internal_anchor")


def check_pdf(stream, flag):
    try:
        from pypdf import PdfReader
    except ImportError:
        flag("file", "pdf_reader_unavailable")
        return
    reader = PdfReader(stream, strict=False)
    if reader.is_encrypted or not len(reader.pages) or len(reader.pages) > 500:
        flag("file", "pdf_requires_manual_review")
        return
    for i, page in enumerate(reader.pages, 1):
        where = "page:" + str(i)
        text = page.extract_text() or ""
        if not text.strip():
            flag(where, "no_readable_text")
        for line in text.splitlines():
            check_text(line, where, flag)
        if BROKEN.search(" ".join(text.split())):
            flag(where, "broken_reference")


def scan(index, value):
    hits, seen = [], set()

    def flag(where, issue):
        if len(hits) >= MAX_FLAGS:
            if len(hits) == MAX_FLAGS:
                hits.append(dict(where="file", issue="more_findings_possible"))
        elif (where, issue) not in seen:
            seen.add((where, issue))
            hits.append(dict(where=where, issue=issue))

    try:
        if str(value).replace("\\", "/").startswith("//"):
            raise ValueError
        path = checked_path(value)
        ext = path.suffix.lower()
        before = path.lstat()
        if ext not in (".docx", ".pdf", ".txt", ".md") or not stat.S_ISREG(before.st_mode):
            raise ValueError
        if not 0 < before.st_size <= MAX_FILE:
            raise ValueError
        with path.open("rb") as handle:
            if not os.path.samestat(before, os.fstat(handle.fileno())):
                raise ValueError
            contents = handle.read(MAX_FILE + 1)
        if len(contents) != before.st_size:
            raise ValueError
        if ext == ".docx":
            check_word(BytesIO(contents), flag)
        elif ext == ".pdf":
            check_pdf(BytesIO(contents), flag)
        else:
            text = contents.decode("utf-8-sig")
            if "\0" in text:
                raise ValueError
            check_plain(text, ext == ".md", flag)
        after = path.lstat()
        if (not os.path.samestat(before, after) or before.st_mtime_ns != after.st_mtime_ns
                or before.st_size != after.st_size):
            raise ValueError
    except Exception:
        return dict(index=index, status="error", issue="input_or_parser_error")
    return dict(index=index, status="review" if hits else "no_flags", findings=hits)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+")
    args = parser.parse_args()
    # Do not expose input text, parser messages, file names or absolute paths.
    logging.disable(logging.CRITICAL)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        rows = [scan(i, value) for i, value in enumerate(args.files, 1)]
    code = max(("no_flags", "review", "error").index(row["status"]) for row in rows)
    print(json.dumps(dict(files=rows, scope="text_and_selected_fields_only",
                          manual=["rendering", "images", "citations", "completeness"])))
    return code


if __name__ == "__main__":
    sys.exit(main())
