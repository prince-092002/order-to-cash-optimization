"""Independent check of the CR-02 flow output.

python check_results.py                       write expected_results.csv from orders.csv + decisions.csv
python check_results.py RUN1_FOLDER           compare exported results.csv, auditlog.csv, summary.csv
python check_results.py RUN1_FOLDER RUN2_FOLDER   also compare a repeat run on the same input
python check_results.py RUN_FOLDER --previous PREV_FOLDER [--inputs INPUTS_FOLDER]
                                              check one run against the results held before it
python check_results.py --self-test           hand-written expectations
"""
import csv
import re
import sys
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
MISSING = {"", "NAN", "NONE", "NULL", "N/A", "NAT"}
MONEY = re.compile(r"^\d+(\.\d{1,2})?$")
TIME = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$")
VERDICTS = {"Approve", "Reject", "Confirmed duplicate", "Not a duplicate"}
FINAL = ("Auto-approved", "Approved after review", "Rejected after review")
SUMMARY_COLS = {
    "auto_approved": "Auto-approved", "pending_review": "Pending review",
    "approved_after_review": "Approved after review", "rejected_after_review": "Rejected after review",
    "on_hold": "On hold", "duplicate_investigation": "Duplicate investigation",
}


def clean(v):
    return (v or "").strip()


def missing(v):
    return clean(v).upper() in MISSING


