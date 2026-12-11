"""Compare rebuilt CSV files with the ones saved in git. Numbers may differ in the last digits between computers."""
import csv
import io
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = ["outputs", "data/raw", "duplicate-control/outputs", "financial-analysis/outputs"]


def same(a, b):
    try:
        return math.isclose(float(a), float(b), rel_tol=1e-6, abs_tol=1e-6)
    except ValueError:
        return a == b


def rows(text):
    return list(csv.reader(io.StringIO(text, newline="")))


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8")


files = [f for f in git("ls-files", "--", *FOLDERS).split("\n") if f.endswith(".csv")]
assert files, "no saved results found"
bad = []
for f in files:
    old, new = rows(git("show", f"HEAD:{f}")), rows((ROOT / f).read_text(encoding="utf-8"))
    if len(old) != len(new) or any(len(a) != len(b) or not all(map(same, a, b)) for a, b in zip(old, new)):
        bad.append(f)
for f in bad:
    print("DIFFERENT:", f)
print(f"{len(files) - len(bad)} of {len(files)} files match")
sys.exit(1 if bad else 0)
