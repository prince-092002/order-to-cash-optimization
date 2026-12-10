"""US-05, US-06, US-07, US-09: stage times, reconciliation, audit log, AR aging (SQL fixtures plus the published database)."""
import csv
from datetime import datetime, timedelta

import pandas as pd
import pytest

from o2c_helpers import ROOT, World, q

F = "%Y-%m-%d %H:%M:%S"
D = lambda s: datetime.strptime(s, F)
days = lambda a, b: (D(b) - D(a)).total_seconds() / 86400


def paid_world():
    """Two paid orders with hand-picked timestamps. Order 1: fulfilment is the largest controllable stage."""
    w = World()
    w.order("ORD-1", "2026-03-02 09:00:00", 1000, decision_ts="2026-03-02 11:00:00", ship="2026-03-04 15:00:00",
            inv="2026-03-06 10:00:00", due="2026-04-05 10:00:00", paid="2026-04-03 09:00:00")
    w.order("ORD-2", "2026-03-03 09:00:00", 500, decision_ts="2026-03-03 21:00:00", ship="2026-03-09 15:00:00",
            inv="2026-03-10 10:00:00", due="2026-04-09 10:00:00", paid="2026-04-12 09:00:00")
    return w.build()


STAGE_COLS = ["approval_days", "fulfilment_days", "invoicing_days", "terms_days", "late_days"]


@pytest.mark.ac("AC-10")
def test_stage_means_match_hand_calculation_fixture():
    con = paid_world()
    ev = [("2026-03-02 09:00:00", "2026-03-02 11:00:00", "2026-03-04 15:00:00", "2026-03-06 10:00:00", "2026-04-05 10:00:00", "2026-04-03 09:00:00"),
          ("2026-03-03 09:00:00", "2026-03-03 21:00:00", "2026-03-09 15:00:00", "2026-03-10 10:00:00", "2026-04-09 10:00:00", "2026-04-12 09:00:00")]
    exp = [sum(days(e[i], e[i + 1]) for e in ev) / 2 for i in range(5)]
    rows = q(con, "SELECT stage, controllable, mean_days FROM kpi_stage ORDER BY ord")
    assert [r[0] for r in rows] == ["Approval", "Fulfilment", "Invoicing", "Contractual terms", "Late payment (signed)"]
    assert [r[1] for r in rows] == [1, 1, 1, 0, 1]
    for (_, _, m), e in zip(rows, exp):
        assert m == pytest.approx(e, abs=1e-6)


@pytest.mark.ac("AC-10")
def test_published_stage_means_match_independent_pandas(db):
    o = pd.read_sql("SELECT order_id, order_ts FROM clean_orders", db).set_index("order_id")
    a = pd.read_sql("SELECT order_id, decision_ts, decision FROM clean_approvals WHERE step='initial'", db).set_index("order_id")
    s = pd.read_sql("SELECT order_id, shipped_ts FROM clean_shipments", db).set_index("order_id")
    i = pd.read_sql("SELECT order_id, invoice_ts, due_ts FROM clean_invoices", db).set_index("order_id")
    p = pd.read_sql("SELECT order_id, payment_ts FROM clean_payments", db).set_index("order_id")
    d = o.join(a).join(s).join(i).join(p).dropna(subset=["payment_ts"])
    d = d[d.decision == "approved"]
    t = {c: pd.to_datetime(d[c]) for c in ["order_ts", "decision_ts", "shipped_ts", "invoice_ts", "due_ts", "payment_ts"]}
    seq = ["order_ts", "decision_ts", "shipped_ts", "invoice_ts", "due_ts", "payment_ts"]
    exp = [(t[b] - t[a_]).dt.total_seconds().div(86400).mean() for a_, b in zip(seq, seq[1:])]
    got = [r[0] for r in q(db, "SELECT mean_days FROM kpi_stage ORDER BY ord")]
    assert len(got) == 5
    assert got == pytest.approx(exp, abs=1e-6)
    with open(ROOT / "outputs" / "kpi_asis.csv", newline="", encoding="utf-8") as f:
        csvst = [float(r["value"]) for r in csv.DictReader(f) if r["section"] == "stage"]
    assert csvst == pytest.approx(got, abs=1e-4)


@pytest.mark.ac("AC-11")
def test_stage_durations_add_to_o2c_fixture_and_flags_a_break():
    con = paid_world()
    for oid, o2c, parts in q(con, "SELECT order_id, o2c_days, approval_days+fulfilment_days+invoicing_days+terms_days+late_days FROM fact_order"):
        assert o2c == pytest.approx(parts, abs=1e-9)
    assert q(con, "SELECT actual, expected FROM qc_checks WHERE chk LIKE 'AC-11%'") == [(0, 0)]


@pytest.mark.ac("AC-11")
def test_stage_durations_add_to_o2c_published(db):
    n, worst = q(db, """SELECT COUNT(*), MAX(ABS(o2c_days - (approval_days+fulfilment_days+invoicing_days+terms_days+late_days)))
                        FROM fact_order WHERE is_paid=1 AND is_rejected=0""")[0]
    assert n > 2000 and worst < 1e-9


