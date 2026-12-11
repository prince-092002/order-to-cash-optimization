"""CR-01 duplicate hold tests. Each test names its DH id; all are 'meta' (they cover no AC in docs/requirements.md)."""
import hashlib
import sqlite3

import pandas as pd
import pytest

import hold as H

RAW = H.ROOT / "data" / "raw"
T0, T1 = "2026-01-05 09:00:00", "2026-01-06 09:00:00"
pytestmark = pytest.mark.meta


def orders(*rows):
    """rows: (order_id, customer, po, order_ts, value)"""
    return pd.DataFrame(rows, columns=["order_id", "customer_id", "po_number", "order_ts", "order_value"])


def dec(oid="B", verdict="Confirmed duplicate", reason="checked", by="A. Person", ts=T1):
    return pd.DataFrame([dict(order_id=oid, verdict=verdict, reason=reason, decided_by=by, decided_ts=ts)])


PAIR = orders(("A", "C1", "P1", T0, "100.00"), ("B", "C1", "P1", T1, "100.00"))


def held_pair():
    return H.find_suspected(PAIR)


def decide(d):
    h, log = H.apply_decisions(held_pair(), d)
    return dict(zip(h.order_id, h.status)), log


def test_DH01_duplicate_held_original_untouched():
    h = held_pair()
    assert list(h.order_id) == ["B"] and h.original_order_id[0] == "A" and h.status[0] == H.HELD
    st = dict(zip(h.order_id, h.status))
    assert not H.can_release("B", st) and not H.can_release("B", st, manual_approvals=["B"])
    assert "A" not in st  # the hold leaves the original's status alone
    assert H.can_release("A", {**st, "A": "Auto-approved"})


def test_DH01_three_identical_orders():
    h = H.find_suspected(orders(("A", "C", "P", T0, "5"), ("B", "C", "P", T1, "5.00"), ("C", "C", "P", "2026-01-07 09:00:00", "5.0")))
    assert list(h.order_id) == ["B", "C"] and set(h.original_order_id) == {"A"}


def test_DH01_tie_on_time_lower_id_is_original():
    h = H.find_suspected(orders(("B", "C", "P", T0, "5"), ("A", "C", "P", T0, "5")))
    assert list(h.order_id) == ["B"] and h.original_order_id[0] == "A"


def test_DH01_value_format_and_spaces_and_case_match():
    h = H.find_suspected(orders(("A", "c1", "po-1", T0, "100"), ("b", " C1 ", "PO-1 ", T1, "100.00")))
    assert list(h.order_id) == ["B"]


def test_DH01_near_values_do_not_match():
    assert H.find_suspected(orders(("A", "C", "P", T0, "100.00"), ("B", "C", "P", T1, "100.01"))).empty


@pytest.mark.parametrize("d", [
    dec(verdict=""), dec(verdict="Maybe"), dec(reason=" "), dec(by=""), dec(by="SYSTEM-AUTO"), dec(by="system-auto"),
    dec(ts=""), dec(ts="not a time"), dec(ts="2026-01-06 08:59:59"), dec(oid="ZZZ"),
], ids=["no-verdict", "unknown-verdict", "no-reason", "no-person", "SYSTEM-AUTO", "system-auto-case", "no-time", "bad-time", "before-order", "unknown-order"])
def test_DH02_incomplete_decision_ignored_and_logged(d):
    st, log = decide(d)
    assert st["B"] == H.HELD
    assert log.outcome.tolist() == ["ignored"] and log.why[0]


def test_DH02_complete_decision_accepted_time_equal_to_order_ok():
    st, log = decide(dec(verdict="not a duplicate", ts=T1))
    assert st["B"] == H.PENDING and log.outcome.tolist() == ["accepted"]


def test_DH02_contradictory_decisions_leave_order_held():
    st, log = decide(pd.concat([dec(), dec(verdict="Not a duplicate")]))
    assert st["B"] == H.HELD and set(log.outcome) == {"ignored"} and "contradictory" in log.why[0]


def test_DH02_same_decision_twice_is_not_contradictory():
    st, _ = decide(pd.concat([dec(), dec()]))
    assert st["B"] == H.REJECTED


