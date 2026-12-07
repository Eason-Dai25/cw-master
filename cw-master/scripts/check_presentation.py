"""Read-only PPTX speaker notes audit. Python 3.8+. Never prints notes or slide text."""
import argparse
import json
import math
from pathlib import Path
import posixpath
import re
import stat
import sys
import unicodedata
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile
import zlib


HAN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U000323af]")
WORDS = re.compile(r"[A-Za-z0-9]+(?:['’\-][A-Za-z0-9]+|(?<=\d)[.,](?=\d)[0-9]+)*")
DEFAULT_TEXT = {"click to add notes", "click to edit master text styles",
                "单击此处添加备注", "单击以添加备注", "单击此处编辑母版文本样式"}
MAX_XML = 8 * 1024 ** 2


def tag(el):
    return el.tag.rsplit("}", 1)[-1]


def clean(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def ordinary(value):
    raw = str(value).replace("\\", "/")
    p = Path(value)
    if raw.startswith(("//", "/??/")) or ":" in raw[len(p.drive):] or ".." in p.parts:
        raise ValueError("unsafe_input_path")
    p = p.absolute()
    for part in reversed([p, *p.parents]):
        st = part.lstat()
        if stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & 0x400:
            raise ValueError("linked_input")
    if not p.is_file():
        raise ValueError("expected_regular_file")
    return p


class Deck:
    def __init__(self, archive):
        self.z = archive
        self.budget = 128 * 1024 ** 2
        parts = archive.infolist()
        if len(parts) > 20000 or sum(p.file_size for p in parts) > 1024 ** 3:
            raise ValueError("archive_limits")
        seen = set()
        for part in parts:
            name = part.orig_filename
            if name.endswith("/"):
                name = name[:-1]
            key = unicodedata.normalize("NFC", name).casefold()
            if (key in seen or any(p in ("", ".", "..") for p in name.split("/"))
                    or any(ch in name for ch in "\\:\0") or part.flag_bits & 1
                    or stat.S_IFMT(part.external_attr >> 16) not in (0, stat.S_IFREG, stat.S_IFDIR)
                    or part.external_attr & 0x400):
                raise ValueError("unsafe_archive_entry")
            seen.add(key)
        if tag(self.read("[Content_Types].xml")) != "Types":
            raise ValueError("invalid_content_types")

    def read(self, name):
        part = self.z.getinfo(name)
        self.budget -= part.file_size
        if self.budget < 0 or part.file_size > MAX_XML:
            raise ValueError("xml_limits")
        buf = self.z.read(part)
        if b"<!DOCTYPE" in buf.replace(b"\0", b"").upper():
            raise ValueError("xml_doctype")
        return ET.fromstring(buf)

    def links(self, source, role):
        folder, name = posixpath.split(source)
        relpath = posixpath.join(folder, "_rels", name + ".rels")
        if relpath not in self.z.NameToInfo and role == "notesSlide":
            return {}
        root = self.read(relpath)
        if tag(root) != "Relationships":
            raise ValueError("invalid_relationships")
        links, ids = {}, set()
        for line in root:
            key = line.get("Id")
            if not key or key in ids:
                raise ValueError("invalid_relationship_id")
            ids.add(key)
            if line.get("Type", "").rsplit("/", 1)[-1] != role:
                continue
            raw = unquote(line.get("Target", ""), errors="strict")
            target = urlsplit(raw)
            if (line.get("TargetMode", "Internal") != "Internal" or raw.startswith("//")
                    or any(ch in raw for ch in "\\:\0") or target.scheme or target.netloc
                    or target.query or target.fragment or not raw.endswith(".xml")):
                raise ValueError("invalid_relationship_target")
            resolved = posixpath.normpath(posixpath.join(folder, raw) if not raw.startswith("/") else raw[1:])
            if resolved.startswith(("../", "/")) or not resolved.startswith("ppt/"):
                raise ValueError("relationship_out_of_bounds")
            links[key] = resolved
        return links

    def slides(self):
        name = "ppt/presentation.xml"
        root = self.read(name)
        refs = self.links(name, "slide")
        if tag(root) != "presentation":
            raise ValueError("invalid_presentation")
        order = [seq for seq in root if tag(seq) == "sldIdLst"]
        if len(order) != 1 or not len(order[0]):
            raise ValueError("no_slide_order")
        seen = set()
        for elem in order[0]:
            if tag(elem) != "sldId":
                raise ValueError("invalid_slide_list")
            keys = [v for k, v in elem.attrib.items() if k.endswith("/relationships}id")]
            if len(keys) != 1 or keys[0] not in refs or refs[keys[0]] in seen:
                raise ValueError("invalid_slide_reference")
            source = refs[keys[0]]
            seen.add(source)
            slide = self.read(source)
            if tag(slide) != "sld":
                raise ValueError("invalid_slide")
            linked = list(self.links(source, "notesSlide").values())
            if len(linked) > 1:
                raise ValueError("ambiguous_notes")
            text, extra = self.notes(linked[0]) if linked else ("", False)
            yield slide.get("show", "1").lower() in ("0", "false", "off"), text, extra

    def notes(self, name):
        root = self.read(name)
        if tag(root) != "notes":
            raise ValueError("invalid_notes")
        bodies, extra = [], False
        for shape in root.iter():
            if tag(shape) != "sp":
                continue
            ph = next((el for el in shape.iter() if tag(el) == "ph"), None)
            lines = []
            for para in shape.iter():
                if tag(para) != "p":
                    continue
                line = []
                for run in para:
                    if tag(run) == "r":
                        line.extend(t.text or "" for t in run if tag(t) == "t")
                    elif tag(run) == "br":
                        line.append(" ")
                lines.append("".join(line))
            text = clean(" ".join(lines))
            if not text or text.casefold() in DEFAULT_TEXT:
                continue
            if ph is None:
                extra = True
            elif ph.get("type") == "body":
                bodies.append(text)
        return clean(" ".join(bodies)), extra or len(bodies) > 1


def run(args):
    path = ordinary(args.deck)
    if path.suffix.lower() != ".pptx":
        raise ValueError("expected_pptx")
    if not all(math.isfinite(x) and 0 < x <= 1000000 for x in
               (args.english_wpm, args.chinese_cpm) if x is not None):
        raise ValueError("invalid_rate")
    if not (0 <= args.extra_seconds <= 1000000) or (args.limit_seconds is not None
            and not 0 < args.limit_seconds <= 1000000):
        raise ValueError("invalid_seconds")
    if args.expected_slides is not None and args.expected_slides <= 0:
        raise ValueError("invalid_expected_slides")
    with ZipFile(path) as package:
        slides = list(Deck(package).slides())
    issues, notices, rows = [], [], []
    if args.expected_slides is not None and args.expected_slides != len(slides):
        issues.append("slide_count_mismatch")
    expected = [None] * len(slides)
    if args.script_json:
        f = ordinary(args.script_json)
        if f.stat().st_size > MAX_XML:
            raise ValueError("script_too_large")
        values = json.loads(f.read_text(encoding="utf-8-sig"))
        if not isinstance(values, list) or any(v is not None and not isinstance(v, str) for v in values):
            raise ValueError("invalid_script_list")
        if len(values) != len(slides):
            issues.append("script_count_mismatch_no_alignment")
        else:
            expected = values
    chinese = words = n = 0
    partial = False
    for i, (hidden, notes, extra) in enumerate(slides, 1):
        counted = not hidden or args.include_hidden
        zh, en = len(HAN.findall(notes)), len(WORDS.findall(notes))
        seconds = 60 * (zh / args.chinese_cpm + en / args.english_wpm)
        if not math.isfinite(seconds):
            raise ValueError("invalid_rate")
        check = "not_checked"
        if expected[i-1] is not None:
            check = "match" if clean(expected[i-1]) == notes else "different"
            if check != "match":
                issues.append("script_diff:%d" % i)
        if extra:
            notices.append("nonstandard_notes_review:%d" % i)
        if counted:
            n += 1
            chinese += zh
            words += en
            other = any(c.isalpha() and not c.isascii() and not HAN.fullmatch(c) for c in notes)
            if not notes:
                (issues if args.require_notes else notices).append("missing_notes:%d" % i)
            elif other or not zh + en:
                notices.append("other_language_or_symbols:%d" % i)
            partial |= not notes or extra or other or not zh + en
        rows.append(dict(slide=i, hidden=hidden, counted=counted, has_notes=bool(notes),
                         han=zh, words=en, seconds=round(seconds, 2), script=check))
    if not n:
        issues.append("no_counted_slides")
        partial = True
    total = 60 * (chinese / args.chinese_cpm + words / args.english_wpm) + args.extra_seconds
    if not math.isfinite(total):
        raise ValueError("invalid_rate")
    if args.limit_seconds is not None:
        if total > args.limit_seconds:
            issues.append("estimate_above_limit")
        elif partial:
            issues.append("timing_incomplete")
    return int(bool(issues)), dict(status="review" if issues else "checked", physical=len(rows),
        counted=n, han=chinese, words=words, english_wpm=args.english_wpm, chinese_cpm=args.chinese_cpm,
        extra_seconds=args.extra_seconds, estimated_seconds=round(total, 2), limit_seconds=args.limit_seconds,
        incomplete=bool(partial), issues=issues, warnings=notices, slides=rows)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("deck")
    cli.add_argument("--expected-slides", type=int)
    cli.add_argument("--require-notes", action="store_true")
    cli.add_argument("--include-hidden", action="store_true")
    cli.add_argument("--english-wpm", type=float, default=130)
    cli.add_argument("--chinese-cpm", type=float, default=220)
    cli.add_argument("--extra-seconds", type=float, default=0)
    cli.add_argument("--limit-seconds", type=float)
    cli.add_argument("--script-json")
    try:
        code, result = run(cli.parse_args())
    except (OSError, RuntimeError, ValueError, OverflowError, ET.ParseError, KeyError,
            LookupError, BadZipFile, zlib.error, EOFError, NotImplementedError, ArithmeticError) as exc:
        reason = str(exc) if type(exc) is ValueError and re.fullmatch("[a-z_]+", str(exc)) else "invalid_input_or_package"
        code, result = 2, {"status": "error", "issue": reason}
    print(json.dumps(result))
    return code


if __name__ == "__main__":
    sys.exit(main())
