"""US-08, US-10, US-11: SLA clock, scenarios, determinism, money case, plus design-document inspection."""
import hashlib
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import pytest

import generate as G
import simulate as S
from o2c_helpers import ROOT, World, q

F = "%Y-%m-%d %H:%M:%S"
# (received, deadline): weekday, Thursday, Friday afternoon, Saturday, Sunday late evening
SLA = [("2026-03-02 10:00:00", "2026-03-03 10:00:00"), ("2026-03-05 09:00:00", "2026-03-06 09:00:00"),
       ("2026-03-06 16:30:00", "2026-03-09 16:30:00"), ("2026-03-07 10:00:00", "2026-03-10 00:00:00"),
       ("2026-03-08 23:00:00", "2026-03-10 00:00:00")]


def sla_world():
    w = World()
    for k, (rec, _) in enumerate(SLA):
        w.order(f"ORD-{k}", rec, 100)
    return w.build()


@pytest.mark.ac("AC-18")
def test_sla_deadline_sql_weekend_and_friday():
    got = dict(q(sla_world(), "SELECT order_id, sla_deadline_ts FROM fact_order"))
    for k, (_, dl) in enumerate(SLA):
        assert got[f"ORD-{k}"] == dl


@pytest.mark.ac("AC-18")
def test_sla_deadline_simulator_and_generator_agree_with_spec(sim, P):
    ep = datetime(2025, 11, 3)
    for rec, dl in SLA:
        t = (datetime.strptime(rec, F) - ep).total_seconds() / 86400
        got = ep + timedelta(days=float(sim.deadline(np.array([t]))[0]))
        assert got == datetime.strptime(dl, F), rec
        assert G.add_working_days(rec, 1) == pd.Timestamp(dl)


@pytest.mark.ac("AC-18")
def test_sla_breach_is_strictly_after_deadline_or_undecided():
    w = World()
    w.order("ORD-A", "2026-03-02 10:00:00", 100, decision_ts="2026-03-03 10:00:00")   # exactly at deadline: ok
    w.order("ORD-B", "2026-03-02 10:00:00", 100, decision_ts="2026-03-03 10:01:00")   # one minute late: breach
    w.order("ORD-C", "2026-03-02 10:00:00", 100)                                      # undecided: breach
    w.order("ORD-D", "2026-03-06 16:30:00", 100, decision_ts="2026-03-09 16:30:00")   # Friday pm, Monday same time: ok
    con = w.build()
    assert q(con, "SELECT kpi_value FROM (SELECT value AS kpi_value, kpi FROM kpi_summary) WHERE kpi='KPI-05'")[0][0] == pytest.approx(0.5)


@pytest.mark.ac("AC-18")
def test_rescued_orders_decided_by_deadline_and_rate_matches_adherence(seed_runs, P):
    resc = would = 0
    for sd, (lat, a, runs) in seed_runs.items():
        r = runs["medium"]
        assert r["man"][r["resc"]].all()
        assert (r["dec_t"][r["resc"]] <= r["dl"][r["resc"]] + 1e-9).all()
        resc += r["resc"].sum()
        would += r["resc"].sum() + (r["man"] & ~r["resc"] & (r["dec_t"] > r["dl"])).sum()
    assert resc > 100 and resc / would == pytest.approx(P("sla_adherence", "medium"), abs=0.03)


@pytest.mark.ac("AC-22")
def test_three_scenarios_on_same_orders_and_frozen_parameters(P):
    R = pd.read_csv(ROOT / "outputs" / "scenario_results.csv")
    for sd, g in R.groupby("seed"):
        assert set(g.scenario) == {"asis", "low", "medium", "high"}
        t = g[g.scenario != "asis"]
        assert t.annual_order_value.nunique() == 1  # same orders: identical revenue base
        assert t[["asis_kpi05", "asis_kpi06", "asis_kpi07", "asis_open_share"]].nunique().max() == 1  # AS-IS side identical
    for name in ("sla_adherence", "hidden_catch_at_entry", "checklist_saving_hours"):
        v = [P(name, s) for s in S.SC]
        assert v[0] < v[1] < v[2]