def test_DH03_confirmed_duplicate_rejected_never_released():
    st, _ = decide(dec())
    assert st["B"] == H.REJECTED and not H.can_release("B", st, ["B"])


def test_DH04_not_a_duplicate_pending_review_never_auto_approved():
    st, _ = decide(dec(verdict="Not a duplicate"))
    assert st["B"] == H.PENDING
    assert not H.can_release("B", st)            # no manual approval: not released
    assert H.can_release("B", st, ["b "])        # a person still has to approve it


def test_DH05_manual_approval_cannot_release_held_or_confirmed():
    st, _ = decide(dec(oid="ZZZ"))
    assert not H.can_release("B", st, ["B"])
    st, _ = decide(dec())
    assert not H.can_release("B", st, ["B"])


@pytest.mark.parametrize("row", [
    ("B", "", "P1", T1, "100.00"), ("B", "C1", "", T1, "100.00"), ("B", "C1", "P1", T1, ""), ("B", "C1", "P1", T1, "-5"),
    ("B", "C1", "P1", T1, "abc"), ("B", "C1", "P1", T1, "0"), ("B", "C1", "P1", T1, "nan"),
], ids=["no-customer", "no-po", "no-value", "negative", "non-numeric", "zero", "nan"])
def test_DH06_missing_or_invalid_key_is_on_hold_and_cannot_be_cleared(row):
    h = H.find_suspected(orders(("A", "C1", "P1", T0, "100.00"), row))
    assert list(h.order_id) == ["B"] and h.status[0] == H.ON_HOLD
    h2, log = H.apply_decisions(h, dec(verdict="Not a duplicate"))
    assert h2.status[0] == H.ON_HOLD and log.outcome.tolist() == ["ignored"] and "DH-06" in log.why[0]
    assert not H.can_release("B", dict(zip(h2.order_id, h2.status)), ["B"])


def test_DH07_time_never_releases_held_order():
    st, _ = decide(dec(ts="2099-01-01 00:00:00", oid="ZZZ"))
    assert st["B"] == H.HELD and not H.can_release("B", st, ["B"])
    assert "Finance Controller" in H.ESCALATION and "1 working day" in H.ESCALATION


@pytest.fixture(scope="module")
def inputs():
    return [RAW / "orders.csv", RAW / "approvals.csv", H.HERE / "decisions.csv"]


def sha(paths):
    return [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]


def test_DH08_rerun_identical_and_inputs_unchanged(inputs, tmp_path):
    before = sha(inputs)
    for d in ("a", "b"):
        H.run(*inputs, tmp_path / d, with_seeds=False)
    assert sha(inputs) == before
    for f in ("held_orders.csv", "summary.csv", "decision_log.csv"):
        assert (tmp_path / "a" / f).read_bytes() == (tmp_path / "b" / f).read_bytes()
    assert "timestamp" not in (tmp_path / "a" / "summary.csv").read_text()


def test_published_data_all_34_stay_held_and_match_sql(inputs, tmp_path):
    """DH-01 / DH-02 on data/o2c.db: no decisions invented, same 34 ids as SQL is_duplicate."""
    held, summ, log = H.run(*inputs, tmp_path, with_seeds=False)
    db = sqlite3.connect(f"file:{H.ROOT / 'data' / 'o2c.db'}?mode=ro", uri=True)
    sql = {r[0] for r in db.execute("SELECT order_id FROM fact_order WHERE is_duplicate = 1")}
    db.close()
    assert len(sql) == 34 and set(held[held.status == H.HELD].order_id) == sql
    assert held.status.eq(H.HELD).all() and log.empty
    assert summ.original_run_released_without_decision[0] == 1 and summ.with_hold_released_without_decision[0] == 0


def test_DH01_published_and_30_seeds_summary(inputs, tmp_path):
    _, summ, _ = H.run(*inputs, tmp_path)
    tot = summ[summ.dataset == "seeds_total"].iloc[0]
    assert len(summ) == 32 and tot.original_run_released_without_decision > 0
    assert tot.with_hold_released_without_decision == 0
    assert (summ.with_hold_released_without_decision == 0).all()


