"""Export the star-schema tables from data/o2c.db (read-only) to powerbi/data/*.csv for Power BI Desktop.
Also exports outputs/scenario_results.csv as scenario_results.csv (core columns checked defensively).
Run: python powerbi/export_tables.py. Used by: powerbi/power_query.m, powerbi/verify_export.py."""
import sqlite3
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent / "data"
TABLES = ["dim_customer", "dim_date", "fact_order", "fact_invoice", "fact_payment"]
# columns power_query.m and measures.dax rely on; the rest of the scenario file is ignored
SCENARIO_COLS = ["seed", "scenario", "n_pop", "o2c_asis", "o2c_tobe", "h1_days_saved", "auto_share", "h3_rate",
                 "n_auto", "n_auto_later_exc", "tobe_kpi05", "asis_approval", "asis_fulfilment", "asis_invoicing",
                 "asis_late"]
SCENARIO_CORE = ["seed", "scenario", "h1_days_saved", "h3_rate"]


def main():
    OUT.mkdir(exist_ok=True)
    con = sqlite3.connect(f"file:{ROOT / 'data' / 'o2c.db'}?mode=ro", uri=True)
    for t in TABLES:
        sql = f"SELECT * FROM {t}"
        if t == "fact_order":  # KPI-03 numerator lives in clean_approvals, not in fact_order
            sql = ("SELECT f.*, CASE WHEN EXISTS (SELECT 1 FROM clean_approvals a WHERE a.order_id = f.order_id "
                   "AND a.approver LIKE 'Auto%') THEN 1 ELSE 0 END AS auto_approved FROM fact_order f")
        df = pd.read_sql(sql, con)
        df.to_csv(OUT / f"{t}.csv", index=False)
        print(f"{t}: {len(df)} rows, {len(df.columns)} columns")
    src = ROOT / "outputs" / "scenario_results.csv"
    if not src.exists():
        print("scenario_results: outputs/scenario_results.csv not found, skipped")
        return 1
    s = pd.read_csv(src)
    missing = [c for c in SCENARIO_CORE if c not in s.columns]
    if missing:
        print(f"scenario_results: core columns missing {missing}, skipped")
        return 1
    print("scenario_results: optional columns missing:", [c for c in SCENARIO_COLS if c not in s.columns] or "none")
    s = s[[c for c in SCENARIO_COLS if c in s.columns]]
    s.to_csv(OUT / "scenario_results.csv", index=False)
    print(f"scenario_results: {len(s)} rows, scenarios {sorted(s.scenario.unique())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
