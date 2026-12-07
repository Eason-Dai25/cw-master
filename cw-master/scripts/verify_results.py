"""Compare a report with an existing output file. Never execute coursework."""
import argparse
import csv
from decimal import Decimal, ROUND_HALF_UP, localcontext
import json
import logging
import os
from pathlib import Path
import re
import stat
import sys
import warnings
from zipfile import ZipFile


class Unknown(Exception):
    """A metric or the context needed to compare it could not be found."""


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def known(condition, reason):
    if not condition:
        raise Unknown(reason)


def unique(items):
    obj = {}
    for k, v in items:
        require(k not in obj, "duplicate_json_key")
        obj[k] = v
    return obj


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique,
                      parse_float=Decimal, parse_constant=lambda _: require(False, "nonfinite_json_value"))


def safe_file(arg):
    raw = os.fspath(arg).replace("\\", "/")
    tail = raw[2:] if re.match("^[a-zA-Z]:/", raw) else raw
    p = Path(arg)
    require(not raw.startswith(("//", "/??/")) and ":" not in tail and ".." not in p.parts,
            "use_ordinary_local_paths")
    p = p.absolute()
    for part in reversed((p, *p.parents)):
        info = part.lstat()
        require(not stat.S_ISLNK(info.st_mode) and not getattr(info, "st_file_attributes", 0) & 0x400,
                "link_or_reparse_point")
    require(stat.S_ISREG(info.st_mode) and info.st_size <= 64 * 1024**2, "file_type_or_size_limit")
    if p.suffix.lower() in (".docx", ".xlsx"):
        with ZipFile(p) as z:
            require(len(z.infolist()) <= 10000 and sum(i.file_size for i in z.infolist()) <= 256 * 1024**2
                    and len(z.namelist()) == len(set(z.namelist())), "invalid_or_large_office_archive")
    return p


def positive(x):
    return type(x) is int and x > 0


def string(x):
    return isinstance(x, str) and bool(x.strip())


def fields(obj, required, optional=()):
    require(isinstance(obj, dict) and set(required) <= obj.keys() <= set(required) | set(optional),
            "missing_or_unknown_fields")


def validate(plan, report_type, output_type):
    fields(plan, ("claims",))
    claims = plan["claims"]
    require(isinstance(claims, list) and 1 <= len(claims) <= 1000, "invalid_claim_list")
    ids = set()
    for claim in claims:
        fields(claim, ("id", "report", "output"), ("places", "abs_tol", "rel_tol"))
        key = claim["id"]
        require(string(key) and key == key.strip() and key not in ids, "invalid_or_duplicate_id")
        ids.add(key)
        for name in ("abs_tol", "rel_tol"):
            val = claim.get(name, 0)
            require(type(val) in (Decimal, int) and 0 <= val <= Decimal("1e30")
                    and abs(Decimal(val).as_tuple().exponent) <= 60, "invalid_tolerance")
        if "places" in claim:
            d = claim["places"]
            require(type(d) is int and 0 <= d <= 15 and not {"abs_tol", "rel_tol"} & claim.keys(),
                    "choose_rounding_or_tolerance")
        r, o = claim["report"], claim["output"]
        for source in (r, o):
            require(isinstance(source, dict) and string(source.get("unit")), "declare_units")
            for k in ("unit", "dataset", "environment"):
                if k in source:
                    require(string(source[k]) and source[k] == source[k].strip(), "invalid_context")
        common = {"unit", "dataset", "environment"}
        if report_type == ".docx" and "table" in r:
            fields(r, ("unit", "table", "row", "column"),
                   ("dataset", "environment"))
            require(all(positive(r[k]) for k in ("table", "row", "column")), "invalid_table_position")
        else:
            fields(r, ("unit", "label"), common | {"before"} | ({"page"} if report_type == ".pdf" else {"paragraph"}))
            require(string(r["label"]) and all(positive(r.get(k, 1)) for k in ("page", "paragraph")),
                    "invalid_report_locator")
            if "before" in r:
                require(string(r["before"]) and not r["before"].lstrip().startswith(("%", "％", "pp", "个百分点")),
                        "invalid_end_marker")
        if output_type == ".json":
            fields(o, ("unit", "path"), common)
            require(isinstance(o["path"], list) and o["path"] and
                    all(string(k) or type(k) is int and k >= 0 for k in o["path"]), "invalid_json_path")
        elif output_type == ".csv":
            fields(o, ("unit", "column"), common | {"row", "where"})
            require(string(o["column"]) and ("row" in o) != ("where" in o), "invalid_csv_locator")
            if "row" in o:
                require(positive(o["row"]), "invalid_row")
            else:
                where = o["where"]
                require(isinstance(where, dict) and where and
                        all(string(k) and string(v) for k, v in where.items()), "invalid_where")
        else:
            fields(o, ("unit", "sheet", "cell"), common)
            require(string(o["sheet"]) and string(o["cell"]) and
                    re.fullmatch(r"[A-Z]{1,3}[1-9]\d{0,6}", o["cell"]), "invalid_cell")
    return claims


