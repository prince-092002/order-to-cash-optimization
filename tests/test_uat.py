"""UAT cases run against the real SQL model and data. Each records what it observed; uat/uat_cases.csv is written from these results.
Not signed off: no real stakeholder took part."""
import pandas as pd
import pytest

from o2c_helpers import ROOT, World, q
from test_rule import sql_rule

CC, FC, SM, AR = "Credit Controller", "Finance Controller", "Sales Manager", "AR Clerk"


def route(v, flag=0, miss=0, dup=0):
    got, _ = sql_rule([(v, flag, miss, dup)])
    return "auto-approve" if got["ORD-000"] else "manual queue"


def case(uat, cid, who, ids, steps, expected, actual, ok, partial=False):
    uat(cid, who, ids, steps, expected, actual, partial)
    assert ok, f"{cid}: expected {expected}; actual {actual}"


@pytest.mark.ac("AC-01")
def test_uat01(uat):
    a = route("2500.00")
    case(uat, "UAT-01", CC, "US-01/AC-01", "Enter order 2,500.00, no flag, credit data present, not a duplicate", "auto-approve (boundary)", a, a == "auto-approve")


@pytest.mark.ac("AC-02")
def test_uat02(uat):
    a = route("2500.01")
    case(uat, "UAT-02", CC, "US-01/AC-02", "Enter order 2,500.01 meeting the other three conditions", "manual queue (boundary, negative)", a, a == "manual queue")


@pytest.mark.ac("AC-03")
def test_uat03(uat):
    a = [route("2499.99"), route("2499.99", miss=1), route("2499.99", flag=1, miss=1, dup=1)]
    case(uat, "UAT-03", CC, "US-01/AC-03", "Enter 2,499.99 clean; 2,499.99 no credit; 2,499.99 flagged + no credit + duplicate",
         "auto-approve; manual queue; manual queue", "; ".join(a), a == ["auto-approve", "manual queue", "manual queue"])


@pytest.mark.ac("AC-04", "AC-06")
def test_uat04(uat, db):
    a = route("50.00", flag=1)
    n = q(db, "SELECT COUNT(*) FROM fact_order WHERE entry_flag=1 AND rule_eligible=1")[0][0]
    case(uat, "UAT-04", CC, "US-02/AC-04,AC-06", "Enter a 50.00 flagged order; then count flagged orders marked auto-approvable in the published data",
         "manual queue; 0 flagged orders auto-approvable", f"{a}; {n} flagged orders auto-approvable", a == "manual queue" and n == 0)


@pytest.mark.ac("AC-07")
def test_uat05(uat):
    a = route("50.00", miss=1)
    case(uat, "UAT-05", CC, "US-03/AC-07", "Enter a 50.00 order with no credit data", "manual queue (negative)", a, a == "manual queue")


@pytest.mark.ac("AC-08", "AC-09")
def test_uat06(uat, db):
    tot = q(db, "SELECT COUNT(*) FROM fact_order WHERE is_duplicate=1")[0][0]
    rej = q(db, "SELECT COUNT(*) FROM fact_order WHERE is_rejected=1")[0][0]
    missed = q(db, "SELECT COUNT(*) FROM fact_order WHERE is_duplicate=1 AND is_rejected=0 AND first_decision_ts IS NOT NULL")[0][0]
    undec = q(db, "SELECT COUNT(*) FROM fact_order WHERE is_duplicate=1 AND first_decision_ts IS NULL")[0][0]
    unlogged = q(db, """SELECT COUNT(*) FROM fact_order f WHERE f.is_rejected=1 AND NOT EXISTS
                        (SELECT 1 FROM clean_approvals a WHERE a.order_id=f.order_id AND a.decision='rejected' AND a.reason LIKE 'Duplicate of%')""")[0][0]
    heads = q(db, "SELECT COUNT(*) FROM fact_order WHERE is_duplicate=0 AND is_rejected=1")[0][0]
    case(uat, "UAT-06", AR, "US-04/AC-08,AC-09", "Count all duplicates and what happened to each; check none is an original order",
         "every duplicate rejected and logged; no original rejected",
         f"{tot} duplicates: {rej} rejected, {missed} missed (processed as normal orders), {undec} undecided; {unlogged} rejections without log, {heads} originals rejected",
         rej > 0 and unlogged == 0 and heads == 0 and tot == rej + missed + undec, partial=missed > 0)


