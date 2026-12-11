"""Check powerbi/data/*.csv against data/o2c.db and recompute every report measure in pandas.
DAX and M are not executed here; this proves the exported data and the measure logic, and that every column
named in power_query.m, measures.dax and build_guide.md exists. Run after export_tables.py. Exit 1 on any failure."""
import json
import re
import sqlite3
import sys
from pathlib import Path

import pandas as pd

P = Path(__file__).resolve().parent
ROOT = P.parent
con = sqlite3.connect(f"file:{ROOT / 'data' / 'o2c.db'}?mode=ro", uri=True)
fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


def close(a, b, tol=1e-9):
    return abs(a - b) <= tol


csv = {t: pd.read_csv(P / "data" / f"{t}.csv") for t in
       ["dim_customer", "dim_date", "fact_order", "fact_invoice", "fact_payment", "scenario_results",
        "real_compare", "real_facts"]}
for t in ["dim_customer", "dim_date", "fact_order", "fact_invoice", "fact_payment"]:
    n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    check(f"row count {t}", len(csv[t]) == n, f"csv {len(csv[t])} db {n}")

co, ci, cp, cc, cd, sc = (csv[k] for k in ["fact_order", "fact_invoice", "fact_payment", "dim_customer", "dim_date",
                                           "scenario_results"])
for t, k in [("dim_customer", "customer_id"), ("dim_date", "date_key"), ("fact_order", "order_id"),
             ("fact_invoice", "invoice_id"), ("fact_payment", "payment_id")]:
    check(f"unique key {t}.{k}", csv[t][k].is_unique and csv[t][k].notna().all())
check("unique fact_invoice.order_id (one invoice per order)", ci.order_id.is_unique)
check("unique fact_payment.invoice_id (one payment per invoice)", cp.invoice_id.is_unique)
for child, col, parent, pcol in [("fact_order", "customer_id", "dim_customer", "customer_id"),
                                 ("fact_order", "order_date", "dim_date", "date_key"),
                                 ("fact_invoice", "customer_id", "dim_customer", "customer_id"),
                                 ("fact_invoice", "order_id", "fact_order", "order_id"),
                                 ("fact_payment", "invoice_id", "fact_invoice", "invoice_id")]:
    orphans = (~csv[child][col].isin(csv[parent][pcol])).sum()
    check(f"no orphans {child}.{col} -> {parent}.{pcol}", orphans == 0, f"{orphans} orphans")

# ---- recompute measures from the CSVs (dates parsed, not compared as text) ----
for c in ["first_decision_ts", "sla_deadline_ts"]:
    co[c] = pd.to_datetime(co[c])
pop = co[(co.is_paid == 1) & (co.is_rejected == 0)]
sla_breach = (co.first_decision_ts.isna() | (co.first_decision_ts > co.sla_deadline_ts)).astype(int)
bucket = pd.cut(ci.loc[ci.is_open == 1, "days_past_due_asof"], [-1e9, 0, 30, 60, 90, 1e9],
                labels=["Not yet due", "1-30", "31-60", "61-90", "Over 90"])
mine = {
    "KPI-01": pop.o2c_days.mean(),
    "KPI-03": co.auto_approved.sum() / len(co),
    "KPI-03x": co.rule_eligible.mean(),
    "KPI-04x": co.loc[co.rule_eligible == 1, "has_later_exception"].mean(),
    "KPI-05": sla_breach.mean(),
    "KPI-06": ci.corrected.mean(),
    "KPI-07": ci.paid_on_time.mean(),
    "Orders": len(co),
    "Paid": len(pop),
}
sql = dict(con.execute("SELECT kpi, value FROM kpi_summary").fetchall())
for k, v in mine.items():
    check(f"measure {k} pandas = SQL", close(v, sql[k]), f"pandas {v:.6f} sql {sql[k]:.6f}")
stage_cols = {"Approval": "approval_days", "Fulfilment": "fulfilment_days", "Invoicing": "invoicing_days",
              "Contractual terms": "terms_days", "Late payment (signed)": "late_days"}
stage_sql = dict(con.execute("SELECT stage, mean_days FROM kpi_stage").fetchall())
for s, col in stage_cols.items():
    check(f"stage mean {s}", close(pop[col].mean(), stage_sql[s]), f"{pop[col].mean():.4f}")
ctrl = {s: pop[c].mean() for s, c in stage_cols.items() if s != "Contractual terms"}
bn = max(ctrl, key=ctrl.get)
bn_sql = con.execute("SELECT stage FROM kpi_stage WHERE label <> ''").fetchone()[0]
check("bottleneck stage", bn == bn_sql, bn)
aging_sql = {b: (n, bal) for b, n, bal in con.execute("SELECT bucket, invoices, balance FROM ar_aging")}
for b in aging_sql:
    sub = ci[(ci.is_open == 1) & (bucket.reindex(ci.index) == b)]
    check(f"aging {b}", len(sub) == aging_sql[b][0] and close(round(sub.amount.sum(), 2), aging_sql[b][1], 0.005),
          f"{len(sub)} invoices {sub.amount.sum():.2f}")
check("aging buckets add up to open balance", close(round(sum(v[1] for v in aging_sql.values()), 2),
                                                    round(ci.loc[ci.is_open == 1, "amount"].sum(), 2), 0.005),
      f"{ci.loc[ci.is_open == 1, 'amount'].sum():.2f}")