def when(v):
    v = clean(v)
    if not TIME.match(v):
        return None
    try:
        return datetime.strptime(v, "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def read(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def complete(d, order_ts):
    ts = when(d["decided_ts"])
    return (clean(d["decision"]) in VERDICTS and not missing(d["reason"])
            and not missing(d["decided_by"]) and clean(d["decided_by"]).upper() != "SYSTEM-AUTO"
            and ts is not None and (order_ts is None or ts >= order_ts))


def evaluate(orders, decisions, prev=None):
    """Return one dict per order row, in input order. prev: reported id -> previous Results row."""
    prev = prev or {}
    raw_ids = [clean(o["order_id"]) for o in orders]
    id_count = Counter(i for i in raw_ids if not missing(i))
    seen, latest, out = set(), None, []
    keys = []
    for o in orders:
        c, po, v = clean(o["customer_id"]), clean(o["po_number"]), clean(o["order_value"])
        keys.append(None if missing(c) or missing(po) or not MONEY.match(v) else (c.upper(), po.upper(), Decimal(v)))
    oids = [f"ROW-{i + 2}" if missing(r) else f"{r} (row {i + 2})" if id_count[r] > 1 else r
            for i, r in enumerate(raw_ids)]
    approved = [(j, k) for j, k in enumerate(keys)
                if k and prev.get(oids[j], {}).get("status") in ("Auto-approved", "Approved after review")]
    for idx, o in enumerate(orders):
        n = idx + 2
        raw = raw_ids[idx]
        cust, po, flag = clean(o["customer_id"]), clean(o["po_number"]), clean(o["entry_flag"])
        val, credit = clean(o["order_value"]), clean(o["credit_limit"])
        ots = when(o["order_ts"])
        ok_val = bool(MONEY.match(val)) and Decimal(val) > 0
        oid, fail = raw, None
        if missing(raw):
            oid, fail = f"ROW-{n}", "order id missing"
        elif id_count[raw] > 1:
            oid, fail = f"{raw} (row {n})", "order id repeated"
        elif missing(cust):
            fail = "customer missing"
        elif missing(po):
            fail = "PO missing"
        elif not ok_val:
            fail = "bad value"
        elif ots is None:
            fail = "bad time"
        elif latest is not None and ots < latest:
            fail = "time out of sequence"
        elif flag not in ("Y", "N"):
            fail = "bad flag"
        key = keys[idx]
        p = prev.get(oid)
        sticky = bool(p) and re.search(r"\bDUPLICATE\b", p["reason"]) is not None
        corrected = bool(p) and (p["status"] == "On hold" or "DATA_CORRECTED" in p["reason"])
        dup = (fail is None and (key in seen or any(j != idx and k == key for j, k in approved))) or sticky
        if key:
            seen.add(key)
        if ots and (latest is None or ots > latest):
            latest = ots
        if p and p["status"] in FINAL:
            out.append({"order_id": oid, "status": p["status"], "reason": p["reason"], "role": p["role"],
                        "eligible": True, "carried": True})
            continue
        codes = []
        if fail is None:
            if Decimal(val) > Decimal("2500.00"):
                codes.append("VALUE_OVER_LIMIT")
            if flag == "Y":
                codes.append("FLAGGED")
            if not MONEY.match(credit):
                codes.append("NO_CREDIT_DATA")
            if corrected:
                codes.append("DATA_CORRECTED")
            if dup:
                codes.append("DUPLICATE")
        if fail:
            status, reason = "On hold", "INVALID_DATA: " + fail + ("; DUPLICATE" if sticky else "")
        elif not codes:
            status, reason = "Auto-approved", "All four conditions met"
        else:
            status, reason = ("Duplicate investigation" if dup else "Pending review"), "; ".join(codes)
        eligible = fail is None and not codes
        by_role = "Credit Controller" if flag == "Y" and fail is None else "Order Desk"
        if status != "Auto-approved" and not missing(raw):
            mine = [d for d in decisions if clean(d["order_id"]) == raw]
            good = [d for d in mine if complete(d, ots)]
            kinds = {clean(d["decision"]) for d in good}
            note = ""
            if not good:
                note = "decision ignored: incomplete" if mine else ""
            elif status == "On hold":
                note = "decision refused: fix the data first"
            else:
                cleared = None
                if status == "Duplicate investigation":
                    if "Confirmed duplicate" in kinds and "Not a duplicate" in kinds:
                        note = "decision refused: contradictory"
                    elif "Confirmed duplicate" in kinds:
                        status, reason = "Rejected after review", "Confirmed duplicate"
                    elif "Not a duplicate" in kinds:
                        status = "Pending review"
                        cleared = max(when(d["decided_ts"]) for d in good if clean(d["decision"]) == "Not a duplicate")
                    else:
                        note = "decision refused: duplicate not resolved"
                if status == "Pending review":
                    approves = [d for d in good if clean(d["decision"]) == "Approve"]
                    live_d = [d for d in approves if cleared is None or when(d["decided_ts"]) >= cleared]
                    fixed_at = None
                    if "DATA_CORRECTED" in codes and p:
                        try:
                            fixed_at = datetime.strptime(clean(p.get("updated_ts")), "%Y-%m-%d %H:%M:%S")
                        except ValueError:
                            pass
                    live = [d for d in live_d if fixed_at is None or when(d["decided_ts"]) >= fixed_at]
                    rejects = [d for d in good if clean(d["decision"]) == "Reject"]
                    if live and rejects:
                        note = "decision refused: contradictory"
                    elif live:
                        d = max(live, key=lambda x: when(x["decided_ts"]))
                        status = "Approved after review"
                        reason = f"Approved by {clean(d['decided_by'])}: {clean(d['reason'])}"
                    elif rejects:
                        d = rejects[0]
                        status = "Rejected after review"
                        reason = f"Rejected by {clean(d['decided_by'])}: {clean(d['reason'])}"
                    elif approves:
                        note = ("decision refused: approved before the data was fixed" if live_d
                                else "decision refused: approved before the duplicate was resolved")
            if note:
                reason += " | " + note
        role = "SYSTEM-AUTO" if status == "Auto-approved" else by_role
        out.append({"order_id": oid, "status": status, "reason": reason, "role": role, "eligible": eligible, "carried": False})
    return out


def expected():
    return evaluate(read(HERE / "orders.csv"), read(HERE / "decisions.csv"))


def check_one(folder):
    return check_run(folder, {e["order_id"]: e for e in expected()})


def check_summary(summary, res, n_orders):
    errs = []
    s = summary[-1]
    counts = Counter(g["status"] for g in res)
    try:
        if int(s["orders_read"]) != n_orders:
            errs.append(f"summary: orders_read {s['orders_read']} != {n_orders} input rows")
        for col, status in SUMMARY_COLS.items():
            if int(s[col]) != counts[status]:
                errs.append(f"summary: {col} {s[col]} != {counts[status]} in results")
    except (ValueError, KeyError) as ex:
        errs.append(f"summary: unreadable ({ex!r})")
    return errs


def check_run(folder, exp, prev=None):
    errs = []
    res = read(folder / "results.csv")
    audit = read(folder / "auditlog.csv")
    summary = read(folder / "summary.csv")
    got = {}
    for r in res:
        if r["order_id"] in got:
            errs.append(f"results: {r['order_id']} appears twice")
        got[r["order_id"]] = r
    for oid in sorted(set(exp) - set(got)):
        errs.append(f"results: missing order {oid}")
    for oid in sorted(set(got) - set(exp)):
        errs.append(f"results: unexpected order {oid}")
    for oid, e in exp.items():
        g = got.get(oid)
        for col in ("status", "reason", "role"):
            if g and g[col] != e[col]:
                errs.append(f"results: {oid} {col}: expected {e[col]!r}, got {g[col]!r}")
    last = {}
    for a in audit:
        last[a["order_id"]] = a
    for oid, g in got.items():
        a = last.get(oid)
        if a is None:
            errs.append(f"auditlog: no row for {oid}")
        elif (a["new_status"], a["reason"], a["role"]) != (g["status"], g["reason"], g["role"]):
            errs.append(f"auditlog: latest row for {oid} does not match its result")
    for oid, g in got.items():
        if g["status"] == "Auto-approved" and not (oid in exp and exp[oid]["eligible"]):
            errs.append(f"auto-approval not allowed for {oid}")
    if not summary:
        errs.append("summary: no rows")
    else:
        errs += check_summary(summary, res, len(exp))
        if prev is None and len(summary) == 1 and summary[0].get("already_final_skipped") != "0":
            errs.append("summary: first run must skip 0 orders")
    return errs


def check_previous(folder, prev_folder, inputs):
    """One run, checked against the Results, AuditLog and Summary held before it."""
    prev_res, prev_audit, prev_sum = (read(prev_folder / f) for f in ("results.csv", "auditlog.csv", "summary.csv"))
    prev = {r["order_id"]: r for r in prev_res}
    orders = read(inputs / "orders.csv")
    exp_rows = evaluate(orders, read(inputs / "decisions.csv"), prev)
    exp = {e["order_id"]: e for e in exp_rows}
    errs = check_run(folder, exp, prev)
    got = {r["order_id"]: r for r in read(folder / "results.csv")}
    audit, summary = read(folder / "auditlog.csv"), read(folder / "summary.csv")
    for oid, p in prev.items():
        if p["status"] in FINAL and oid in got and (got[oid]["status"], got[oid]["reason"], got[oid]["role"]) != (
                p["status"], p["reason"], p["role"]):
            errs.append(f"final order {oid} was changed")
    for oid, e in exp.items():
        p = prev.get(oid)
        if p and oid in got and (p["status"], p["reason"]) == (e["status"], e["reason"]) \
                and got[oid]["updated_ts"] != p["updated_ts"]:
            errs.append(f"results: {oid} updated_ts rewritten without a change")
    if audit[:len(prev_audit)] != prev_audit:
        errs.append("auditlog: earlier rows changed")
    new = audit[len(prev_audit):]
    changed = [oid for oid, e in exp.items() if oid not in prev
               or (prev[oid]["status"], prev[oid]["reason"]) != (e["status"], e["reason"])]
    if Counter(a["order_id"] for a in new) != Counter(changed):
        errs.append(f"auditlog: new rows for {sorted(Counter(a['order_id'] for a in new).elements())}, "
                    f"expected exactly one each for {sorted(changed)}")
    for a in new:
        e = exp.get(a["order_id"])
        if e and (a["old_status"], a["new_status"], a["reason"], a["role"]) != (
                prev.get(a["order_id"], {}).get("status", ""), e["status"], e["reason"], e["role"]):
            errs.append(f"auditlog: new row for {a['order_id']} has the wrong old/new status, reason or role")
    if len(summary) != len(prev_sum) + 1:
        errs.append(f"summary: {len(summary)} rows, expected {len(prev_sum) + 1}")
    else:
        if summary[:-1] != prev_sum:
            errs.append("summary: earlier rows changed")
        skipped = sum(1 for p in prev.values() if p["status"] in FINAL)
        if summary[-1]["already_final_skipped"] != str(skipped):
            errs.append(f"summary: already_final_skipped {summary[-1]['already_final_skipped']} != {skipped}")
    return errs


def check_repeat(f1, f2):
    errs = check_one(f2)
    strip = lambda rows: [{k: v for k, v in r.items() if k != "updated_ts"} for r in rows]
    if strip(read(f1 / "results.csv")) != strip(read(f2 / "results.csv")):
        errs.append("repeat run: results changed")
    if read(f1 / "auditlog.csv") != read(f2 / "auditlog.csv"):
        errs.append("repeat run: auditlog changed")
    s1, s2 = read(f1 / "summary.csv"), read(f2 / "summary.csv")
    if len(s2) != len(s1) + 1:
        errs.append(f"repeat run: summary has {len(s2)} rows, expected {len(s1) + 1}")
    elif s2[:-1] != s1:
        errs.append("repeat run: earlier summary rows changed")
    else:
        final = sum(1 for r in read(f1 / "results.csv") if r["status"] in FINAL)
        if s2[-1]["already_final_skipped"] != str(final):
            errs.append(f"repeat run: already_final_skipped {s2[-1]['already_final_skipped']} != {final}")
    return errs


def self_test():
    def o(i, c="C1", p="P1", t="2026-03-02 08:00", v="100.00", cr="500.00", f="N"):
        return dict(order_id=i, customer_id=c, po_number=p, order_ts=t, order_value=v, credit_limit=cr, entry_flag=f)

    def d(i, k, r="why", by="Order Desk 1", t="2026-03-03 09:00"):
        return dict(order_id=i, decision=k, reason=r, decided_by=by, decided_ts=t)

    def run(orders, decs=(), prev=None):
        prev = {k: dict(status=v[0], reason=v[1], role=v[2], updated_ts=(v + ("",))[3]) for k, v in (prev or {}).items()}
        return [(x["status"], x["reason"], x["role"]) for x in evaluate(orders, list(decs), prev)]

    assert run([o("A", v="2500.00")]) == [("Auto-approved", "All four conditions met", "SYSTEM-AUTO")]
    assert run([o("A", v="2500.01")]) == [("Pending review", "VALUE_OVER_LIMIT", "Order Desk")]
    assert run([o("A", f="Y", cr="")]) == [("Pending review", "FLAGGED; NO_CREDIT_DATA", "Credit Controller")]
    assert run([o("A", v="1.005")])[0][:2] == ("On hold", "INVALID_DATA: bad value")
    assert run([o("")])[0][1] == "INVALID_DATA: order id missing"
    assert run([o("A", t="2026-13-40 10:00")])[0][1] == "INVALID_DATA: bad time"
    assert run([o("A", p="NaT")])[0][1] == "INVALID_DATA: PO missing"
    # copy of an earlier row, PO in other case, value 100 = 100.00
    two = [o("A"), o("B", p=" p1 ", v="100")]
    assert run(two)[1] == ("Duplicate investigation", "DUPLICATE", "Order Desk")
    assert run(two, [d("B", "Confirmed duplicate")])[1][:2] == ("Rejected after review", "Confirmed duplicate")
    assert run(two, [d("B", "Approve")])[1][1] == "DUPLICATE | decision refused: duplicate not resolved"
    assert run(two, [d("B", "Not a duplicate"), d("B", "Approve", "ok", "Order Desk 2")])[1][:2] == (
        "Approved after review", "Approved by Order Desk 2: ok")
    assert run([o("A", v="3000")], [d("A", "Reject", by="SYSTEM-AUTO")])[0][1] == (
        "VALUE_OVER_LIMIT | decision ignored: incomplete")
    assert run([o("A")], [d("A", "Reject")])[0][0] == "Auto-approved"
    # v2: sticky duplicate
    held = {"B": ("Duplicate investigation", "DUPLICATE", "Order Desk")}
    assert run([o("A"), o("B", p="P2")], prev=held)[1] == held["B"]  # edited copy stays held
    assert run([o("B")], prev=held)[0] == held["B"]  # original removed
    assert run([o("A"), o("B", v="")], prev=held)[1] == ("On hold", "INVALID_DATA: bad value; DUPLICATE", "Order Desk")
    assert run([o("A"), o("B", p="P2")])[1][0] == "Auto-approved"  # no history, no hold
    assert run([o("A"), o("B", c="c1")])[1][:2] == ("Duplicate investigation", "DUPLICATE")  # customer case ignored
    # v2: approvals against the clearance time (cleared at 10:00)
    two, nd = [o("A"), o("B")], d("B", "Not a duplicate", t="2026-03-03 10:00")
    stale = d("B", "Approve", "old", t="2026-03-03 09:00")
    assert run(two, [stale, nd])[1][:2] == (
        "Pending review", "DUPLICATE | decision refused: approved before the duplicate was resolved")
    assert run(two, [d("B", "Approve", "same", t="2026-03-03 10:00"), nd])[1][:2] == (
        "Approved after review", "Approved by Order Desk 1: same")
    assert run(two, [stale, nd, d("B", "Approve", "new", t="2026-03-03 11:00")])[1][:2] == (
        "Approved after review", "Approved by Order Desk 1: new")
    assert run(two, [stale, nd, d("B", "Reject", "no", t="2026-03-03 10:30")])[1][:2] == (
        "Rejected after review", "Rejected by Order Desk 1: no")
    # v4: corrected data never auto-approves
    fixed = {"B": ("On hold", "INVALID_DATA: bad value", "Order Desk", "2026-03-03 11:00:00")}
    assert run([o("B")], prev=fixed)[0] == ("Pending review", "DATA_CORRECTED", "Order Desk")
    assert run([o("B")], prev={"B": ("Pending review", "DATA_CORRECTED", "Order Desk")})[0][:2] == (
        "Pending review", "DATA_CORRECTED")  # next run: still held back
    assert run([o("B", v="3000")], prev=fixed)[0][1] == "VALUE_OVER_LIMIT; DATA_CORRECTED"
    later = {"B": fixed["B"], "C": ("Auto-approved", "All four conditions met", "SYSTEM-AUTO")}
    r = run([o("B"), o("C", c="c1", p="p1")], prev=later)  # C is later, same customer, PO and value
    assert r[0][:2] == ("Duplicate investigation", "DATA_CORRECTED; DUPLICATE")
    assert r[1] == later["C"]  # final order never changed
    kept = {"B": ("Pending review", "DATA_CORRECTED", "Order Desk", "2026-03-03 11:00:00")}
    assert run([o("B")], [d("B", "Approve", "early", t="2026-03-03 10:00")], kept)[0][:2] == (
        "Pending review", "DATA_CORRECTED | decision refused: approved before the data was fixed")
    assert run([o("B")], [d("B", "Approve", "late", t="2026-03-03 11:01")], kept)[0][:2] == (
        "Approved after review", "Approved by Order Desk 1: late")
    assert run([o("B", v="9999")], prev={"C": later["C"], "B": ("Approved after review", "x", "Order Desk")})[0] == (
        "Approved after review", "x", "Order Desk")
    print("self-test OK")


def main(argv):
    if argv == ["--self-test"]:
        return self_test()
    if not argv:
        with open(HERE / "expected_results.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["order_id", "status", "reason", "role"])
            w.writerows([[e["order_id"], e["status"], e["reason"], e["role"]] for e in expected()])
        return 0
    if "--previous" in argv:
        opt = dict(zip(argv[1::2], argv[2::2]))
        errs = check_previous(Path(argv[0]), Path(opt["--previous"]), Path(opt.get("--inputs", HERE)))
    else:
        folders = [Path(a) for a in argv[:2]]
        errs = check_one(folders[0]) if len(folders) == 1 else check_one(folders[0]) + check_repeat(*folders)
    for e in errs:
        print("MISMATCH:", e)
    print("FAIL" if errs else "OK")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
