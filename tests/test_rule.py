"""US-01..US-04: the approval rule, through the real SQL model and the real simulator (no standalone rule function exists)."""
import itertools

import numpy as np
import pytest

import simulate as S
from o2c_helpers import ROOT, World, q

VALUES = ["2499.99", "2500.00", "2500.01"]
COMBOS = list(itertools.product(VALUES, [0, 1], [0, 1], [0, 1]))  # value, flagged, missing credit, duplicate


def expect(v, flag, miss, dup):
    return float(v) <= 2500.00 and not flag and not miss and not dup


def sql_rule(combos):
    w = World()
    for i, (v, flag, miss, dup) in enumerate(combos):
        po = f"PO-{i}"
        if dup:
            w.order(f"ORD-{i:03d}o", "2026-03-02 09:00:00", v, cust=f"C{i}", po=po)  # the original
        w.order(f"ORD-{i:03d}", "2026-03-03 09:00:00", v, cust=f"C{i}", po=po, flag="Y" if flag else "N",
                credit="" if miss else "25000")
    con = w.build()
    return dict(q(con, "SELECT order_id, rule_eligible FROM fact_order")), con


def sim_rule(P, sim, lat1, combos, sc="medium"):
    n = len(combos)
    O = lat1["orders"].head(n).copy()
    O["order_value"] = [float(c[0]) for c in combos]
    O["flag_entry"] = [bool(c[1]) for c in combos]
    O["missing_credit"] = [bool(c[2]) for c in combos]
    O["is_dup"] = [bool(c[3]) for c in combos]
    O["hidden"] = False
    O["long_hold"] = False
    return sim.simulate({"seed": 0, "customers": lat1["customers"], "orders": O}, sc)


@pytest.mark.ac("AC-01")
def test_exactly_2500_auto_approved_sql_and_sim(sim, P, lat1):
    got, _ = sql_rule([("2500.00", 0, 0, 0)])
    assert got["ORD-000"] == 1
    assert sim_rule(P, sim, lat1, [("2500.00", 0, 0, 0)])["auto"][0]


@pytest.mark.ac("AC-02")
def test_2500_01_goes_manual_sql_and_sim(sim, P, lat1):
    got, _ = sql_rule([("2500.01", 0, 0, 0)])
    assert got["ORD-000"] == 0
    r = sim_rule(P, sim, lat1, [("2500.01", 0, 0, 0)])
    assert not r["auto"][0] and r["man"][0]


@pytest.mark.ac("AC-03")
def test_only_all_four_conditions_auto_approve_matrix(sim, P, lat1):
    got, _ = sql_rule(COMBOS)
    r = sim_rule(P, sim, lat1, COMBOS)
    for i, c in enumerate(COMBOS):
        assert got[f"ORD-{i:03d}"] == int(expect(*c)), f"SQL {c}"
        assert bool(r["auto"][i]) == expect(*c), f"simulator {c}"
    assert sum(expect(*c) for c in COMBOS) == 2  # both 2499.99 and 2500.00 clean combos


@pytest.mark.ac("AC-03")
def test_asis_has_no_auto_and_sql_agrees_with_simulator_on_seed1(db, sim, lat1):
    a = sim.simulate(lat1)
    assert not a["auto"].any()
    ids = [r[1] for r in q(db, "SELECT order_id, rule_eligible FROM fact_order ORDER BY order_id")]
    assert (np.array(ids) == a["elig"]).all()


@pytest.mark.ac("AC-04")
def test_flagged_order_goes_manual(sim, P, lat1):
    c = [("100.00", 1, 0, 0)]
    assert sql_rule(c)[0]["ORD-000"] == 0
    r = sim_rule(P, sim, lat1, c)
    assert r["man"][0] and not r["auto"][0]


@pytest.mark.ac("AC-04")
def test_hidden_exception_caught_at_entry_becomes_flagged(sim, P, lat1):
    O = lat1["orders"].head(2).copy()
    O["order_value"], O["flag_entry"], O["missing_credit"], O["is_dup"] = 100.0, False, False, False
    O["hidden"], O["long_hold"] = True, False
    O["hidden_catch_u"] = [0.0, 0.99]  # medium catch rate 0.35
    r = sim.simulate({"seed": 0, "customers": lat1["customers"], "orders": O}, "medium")
    assert list(r["auto"]) == [False, True] and list(r["caught"]) == [True, False]


