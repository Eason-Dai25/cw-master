"""Read-only final text checks for explicitly named local coursework files."""
import argparse
from collections import Counter
from decimal import Decimal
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
from semantic_math import Arithmetic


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


METRICS = {
    "mean": ("mean", "average", "平均值", "均值"),
    "median": ("median", "中位数"),
    "mae": ("mae", "平均绝对误差"),
    "rmse": ("rmse", "均方根误差"),
    "accuracy": ("accuracy", "准确率"),
}
ALIASES = {alias: key for key, names in METRICS.items() for alias in names}
METRIC = "(" + "|".join(ALIASES) + ")"
TABLE = r"(?:table\s*|表\s*)([0-9]{1,4}(?:\.[0-9]{1,3})?)"
VALUE = (r"\s*(?:=|:|is|was|为|是)\s*"
         r"([+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?)"
         r"\s*(%|kg|g|m|cm|mm|ms|s|千克|克|米|秒)?")
FORWARD = re.compile(TABLE + r"\s*(?::|中的|的|中|shows\s+(?:the\s+)?)?\s*" + METRIC + VALUE, re.I | re.ASCII)
REVERSE = re.compile(r"(?:the\s+)?" + METRIC + r"\s*(?:in|of|from|见)\s*" + TABLE + VALUE, re.I | re.ASCII)
END = re.compile(r"[。!?！？]|\.(?=\s|$)|$")
CONTEXT = re.compile(r"^(?:#{1,6}\s|(?:group|cohort|period|quarter|year|sample|model|case|"
                     r"scenario|chapter)\b|(?:19|20)[0-9]{2}\b|[A-Z0-9]组|第.{1,6}[组季期章])", re.I)


class Claims:
    """Compare only simple, explicit table references within the same file."""
    def __init__(self):
        self.first = {}
        self.pairs = 0
        self.math = Arithmetic()

    def observe(self, text, where, flag):
        self.math.observe(text, where, flag)
        if CONTEXT.match(text.lstrip()):
            self.first.clear()
            return
        if "表" not in text and "table" not in text.casefold():
            return
        start = 0
        for end in END.finditer(text):
            sentence = text[start:end.start()].strip() if end.start() - start <= 200 else ""
            start = end.end()
            if not sentence:
                continue
            match = FORWARD.fullmatch(sentence)
            if match:
                table, metric, value, unit = match.groups()
            else:
                match = REVERSE.fullmatch(sentence)
                if not match:
                    continue
                metric, table, value, unit = match.groups()
            key = (table, ALIASES[metric.casefold()], unit)
            number = Decimal(value.replace(",", ""))
            if key in self.first:
                self.pairs += 1
                original, location = self.first[key]
                if number != original:
                    flag(where, "check_numeric_claim", location)
            elif len(self.first) < 4096:
                self.first[key] = (number, where)
            else:
                flag("file", "numeric_check_limit")
                return


PAGE_NUMBER = re.compile(r"[-–—]?\s*(?:page\s*|第\s*)?\d+(?:\s*(?:of|/)\s*\d+)?\s*页?\s*[-–—]?")
SECTION_BREAK = re.compile(
    r"^(?:appendi(?:x|ces)\b|references$|bibliography$|附录|参考文献"
    r"|(?:\d+(?:\.\d+)*|q(?:uestion)?\s*\d+)[.):、]?\s+\S|第\S{1,8}[节章题])")


def normalized(text):
    text = unicodedata.normalize("NFKC", text).replace("\u200b", "")
    return " ".join(text.casefold().split())


class Sections:
    """Track text candidates only for explicitly supplied headings, in body order."""
    def __init__(self, titles, flag):
        self.flag = flag
        self.targets = {}
        for index, title in enumerate(titles, 1):
            self.targets.setdefault(title, []).append("section:" + str(index))
        self.found = set()
        self.edges = Counter()
        self.pending = None
        self.active = None

    def close_section(self):
        if self.active:
            title, where = self.active
            for related in self.targets[title]:
                self.flag(where, "check_section_text", related)
            self.active = None

    def observe(self, text, where, *, heading=False, md=False):
        line = normalized(text)
        if md:
            if re.match(r"^#{1,6} ", line):
                heading = True
                line = re.sub(r"^#{1,6} | +#+$", "", line)
            line = re.sub(r"!\[[^\]]*\]\([^)]*\)|<img\b[^>]*>", "", line).strip("*_ ")
        if not line or PAGE_NUMBER.fullmatch(line):
            return
        if line in self.targets or heading or SECTION_BREAK.match(line):
            self.close_section()
            if line in self.targets:
                self.found.add(line)
                self.active = (line, where)
        elif self.active is not None and any(c.isalnum() for c in line) and not PLACEHOLDER.search(line):
            self.active = None

    def pdf_page(self, lines, where):
        # Hold one page until the next page can confirm a running header/footer.
        body = [line for line in lines if line.strip() and not PAGE_NUMBER.fullmatch(normalized(line))]
        if body:
            edges = {i: (i == 0, re.sub(r"\d+", "#", normalized(body[i])))
                     for i in (0, len(body) - 1)}
            self.edges.update(edges.values())
            self.flush_page()
            self.pending = body, edges, where

    def flush_page(self):
        if self.pending:
            body, edges, where = self.pending
            for i, line in enumerate(body):
                if i not in edges or self.edges[edges[i]] == 1:
                    self.observe(line, where)
            self.pending = None

    def finish(self):
        self.flush_page()
        self.close_section()
        for title, indices in self.targets.items():
            if title not in self.found:
                for related in indices:
                    self.flag("file", "check_section_heading", related)


