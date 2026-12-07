"""Private, read-only hints for an explicit list of coursework files."""
import argparse
import json
import re
import sys
import unicodedata

sys.dont_write_bytecode = True
from check_files import checked_path, digest

HINTS = {
    "brief": r"\b(brief|instructions|requirements|assignment|specification)\b|题目|题面|作业要求",
    "rubric": r"\b(rubrics?|marking (scheme|criteria|grid)|assessment criteria)\b|评分表|评分标准",
    "lecture": r"\b(lecture|slides?|tutorial|week)\s*\d*\b|讲义|课件|课堂",
    "feedback": r"\b(feedback|comments?|clarification)\b|反馈|澄清|批改",
    "template": r"\b(template|cover sheet)\b|模板|封面",
    "report": r"\b(report|essay|draft|memo|thesis)\b|报告|初稿|论文",
    "code": r"\b(code|source|program)\b|源码|代码",
    "data": r"\b(data|dataset|forecasts?)\b|数据|预测",
    "screenshot": r"\b(screen ?shot|capture)\b|截图",
    "presentation": r"\b(slides?|presentation)\b|演示文稿",
}
TYPES = {
    "code": "py java cpp c cs h r m ipynb sql js ts kt",
    "data": "csv tsv xlsx xls sav dta",
    "archive": "zip tar gz rar 7z",
    "demo": "mp4 mov avi mkv webm",
    "image": "png jpg jpeg webp bmp",
    "presentation": "ppt pptx odp",
    "document": "pdf doc docx odt md txt",
}


def identify(paths):
    rows, seen, groups = [], {}, {}
    for index, raw in enumerate(paths, 1):
        if str(raw).replace(chr(92), "/").startswith("//"):
            raise ValueError("Expected local files.")
        path = checked_path(raw)
        if not path.is_file():
            raise ValueError("Expected regular files.")
        key = digest(path)["sha256"]
        suffix = path.suffix.lower()[1:]
        kind = next((k for k, v in TYPES.items() if suffix in v.split()), "unknown")
        name = unicodedata.normalize("NFKC", path.stem).casefold()
        name = re.sub(r"[\W_]+", " ", name)
        hints = {k for k, pat in HINTS.items() if re.search(pat, name)}
        if suffix in ("txt", "md"):
            with path.open("rb") as stream:
                head = stream.read(2048).decode("utf-8-sig", errors="replace")
            title = next((l.strip() for l in head.splitlines() if l.strip()), "")
            hints.update(k for k, pat in HINTS.items() if re.search(pat, title[:120].casefold()))
        if kind not in ("unknown", "document"):
            hints.add(kind)
        row = dict(index=index, kind=kind, candidates=sorted(hints))
        if key in seen:
            row["same_bytes_as"] = seen[key]
        else:
            seen[key] = index
        for hint in hints:
            groups.setdefault(hint, {}).setdefault(key, index)
        rows.append(row)
    conflicts = {k: sorted(v.values()) for k, v in sorted(groups.items())
                 if k in ("brief", "report", "rubric", "template", "feedback") and len(v) > 1}
    return dict(files=rows, compare=conflicts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+")
    try:
        print(json.dumps(identify(parser.parse_args().files)))
    except (ValueError, OSError, RuntimeError):
        sys.exit("Cannot inspect input. Check approved paths and file stability.")
