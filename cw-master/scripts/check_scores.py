"""Check a raw-point/weighted rubric tree. No grade inference or penalty rules."""
import argparse
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import json
from pathlib import Path
import re
import sys


def unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("Duplicate JSON key: " + key)
        obj[key] = value
    return obj


def number(value, label):
    if type(value) not in (int, Decimal):
        raise ValueError(label + " must be a JSON number")
    dec = Decimal(value)
    if not dec.is_finite() or abs(dec.as_tuple().exponent) > 100 or len(dec.as_tuple().digits) > 100:
        raise ValueError(label + " must be finite and of reasonable precision")
    return Fraction(dec)


def decimal_text(value, digits):
    # Exact half-up display for nonnegative fractions. Never round a subtotal in the tree.
    scale = 10 ** digits
    q, r = divmod(value.numerator * scale, value.denominator)
    whole, tail = divmod(q + int(2 * r >= value.denominator), scale)
    return str(whole) if not tail else (str(whole) + "." + str(tail).zfill(digits).rstrip("0"))


def calculate(text, digits=2, *, nodes=None, context=None):
    """Optionally collect exact rubric nodes and comparison fingerprints."""
    if not 0 <= digits <= 10:
        raise ValueError("digits must be between 0 and 10")
    doc = json.loads(text, parse_float=Decimal, parse_int=Decimal,
                     parse_constant=Decimal, object_pairs_hook=unique_keys)
    # Peel off comparison metadata after parsing once, never converting scores to floats.
    if context is not None and isinstance(doc, dict) and set(doc) == {"context", "rubric"}:
        meta = doc["context"]
        if not isinstance(meta, dict) or set(meta) != {"rules", "scope", "version"}:
            raise ValueError("context requires rules, scope and version")
        if not all(isinstance(x, str) and re.fullmatch(r"[0-9a-fA-F]{64}", x) for x in meta.values()):
            raise ValueError("context values must be SHA-256 fingerprints")
        context.update({k: v.lower() for k, v in meta.items()})
        doc = doc["rubric"]

    def visit(node, path, depth, parent=()):
        if depth > 32 or not isinstance(node, dict):
            raise ValueError(path + " requires an object at a depth of at most 32")
        name = node.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(path + " requires a nonempty name")
        name = name.strip()
        key = parent + (name,)
        path += "/" + name
        group = "children" in node
        allowed = {"name", "max", "children" if group else "score"}
        if depth:
            allowed.add("weight")
        if set(node) - allowed:
            raise ValueError(path + " unsupported fields: " + ", ".join(sorted(set(node) - allowed)))
        maximum = number(node["max"], path + ".max") if "max" in node else None
        if maximum is not None and maximum <= 0:
            raise ValueError(path + ".max must be positive")
        result = {"name": name}
        if group:
            children = node["children"]
            if not isinstance(children, list) or not children or not all(isinstance(c, dict) for c in children):
                raise ValueError(path + " requires a nonempty array of child objects")
            weighted = any("weight" in c for c in children)
            if weighted:
                weights = [number(c.get("weight"), path + ".weight") for c in children]
                if min(weights) <= 0 or sum(weights) != 100:
                    raise ValueError(path + " requires positive weights summing to 100")
                if maximum is None:
                    maximum = Fraction(100)
            earned = covered = capacity = Fraction(0)
            seen = set()
            result["mode"] = "weighted" if weighted else "points"
            result["children"] = []
            for i, child in enumerate(children):
                part, known, full, row = visit(child, path, depth + 1, key)
                if row["name"] in seen:
                    raise ValueError(path + " duplicate child: " + row["name"])
                seen.add(row["name"])
                share = maximum * weights[i] / 100 if weighted else full
                earned += part * share / full
                covered += known * share / full
                capacity += share
                if weighted:
                    row["weight_percent"] = decimal_text(weights[i], digits)
                    row["earned_in_parent"] = decimal_text(part * share / full, digits) if known else None
                result["children"].append(row)
            if maximum is not None and maximum != capacity:
                raise ValueError(path + " declared max disagrees with summed points")
            maximum = capacity
        else:
            if maximum is None or "score" not in node:
                raise ValueError(path + " requires max and score (null for unassessed)")
            earned = covered = Fraction(0)
            if node["score"] is not None:
                earned = number(node["score"], path + ".score")
                if not 0 <= earned <= maximum:
                    raise ValueError(path + ".score must lie between 0 and max")
                covered = maximum
        result.update(
            earned=decimal_text(earned, digits) if covered else None,
            assessed_max=decimal_text(covered, digits),
            pending_max=decimal_text(maximum - covered, digits),
            max=decimal_text(maximum, digits),
            total=decimal_text(earned, digits) if covered == maximum else None,
        )
        if nodes is not None:
            weight = number(node["weight"], path + ".weight") if "weight" in node else None
            nodes[key] = (result.get("mode", "leaf"), maximum, weight,
                          earned if covered == maximum else None, earned, covered)
        return earned, covered, maximum, result

    return visit(doc, "root", 0)[3]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", help="UTF-8 JSON file, or - for standard input")
    cli.add_argument("--digits", type=int, default=2, help="Display precision, 0 to 10")
    args = cli.parse_args()
    try:
        raw = sys.stdin.buffer.read() if args.input == "-" else Path(args.input).read_bytes()
        result = calculate(raw.decode("utf-8-sig"), args.digits)
    except (InvalidOperation, ValueError, RecursionError, OSError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