@pytest.mark.ac("AC-11")
def test_stage_durations_add_up_in_simulator_30_seeds(seed_runs, sim):
    for sd, (lat, a, runs) in seed_runs.items():
        for r in [a] + list(runs.values()):
            m = ~r["rej"] & (r["paid"] < sim.end)
            st = sim.stages(r, m)
            assert sum(st[k] for k in ("approval", "fulfilment", "invoicing", "terms", "late")) == pytest.approx(st["o2c"], abs=1e-9)


@pytest.mark.ac("AC-12")
def test_bottleneck_is_largest_controllable_not_terms():
    con = paid_world()
    rows = q(con, "SELECT stage, mean_days, label FROM kpi_stage ORDER BY ord")
    labelled = [r[0] for r in rows if r[2]]
    assert labelled == ["Fulfilment"]  # terms (30 d) is larger but not controllable
    assert max(rows, key=lambda r: r[1])[0] == "Contractual terms"


@pytest.mark.ac("AC-12")
def test_published_bottleneck_label_and_h2_verdict(db):
    rows = q(db, "SELECT stage, controllable, mean_days, label FROM kpi_stage")
    top = max((r for r in rows if r[1] == 1), key=lambda r: r[2])[0]
    assert [r[0] for r in rows if r[3]] == [top]
    st = pd.read_csv(ROOT / "outputs" / "asis_stage_means.csv")
    ctrl = st[st.controllable]
    approval_top = ctrl.loc[ctrl.mean_days_h2_population.idxmax(), "stage"] == "approval"
    h2 = pd.read_csv(ROOT / "outputs" / "hypothesis_verdict.csv").query("hypothesis == 'H2'").verdict.iloc[0]
    assert h2 == ("PASS" if approval_top else "FAIL")


@pytest.mark.ac("AC-13")
def test_invoice_links_to_one_order(db):
    inv = pd.read_sql("SELECT invoice_id, order_id FROM clean_invoices", db)
    orders = set(pd.read_sql("SELECT order_id FROM clean_orders", db).order_id)
    assert inv.order_id.is_unique and inv.order_id.isin(orders).all() and len(inv) > 2000


@pytest.mark.ac("AC-13", "AC-14", "AC-15")
def test_reconciliation_checks_can_fail_fixture():
    w = World()
    w.order("ORD-1", "2026-03-02 09:00:00", 100, inv="2026-03-06 10:00:00", due="2026-04-05 10:00:00",
            paid="2026-04-03 09:00:00", paid_amount=99.0)
    con = w.build()
    con.execute("INSERT INTO clean_invoices SELECT 'INV-DUP', order_id, invoice_ts, due_ts, terms_days, amount, original_amount, corrected, corrected_ts FROM clean_invoices")
    con.execute("INSERT INTO clean_payments SELECT 'PAY-DUP', order_id, invoice_id, payment_ts, amount, payment_run FROM clean_payments")
    con.executescript("DROP TABLE qc_checks;" + open(ROOT / "sql" / "03_kpis.sql", encoding="utf-8").read().split("-- Self-checks")[1].split("-- One long table")[0].split("\n", 1)[1])
    bad = dict(q(con, "SELECT substr(chk,1,5), actual FROM qc_checks WHERE chk LIKE 'AC-1%'"))
    assert bad["AC-13"] == 1 and bad["AC-14"] == 1 and bad["AC-15"] >= 1


@pytest.mark.ac("AC-14")
def test_payment_links_to_one_invoice(db):
    p = pd.read_sql("SELECT p.payment_id, p.invoice_id, p.order_id, i.order_id AS inv_order FROM clean_payments p LEFT JOIN clean_invoices i USING(invoice_id)", db)
    assert p.invoice_id.is_unique and p.inv_order.notna().all() and (p.order_id == p.inv_order).all() and len(p) > 2000


@pytest.mark.ac("AC-15")
def test_paid_equals_invoice_total_within_cent(db):
    d = pd.read_sql("SELECT i.amount a, p.amount b FROM clean_invoices i JOIN clean_payments p USING(invoice_id)", db)
    assert len(d) > 2000 and (d.a - d.b).abs().max() <= 0.01
    assert q(db, "SELECT COUNT(*) FROM clean_invoices WHERE corrected='Y' AND ABS(amount-original_amount)<0.005")[0][0] == 0