def get_one(values, index):
    known(0 <= index < len(values), "index_not_found")
    return values[index]


def load_report(p):
    suffix = p.suffix.lower()
    if suffix == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(p)
        require(not reader.is_encrypted, "encrypted_pdf")
        return [(page.extract_text() or "") for page in reader.pages], []
    if suffix == ".docx":
        from docx import Document
        doc = Document(p)
        return [paragraph.text for paragraph in doc.paragraphs], doc.tables
    return p.read_text(encoding="utf-8-sig").splitlines(), []


def load_output(p):
    suffix = p.suffix.lower()
    if suffix == ".json":
        return read_json(p)
    if suffix == ".csv":
        with p.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            header = next(reader, [])
            require(header and all(map(string, header)) and len(set(header)) == len(header), "invalid_csv_header")
            rows = []
            for row in reader:
                require(len(row) == len(header), "invalid_csv_width")
                rows.append(dict(zip(header, row)))
            return rows
    from openpyxl import load_workbook
    return load_workbook(p, data_only=True, read_only=True, keep_links=False)


def output_value(data, o):
    if "path" in o:
        for part in o["path"]:
            if isinstance(part, int):
                known(isinstance(data, list), "expected_list")
                data = get_one(data, part)
            else:
                known(isinstance(data, dict) and part in data, "missing_key")
                data = data[part]
        return data
    if "cell" in o:
        known(o["sheet"] in data.sheetnames, "missing_sheet")
        cell = data[o["sheet"]][o["cell"]]
        known(cell.value is not None and cell.data_type != "e", "missing_value_or_formula_cache")
        return cell.value
    if "where" in o:
        matches = [row for row in data if all(row.get(k) == v for k, v in o["where"].items())]
        known(len(matches) == 1, "missing_or_ambiguous_csv_row")
        row = matches[0]
    else:
        row = get_one(data, o["row"] - 1)
    known(o["column"] in row, "missing_csv_column")
    return row[o["column"]]


NUM = re.compile(r"[-+]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][-+]?\d+)?")
MARKS = {"%": "percent", "％": "percent", "pp": "pp", "个百分点": "pp",
         "percentage points": "pp", "percentage point": "pp", "percent": "percent"}


def parse_number(raw, unit, in_text=False):
    known(type(raw) in (str, int, Decimal, float), "value_is_not_numeric")
    raw = str(raw).strip().replace("−", "-")
    match = NUM.match(raw)
    known(match and len(match[0]) <= 60, "missing_or_invalid_number")
    value = Decimal(match[0])
    known(value.is_finite() and abs(value.as_tuple().exponent) <= 60, "number_out_of_range")
    rest = raw[match.end():]
    known(not re.match(r"(?:[.,]\d|\s+\d|[/–-]\d)", rest), "ambiguous_number")
    rest = rest.lstrip()
    for symbol in sorted(set(MARKS) | {unit}, key=len, reverse=True):
        if rest.startswith(symbol) and (not symbol[-1].isalpha() or not rest[len(symbol):][:1].isalpha()):
            known(MARKS.get(symbol, symbol) == unit, "unit_marker_conflict")
            rest = rest[len(symbol):]
            break
    known(not rest.strip() or in_text and rest[0] in ".,;:!?，。；：、)]}", "unclear_suffix_or_unit")
    return value


