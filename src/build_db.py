"""Load data/raw CSVs verbatim into SQLite (data/o2c.db) and run sql/01..03. Python only runs the SQL.
Callers: run_all.py. Export: outputs/kpi_asis.csv from the SQL table kpi_export."""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ["customers", "orders", "approvals", "shipments", "invoices", "payments", "exceptions", "event_log"]


def build(db=ROOT / "data" / "o2c.db"):
    par = pd.read_csv(ROOT / "config" / "parameters.csv", dtype=str, keep_default_na=False)
    p = {(r.name, r.scenario): r.value for r in par.itertuples()}
    # SQL hardcodes two structural values; fail loudly if the parameters ever change
    assert p[("sla_working_days", "all")] == "1" and p[("aging_bucket_edges", "all")] == "0;30;60;90"
    db.unlink(missing_ok=True)
    con = sqlite3.connect(db)
    par[["name", "scenario", "value"]].to_sql("param", con, index=False)
    for t in TABLES:
        pd.read_csv(ROOT / "data" / "raw" / f"{t}.csv", dtype=str, keep_default_na=False).to_sql(f"raw_{t}", con, index=False)
    for f in sorted((ROOT / "sql").glob("0*.sql")):
        con.executescript(f.read_text(encoding="utf-8"))
    out = ROOT / "outputs"
    out.mkdir(exist_ok=True)
    k = pd.read_sql("SELECT * FROM kpi_export", con)
    k["basis"] = "seed 1 (published dataset)"
    k.to_csv(out / "kpi_asis.csv", index=False)
    return con


if __name__ == "__main__":
    c = build()
    print(pd.read_sql("SELECT * FROM kpi_export", c).to_string())
