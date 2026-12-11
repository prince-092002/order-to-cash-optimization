"""Checks for business_case.py. Expected numbers are worked by hand from the fixed inputs below."""
import csv
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import business_case as B  # noqa: E402

# Fixed inputs: staff 40, analyst 100, realization 0.5, build 10 h, training 5 h, support 10 h, 2 users at 10, 1 unattended at 100.
I = dict(staff_cost_per_hour=40, analyst_cost_per_hour=100, benefit_realization_rate=0.5, build_hours=10, staff_training_hours=5,
         support_hours_per_year=10, user_licences=2, licence_price_per_user_month=10, unattended_licences=1,
         unattended_price_per_month=100)
# Hand work: licences 12 x (2x10 + 100) = 1,440; maintenance 10x100 + 1,440 = 2,440; implementation 10x100 + 5x40 = 1,200.
SIM = dict(hours=300, financing=200, cash=5000, days=0.5, touch_asis=1000)
# 300 h x 40 x 0.5 = 6,000 capacity; net 6,000 + 200 - 2,440 = 3,760.


@pytest.fixture(scope="module")
def sims():
    return B.simulate_all()


@pytest.fixture(scope="module")
def tables(sims):
    return B.build_tables(B.load_assumptions(), sims)


@pytest.mark.meta
def test_hand_worked_metrics():
    m = B.metrics(I, SIM)
    assert m["capacity_benefit"] == 6000 and m["maintenance"] == 2440 and m["implementation"] == 1200
    assert m["net_benefit"] == 3760
    assert m["roi_pct"] == pytest.approx(213.3333, abs=1e-3)       # (3,760 - 1,200) / 1,200
    assert m["payback_months"] == pytest.approx(3.829787, abs=1e-5)  # 1,200 / 3,760 x 12
    assert m["three_year"] == 10080                                 # 3 x 3,760 - 1,200
    assert m["flags"] == []


@pytest.mark.meta
@pytest.mark.parametrize("hours", [112, 100])  # 112 h: net exactly 0; 100 h: net -240
def test_net_benefit_zero_or_negative_not_recoverable(hours):
    m = B.metrics(I, {**SIM, "hours": hours})
    assert m["net_benefit"] in (0, -240)
    assert m["payback_months"] == "not recoverable"


@pytest.mark.meta
def test_zero_implementation_cost_roi_undefined_and_flagged():
    m = B.metrics({**I, "build_hours": 0, "staff_training_hours": 0}, SIM)
    assert m["implementation"] == 0 and m["roi_pct"] == "undefined"
    assert m["flags"] and m["payback_months"] == 0 and m["three_year"] == 11280


@pytest.mark.meta
def test_negative_or_missing_inputs_raise():
    with pytest.raises(ValueError, match="negative input: build_hours"):
        B.metrics({**I, "build_hours": -1}, SIM)
    with pytest.raises(ValueError, match="missing input: support_hours_per_year"):
        B.metrics({**I, "support_hours_per_year": None}, SIM)
    with pytest.raises(ValueError, match="missing input: staff_cost_per_hour"):
        B.metrics({k: v for k, v in I.items() if k != "staff_cost_per_hour"}, SIM)
    with pytest.raises(ValueError, match="between|share"):
        B.metrics({**I, "benefit_realization_rate": 1.5}, SIM)
    with pytest.raises(ValueError, match="missing simulation result: hours"):
        B.metrics(I, {**SIM, "hours": float("nan")})


@pytest.mark.meta
def test_one_time_cash_never_in_net_benefit_roi_or_three_year():
    a, b = B.metrics(I, SIM), B.metrics(I, {**SIM, "cash": 1_000_000})
    assert a == b                      # cash has no effect at all
    assert a["net_benefit"] == 3760    # 3,760 + 5,000 = 8,760 would mean cash was added
    assert a["three_year"] == 10080


@pytest.mark.meta
def test_break_even_hand_worked():
    got = {(t, v): (n, s) for t, v, _, n, s in B.break_even(I, SIM)}
    assert got[("net benefit = 0", "hours released per year")][0] == pytest.approx(112)
    assert got[("net benefit = 0", "benefit realization rate")][0] == pytest.approx(0.186667, abs=1e-5)  # 2,240 / (300 x 40)
    assert got[("net benefit = 0", "support hours per year")][0] == pytest.approx(47.6)
    assert got[("payback in 12 months", "hours released per year")][0] == pytest.approx(172)  # net must reach 1,200
    assert got[("payback in 12 months", "support hours per year")][0] == pytest.approx(35.6)
    assert got[("three-year total = 0", "hours released per year")][0] == pytest.approx(132)  # net must reach 400: (400+2,440-200)/20
    assert got[("net benefit = 0", "hours released per year")][1] == "met at base"
    for n, _ in got.values():
        assert n == n  # no NaN


@pytest.mark.meta
def test_break_even_not_reachable_cases():
    got = {(t, v): s for t, v, _, n, s in B.break_even(I, {**SIM, "hours": 50, "touch_asis": 100})}
    assert got[("net benefit = 0", "benefit realization rate")] == "not reachable (above 100%)"  # 2,240 / 2,000 = 1.12
    assert got[("net benefit = 0", "support hours per year")].startswith("not reachable")        # (1,000+200-1,440)/100 < 0
    assert got[("net benefit = 0", "hours released per year")].startswith("not reachable")       # needs 112 of 100 hours


@pytest.mark.meta
def test_assumptions_have_three_scenarios_and_valid_labels():
    A = B.load_assumptions()
    with open(HERE / "assumptions.csv", newline="", encoding="utf-8") as f:
        assert {"conservative", "base", "optimistic"} <= set(csv.DictReader(f).fieldnames)
    assert {r["label"] for r in A.values()} <= B.LABELS
    for sc in B.SCEN:
        B.check(B.scenario_inputs(A, sc))  # every required input present, non-negative


@pytest.mark.meta
def test_39_minutes_reproduces_money_case_medium_row(sims):
    s = sims[39]  # medium row of outputs/money_case.csv
    assert s["days"] == pytest.approx(0.841257, abs=1e-6)
    assert s["cash"] == pytest.approx(14952.3, abs=0.05)
    assert s["financing"] == pytest.approx(1046.66, abs=0.005)
    assert s["hours"] == pytest.approx(1136.6, abs=0.05)


@pytest.mark.meta
def test_outputs_labels_and_cash_on_its_own_line(tables):
    scen = {r[0]: r for r in tables[0][1:]}
    assert {r[2] for r in tables[0][1:]} <= B.LABELS
    for sc in (3, 4, 5):
        net, cap, fin, mt = (float(scen[k][sc]) for k in ("annual_net_benefit", "capacity_benefit", "annual_financing_saving", "annual_maintenance"))
        assert net == pytest.approx(cap + fin - mt, abs=0.011)
        assert float(scen["one_time_cash_freed_working_capital_not_profit"][sc]) not in (net, net + fin)
    assert len(tables[1]) > 12 and len(tables[2]) == 10


@pytest.mark.meta
def test_deterministic_and_lf(tables, sims, tmp_path):
    for d in ("a", "b"):
        B.write(B.build_tables(B.load_assumptions(), sims), tmp_path / d)
    for n in ("scenarios", "sensitivity", "break_even"):
        x, y = (tmp_path / d / f"{n}.csv" for d in "ab")
        assert x.read_bytes() == y.read_bytes() and b"\r" not in x.read_bytes()
    assert B.run_simulation(10) == sims[10]  # a fresh simulation gives the same numbers