def report_value(material, r):
    blocks, tables = material
    if "table" in r:
        table = get_one(tables, r["table"] - 1)
        row = get_one(table.rows, r["row"] - 1)
        return parse_number(get_one(row.cells, r["column"] - 1).text, r["unit"])
    index = r.get("page", r.get("paragraph"))
    if index:
        blocks = [get_one(blocks, index - 1)]
    label = r["label"]
    pattern = re.compile((r"(?<!\w)" if label[0].isalnum() else "") + re.escape(label))
    hits = [line[m.end():] for block in blocks for line in block.splitlines() for m in pattern.finditer(line)]
    known(len(hits) == 1, "missing_or_ambiguous_report_label")
    if "before" in r:
        known(r["before"] in hits[0], "missing_end_marker")
        return parse_number(hits[0].split(r["before"], 1)[0], r["unit"])
    return parse_number(hits[0], r["unit"], True)


def check(c, report, output):
    result = {"id": c["id"], "unit": c["report"]["unit"]}
    r, o = c["report"], c["output"]
    result["declared_context"] = [k for k in ("dataset", "environment") if k in r and k in o]
    try:
        for k in ("dataset", "environment"):
            known(r.get(k) == o.get(k), "different_or_incomplete_" + k)
        ru, ou = r["unit"], o["unit"]
        known(ru == ou or {ru, ou} == {"percent", "fraction"}, "incompatible_units")
        x, y = report_value(report, r), parse_number(output_value(output, o), ou)
        if ru != ou:
            y *= Decimal(100) if ru == "percent" else Decimal("0.01")
        diff = abs(x-y)
        if "places" in c:
            step = Decimal(1).scaleb(-c["places"])
            expected = y.quantize(step, rounding=ROUND_HALF_UP)
            result["rounded_output"] = str(expected)
            equal = x == expected
        else:
            tol = max(Decimal(c.get("abs_tol", 0)), abs(y) * Decimal(c.get("rel_tol", 0)))
            result["tolerance"] = str(tol)
            equal = diff <= tol
        result.update(status="matched" if equal else "mismatch", reported=str(x),
                      output_in_report_unit=str(y), absolute_difference=str(diff))
    except Unknown as ex:
        result.update(status="unverified", reason=str(ex))
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("report", "data", "plan"):
        cli.add_argument(key)
    args = cli.parse_args()
    try:
        rp, op, pp = (safe_file(v) for v in (args.report, args.data, args.plan))
        require(rp.suffix.lower() in (".docx", ".txt", ".pdf") and
                op.suffix.lower() in (".json", ".csv", ".xlsx") and pp.suffix.lower() == ".json",
                "unsupported_file_type")
        require(not any(a.samefile(b) for a, b in ((rp, op), (op, pp), (pp, rp))), "use_separate_files")
        claims = validate(read_json(pp), rp.suffix.lower(), op.suffix.lower())
        with warnings.catch_warnings(), localcontext() as ctx:
            ctx.prec = 300
            warnings.simplefilter("ignore")
            logging.disable(logging.CRITICAL)
            report, output = load_report(rp), load_output(op)
            try:
                rows = [check(c, report, output) for c in claims]
            finally:
                if op.suffix.lower() == ".xlsx":
                    output.close()
        counts = {s: sum(r["status"] == s for r in rows) for s in ("matched", "mismatch", "unverified")}
        print(json.dumps({"mode": "existing_outputs_only", "counts": counts, "claims": rows}))
        return int(counts["matched"] != len(rows))
    except ImportError as ex:
        print(json.dumps({"error": "missing_optional_dependency", "module": ex.name}))
    except Exception as ex:
        code = str(ex) if type(ex) is ValueError and re.fullmatch("[a-z_]+", str(ex)) else "invalid_input_or_unreadable_file"
        print(json.dumps({"error": code}))
    return 2


if __name__ == "__main__":
    sys.exit(main())