def check_text(text, where, flag, claims, sections=None, *, heading=False, md=False):
    text = unicodedata.normalize("NFKC", text).replace("\u200b", "")
    if PLACEHOLDER.search(text):
        flag(where, "placeholder")
    if BROKEN.search(text):
        flag(where, "broken_reference")
    if not where.startswith(("header", "footer", "footnotes", "endnotes", "comments")):
        claims.observe(text, where, flag)
        if sections:
            sections.observe(text, where, heading=heading, md=md)


def check_plain(text, md, flag, claims, sections=None):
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
        check_text(line, where, flag, claims, sections, md=md)
    if fence:
        flag("file", "unclosed_code_fence")
    for where, target in refs:
        if target not in anchors:
            flag(where, "check_internal_anchor")


def check_word(stream, flag, claims, sections=None):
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
            heading = False
            where = match[1]
            for tag, el in nodes:
                if tag == "p":
                    if text:
                        check_text("".join(text), where, flag, claims, sections, heading=heading)
                    n += 1
                    where = match[1] + ":p" + str(n)
                    text = []
                    heading = False
                elif tag == "pStyle" and sections:
                    heading = bool(re.match(r"^(heading|标题)\s*\d+", el.get(ns + "val", ""), re.I))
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
                check_text("".join(text), where, flag, claims, sections, heading=heading)
            if instructions:
                flag(match[1], "incomplete_field")
    if not visible:
        flag("document", "no_readable_text")
    for where, target in refs:
        if target not in bookmarks:
            flag(where, "check_internal_anchor")


def check_pdf(stream, flag, claims, sections=None):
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
        lines = text.splitlines()
        if sections:
            sections.pdf_page(lines, where)
        for line in lines:
            check_text(line, where, flag, claims)
        if BROKEN.search(" ".join(text.split())):
            flag(where, "broken_reference")


def scan(index, value, titles=()):
    hits, seen = [], set()
    claims = Claims()

    def flag(where, issue, related=None):
        if len(hits) >= MAX_FLAGS:
            if len(hits) == MAX_FLAGS:
                hits.append(dict(where="file", issue="more_findings_possible"))
        elif (where, issue, related) not in seen:
            seen.add((where, issue, related))
            hits.append(dict(where=where, issue=issue))
            if related is not None:
                hits[-1]["related"] = related

    sections = Sections(titles, flag) if titles else None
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
            check_word(BytesIO(contents), flag, claims, sections)
        elif ext == ".pdf":
            check_pdf(BytesIO(contents), flag, claims, sections)
        else:
            text = contents.decode("utf-8-sig")
            if "\0" in text:
                raise ValueError
            check_plain(text, ext == ".md", flag, claims, sections)
        if sections:
            sections.finish()
        after = path.lstat()
        if (not os.path.samestat(before, after) or before.st_mtime_ns != after.st_mtime_ns
                or before.st_size != after.st_size):
            raise ValueError
    except Exception:
        return dict(index=index, status="error", issue="input_or_parser_error")
    return dict(index=index, status="review" if hits else "no_flags", findings=hits,
                numeric_pairs_checked=claims.pairs, arithmetic=claims.math.summary())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+")
    parser.add_argument("--section", action="append", default=[], type=normalized, metavar="TITLE",
                        help="check an explicit body heading for extractable text (repeatable)")
    args = parser.parse_args()
    if not all(args.section):
        parser.error("--section requires a nonempty heading")
    # Do not expose input text, parser messages, file names or absolute paths.
    logging.disable(logging.CRITICAL)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        rows = [scan(i, value, args.section) for i, value in enumerate(args.files, 1)]
    code = max(("no_flags", "review", "error").index(row["status"]) for row in rows)
    print(json.dumps(dict(files=rows, scope="text_and_selected_fields_only",
                          submission_assessed=False,
                          manual=["rendering", "images", "citations", "completeness",
                                  "rubric", "numeric_accuracy", "cross_file_consistency"])))
    return code


if __name__ == "__main__":
    sys.exit(main())