@pytest.mark.ac("AC-13", "AC-14", "AC-15")
def test_uat07(uat, db):
    d = pd.read_sql("""SELECT p.payment_id, p.order_id po, p.amount b, i.order_id io, i.amount a
                       FROM clean_payments p LEFT JOIN clean_invoices i USING(invoice_id)""", db)
    bad = int(d.io.isna().sum() + (d.po != d.io).sum() + ((d.a - d.b).abs() > 0.01).sum())
    w = World()
    w.order("ORD-1", "2026-03-02 09:00:00", 100, inv="2026-03-06 10:00:00", due="2026-04-05 10:00:00", paid="2026-04-03 09:00:00", paid_amount=90)
    flagged = q(w.build(), "SELECT actual FROM qc_checks WHERE chk LIKE 'AC-15%'")[0][0]
    case(uat, "UAT-07", AR, "US-06/AC-13,AC-14,AC-15", "Match every payment to its invoice and order; then try a payment 10.00 short",
         "0 mismatches in the data; the short payment is flagged", f"{bad} orphan, order or amount mismatches across {len(d)} payments; short payment flagged count {flagged}", bad == 0 and flagged == 1)


@pytest.mark.ac("AC-20")
def test_uat08(uat):
    w = World()
    for k, dpd in enumerate([30, 31, 90, 91]):
        due = (pd.Timestamp("2026-11-30") - pd.Timedelta(days=dpd)).strftime("%Y-%m-%d 10:00:00")
        w.order(f"ORD-{k}", "2026-01-05 09:00:00", 10 ** k, inv="2026-01-06 10:00:00", due=due)
    got = {r[0]: r[1] for r in q(w.build(), "SELECT bucket, balance FROM ar_aging")}
    exp = {"1-30": 1, "31-60": 10, "61-90": 100, "Over 90": 1000}
    case(uat, "UAT-08", AR, "US-09/AC-20", "Open invoices 30, 31, 90 and 91 days past due", "1-30, 31-60, 61-90, Over 90 respectively",
         "; ".join(f"{k} bucket holds {got[k]:.0f}" for k in exp), all(got[k] == v for k, v in exp.items()))


@pytest.mark.ac("AC-21")
def test_uat09(uat, db):
    t = q(db, "SELECT ROUND(SUM(balance),2) FROM ar_aging")[0][0]
    o = q(db, "SELECT ROUND(SUM(amount),2) FROM fact_invoice WHERE is_open=1")[0][0]
    case(uat, "UAT-09", AR, "US-09/AC-21", "Add the five aging buckets and compare to total open balance", "equal", f"buckets add up to {t:,.2f}; open balance is {o:,.2f}", abs(t - o) < 0.005)


@pytest.mark.ac("AC-16", "AC-17")
def test_uat10(uat, db):
    n = q(db, "SELECT COUNT(*) FROM clean_approvals WHERE TRIM(decision_ts)='' OR TRIM(approver)='' OR TRIM(reason)=''")[0][0]
    m = q(db, "SELECT COUNT(*) FROM fact_order WHERE order_id NOT IN (SELECT order_id FROM clean_approvals)")[0][0]
    case(uat, "UAT-10", FC, "US-07/AC-16,AC-17", "Audit the approval log for blank time, approver or reason; list orders with no log row",
         "0 blank; unlogged orders only those still waiting at the as-of date (a handful)", f"{n} decisions with a blank time, approver or reason; {m} orders with no log row (still waiting at the as-of date)", n == 0 and m < 20)


