"""Independent recomputation of four KPIs, checked against the values the project saved.

KPI-06 and KPI-07 are recomputed from the raw CSV files with pandas (no SQL).
KPI-03 and KPI-04 are recomputed from the order-level draws of one simulated seed (no simulator rule code).
Each test fails if the saved value is off by more than rounding.
"""
import csv
import math
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
SEED = 7
SCENARIOS = ["low", "medium", "high"]


def saved_kpi(item):
    with open(ROOT / "outputs" / "kpi_asis.csv", newline="", encoding="utf-8") as f:
        return float(next(r for r in csv.DictReader(f) if r["section"] == "kpi" and r["item"] == item)["value"])


def same(a, b, tol=1e-9):
    return math.isclose(a, b, rel_tol=tol, abs_tol=tol)


@pytest.mark.meta
def test_comparison_rejects_a_wrong_value():
    assert same(0.3142987, 0.3142987) and not same(0.3142987, 0.3143987)


@pytest.mark.meta
def test_kpi06_invoice_error_rate_published():
    inv = pd.read_csv(RAW / "invoices.csv", dtype=str)
    assert inv.invoice_id.is_unique and len(inv) > 0
    assert same((inv.corrected == "Y").sum() / len(inv), saved_kpi("KPI-06"))


@pytest.mark.meta
def test_kpi07_on_time_payment_share_published():
    inv = pd.read_csv(RAW / "invoices.csv", dtype=str)
    pay = pd.read_csv(RAW / "payments.csv", dtype=str)
    m = pay.merge(inv[["invoice_id", "due_ts"]], on="invoice_id", how="inner", validate="many_to_one")
    assert len(m) == len(pay), "a payment points at an unknown invoice"
    paid = pd.to_datetime(m.payment_ts, format="mixed")  # raw file mixes ISO and DD-Mon-YYYY times
    due = pd.to_datetime(m.due_ts, format="mixed")
    assert same(float((paid <= due).mean()), saved_kpi("KPI-07"))


@pytest.mark.meta
@pytest.mark.parametrize("sc", SCENARIOS)
def test_kpi03_kpi04_one_simulated_seed(sc):
    sys.path.insert(0, str(ROOT / "src"))
    import generate as G
    P = G.Params()
    O = G.draw_latents(SEED, P)["orders"]
    caught = O.hidden & (O.hidden_catch_u < P("hidden_catch_at_entry", sc))
    auto = (O.order_value <= P("auto_approve_threshold")) & ~(O.flag_entry | caught) & ~O.missing_credit & ~O.is_dup
    saved = pd.read_csv(ROOT / "outputs" / "scenario_results.csv")
    row = saved[(saved.seed == SEED) & (saved.scenario == sc)].iloc[0]
    assert auto.sum() == row.n_auto
    assert (O.hidden & ~caught)[auto].sum() == row.n_auto_later_exc
    assert same(auto.mean(), row.auto_share, 1e-5)                      # KPI-03, file keeps 6 digits
    assert same((O.hidden & ~caught)[auto].mean(), row.h3_rate, 1e-5)   # KPI-04