@pytest.mark.ac("AC-22")
def test_same_latents_feed_every_scenario(seed_runs):
    for sd, (lat, a, runs) in seed_runs.items():
        for r in runs.values():
            assert (r["rej"] == a["rej"]).all() and (r["value"] == a["value"]).all() and (r["t0"] == a["t0"]).all()


@pytest.mark.ac("AC-22")
def test_parameters_hash_matches_frozen_value_in_decision_log():
    text = (ROOT / "docs" / "requirements.md").read_text(encoding="utf-8")
    frozen = re.search(r"config/parameters\.csv SHA-256 ([0-9a-f]{64})", text).group(1)
    assert hashlib.sha256((ROOT / "config" / "parameters.csv").read_bytes()).hexdigest() == frozen


@pytest.mark.ac("AC-23")
def test_same_seed_same_result_and_different_seed_differs(P, sim):
    a1, a2 = G.draw_latents(7, P), G.draw_latents(7, P)
    pd.testing.assert_frame_equal(a1["orders"], a2["orders"])
    r1, r2 = sim.compare(sim.simulate(a1), sim.simulate(a1, "medium"), "medium"), sim.compare(sim.simulate(a2), sim.simulate(a2, "medium"), "medium")
    assert r1 == r2
    b = G.draw_latents(8, P)
    assert sim.compare(sim.simulate(b), sim.simulate(b, "medium"), "medium")["h1_days_saved"] != r1["h1_days_saved"]


@pytest.mark.ac("AC-23")
def test_published_outputs_reproduce_from_seeds(seed_runs, sim):
    R = pd.read_csv(ROOT / "outputs" / "scenario_results.csv")
    for sd in (1, 17, 30):
        lat, a, runs = seed_runs[sd]
        for sc in S.SC:
            row = sim.compare(a, runs[sc], sc)
            pub = R[(R.seed == sd) & (R.scenario == sc)].iloc[0]
            for k in ("h1_days_saved", "h3_rate", "o2c_asis", "o2c_tobe", "auto_share", "one_time_cash_freed"):
                assert pub[k] == pytest.approx(row[k], rel=1e-4, abs=1e-6), (sd, sc, k)


# ---- money case
@pytest.mark.ac("AC-24")
def test_cash_freed_and_financing_saving_separate_and_consistent(P):
    m = pd.read_csv(ROOT / "outputs" / "money_case.csv")
    assert {"one_time_cash_freed_usd", "annual_financing_saving_usd"} <= set(m.columns)
    assert (m.annual_financing_saving_usd == m.one_time_cash_freed_usd).sum() == 0
    assert (m.annual_financing_saving_usd / m.one_time_cash_freed_usd).tolist() == pytest.approx([P("financing_rate_annual")] * 3, rel=1e-3)
    ndays = (pd.Timestamp(P("as_of_date")) - pd.Timestamp(P("order_window_start"))).days + 1
    assert m.one_time_cash_freed_usd.tolist() == pytest.approx((m.days_saved_to_cash * m.annual_order_value_usd / ndays).tolist(), rel=1e-3)


@pytest.mark.ac("AC-24", "AC-25")
def test_money_case_matches_fresh_30_seed_run(seed_runs, sim):
    m = pd.read_csv(ROOT / "outputs" / "money_case.csv").set_index("scenario")
    for sc in S.SC:
        rows = pd.DataFrame([sim.compare(a, runs[sc], sc) for _, (lat, a, runs) in seed_runs.items()]).mean(numeric_only=True)
        assert m.loc[sc, "one_time_cash_freed_usd"] == pytest.approx(rows.one_time_cash_freed, rel=1e-4)
        assert m.loc[sc, "approver_touch_hours_tobe"] == pytest.approx(rows.touch_hours_tobe, rel=1e-4)
        assert m.loc[sc, "approver_touch_hours_asis"] == pytest.approx(rows.touch_hours_asis, rel=1e-4)