@pytest.mark.ac("AC-06")
def test_no_flagged_order_auto_approved_in_all_30_seeds(seed_runs):
    n_flag = n_auto = 0
    for sd, (lat, a, runs) in seed_runs.items():
        fe = lat["orders"].flag_entry.to_numpy()
        for sc, r in runs.items():
            assert not (r["flag"] & r["auto"]).any(), f"seed {sd} {sc}: flagged order auto-approved"
            assert not (fe & r["auto"]).any(), f"seed {sd} {sc}: entry-flagged order auto-approved"
        n_flag += fe.sum()
        n_auto += runs["medium"]["auto"].sum()
    assert n_flag > 1000 and n_auto > 10000  # not vacuous


@pytest.mark.ac("AC-06")
def test_no_flagged_order_auto_approved_in_published_db(db):
    n, = q(db, "SELECT COUNT(*) FROM fact_order WHERE entry_flag = 1")[0]
    assert n > 0
    assert q(db, "SELECT COUNT(*) FROM fact_order WHERE entry_flag = 1 AND rule_eligible = 1")[0][0] == 0
    assert q(db, "SELECT COUNT(*) FROM clean_approvals WHERE approver LIKE 'Auto%' OR approver LIKE 'SYSTEM%'")[0][0] == 0


@pytest.mark.ac("AC-03", "AC-06", "AC-07", "AC-08")
def test_every_auto_order_meets_all_four_conditions_30_seeds(seed_runs, P):
    thr = P("auto_approve_threshold")
    for sd, (lat, a, runs) in seed_runs.items():
        O = lat["orders"]
        for sc, r in runs.items():
            au = r["auto"]
            assert (O.order_value.to_numpy()[au] <= thr).all()
            assert not O.missing_credit.to_numpy()[au].any()
            assert not O.is_dup.to_numpy()[au].any()
            assert not r["rej"][au].any()


@pytest.mark.ac("AC-07")
def test_missing_credit_goes_manual(sim, P, lat1):
    c = [("100.00", 0, 1, 0)]
    assert sql_rule(c)[0]["ORD-000"] == 0
    r = sim_rule(P, sim, lat1, c)
    assert r["man"][0] and not r["auto"][0]
    got, con = sql_rule(c)
    assert q(con, "SELECT credit_missing FROM fact_order")[0][0] == 1


@pytest.mark.ac("AC-08")
def test_duplicate_never_auto_sql_and_sim(sim, P, lat1):
    got, con = sql_rule([("100.00", 0, 0, 1)])
    assert got["ORD-000"] == 0 and got["ORD-000o"] == 1
    assert q(con, "SELECT is_duplicate FROM fact_order WHERE order_id='ORD-000'")[0][0] == 1
    r = sim_rule(P, sim, lat1, [("100.00", 0, 0, 1)])
    assert r["man"][0] and not r["auto"][0]


@pytest.mark.ac("AC-08")
def test_rejected_duplicates_are_logged_in_published_db(db):
    rej = q(db, "SELECT order_id FROM fact_order WHERE is_rejected = 1")
    assert len(rej) > 0
    for (oid,) in rej:
        row = q(db, f"SELECT decision, approver, reason, decision_ts FROM clean_approvals WHERE order_id='{oid}' AND step='initial'")
        assert len(row) == 1 and row[0][0] == "rejected" and row[0][1] and row[0][2].startswith("Duplicate of") and row[0][3]
        assert q(db, f"SELECT is_duplicate, rule_eligible FROM fact_order WHERE order_id='{oid}'")[0] == (1, 0)
        assert q(db, f"SELECT COUNT(*) FROM clean_shipments WHERE order_id='{oid}'")[0][0] == 0


