"""CR-01 duplicate hold (docs/requirements.md, section 15).

Suspected duplicates (same customer, PO number and value as an earlier order) are held until a
complete, named decision is recorded. Reads data/raw and decisions.csv, never writes to them.
Run: python duplicate-control/hold.py
"""
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
HELD, ON_HOLD, REJECTED, PENDING = "Duplicate investigation", "On hold", "Rejected after review", "Pending review"
VERDICTS = {"confirmed duplicate": REJECTED, "not a duplicate": PENDING}
RELEASABLE = {"Auto-approved", "Approved after review"}  # everything else is kept back
BLANK = {"", "NAN", "NONE", "NULL", "N/A", "NAT"}
ESCALATION = "Finance Controller after 1 working day"
DEC_COLS = ["order_id", "verdict", "reason", "decided_by", "decided_ts"]
LOG_COLS = DEC_COLS + ["outcome", "why"]
KEY = ["customer_id", "po_number", "value"]


def norm_id(x):
    t = str(x).strip().upper()
    return "" if t in BLANK else t


def to_time(x):
    """Unreadable times become NaT; a time zone, if given, is converted to UTC."""
    return pd.to_datetime(x, errors="coerce", format="mixed", utc=True)


def norm_value(v):
    """Exact two-decimal text ('100' and '100.00' both give '100.00'), or None if missing, not positive, or finer than a cent."""
    try:
        d = Decimal(str(v).strip())
    except InvalidOperation:
        return None
    if not d.is_finite() or d <= 0 or d != round(d, 2):
        return None
    return f"{d:.2f}"


def find_suspected(orders):
    """Held orders: 'Duplicate investigation' (matches an earlier order) and 'On hold' (a needed field is missing, invalid or repeated)."""
    o = pd.DataFrame({"order_id": orders.order_id.map(norm_id), "customer_id": orders.customer_id.map(norm_id),
                      "po_number": orders.po_number.map(norm_id), "value": orders.order_value.map(norm_value),
                      "order_ts": to_time(orders.order_ts), "raw_value": orders.order_value})
    nokey = (o.customer_id == "") | (o.po_number == "") | o.value.isna() | (o.order_id == "")
    bad = nokey | o.order_ts.isna() | o.order_id.duplicated(keep=False)
    ok = o[~nokey].sort_values(["order_ts", "order_id"], na_position="first")  # earliest first, tie: lower order id; a copy of an on-hold order is held too
    ok = ok.assign(original_order_id=ok.groupby(KEY).order_id.transform("first"))
    dup = ok[~bad[ok.index] & (ok.order_id != ok.original_order_id)].assign(status=HELD)
    dup["reason"] = "Same customer, PO number and value as " + dup.original_order_id
    miss = o[bad].assign(original_order_id="", status=ON_HOLD, reason="Order number, customer, PO number, value or order time is missing, invalid or repeated")
    h = pd.concat([dup, miss]).sort_values("order_id")
    h["order_value"] = h.value.fillna(h.raw_value.astype(str))
    return h[["order_id", "original_order_id", "customer_id", "po_number", "order_value", "status", "reason", "order_ts"]].reset_index(drop=True)


def _refusal(d, held):
    """Why a decision row is not accepted, or '' if it is complete and valid (DH-02, DH-06)."""
    oid = norm_id(d.order_id)
    if oid not in held.index:
        return "order is not a suspected duplicate"
    if held.status[oid] == ON_HOLD:
        return "DH-06: order has a missing, invalid or repeated field and cannot be cleared"
    if str(d.verdict).strip().lower() not in VERDICTS:
        return "unknown verdict"
    if not re.search(r"\w", norm_id(d.reason)):
        return "reason missing"
    who = re.sub(r"[\W_]", "", norm_id(d.decided_by))
    if not who:
        return "decided_by missing"
    if who == "SYSTEMAUTO":
        return "SYSTEM-AUTO is not a named person"
    ts = to_time(str(d.decided_ts).strip() or None)
    if pd.isna(ts):
        return "decided_ts missing or not a time"
    if not ts >= held.order_ts[oid]:
        return "decision time is before the order was received"
    return ""