@pytest.mark.ac("AC-25")
def test_touch_hours_shown_not_wait_days(seed_runs, P):
    m = pd.read_csv(ROOT / "outputs" / "money_case.csv")
    cols = [c for c in m.columns if "touch" in c]
    assert len(cols) == 3 and not [c for c in m.columns if "wait" in c.lower()]
    assert (m.approver_touch_hours_tobe < m.approver_touch_hours_asis).all()
    lat, a, runs = seed_runs[1]
    r = runs["medium"]  # hand recompute: manual service hours plus 45 min per flagged order, 0 for auto
    O = lat["orders"]
    svc = (O.service_hours + np.where(O.missing_credit, O.credit_lookup_hours, 0)).to_numpy()
    exp = svc[r["man"]].sum() + r["flag"].sum() * P("touch_minutes_flag_review") / 60
    assert r["touch_h"] == pytest.approx(exp)


@pytest.mark.ac("AC-26")
def test_money_case_labelled_illustrative():
    m = pd.read_csv(ROOT / "outputs" / "money_case.csv")
    assert len(m) == 3 and m.label.str.startswith("ILLUSTRATIVE").all()


# ---- design inspection (no built flow exists, requirements D-01)
RULES = (ROOT / "process" / "approval-rules.md").read_text(encoding="utf-8")


def bpmn():
    ns = {"b": "http://www.omg.org/spec/BPMN/20100524/MODEL"}
    root = ET.parse(ROOT / "process" / "to-be.bpmn").getroot()
    tasks = {t.get("id"): t.get("name", "") for t in root.iter("{%s}task" % ns["b"])}
    flows = {(f.get("sourceRef"), f.get("targetRef")) for f in root.iter("{%s}sequenceFlow" % ns["b"])}
    return tasks, flows


@pytest.mark.ac("AC-05")
@pytest.mark.inspection
def test_inspection_flagged_goes_to_credit_controller_with_checklist():
    tasks, _ = bpmn()
    assert any("Credit Controller" in n and "checklist" in n for n in tasks.values())
    sec = RULES.split("## 5. Checklist")[1].split("## 6.")[0]
    assert len(re.findall(r"^\d\. ", sec, re.M)) >= 5 and "Credit Controller" in sec
    assert re.search(r"FLAGGED.*reviewer is the Credit Controller and the checklist", RULES, re.S)


@pytest.mark.ac("AC-18")
@pytest.mark.inspection
def test_inspection_breach_escalates_to_finance_controller_after_one_working_day():
    tasks, _ = bpmn()
    assert any("Escalate" in n and "Finance Controller" in n for n in tasks.values())
    assert re.search(r"SLA: 1 working day", RULES) and re.search(r"notifies the Finance Controller", RULES)


@pytest.mark.ac("AC-19")
@pytest.mark.inspection
def test_inspection_escalation_is_logged():
    tasks, flows = bpmn()
    esc = [i for i, n in tasks.items() if "Escalate" in n]
    log = [i for i, n in tasks.items() if n.startswith("Log decision")]
    assert esc and log and any((e, l) in flows for e in esc for l in log)
    assert "escalated" in RULES and "Also logged: each escalation" in RULES


@pytest.mark.ac("AC-16", "AC-17")
@pytest.mark.inspection
def test_inspection_design_logs_time_approver_reason_for_every_decision():
    tasks, flows = bpmn()
    log = [i for i, n in tasks.items() if "time, approver, reason" in n]
    assert log
    assert all(any(t == l for _, t in flows) for l in log)
    for field in ("decision_ts", "approver", "reason"):
        assert field in RULES
    assert "Every order that reaches approval has at least one row" in RULES
    assert any("log decision" in n.lower() for n in tasks.values() if "Auto-approve" in n)
