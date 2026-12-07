"""Run synthetic regression tests in a new isolated temporary directory."""
from pathlib import Path
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from importlib.util import find_spec


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, help="existing scratch directory outside the skill")
    args = parser.parse_args()
    skill = Path(__file__).resolve().parents[1]
    if args.work:
        folder = args.work.resolve(strict=True)
        if not folder.is_dir() or skill == folder or skill in folder.parents:
            parser.error("use a separate local scratch folder")
    missing = [p for p in ("docx","openpyxl","pypdf","PIL") if not find_spec(p)]
    if missing:
        parser.error("missing optional packages for full regression: " + ", ".join(missing))
    with tempfile.TemporaryDirectory(dir=args.work, prefix="cw-qa-") as temp:
        root = Path(temp)
        for source, dest, pattern in (("scripts","scripts","*.py"),("evals/regression","tests","test_*.py"),
                                       ("evals","evals","*.json")):
            (root/dest).mkdir()
            for p in (skill/source).glob(pattern):
                if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(skill):
                    parser.error("unexpected link in test resources")
                shutil.copyfile(p,root/dest/p.name)
        run = subprocess.run([sys.executable,"-B","-m","unittest","discover","-s","tests","-v"],cwd=root,
                             env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1","PYTHONUTF8":"1"})
        return run.returncode


if __name__=="__main__":
    sys.exit(main())