def test_DH01_known_limit_typo_changed_value_split_not_matched():
    """Known limit (spec 'Honest limits'): only exact copies match."""
    h = H.find_suspected(orders(
        ("A", "C", "P-100", T0, "100.00"), ("B", "C", "P-1OO", T1, "100.00"),             # PO typo
        ("C", "C", "P-100", T1, "100.50"),                                                 # changed value
        ("D", "C", "P-100", T1, "40.00"), ("E", "C", "P-100", T1, "60.00")))               # split order
    assert h.empty


def test_gate_removed_is_detected(monkeypatch):
    """Proof the gate tests can fail: if a held status counted as releasable, the DH-01/03/05 assertions would be false."""
    st = {"B": H.HELD}
    assert not H.can_release("B", st, ["B"])
    monkeypatch.setattr(H, "RELEASABLE", {H.HELD})
    assert H.can_release("B", st)


# regressions from independent testing (D-01 to D-07)
def test_DH02_time_zones_and_missing_columns_do_not_crash():
    assert decide(dec(ts="2026-01-06T09:00:00+00:00"))[0]["B"] == H.REJECTED
    st, log = decide(dec().drop(columns="reason"))
    assert st["B"] == H.HELD and log.why[0] == "reason missing"


@pytest.mark.parametrize("value", ["100.004", "0.004", "1,000.00"])
def test_DH06_values_finer_than_a_cent_or_unreadable_are_not_rounded(value):
    h = H.find_suspected(orders(("A", "C1", "P1", T0, "100.00"), ("B", "C1", "P1", T1, value)))
    assert dict(zip(h.order_id, h.status)) == {"B": H.ON_HOLD}


def test_DH01_copy_of_an_on_hold_order_is_held():
    h = H.find_suspected(orders(("A", "C1", "P1", T0, "100"), ("A", "C1", "P1", T0, "100"), ("B", "C1", "P1", T1, "100")))
    assert dict(zip(h.order_id, h.status)) == {"A": H.ON_HOLD, "B": H.HELD}


def test_DH06_repeated_order_number_is_on_hold_and_cannot_be_cleared():
    h = H.find_suspected(orders(("B", "C1", "P1", T0, "100"), ("B", "C1", "P1", T1, "100")))
    assert h.status.tolist() == [H.ON_HOLD] * 2
    h2, log = H.apply_decisions(h, dec(verdict="Not a duplicate"))
    assert h2.status.tolist() == [H.ON_HOLD] * 2 and log.outcome.tolist() == ["ignored"]


@pytest.mark.parametrize("ts", ["", "not a time", None])
def test_DH06_original_with_unreadable_time_is_the_one_on_hold(ts):
    h = H.find_suspected(orders(("A", "C1", "P1", ts, "100"), ("B", "C1", "P1", T1, "100")))
    assert dict(zip(h.order_id, h.status)) == {"A": H.ON_HOLD, "B": H.HELD}


@pytest.mark.parametrize("blank", ["nan", "None", "NULL", "N/A", None, float("nan")])
def test_DH06_blank_markers_are_not_real_values(blank):
    h = H.find_suspected(orders(("A", blank, "P1", T0, "100"), ("B", "C1", blank, T1, "100")))
    assert h.status.tolist() == [H.ON_HOLD] * 2
    assert decide(dec(by=blank))[0]["B"] == H.HELD and decide(dec(reason=blank))[0]["B"] == H.HELD


@pytest.mark.parametrize("by", ["SYSTEM_AUTO", "System Auto", "SYSTEM-AUTO.", "."])
def test_DH02_system_or_symbol_is_not_a_person(by):
    assert decide(dec(by=by))[0]["B"] == H.HELD


@pytest.mark.parametrize("oid", ["Z", "", None, "ORD-0116"])
def test_DH05_gate_fails_closed_for_unknown_orders(oid):
    assert not H.can_release(oid, {"b": H.HELD}, [oid]) and not H.can_release("B", {"b": H.HELD}, None)