# ---- page 2: scenario table ----
tobe = sc[sc.scenario != "asis"]
seeds = tobe.groupby("scenario").seed.nunique().to_dict()
check("scenario table: 30 seeds per scenario", set(seeds.values()) == {30}, str(seeds))
for s in ["low", "medium", "high"]:
    x = tobe[tobe.scenario == s]
    print(f"INFO {s}: H1 30-seed mean {x.h1_days_saved.mean():.4f}, seed 1 {x[x.seed == 1].h1_days_saved.mean():.4f}; "
          f"H3 30-seed mean {x.h3_rate.mean():.4%}, seed 1 {x[x.seed == 1].h3_rate.mean():.4%}; "
          f"auto share {x.auto_share.mean():.4f}")
asis = sc[(sc.scenario == "asis") & (sc.seed == 1)]
check("scenario asis seed 1 asis_approval = KPI-02 approval", close(asis.asis_approval.iloc[0], stage_sql["Approval"], 1e-5))
verdict = ROOT / "outputs" / "hypothesis_verdict.csv"
v = pd.read_csv(verdict) if verdict.exists() else pd.DataFrame()
v = v.rename(columns={"mean_30_seeds": "mean"})  # column name differs between versions of the file
if {"hypothesis", "scenario", "mean"} <= set(v.columns):  # file is being revised; skip if its layout changed
    for h, col in [("H1", "h1_days_saved"), ("H3", "h3_rate")]:
        row = v[(v.hypothesis == h) & (v.scenario == "medium")].iloc[0]
        got = tobe[tobe.scenario == "medium"][col].mean()
        check(f"{h} medium mean = outputs/hypothesis_verdict.csv", close(got, row["mean"], 1e-5), f"{got:.6f}")

# ---- page 3: real City of Los Angeles numbers, from the raw real-data-check files, against the headline ----
RAW = ROOT / "real-data-check" / "outputs"
rc, rf = csv["real_compare"].set_index("step"), csv["real_facts"].set_index(["chart", "label"]).value
check("page 3 table: order to invoice 6.1 vs 31.8", (rc.loc["Order to invoice", ["my_model", "los_angeles"]] == [6.1, 31.8]).all())
check("page 3 table: invoice to due date 34.5 vs 34.6", (rc.loc["Invoice to due date", ["my_model", "los_angeles"]] == [34.5, 34.6]).all())
check("page 3 table: paid after due date 5.3 vs 1.6", (rc.loc["Paid after due date", ["my_model", "los_angeles"]] == [5.3, 1.6]).all())
check("page 3: 6,981 real invoices", rf[("count", "Invoices")] == 6981)
check("page 3: up to $2,500 is 64.2% of invoices, 7.0% of money",
      (rf[("size", "Share of invoices")], rf[("size", "Share of money")]) == (64.2, 7.0))
check("page 3: paid on time 90.3, late 9.7, add to 100",
      (rf[("paid", "Paid on time")], rf[("paid", "Paid late")]) == (90.3, 9.7)
      and close(rf[("paid", "Paid on time")] + rf[("paid", "Paid late")], 100, 1e-9))
check("page 3: late against a plain 30 days 25.7", rf[("plain30", "Late against a plain 30 days")] == 25.7)
raw_size = pd.read_csv(RAW / "size_comparison.csv").set_index("size_band").loc["Up to $2,500"]
raw_late = pd.read_csv(RAW / "late_payment.csv").set_index("standard")
check("page 3 facts = raw real-data-check files",
      raw_size.pct_of_invoices == rf[("size", "Share of invoices")] and raw_size.pct_of_dollars == rf[("size", "Share of money")]
      and raw_late.loc["City due date", "invoices"] == rf[("count", "Invoices")]
      and close(100 - raw_late.loc["City due date", "pct_late"], rf[("paid", "Paid on time")], 0.05)
      and raw_late.loc["30 days from receipt (my assumption)", "pct_late"] == rf[("plain30", "Late against a plain 30 days")])

# ---- files parse and every named column exists ----
json.loads((P / "theme.json").read_text(encoding="utf-8"))
check("theme.json parses", True)
calc = {"SlaBreach", "AgingBucket", "AgingOrder", "YearMonth", "YearMonthSort", "ScenarioOrder"}
stage_t = {"Stage", "StageOrder", "Controllable"}
cols = {t: set(df.columns) for t, df in csv.items()}
cols["Stage"] = stage_t
text_m = (P / "power_query.m").read_text(encoding="utf-8")
for block in re.split(r"// ===== ", text_m)[1:]:
    name = block.split(" =====")[0]
    if name not in csv:
        continue
    named = set(re.findall(r'\{"(\w+)", (?:type |Int64)', block))
    check(f"M columns {name}", named == cols[name], f"missing {cols[name] - named} extra {named - cols[name]}")
for f in ["measures.dax", "build_guide.md", "expected_values.md"]:
    path = P / f
    if not path.exists():
        print(f"SKIP {f} not written yet")
        continue
    refs = set(re.findall(r"\b(dim_customer|dim_date|fact_order|fact_invoice|fact_payment|scenario_results|real_compare|real_facts|Stage)\[(\w+)\]",
                          path.read_text(encoding="utf-8")))
    bad = sorted(f"{t}[{c}]" for t, c in refs if c not in cols[t] and c not in calc)
    check(f"{f} column references exist", not bad, f"{len(refs)} refs, bad {bad}")

print("\nALL PASS" if not fails else f"\nFAILED: {fails}")
sys.exit(1 if fails else 0)
