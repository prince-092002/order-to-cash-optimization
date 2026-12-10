"""Mutation check: break one thing at a time in a temp copy and confirm the relevant tests fail.
Usage: python tests/mutation_check.py   (never touches the real files; exit code 1 if a mutant survives)"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULE, METRICS, SLA = "tests/test_rule.py", "tests/test_metrics.py", "tests/test_sla_scenarios.py"
Q = 'AND b.order_value'
# (name, file, old, new, test files that should catch it)
MUTANTS = [
    ("threshold <= becomes < (SQL)", "sql/02_model.sql", "b.order_value <= CAST", "b.order_value < CAST", [RULE]),
    ("drop flag condition (SQL)", "sql/02_model.sql", "AND b.entry_flag = 0 ", "", [RULE]),
    ("drop missing-credit check (SQL)", "sql/02_model.sql", "AND b.credit_missing = 0 ", "", [RULE]),
    ("drop duplicate check (SQL)", "sql/02_model.sql", "AND b.is_duplicate = 0 THEN 1", "THEN 1", [RULE]),
    ("threshold <= becomes < (simulator)", "src/simulate.py", '(value <= P("auto_approve_threshold")) & ~flag', '(value < P("auto_approve_threshold")) & ~flag', [RULE]),
    ("drop flag condition (simulator)", "src/simulate.py", '& ~flag & ~g("missing_credit") & ~dup\n            fh', '& ~g("missing_credit") & ~dup\n            fh', [RULE]),
    ("drop missing-credit check (simulator)", "src/simulate.py", '& ~flag & ~g("missing_credit") & ~dup\n            fh', '& ~flag & ~dup\n            fh', [RULE]),
    ("drop duplicate check (simulator)", "src/simulate.py", '& ~g("missing_credit") & ~dup\n            fh', '& ~g("missing_credit")\n            fh', [RULE]),
    ("aging edge 30 shifted to 29", "sql/03_kpis.sql", "days_past_due_asof <= 30", "days_past_due_asof <= 29", [METRICS]),
    ("aging edge 90 shifted to 91", "sql/03_kpis.sql", "days_past_due_asof <= 90", "days_past_due_asof <= 91", [METRICS]),
    ("payment amounts off by 0.05 (reconciliation)", "sql/01_clean.sql", "CAST(amount AS REAL) AS amount, payment_run", "CAST(amount AS REAL) + 0.05 AS amount, payment_run", [METRICS]),
    ("Friday SLA +3 days becomes +1", "sql/02_model.sql", "WHEN '5' THEN '+3 days'", "WHEN '5' THEN '+1 day'", [SLA]),
    ("stage sum broken (terms stage)", "sql/02_model.sql", "julianday(b.due_ts)      - julianday(b.invoice_ts)", "julianday(b.due_ts)      - julianday(b.shipped_ts)", [METRICS]),
    ("duplicate key ignores value", "sql/02_model.sql", "PARTITION BY customer_id, po_number, order_value", "PARTITION BY customer_id, po_number", [RULE]),
]


def main():
    survivors = []
    for name, rel, old, new, tests in MUTANTS:
        with tempfile.TemporaryDirectory() as tmp:
            for d in ("src", "sql", "config", "docs", "process", "outputs", "tests", "data"):
                shutil.copytree(ROOT / d, Path(tmp) / d, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
            f = Path(tmp) / rel
            text = f.read_text(encoding="utf-8")
            assert text.count(old) == 1, f"mutation target not found exactly once: {name}"
            f.write_text(text.replace(old, new), encoding="utf-8")
            r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *tests],
                               cwd=tmp, capture_output=True, text=True)
            caught = r.returncode == 1
            first = next((l for l in r.stdout.splitlines() if l.startswith("FAILED")), "")
            print(f"{'CAUGHT  ' if caught else 'SURVIVED'} {name}  {first[:110]}")
            if not caught:
                survivors.append(name)
    print(f"{len(MUTANTS) - len(survivors)} of {len(MUTANTS)} mutants caught")
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main())