@pytest.mark.ac("AC-13", "AC-14", "AC-15")
def test_record_counts_reconcile_raw_to_kpi_output(db):
    for t in ("orders", "invoices", "payments", "approvals", "shipments"):
        n = len(pd.read_csv(ROOT / "data" / "raw" / f"{t}.csv", dtype=str, keep_default_na=False))
        assert q(db, f"SELECT COUNT(*) FROM raw_{t}")[0][0] == n
    assert all(a == e for _, a, e in q(db, "SELECT chk, actual, expected FROM qc_checks"))
    with open(ROOT / "outputs" / "kpi_asis.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert all(r["detail"] == "PASS" for r in rows if r["section"] == "check")
    orders = [float(r["value"]) for r in rows if r["item"] == "Orders"][0]
    assert orders == len(pd.read_csv(ROOT / "data" / "raw" / "orders.csv"))


@pytest.mark.ac("AC-16")
def test_audit_fields_complete_and_blank_is_flagged(db):
    assert q(db, "SELECT COUNT(*) FROM clean_approvals")[0][0] > 2000
    assert q(db, "SELECT COUNT(*) FROM clean_approvals WHERE TRIM(decision_ts)='' OR TRIM(approver)='' OR TRIM(reason)=''")[0][0] == 0
    w = World()
    w.order("ORD-1", "2026-03-02 09:00:00", 100, decision_ts="2026-03-02 10:00:00", reason="")
    assert q(w.build(), "SELECT actual FROM qc_checks WHERE chk LIKE 'AC-16%'") == [(1,)]


@pytest.mark.ac("AC-17")
def test_every_order_reaching_a_decision_is_logged(db, sim, lat1):
    a = sim.simulate(lat1)
    undecided = set(lat1["orders"].order_id.to_numpy()[a["dec_t"] >= sim.end])
    unlogged = {r[0] for r in q(db, "SELECT order_id FROM fact_order WHERE order_id NOT IN (SELECT order_id FROM clean_approvals)")}
    assert unlogged == undecided  # only orders still waiting at the as-of date lack a log row
    assert len(unlogged) < 20


# ---- AR aging (AC-20, AC-21)
EDGES = [(-1, "Not yet due"), (0, "Not yet due"), (1, "1-30"), (30, "1-30"), (31, "31-60"), (60, "31-60"),
         (61, "61-90"), (90, "61-90"), (91, "Over 90")]


@pytest.mark.ac("AC-20", "AC-21")
def test_aging_buckets_at_edges_fixture():
    w = World()
    asof = datetime(2026, 11, 30)
    for k, (dpd, _) in enumerate(EDGES):
        due = (asof - timedelta(days=dpd)).strftime("%Y-%m-%d 10:00:00")
        w.order(f"ORD-{k}", "2026-01-05 09:00:00", 2 ** k, inv="2026-01-06 10:00:00", due=due)
    w.order("ORD-PAID", "2026-01-05 09:00:00", 9999, inv="2026-01-06 10:00:00", due="2026-01-20 10:00:00", paid="2026-01-19 09:00:00")
    con = w.build()
    got = {r[0]: (r[1], r[2]) for r in q(con, "SELECT bucket, invoices, balance FROM ar_aging")}
    for k, (dpd, b) in enumerate(EDGES):
        exp = [2 ** j for j, (_, bb) in enumerate(EDGES) if bb == b]
        assert got[b] == (len(exp), sum(exp)), f"bucket {b}"
    assert sum(v[1] for v in got.values()) == sum(2 ** k for k in range(len(EDGES)))  # paid invoice excluded, total = open balance
    assert q(con, "SELECT actual, expected FROM qc_checks WHERE chk LIKE 'AC-21%'")[0][0] == q(con, "SELECT expected FROM qc_checks WHERE chk LIKE 'AC-21%'")[0][0]


@pytest.mark.ac("AC-20", "AC-21")
def test_published_aging_matches_independent_calc(db, P):
    asof = pd.Timestamp(P("as_of_date"))
    o = pd.read_sql("""SELECT i.amount, i.due_ts FROM clean_invoices i LEFT JOIN clean_payments p USING(invoice_id)
                       WHERE p.payment_id IS NULL""", db)
    dpd = (asof - pd.to_datetime(o.due_ts).dt.normalize()).dt.days
    b = pd.cut(dpd, [-10**6, 0, 30, 60, 90, 10**6], labels=["Not yet due", "1-30", "31-60", "61-90", "Over 90"])
    exp = o.groupby(b, observed=False).amount.sum().round(2)
    got = pd.read_sql("SELECT bucket, balance FROM ar_aging", db).set_index("bucket").balance
    assert got.reindex(exp.index).tolist() == pytest.approx(exp.tolist(), abs=0.01)
    assert got.sum() == pytest.approx(o.amount.sum(), abs=0.01)


@pytest.mark.ac("AC-15")
def test_matching_payment_reconciles_in_fixture():
    w = World()
    w.order("ORD-1", "2026-03-02 09:00:00", 123.45, inv="2026-03-06 10:00:00", due="2026-04-05 10:00:00", paid="2026-04-03 09:00:00")
    con = w.build()
    assert q(con, "SELECT paid_amount - amount FROM fact_invoice")[0][0] == pytest.approx(0, abs=1e-9)
    assert q(con, "SELECT actual FROM qc_checks WHERE chk LIKE 'AC-15%'") == [(0,)]
