"""The figures typed on the front page must match the saved results."""
import csv
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")
pytestmark = pytest.mark.meta


def shown(text):
    assert text in README, f"front page does not say: {text}"


def test_model_figures():
    r = pd.read_csv(ROOT / "outputs" / "scenario_results.csv")
    m = r[r.scenario == "medium"]
    shown(f"{m.h1_days_saved.mean():.2f} days sooner")
    shown(f"{m.h3_rate.mean():.1%} of the orders it approve")


def test_real_record_figures():
    c = pd.read_csv(ROOT / "real-data-check" / "outputs" / "comparison.csv").set_index("stage")
    for (_, v), label in zip(c.iterrows(), ["From order to invoice", "From invoice to due date", "Paid after the due date"]):
        shown(f"| {label} | {v.model_mean_days:.1f} | {v.real_mean_days:.1f} |")


def test_business_case_figures():
    with open(ROOT / "financial-analysis" / "outputs" / "scenarios.csv", newline="", encoding="utf-8") as f:
        s = {r["metric"]: r for r in csv.DictReader(f)}
    shown(f"about {round(float(s['implementation_cost']['base']), -3):,.0f} dollars to build")
    shown(f"{round(float(s['annual_net_benefit']['base']), -2):,.0f} dollars a year")
    shown(f"{float(s['payback_months']['base']) / 12:.0f} years to pay back")
    assert round(float(s["payback_months"]["optimistic"])) == 5 and "five months" in README
    assert s["payback_months"]["conservative"] == "not recoverable" and "never" in README


def test_small_order_share_in_the_model():
    """About 29% of order value, mean of the 30 simulated years (defect F04)."""
    import sys
    sys.path.insert(0, str(ROOT / "src"))
    import generate as G
    P = G.Params()
    shares = []
    for seed in range(1, 31):
        O = G.draw_latents(seed, P)["orders"]
        shares.append(O.order_value[O.order_value <= 2500].sum() / O.order_value.sum())
    share = sum(shares) / len(shares)
    shown(f"about {share:.0%}")
