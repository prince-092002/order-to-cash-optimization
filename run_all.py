"""One command: generate data (seed 1), build the SQLite model, run SQL, simulate 30 seeds, write outputs and charts,
print the headline table. Deterministic. Usage: python run_all.py"""
import contextlib
import io
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
import build_db, charts, generate, simulate  # noqa: E402

t0 = time.time()
with contextlib.redirect_stdout(io.StringIO()):
    generate.main()                      # writes data/raw for the published seed; asserts inside
con = build_db.build()
P = generate.Params()
R, H, B, M = simulate.run(P)

# cross-check: SQL stage means (cleaned raw, seed 1) vs simulator AS-IS seed 1
sql = pd.read_sql("SELECT stage, mean_days FROM kpi_stage ORDER BY ord", con).mean_days.tolist()
kp = pd.read_sql("SELECT kpi, value FROM kpi_summary", con).set_index("kpi").value
a = R[(R.scenario == "asis") & (R.seed == P("published_seed"))].iloc[0]
sim = [a.asis_approval, a.asis_fulfilment, a.asis_invoicing, a.asis_terms, a.asis_late]
cc = pd.DataFrame({"SQL": sql + [kp["KPI-01"], kp["KPI-05"], kp["KPI-06"], kp["KPI-07"]],
                   "simulator": sim + [a.asis_o2c, a.asis_kpi05, a.asis_kpi06, a.asis_kpi07]},
                  index=["approval", "fulfilment", "invoicing", "terms", "late (signed)", "KPI-01 O2C", "KPI-05", "KPI-06", "KPI-07"])
cc["diff"] = cc.SQL - cc.simulator
assert cc["diff"].abs().max() < 1e-4, "SQL and simulator disagree"
charts.main()

print("\n=== Pre-registered verdict (medium scenario; 30 seeds) ===")
v = H.copy()
v["range across 30 seeds"] = [f"{x:.3f} to {y:.3f}" if pd.notna(x) else "" for x, y in zip(v["range_min_across_30_seeds"], v["range_max_across_30_seeds"])]
v = v.rename(columns={"mean_30_seeds": "30-seed mean"})
print(v[["hypothesis", "scenario", "metric", "threshold", "30-seed mean", "range across 30 seeds", "verdict"]].round(3).to_string(index=False))
print("\nRecommendation:", H[H.hypothesis == "RECOMMENDATION"].verdict.iloc[0])
print("Wording: the verdict follows from our assumptions; it is not evidence about a real company.")
m = R[R.scenario == "medium"].mean(numeric_only=True)
print("\nH1 decomposition (medium, days): saved in approval %.2f | fulfilment %.2f | invoicing %.2f | late payment %.2f | reaches cash %.2f"
      % (m.save_approval, m.save_fulfilment, m.save_invoicing, m.save_late, m.h1_days_saved))
print("H3 beside AS-IS (medium): TO-BE auto-approved later-exception rate %.2f%% | same orders in AS-IS %.2f%% (identical by construction) | all rule-eligible AS-IS orders %.2f%% (beside it)"
      % (100 * m.h3_rate, 100 * m.h3_asis_same_orders, 100 * m.asis_rule_eligible_rate))
print("\nExploratory break-even (does not change the verdict):")
print(B[["parameter", "h1_at_min", "h1_at_max", "h1_status", "h3_status"]].to_string(index=False))
print(B[["parameter", "asis_approval_days_at_h1_crossing", "review_time_increase_pct_at_h1_crossing"]].dropna().to_string(index=False))
print("\nCross-check seed 1 (SQL KPIs are seed 1), SQL vs simulator:\n", cc.round(6).to_string())
print("\nRuntime %.0f s" % (time.time() - t0))
