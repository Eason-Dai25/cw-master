"""Inspect one local Python CLI, or generate a version-bound test script. Never runs the project."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile


def require(ok, message):
    if not ok:
        raise ValueError(message)


def local(path):
    require(not str(path).replace("\\", "/").startswith("//"), "local paths only")
    return Path(path).resolve(strict=True)


def plain(path):
    info = path.lstat()
    require(not stat.S_ISLNK(info.st_mode) and not getattr(info, "st_file_attributes", 0) & 1024,
            "links and reparse points are unsupported")
    return info


def read(path, limit):
    info = plain(path)
    require(stat.S_ISREG(info.st_mode) and info.st_size <= limit, f"not a small regular file: {path.name}")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, "file exceeds limit")
    return data


def source(root):
    files = []
    for item in root.iterdir():
        if stat.S_ISDIR(plain(item).st_mode):
            require(item.name in (".git", "__pycache__"), "use a flat single-script copy")
        elif item.suffix.lower() in (".py", ".pyw"):
            files.append(item)
    require(len(files) == 1 and re.fullmatch(r"[\w][\w.-]*\.py", files[0].name),
            "need exactly one standalone .py entry; adapt other projects separately")
    data = read(files[0], 524288)
    return files[0].name, hashlib.sha256(data).hexdigest(), data


def seed(case, cwd):
    for name, text in case.get("files", {}).items():
        (cwd / name).write_bytes(text.encode())
    if "csv" in case:
        cfg = case["csv"]
        row = cfg["row"]
        with (cwd / cfg["name"]).open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(row))
            writer.writeheader()
            for i in range(cfg.get("repeat", 1)):
                writer.writerow({k: str(v).replace("{i}", str(i)) for k, v in
                                 (row | cfg.get("first", {}) if i == 0 else row).items()})
    for name in case.get("dirs", []):
        (cwd / name).mkdir()
    for name, target in case.get("links", {}).items():
        os.link(cwd / target, cwd / name)


def snapshot(cwd):
    result = {}
    require(stat.S_ISDIR(plain(cwd).st_mode), "missing working directory")
    for path in cwd.iterdir():
        require(len(result) < 64, "too many files")
        if stat.S_ISDIR(plain(path).st_mode):
            require(not any(path.iterdir()), "unexpected directory contents")
            result[path.name] = None
        else:
            result[path.name] = hashlib.sha256(read(path, 8 << 20)).hexdigest()
    return result


def trial(case, entry, data, timeout, result):
    with tempfile.TemporaryDirectory(prefix="cw-test-") as tmp:
        cwd = Path(tmp) / "case"
        cwd.mkdir()
        (cwd / entry).write_bytes(data)
        seed(case, cwd)
        before = snapshot(cwd)
        env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "SYSTEMDRIVE") if k in os.environ}
        env.update(dict.fromkeys(("HOME", "USERPROFILE", "TEMP", "TMP", "TMPDIR", "MPLCONFIGDIR",
                                  "LOCALAPPDATA", "APPDATA", "XDG_CACHE_HOME"), tmp))
        env.update(MPLBACKEND="Agg", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
        cmd = [sys.executable, "-I", "-B", "-X", "utf8", entry, *case.get("args", [])]
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            proc = subprocess.run(cmd, input=case.get("stdin", "").encode(), cwd=cwd, env=env,
                                  stdout=out, stderr=err, timeout=timeout, shell=False)
            result.update(executed=True, exit=proc.returncode)
            streams = {}
            for key, stream in (("stdout", out), ("stderr", err)):
                stream.seek(0)
                payload = stream.read(1048577)
                require(len(payload) <= 1048576, "output exceeds 1 MiB")
                streams[key] = payload.decode("utf-8", "replace")
        after = snapshot(cwd)
        expected = case["expect"]
        changed = sorted(k for k in before.keys() | after.keys()
                         if k not in before or k not in after or before[k] != after[k])
        checks = {"exit": proc.returncode == expected["exit"],
                  "no_traceback": "Traceback (most recent call last)" not in streams["stderr"]}
        for key in streams:
            if key in expected:
                checks[key] = expected[key] in streams[key]
        for key in expected.get("unchanged", []):
            checks["unchanged:" + key] = key in before and key not in changed
        for key in expected.get("absent", []):
            checks["absent:" + key] = key not in after
        allowed = set()
        for kind in ("contains", "prefix_hex"):
            for key, value in expected.get(kind, {}).items():
                allowed.add(key)
                content = read(cwd / key, 8 << 20) if after.get(key) else b""
                checks[kind + ":" + key] = key in changed and (
                    value.encode() in content if kind == "contains" else content.startswith(bytes.fromhex(value)))
        checks["only_expected_writes"] = set(changed) <= allowed
        result.update(passed=all(checks.values()), checks=checks, changed=changed,
                      stdout=streams["stdout"][-240:], stderr=streams["stderr"][-240:])


def run(bundle):
    parser = argparse.ArgumentParser(description="Preview by default. Run only trusted, reviewed code. No security sandbox.",
                                     allow_abbrev=False)
    parser.add_argument("project")
    parser.add_argument("--run", action="store_true", help="execute each case in a fresh temporary directory")
    parser.add_argument("--timeout", type=int, default=30, help="seconds per case, 1 to 120")
    args = parser.parse_args()
    require(1 <= args.timeout <= 120, "bad timeout")
    name, digest, data = source(local(args.project))
    require((name, digest) == (bundle["entry"], bundle["sha256"]), "source changed; review and regenerate")
    require(hashlib.sha256(json.dumps(bundle["cases"]).encode()).hexdigest() == bundle["spec_sha256"],
            "cases changed; regenerate from the reviewed specification")
    if not args.run:
        print(json.dumps(dict(status="preview", executed=False, **bundle)))
        return 0
    results = []
    for case in bundle["cases"]:
        result = dict(id=case["id"], executed=False, passed=False, expect=case["expect"])
        try:
            trial(case, name, data, args.timeout, result)
        except subprocess.TimeoutExpired as exc:
            result.update(executed=True, error=str(exc))
        except (ValueError, OSError) as exc:
            result.update(passed=False, error=str(exc))
        results.append(result)
    ok = all(r["passed"] for r in results)
    print(json.dumps(dict(status="passed" if ok else "failed", executed=any(r["executed"] for r in results), entry=name,
                          sha256=digest, spec_sha256=bundle["spec_sha256"], results=results)))
    return 0 if ok else 1


def cli(main):
    try:
        return main()
    except (ValueError, OSError, KeyError, TypeError, SyntaxError, RecursionError) as exc:
        print(json.dumps(dict(status="error", executed=False, error=str(exc))))
        return 2


# Generator only
import ast


def inspect_project(data):
    tree = ast.parse(data.decode("utf-8-sig"))
    args, risks, effects = [], [], []
    guards = [n.lineno for n in tree.body if isinstance(n, ast.If)
              and ast.unparse(n.test) in ("__name__ == '__main__'", "'__main__' == __name__")]
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [node.module or ""] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names]
            for name in names:
                if name.split(".")[0] in {"subprocess", "socket", "requests", "urllib", "http", "ctypes",
                                         "multiprocessing", "ftplib", "smtplib", "webbrowser", "shutil"}:
                    risks.append(f"{node.lineno}: import {name}")
        if isinstance(node, ast.Call):
            method = getattr(node.func, "attr", getattr(node.func, "id", ""))
            if method == "add_argument":
                args.extend(a.value for a in node.args if isinstance(a, ast.Constant) and type(a.value) is str)
            if method in ("Path", "open", "read_csv", "to_csv", "savefig") and node.args:
                arg = node.args[0]
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    path = arg.value.replace("\\", "/")
                    if path.startswith(("/", "~")) or ":" in path or ".." in path.split("/"):
                        risks.append(f"{node.lineno}: external path")
            if method in ("open", "write_text", "write_bytes", "savefig", "to_csv", "mkdir", "input", "rename"):
                effects.append(f"{node.lineno}: {method}")
            if method in ("eval", "exec", "__import__", "system", "popen", "remove", "unlink", "rmdir",
                          "chdir", "startfile", "connect", "fork", "spawn"):
                risks.append(f"{node.lineno}: {method}")
    return dict(main_guards=guards, arguments=args, review=effects, blocked=risks)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def keys(obj, allowed):
    require(type(obj) is dict and obj.keys() <= set(allowed.split()), "expected object with keys: " + allowed)


def filename(name):
    require(type(name) is str and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,79}", name)
            and not name.endswith(".") and not name.lower().endswith((".py", ".pyw", ".pth"))
            and not re.fullmatch(r"con|nul|prn|aux|com\d|lpt\d", name.split(".")[0], re.I),
            "unsafe fixture name or argument")
    return name


def validate(case, flags):
    keys(case, "id stdin args files csv links dirs expect")
    require(type(case["id"]) is str and case["id"].strip() and type(case.get("stdin", "")) is str, "bad id/stdin")
    require(type(case.get("args", [])) is list, "args must be a list")
    for arg in case.get("args", []):
        require(type(arg) is str, "use string arguments")
        if arg.startswith("-"):
            require(arg in flags or re.fullmatch(r"-\d+(\.\d+)?", arg), "unknown CLI flag: " + arg)
        else:
            for part in arg.split("/"):
                filename(part.rstrip(".") if "/" not in arg else part)
    files, links, dirs = (case.get("files", {}), case.get("links", {}), case.get("dirs", []))
    require(type(files) is dict and type(links) is dict and type(dirs) is list and
            all(type(v) is str for v in files.values()), "bad fixture")
    names = list(files)
    if "csv" in case:
        cfg = case["csv"]
        keys(cfg, "name row first repeat")
        row, first, n = cfg["row"], cfg.get("first", {}), cfg.get("repeat", 1)
        require(type(row) is dict and row and type(first) is dict and first.keys() <= row.keys()
                and all(type(v) in (str, int) for v in [*row.values(), *first.values()])
                and type(n) is int and 1 <= n <= 10000 and len(json.dumps(cfg)) * n <= 4000000,
                "bad or oversized CSV; use string values for decimals")
        names.append(cfg["name"])
    require(all(target in names for target in links.values()), "link only to synthetic input")
    names += list(links) + dirs
    require(len({filename(name).lower() for name in names}) == len(names) <= 32, "duplicate or excessive fixtures")
    exp = case["expect"]
    keys(exp, "exit stdout stderr unchanged absent contains prefix_hex")
    require(type(exp["exit"]) is int and 0 <= exp["exit"] <= 255, "need an explicit exit code")
    for key in ("stdout", "stderr"):
        if key in exp:
            require(type(exp[key]) is str and exp[key].strip(), "empty output expectation")
    for key in ("unchanged", "absent"):
        require(type(exp.get(key, [])) is list, "expected name list")
        for name in exp.get(key, []):
            require((filename(name) in names) == (key == "unchanged"), "inconsistent initial file state")
    for key in ("contains", "prefix_hex"):
        require(type(exp.get(key, {})) is dict, "expected file map")
        for name, value in exp.get(key, {}).items():
            require(filename(name) not in exp.get("absent", []) + exp.get("unchanged", [])
                    and type(value) is str and value.strip()
                    and (key != "prefix_hex" or bytes.fromhex(value)), "invalid file expectation")
    require(exp.get("stdout") or exp.get("stderr") or
            (exp["exit"] == 0 and (exp.get("contains") or exp.get("prefix_hex"))), "need an observable result")


def load(path):
    return json.loads(read(local(path), 131072).decode("utf-8-sig"), object_pairs_hook=unique)


def generate():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("project", help="flat directory containing one Python CLI")
    parser.add_argument("--spec", help="local JSON with synthetic cases and expectations")
    parser.add_argument("--out", help="new .py outside the project; never overwritten")
    parser.add_argument("--plan", help="optional boundary-only JSON from fault_cases.py")
    args = parser.parse_args()
    root = local(args.project)
    name, digest, data = source(root)
    info = inspect_project(data)
    summary = dict(entry=name, sha256=digest, executed=False, **info)
    if not (args.spec or args.out or args.plan):
        print(json.dumps(dict(status="inspected", **summary)))
        return 0
    require(args.spec and args.out and not info["blocked"], "need --spec, --out and no blocked calls; inspect first")
    spec = load(args.spec)
    keys(spec, "cases boundary")
    cases = spec.get("cases", [])
    require(type(cases) is list and bool(args.plan) == ("boundary" in spec), "pair --plan with boundary")
    if args.plan:
        plan = load(args.plan)
        keys(spec["boundary"], "accept reject")
        require(plan["status"] == "planned" and plan["executed"] is False and
                [c["id"] for c in plan["cases"]] == ["below_min", "min", "max", "above_max", "invalid", "empty"],
                "need a boundary-only fault plan")
        for c in plan["cases"]:
            require(c["group"] == "boundary" and len(c["steps"]) == 1 and c["steps"][0]["action"] == "submit",
                    "unsupported plan operation")
            kind = "accept" if c["id"] in ("min", "max") else "reject"
            cases.append(dict(id=c["id"], stdin=c["steps"][0]["input"], expect=spec["boundary"][kind]))
    require(1 <= len(cases) <= 32, "need 1 to 32 cases")
    for case in cases:
        validate(case, info["arguments"])
    require(len({c["id"] for c in cases}) == len(cases), "duplicate case id")
    out = Path(args.out)
    require(not args.out.replace("\\", "/").startswith("//") and out.suffix == ".py"
            and re.fullmatch(r"[\w][\w.-]*\.py", out.name)
            and not out.resolve().is_relative_to(root), "use a new local .py outside the project")
    spec_hash = hashlib.sha256(json.dumps(cases).encode()).hexdigest()
    bundle = dict(entry=name, sha256=digest, cases=cases, spec_sha256=spec_hash)
    runtime = Path(__file__).read_text(encoding="utf-8").split("# Generator only")[0]
    program = ('"""Generated CLI checks. Inspect the project before --run."""\n' + runtime.split("\n", 1)[1]
               + "BUNDLE = " + ascii(bundle) + "\nif __name__ == '__main__':\n    sys.exit(cli(lambda: run(BUNDLE)))\n")
    with out.open("x", encoding="utf-8") as stream:
        stream.write(program)
    print(json.dumps(dict(status="generated", script=str(out), cases=len(cases), spec_sha256=spec_hash, **summary)))
    return 0


if __name__ == "__main__":
    sys.exit(cli(generate))
