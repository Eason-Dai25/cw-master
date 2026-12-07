"""Plan synthetic fault probes only. No program is loaded or executed."""
import argparse
from decimal import Decimal, InvalidOperation, localcontext
import json
from pathlib import Path
from string import Formatter
import sys


GROUPS = ("boundary", "restart", "duplicate", "race", "failure")
OPTIONS = {
    "entry": "entry point label (default submit)",
    "field": "target field label (default value)",
    "min": "inclusive lower bound", "max": "inclusive upper bound",
    "step": "positive offset outside each bound (default 1)",
    "key": "target key (default A)", "other_key": "independent key (default B)",
    "value": "valid payload (default min or 1)", "changed": "alternative valid payload (default max or 2)",
    "ref": "reference ID (default R1)", "original": "initial reference content (default v1)",
    "replacement": "changed content for the same ID (default v2)",
    "template": "literal input with {value} and optional {key}, {ref}. No newline is added.",
}
LIMIT = 65536


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON field")
    return obj


def read_config(name):
    if name == "-":
        data = sys.stdin.buffer.read(LIMIT + 1)
    else:
        path = Path(name)
        if name.replace("\\", "/").startswith("//") or not path.is_file():
            raise ValueError("use a regular local file")
        with path.open("rb") as stream:
            data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("configuration exceeds 64 KiB")
    return json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique, parse_float=Decimal)


def number(text):
    n = Decimal(text)
    if (not n.is_finite() or len(n.as_tuple().digits) > 100
            or abs(n.as_tuple().exponent) > 100):
        raise ValueError("use finite bounds and step with at most 100 digits and exponent +/-100")
    return n


def plan(config):
    if not isinstance(config, dict) or set(config) - set(OPTIONS) - {"groups"}:
        raise ValueError("expected an object with known options only")
    groups = config.get("groups", ["boundary"])
    if (not isinstance(groups, list) or not groups or any(g not in GROUPS for g in groups)
            or len(set(groups)) != len(groups)):
        raise ValueError("select distinct groups from " + ", ".join(GROUPS))

    def arg(name, default=None):
        x = config.get(name, default)
        if (type(x) not in (str, int, Decimal) or not str(x).strip() or len(str(x)) > 4096
                or isinstance(x, Decimal) and not x.is_finite()):
            raise ValueError("supply a nonempty string or number for " + name)
        return str(x)

    key, other = arg("key", "A"), arg("other_key", "B")
    ref = arg("ref", "R1")
    original, replacement = arg("original", "v1"), arg("replacement", "v2")
    value, changed = arg("value", config.get("min", "1")), arg("changed", config.get("max", "2"))
    if key == other or original == replacement:
        raise ValueError("use distinct keys and distinct reference versions")
    template = arg("template", "{value}")
    parts = list(Formatter().parse(template))
    if (not any(name == "value" for _, name, _, _ in parts)
            or any(name not in (None, "key", "ref", "value") or spec or conv
                   for _, name, spec, conv in parts)):
        raise ValueError("template needs {value} and permits only plain {key}, {value}, {ref}")

    def submit(k=key, v=value):
        data = dict(key=k, ref=ref, value=v)
        if sum(len(literal) + len(data.get(name, "")) for literal, name, _, _ in parts) > LIMIT:
            raise ValueError("expanded input exceeds 65536 characters")
        raw = "".join(literal + (data[name] if name else "") for literal, name, _, _ in parts)
        return dict(action="submit", input=raw, **data)

    cases = []
    state = ["receipts_and_errors", "raw_count_per_key", "stored_content_and_effects",
             "live_state", "fresh_reload", "unrelated_record"]

    def add(group, name, steps, expected, extra=()):
        checks = ["parsed_value_or_error", "next_prompt_or_exit", "side_effects"] if group == "boundary" else state
        cases.append(dict(id=name, group=group, steps=steps, expected=expected, observe=checks + list(extra)))

    if "boundary" in groups:
        lo, hi, step = (number(arg("min")), number(arg("max")), number(arg("step", 1)))
        if lo > hi or step <= 0:
            raise ValueError("require min <= max and step > 0")
        with localcontext() as ctx:
            ctx.prec = 310
            probes = [("below_min", format(lo - step, "f")), ("min", format(lo, "f")),
                      ("max", format(hi, "f")), ("above_max", format(hi + step, "f")),
                      ("invalid", "x"), ("empty", "")]
        for name, v in probes:
            expected = ("Accept the endpoint and preserve its value." if name in ("min", "max")
                        else "Reject without committing. Check recovery or exit against the interface.")
            add("boundary", name, [submit(key, v)], expected)

    restart = dict(action="restart")
    check = dict(action="inspect")
    replay = "At most one effect for the key. Preserve the first accepted result or flag an explicit conflict."
    if "restart" in groups:
        seed = dict(action="set_reference", ref=ref, value=original)
        for name, edit in [("restart_missing", dict(action="remove_reference", ref=ref)),
                           ("restart_changed", dict(action="set_reference", ref=ref, value=replacement))]:
            add("restart", name, [seed, submit(), check, dict(action="stop"), edit, restart, check,
                                  submit(), check, dict(action="stop"), seed, restart, submit(), check],
                replay + " Never silently rescore or forget a completed key. Recheck with the original restored.",
                ["reference_version", "original_result", "recovery_warning"])
    if "duplicate" in groups:
        steps = [submit(), submit()]
        if changed != value:
            steps.append(submit(key, changed))
        add("duplicate", "duplicate", steps + [check, restart, submit(), check], replay)
    if "race" in groups:
        for name, second, expected in [
            ("race_same", submit(key, changed), "One winner. " + replay),
            ("race_distinct", submit(other), "Both independent keys survive exactly once.")]:
            race = dict(action="parallel", barrier="before_submit", requests=[submit(), second], join=True)
            add("race", name, [race, check, restart, check], expected,
                ["both_workers_ready", "worker_exceptions", "winner_payload"])
    if "failure" in groups:
        for name, first in [
            ("before_write", "No effect before retry. A clean retry commits once."),
            ("after_commit_receipt", "One effect despite a lost receipt. Retry must not duplicate it."),
            ("after_commit_release", "One effect despite a release error. Check for a stranded lock.")]:
            fault = dict(action="inject_once", point=name)
            add("failure", name, [fault, submit(), check, submit(), check, restart, submit(), check],
                first + " Check caller-visible status against durable state.",
                ["injection_reached", "timeout_or_lock", "effect_count_before_retry"])
    return dict(status="planned", executed=False, entry=arg("entry", "submit"),
                field=arg("field", "value"), cases=cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("config", nargs="?", help="local UTF-8 JSON file or - for stdin, instead of flags")
    parser.add_argument("--groups", nargs="+", choices=GROUPS, help="default: boundary (requires --min and --max)")
    for name, help_text in OPTIONS.items():
        parser.add_argument("--" + name.replace("_", "-"), help=help_text)
    flags = vars(parser.parse_args())
    path = flags.pop("config")
    config = {k: v for k, v in flags.items() if v is not None}
    try:
        if path is not None and config:
            raise ValueError("choose either JSON or flags")
        result = plan(read_config(path) if path is not None else config)
    except (OSError, ValueError, InvalidOperation, RecursionError) as exc:
        print(json.dumps(dict(status="error", executed=False, error=str(exc))))
        return 2
    print(json.dumps(result, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
