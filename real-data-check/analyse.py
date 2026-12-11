"""Loads data/la_invoices.csv into SQLite, runs analysis.sql and writes outputs/*.csv. Offline, no network."""
import re
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent


class Pct:
    """SQLite aggregate: percentile that ignores NULLs."""
    q = 50

    def __init__(self):
        self.v = []

    def step(self, x):
        if x is not None:
            self.v.append(x)

    def finalize(self):
        return float(np.percentile(self.v, self.q)) if self.v else None


class Median(Pct):
    q = 50


class P90(Pct):
    q = 90


def run(csv=HERE / "data" / "la_invoices.csv", sql=HERE / "analysis.sql", out=HERE / "outputs"):
    db = sqlite3.connect(":memory:")
    db.create_aggregate("median", 1, Median)
    db.create_aggregate("p90", 1, P90)
    pd.read_csv(csv).to_sql("lines", db, index=False)
    setup, *parts = re.split(r"^-- OUTPUT (\w+)\s*$", sql.read_text(encoding="utf-8"), flags=re.M)
    db.executescript(setup)
    out.mkdir(exist_ok=True)
    results = {}
    for name, query in zip(parts[::2], parts[1::2]):
        df = pd.read_sql_query(query, db).round(2)
        df.to_csv(out / f"{name}.csv", index=False)
        results[name] = df
    results["comparison"] = comparison(results["stage_summary"], out)
    return results


def comparison(stage, out):
    """Model (outputs/asis_stage_means.csv) next to the real data. The paid-versus-due row is SIGNED (early = negative), like the model's late stage."""
    m = pd.read_csv(HERE.parent / "outputs" / "asis_stage_means.csv").set_index("stage")["mean_days_30_seeds"]
    r = stage.set_index("stage")
    rows = [("Order to invoice (model: approval + fulfilment + invoicing; real: one-off orders)",
             m[["approval", "fulfilment", "invoicing"]].sum(), "Order (PO date) to invoice received"),
            ("Payment terms", m["terms"], "Invoice received to due date (payment terms)"),
            ("Paid versus due date, signed (early = negative)", m["late"], "Due date to paid (negative = paid early)")]
    df = pd.DataFrame([(n, mv, r.loc[k, "mean_days"], r.loc[k, "median_days"]) for n, mv, k in rows],
                      columns=["stage", "model_mean_days", "real_mean_days", "real_median_days"]).round(2)
    df.to_csv(out / "comparison.csv", index=False)
    return df


if __name__ == "__main__":
    for name, df in run().items():
        print(f"\n== {name}\n{df.to_string(index=False)}")
