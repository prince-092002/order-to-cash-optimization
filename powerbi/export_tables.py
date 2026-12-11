"""Export the star-schema tables from data/o2c.db (read-only) to powerbi/data/*.csv for Power BI Desktop.
Also exports outputs/scenario_results.csv as scenario_results.csv (core columns checked defensively), and two small
page 3 tables (real_compare.csv, real_facts.csv) built from real-data-check/outputs.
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


def export_real():
    """Page 3 tables from the real City of Los Angeles check; nothing typed in except labels."""
    src = ROOT / "real-data-check" / "outputs"
    cmp_ = pd.read_csv(src / "comparison.csv")
    steps = ["Order to invoice", "Invoice to due date", "Paid after due date"]
    assert len(cmp_) == 3 and [s.split(" ")[0] for s in cmp_.stage] == ["Order", "Payment", "Paid"], cmp_.stage.tolist()
    pd.DataFrame({"step": steps, "step_order": [1, 2, 3], "my_model": cmp_.model_mean_days.round(1),
                  "los_angeles": cmp_.real_mean_days.round(1)}).to_csv(OUT / "real_compare.csv", index=False)
    size = pd.read_csv(src / "size_comparison.csv").set_index("size_band").loc["Up to $2,500"]
    late = pd.read_csv(src / "late_payment.csv").set_index("standard")
    city, plain = late.loc["City due date"], late.loc["30 days from receipt (my assumption)"]
    rows = [("count", "Invoices", city.invoices, 1),
            ("size", "Share of invoices", size.pct_of_invoices, 1), ("size", "Share of money", size.pct_of_dollars, 2),
            ("paid", "Paid on time", round(100 - city.pct_late, 1), 1), ("paid", "Paid late", city.pct_late, 2),
            ("plain30", "Late against a plain 30 days", plain.pct_late, 1)]
    pd.DataFrame(rows, columns=["chart", "label", "value", "label_order"]).to_csv(OUT / "real_facts.csv", index=False)
    print(f"real_compare: 3 rows, real_facts: {len(rows)} rows")


def main():
    OUT.mkdir(exist_ok=True)
    export_real()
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