@pytest.mark.ac("AC-18")
def test_uat11(uat):
    from test_sla_scenarios import SLA, sla_world
    got = dict(q(sla_world(), "SELECT order_id, sla_deadline_ts FROM fact_order"))
    fri, sat = got["ORD-2"], got["ORD-3"]
    case(uat, "UAT-11", FC, "US-08/AC-18", "Orders arrive Friday 16:30 and Saturday 10:00; read the SLA deadline",
         "Monday 16:30; Tuesday 00:00", f"{fri}; {sat}", (fri, sat) == (SLA[2][1], SLA[3][1]))


@pytest.mark.ac("AC-18")
def test_uat12(uat):
    w = World()
    w.order("ORD-A", "2026-03-02 10:00:00", 100, decision_ts="2026-03-03 10:00:00")
    w.order("ORD-B", "2026-03-02 10:00:00", 100, decision_ts="2026-03-03 10:01:00")
    f = dict(q(w.build(), "SELECT order_id, first_decision_ts > sla_deadline_ts FROM fact_order"))
    case(uat, "UAT-12", FC, "US-08/AC-18", "Decide at exactly the deadline; decide one minute later", "on time; breach (boundary, negative)",
         f"decision at the deadline: {'breach' if f['ORD-A'] else 'on time'}; one minute later: {'breach' if f['ORD-B'] else 'on time'}", f["ORD-A"] == 0 and f["ORD-B"] == 1)


@pytest.mark.ac("AC-12")
def test_uat13(uat, db):
    lab = q(db, "SELECT stage FROM kpi_stage WHERE label <> ''")
    case(uat, "UAT-13", FC, "US-05/AC-12", "Open the stage breakdown; read the bottleneck label",
         "exactly one controllable stage labelled; never Contractual terms", ", ".join(r[0] for r in lab) + " is labelled the bottleneck", len(lab) == 1 and lab[0][0] != "Contractual terms")


@pytest.mark.ac("AC-24", "AC-26")
def test_uat14(uat):
    m = pd.read_csv(ROOT / "outputs" / "money_case.csv")
    ok = {"one_time_cash_freed_usd", "annual_financing_saving_usd"} <= set(m.columns) and m.label.str.startswith("ILLUSTRATIVE").all()
    case(uat, "UAT-14", FC, "US-11/AC-24,AC-26", "Open the money case", "cash freed and financing saving in separate columns; labelled ILLUSTRATIVE",
         "separate cash-freed and financing-saving columns; every row labelled " + ", ".join(m.label.str.split(":").str[0].unique()), ok)


@pytest.mark.ac("AC-02", "AC-03")
def test_uat15(uat):
    a = route("25000.00")
    case(uat, "UAT-15", SM, "US-01/AC-02,AC-03", "Key a 25,000.00 order for a good customer", "manual queue (large orders are not auto-approved)", a, a == "manual queue")


@pytest.mark.ac("AC-22")
def test_uat16(uat):
    R = pd.read_csv(ROOT / "outputs" / "scenario_results.csv")
    seeds = R[R.scenario == "low"].seed.nunique()
    ok = {"low", "medium", "high"} <= set(R.scenario) and all(R[R.scenario == s].seed.nunique() == 30 for s in ("low", "medium", "high"))
    case(uat, "UAT-16", SM, "US-10/AC-22", "Check low, medium and high results exist for all 30 seeds", "3 scenarios x 30 seeds present",
         f"low, medium and high all present for {seeds} seeds", ok)


@pytest.mark.ac("AC-23")
def test_uat17(uat, P, sim):
    import generate as G
    a, b = G.draw_latents(3, P), G.draw_latents(3, P)
    ra, rb = sim.simulate(a, "medium"), sim.simulate(b, "medium")
    same = bool((ra["paid"] == rb["paid"]).all())
    case(uat, "UAT-17", SM, "US-10/AC-23", "Run seed 3 twice", "identical results", "both runs gave identical results" if same else "the two runs differ", same)
