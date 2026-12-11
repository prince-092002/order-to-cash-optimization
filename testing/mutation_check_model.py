"""Extra seeded faults, applied to a temporary copy only. The project itself is never written to.

Each fault is one small edit. The existing tests (and test_kpis.py for the KPI faults) are run on the
copy. A fault is CAUGHT if at least one test fails, and SURVIVED if every test still passes. A survivor
means no test checks that behaviour, so it is a finding, not a pass.

Usage: python testing/mutation_check_model.py     (about 3 to 6 minutes; exit code 1 if a fault survived)
"""
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COPY = ("src", "sql", "config", "docs", "process", "outputs", "tests", "data", "duplicate-control", "financial-analysis", "testing")
MAIN = ["tests", "financial-analysis/test_business_case.py", "duplicate-control/test_hold.py"]
KPI = ["testing/test_kpis.py", "testing/test_pass_marks.py"]
SIM, HOLD, BC, SQLM = "src/simulate.py", "duplicate-control/hold.py", "financial-analysis/business_case.py", "sql/02_model.sql"
REBUILD = [sys.executable, "src/build_db.py"]  # regenerates data/o2c.db and outputs/kpi_asis.csv from the (edited) SQL

# (name, file, old text, new text, tests to run, command to run first or None)
FAULTS = [
    ("queue order: first-in-first-out becomes last-in-first-out", SIM, 'idx[np.argsort(arr[idx], kind="stable")]', 'idx[np.argsort(-arr[idx], kind="stable")]', MAIN, None),
    ("queue: server never sits idle (max with arrival time removed)", SIM, "free = max(free, arr[i]) + svc[i]", "free = free + svc[i]", MAIN, None),
    ("SLA rescue switched off", SIM, '(g("sla_adhere_u") < P("sla_adherence", sc))', '(g("sla_adhere_u") < 0)', MAIN, None),
    ("SLA rescue: breach test > becomes >=", SIM, "resc = man & (dec_t > dl)", "resc = man & (dec_t >= dl)", KPI, None),
    ("days saved: population ignores TO-BE paid", SIM, ' & (b["paid"] < s.end)  # paid in both', "  # paid in both", MAIN, None),
    ("days saved: sign reversed", SIM, 'saved = sa["o2c"] - sb["o2c"]', 'saved = sb["o2c"] - sa["o2c"]', MAIN, None),
    ("H3 rate: share taken over all orders, not only auto-approved ones", SIM, 'h3_rate=b["hid_eff"][au].mean() if au.any() else np.nan', 'h3_rate=b["hid_eff"].mean() if au.any() else np.nan', MAIN, None),
    ("H3 limit loosened from 1% to 3%", SIM, "H1_MIN_DAYS, H3_MAX_RATE = 2.0, 0.01", "H1_MIN_DAYS, H3_MAX_RATE = 2.0, 0.03", KPI, None),
    ("cash freed: daily order value uses one extra day", SIM, "daily = rev / s.ndays", "daily = rev / (s.ndays + 1)", MAIN, None),
    ("financing saving: rate halved", SIM, 'saved * daily * P("financing_rate_annual")', 'saved * daily * P("financing_rate_annual") / 2', MAIN, None),
    ("touch hours: flagged-order review time dropped", SIM, 'touch_h = svc[man].sum() + flag.sum() * P("touch_minutes_flag_review") / 60 + ', "touch_h = svc[man].sum() + ", MAIN, None),
    ("duplicate hold gate: Pending review released without a manual approval", HOLD, "(status == PENDING and oid in {norm_id(a) for a in manual_approvals or ()})", "(status == PENDING)", MAIN, None),
    ("duplicate hold gate: held duplicate released once approved", HOLD, "(status == PENDING and oid in", "(status in (PENDING, HELD) and oid in", MAIN, None),
    ("business case: three-year total forgets the build cost", BC, "three_year=3 * net - impl", "three_year=3 * net", MAIN, None),
    ("business case: licences counted for one month, not twelve", BC, "return 12 * (i[", "return 1 * (i[", MAIN, None),
    ("business case: three-year break-even target uses impl / 2", BC, '"three-year total = 0": impl / 3', '"three-year total = 0": impl / 2', MAIN, None),
    ("KPI-07 SQL: one day of grace on the due date", SQLM, "WHEN p.payment_ts <= i.due_ts THEN 1", "WHEN p.payment_ts <= datetime(i.due_ts, '+1 day') THEN 1", KPI, REBUILD),
    ("KPI-06 SQL: corrected flag read from the wrong letter", SQLM, "CASE WHEN i.corrected = 'Y' THEN 1 ELSE 0 END AS corrected,", "CASE WHEN i.corrected = 'N' THEN 1 ELSE 0 END AS corrected,", KPI, REBUILD),
    ("saved KPI-07 value edited by hand (outputs/kpi_asis.csv)", "outputs/kpi_asis.csv", "kpi,KPI-07,On-time payment share (paid on or before due / paid),0.3142987665600731", "kpi,KPI-07,On-time payment share (paid on or before due / paid),0.3242987665600731", KPI, None),
    ("saved KPI-06 value edited by hand (outputs/kpi_asis.csv)", "outputs/kpi_asis.csv", "0.031739488870568835", "0.041739488870568835", KPI, None),
    ("saved KPI-03/04 row edited by hand (seed 7, medium)", "outputs/scenario_results.csv", None, None, KPI, None),
]


def edit_scenario_row(path):
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    head = lines[0].split(",")
    i = next(k for k, l in enumerate(lines) if l.startswith("7,medium,"))
    cells = lines[i].split(",")
    col = head.index("h3_rate")
    cells[col] = str(float(cells[col]) * 1.5)
    lines[i] = ",".join(cells)
    path.write_text("".join(lines), encoding="utf-8")


def make_copy(dst):
    for d in COPY:
        shutil.copytree(ROOT / d, Path(dst) / d, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))


def pytest_run(cwd, tests):
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *tests], cwd=cwd, capture_output=True, text=True)
    first = next((l for l in r.stdout.splitlines() if l.startswith(("FAILED", "ERROR"))), "")
    return r.returncode, first, r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""


def one(fault):
    name, rel, old, new, tests, pre = fault
    with tempfile.TemporaryDirectory() as tmp:
        make_copy(tmp)
        f = Path(tmp) / rel
        if old is None:
            edit_scenario_row(f)
        else:
            text = f.read_text(encoding="utf-8")
            assert text.count(old) == 1, f"fault target not found exactly once: {name}"
            f.write_text(text.replace(old, new), encoding="utf-8")
        if pre:
            b = subprocess.run(pre, cwd=tmp, capture_output=True, text=True)
            assert b.returncode == 0, f"rebuild failed for {name}: {b.stderr[-300:]}"
        rc, first, last = pytest_run(tmp, tests)
        status = "CAUGHT" if rc == 1 else "SURVIVED" if rc == 0 else f"ERROR(rc={rc})"
        return name, tests, status, first[:120]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        make_copy(tmp)
        rc, _, last = pytest_run(tmp, MAIN + KPI)
    print(f"clean copy, all test sets: {last}")
    if rc != 0:
        print("The unmodified copy does not pass, so the results below would mean nothing.")
        return 2
    with ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(one, FAULTS))
    for name, tests, status, first in results:
        print(f"{status:9} [{'new tests' if tests == KPI else 'existing tests'}] {name}  {first}")
    survived = [r for r in results if r[2] != "CAUGHT"]
    print(f"{len(results) - len(survived)} of {len(results)} faults caught, {len(survived)} survived or errored")
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main())