@pytest.mark.ac("AC-09")
def test_original_keeps_status_fixture():
    w = World()
    w.order("ORD-1", "2026-03-02 09:00:00", 800, cust="C1", po="PO-X", decision_ts="2026-03-02 10:00:00")
    w.order("ORD-2", "2026-03-03 09:00:00", 800, cust="C1", po="PO-X", decision_ts="2026-03-03 10:00:00",
            decision="rejected", reason="Duplicate of ORD-1")
    con = w.build()
    assert q(con, "SELECT order_id, is_duplicate, is_rejected FROM fact_order ORDER BY 1") == [("ORD-1", 0, 0), ("ORD-2", 1, 1)]
    assert q(con, "SELECT approved_ts FROM fact_order WHERE order_id='ORD-1'")[0][0] == "2026-03-02 10:00:00"


@pytest.mark.ac("AC-09")
def test_original_never_rejected_in_published_db(db):
    heads = q(db, """SELECT COUNT(*) FROM fact_order f WHERE f.is_duplicate = 0 AND f.is_rejected = 1""")[0][0]
    assert heads == 0
    n = q(db, """SELECT COUNT(*) FROM fact_order f JOIN clean_orders o USING(order_id)
                 WHERE f.is_duplicate = 0 AND EXISTS (SELECT 1 FROM clean_orders d JOIN fact_order fd USING(order_id)
                   WHERE d.customer_id=o.customer_id AND d.po_number=o.po_number AND d.order_value=o.order_value
                     AND fd.is_duplicate = 1)""")[0][0]
    assert n > 10  # originals of duplicates exist and stay unrejected (checked above)


@pytest.mark.ac("AC-08")
def test_duplicate_needs_same_customer_po_and_value():
    w = World()
    w.order("ORD-1", "2026-03-02 09:00:00", 100, cust="C1", po="PO-X")
    w.order("ORD-2", "2026-03-03 09:00:00", 101, cust="C1", po="PO-X")   # different value
    w.order("ORD-3", "2026-03-03 09:00:00", 100, cust="C2", po="PO-X")   # different customer
    w.order("ORD-4", "2026-03-03 09:00:00", 100, cust="C1", po="PO-Y")   # different PO
    w.order("ORD-5", "2026-03-04 09:00:00", 100, cust="C1", po="PO-X")   # real duplicate
    got = dict(q(w.build(), "SELECT order_id, is_duplicate FROM fact_order"))
    assert got == {"ORD-1": 0, "ORD-2": 0, "ORD-3": 0, "ORD-4": 0, "ORD-5": 1}


@pytest.mark.ac("AC-08")
def test_missed_duplicates_are_manual_queued_never_auto_and_counted(db, seed_runs, partial):
    dups = q(db, "SELECT COUNT(*) FROM fact_order WHERE is_duplicate=1")[0][0]
    rejected = q(db, "SELECT COUNT(*) FROM fact_order WHERE is_duplicate=1 AND is_rejected=1")[0][0]
    undecided = q(db, "SELECT COUNT(*) FROM fact_order WHERE is_duplicate=1 AND first_decision_ts IS NULL")[0][0]
    missed = q(db, "SELECT COUNT(*) FROM fact_order WHERE is_duplicate=1 AND is_rejected=0 AND first_decision_ts IS NOT NULL")[0][0]
    assert dups == rejected + missed + undecided and dups > 0
    # every missed duplicate went through the manual queue (a named Order Desk or controller decision, never SYSTEM-AUTO)
    assert q(db, """SELECT COUNT(*) FROM fact_order f JOIN clean_approvals a ON a.order_id=f.order_id AND a.step='initial'
                    WHERE f.is_duplicate=1 AND f.is_rejected=0 AND (f.rule_eligible=1 OR a.approver LIKE 'Auto%' OR a.approver LIKE 'SYSTEM%')""")[0][0] == 0
    m30 = t30 = 0
    for sd, (lat, a, runs) in seed_runs.items():
        for r in runs.values():
            d = lat["orders"].is_dup.to_numpy()
            assert not (r["auto"] & d).any() and r["man"][d].all()
        d = lat["orders"].is_dup.to_numpy()
        t30 += d.sum()
        m30 += (d & ~a["rej"]).sum()
    if missed or m30:
        partial("AC-08", f"{missed} of {dups} duplicates missed by the modelled reviewer in the published dataset "
                         f"({rejected} rejected, {undecided} undecided); {m30} of {t30} across 30 seeds; missed ones proceed as normal orders")