def apply_decisions(held, decisions):
    """Returns (held with updated status, decision log). Contradictory valid decisions leave the order held."""
    held, rows, verdicts = held.copy(), [], {}
    idx = held.drop_duplicates("order_id").set_index("order_id")
    for d in decisions.reindex(columns=DEC_COLS, fill_value="").itertuples(index=False):
        why = _refusal(d, idx)
        rows.append({**d._asdict(), "outcome": "ignored" if why else "accepted", "why": why})
        if not why:
            verdicts.setdefault(norm_id(d.order_id), set()).add(VERDICTS[str(d.verdict).strip().lower()])
    for r in rows:
        if r["outcome"] == "accepted" and len(verdicts[norm_id(r["order_id"])]) > 1:
            r["outcome"], r["why"] = "ignored", "contradictory decisions; order stays held"
    final = {o: next(iter(v)) for o, v in verdicts.items() if len(v) == 1}
    held["status"] = [final.get(o, s) for o, s in zip(held.order_id, held.status)]
    return held, pd.DataFrame(rows, columns=LOG_COLS)


def can_release(order_id, statuses, manual_approvals=()):
    """The gate (DH-01/03/05/06/07). No time argument: time never releases a held order.
    Fails closed: pass the status of every order; an unknown order is kept back. Pending review needs a manual approval."""
    oid = norm_id(order_id)
    status = {norm_id(k): v for k, v in statuses.items()}.get(oid)
    return status in RELEASABLE or (status == PENDING and oid in {norm_id(a) for a in manual_approvals or ()})


def released_without_decision(found_ids, held, manual_approvals):
    """Suspected duplicates released although no accepted decision is recorded, when a reviewer approves every one."""
    statuses = dict(zip(held.order_id, held.status))
    return sum(can_release(o, statuses, manual_approvals) and statuses[o] == HELD for o in found_ids)


def original_decisions(approvals):
    a = approvals.assign(order_id=approvals.order_id.map(norm_id)).sort_values("decision_ts", kind="stable")
    return a.groupby("order_id").decision.last()


def _row(name, n, held, rel_orig):
    found = held[held.status != ON_HOLD].order_id
    # with_hold: a manual approval is attempted on every suspected duplicate. Zero is by design, a check on the gate, not a finding
    return dict(dataset=name, orders=n, duplicates_found=len(found), original_run_released_without_decision=rel_orig,
                with_hold_released_without_decision=released_without_decision(set(found), held, set(found)))


def seed_rows():
    sys.path.insert(0, str(ROOT / "src"))
    import generate as G  # read-only imports, mirrors tests/conftest.py
    import simulate as S
    P = G.Params()
    sim, rows = S.Sim(P), []
    for sd in range(P("seed_first"), P("seed_last") + 1):
        lat = G.draw_latents(sd, P)
        O, rej = lat["orders"], sim.simulate(lat)["rej"]
        held = find_suspected(O.astype({"order_ts": str}))
        found = O.order_id.map(norm_id).isin(held[held.status == HELD].order_id)
        rows.append(_row(f"seed_{sd}", len(O), held, int((found.to_numpy() & ~rej).sum())))
    return rows


def run(orders_path, approvals_path, decisions_path, out_dir, with_seeds=True):
    rd = lambda p: pd.read_csv(p, dtype=str, keep_default_na=False)
    orders, approvals, decisions = rd(orders_path), rd(approvals_path), rd(decisions_path)
    held, log = apply_decisions(find_suspected(orders), decisions)
    orig = original_decisions(approvals)
    held["original_run_decision"] = held.order_id.map(orig).fillna("none")
    held["escalation"] = held.status.isin([HELD, ON_HOLD]).map({True: ESCALATION, False: ""})
    found = held[held.status != ON_HOLD]
    rows = [_row("published", len(orders), held, int((found.original_run_decision == "approved").sum()))]
    if with_seeds:
        rows += seed_rows()
        s = pd.DataFrame(rows[1:])
        rows.append({"dataset": "seeds_total", **s.drop(columns="dataset").sum().to_dict()})
    out = Path(out_dir)
    out.mkdir(exist_ok=True, parents=True)
    kw = dict(index=False, lineterminator="\n")
    held.drop(columns="order_ts").to_csv(out / "held_orders.csv", **kw)
    pd.DataFrame(rows).to_csv(out / "summary.csv", **kw)
    log.to_csv(out / "decision_log.csv", **kw)
    return held, pd.DataFrame(rows), log


if __name__ == "__main__":
    h, s, lg = run(ROOT / "data/raw/orders.csv", ROOT / "data/raw/approvals.csv", HERE / "decisions.csv", HERE / "outputs")
    print(h.status.value_counts().to_string())
    print(s.iloc[[0, -1]].to_string(index=False))
    print("decisions read:", len(lg), "| accepted:", int((lg.outcome == "accepted").sum()))
