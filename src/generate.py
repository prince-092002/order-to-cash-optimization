"""D3: synthetic AS-IS order-to-cash dataset. All numbers come from config/parameters.csv.

Callers: D4 simulation (draw_latents / Clock / queue helpers) and D5 SQL cleaning (reads data/raw/*.csv).
Usage: python src/generate.py [seed]
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FMT = "%Y-%m-%d %H:%M:%S"


class Params:
    def __init__(self, path=ROOT / "config" / "parameters.csv"):
        d = pd.read_csv(path, dtype=str, keep_default_na=False)
        self.t = {(r.name, r.scenario): r.value for r in d.itertuples()}

    def raw(self, name, scenario="all"):
        return self.t[(name, scenario)] if (name, scenario) in self.t else self.t[(name, "all")]

    def __call__(self, name, scenario="all"):
        v = self.raw(name, scenario)
        for f in (int, float):
            try:
                return f(v)
            except ValueError:
                pass
        return v

    def lst(self, name, cast=str, scenario="all"):
        return [cast(x) for x in self.raw(name, scenario).split(";")]


class Clock:
    """Working-hours clock: Mon-Fri, work_start..work_end; w = working hours since the epoch Monday."""

    def __init__(self, P):
        self.ws, self.we = P("work_start_hour"), P("work_end_hour")
        self.L = self.we - self.ws
        self.base = np.datetime64(P("calendar_epoch"), "D")

    def to_w(self, ts):
        d = np.datetime64(ts.date(), "D")
        h = ts.hour + ts.minute / 60
        if not np.is_busday(d):
            d, h = np.busday_offset(d, 0, roll="forward"), self.ws
        elif h < self.ws:
            h = self.ws
        elif h >= self.we:
            d, h = np.busday_offset(d, 1, roll="forward"), self.ws
        return int(np.busday_count(self.base, d)) * self.L + (h - self.ws)

    def from_w(self, w):
        k = int(w // self.L)
        r = w - k * self.L
        return (pd.Timestamp(np.busday_offset(self.base, k)) + pd.Timedelta(hours=self.ws + r)).round("min")


def next_bday(ts):
    return pd.Timestamp(np.busday_offset(np.datetime64(ts.date(), "D"), 1, roll="forward"))


def add_working_days(ts, n):
    """SLA clock (requirements s5): weekend start = Monday 00:00; deadline = same clock time n working days later."""
    ts = pd.Timestamp(ts)
    d = np.busday_offset(np.datetime64(ts.date(), "D"), 0, roll="forward")
    tod = ts - ts.normalize() if np.is_busday(np.datetime64(ts.date(), "D")) else pd.Timedelta(0)
    return pd.Timestamp(np.busday_offset(d, n)) + tod


def run_dates(kind, start, stop):
    days = pd.date_range(start, stop)
    if kind == "weekly_fri":
        d = days[days.weekday == 4]
    elif kind == "twice_monthly":
        d = days[(days.day == 15) | days.is_month_end]
    else:  # monthly_end
        d = days[days.is_month_end]
    return pd.DatetimeIndex(np.unique(np.busday_offset(d.values.astype("datetime64[D]"), 0, roll="backward")))


def lognorm(rng, median, sigma, n):
    return median * np.exp(sigma * rng.standard_normal(n))


# ---------------------------------------------------------------- latent draws (same for AS-IS and TO-BE)
def draw_latents(seed, P):
    """Per-order random draws for any seed. Scenario-agnostic: D4 reuses them for AS-IS and every TO-BE scenario."""
    rng = np.random.default_rng(seed)
    N, C = P("n_orders"), P("n_customers")
    A = ["Lakeshore", "Prairie", "Northgate", "Riverbend", "Summit", "Harbor", "Ironwood", "Bluestem", "Cedar", "Midway",
         "Fulton", "Wabash", "Kinzie", "Halsted", "Pullman", "Maple", "Granite", "Oakline", "Westfield", "Eastgate"]
    B = ["Plumbing", "Mechanical", "Heating", "Electric", "Builders", "Contracting", "Services", "Mechanicals",
         "Climate", "Pipe", "Industrial", "Home Systems", "Restoration", "Facilities", "Installations"]
    sfx = ["Inc.", "LLC", "Co.", "Group"]
    pick = rng.permutation(len(A) * len(B))[:C]
    cw = np.exp(P("customer_weight_sigma") * rng.standard_normal(C))
    cust = pd.DataFrame({
        "customer_id": [f"CUS-{i + 1:03d}" for i in range(C)],
        "customer_name": [f"{A[k // len(B)]} {B[k % len(B)]} {sfx[rng.integers(len(sfx))]}" for k in pick],
        "segment": rng.choice(P.lst("segments"), C),
        "region": rng.choice(P.lst("regions"), C, p=P.lst("region_weights", float)),
        "terms_days": rng.choice(P.lst("terms_values", int), C, p=P.lst("terms_weights", float)),
        "payment_run": rng.choice(P.lst("payment_runs"), C, p=P.lst("payment_run_weights", float)),
        "credit_limit": np.round(lognorm(rng, P("customer_credit_limit_median"), P("customer_credit_limit_sigma"), C), -3),
        "lateness_bias": np.clip(rng.normal(P("cust_lateness_mean"), P("cust_lateness_sd"), C),
                                 P("cust_lateness_min"), P("cust_lateness_max")),
    })
    wts = cw / cw.sum()
    end = pd.Timestamp(P("as_of_date")) + pd.Timedelta(days=1)
    days = pd.date_range(P("order_window_start"), P("as_of_date"))
    dw = np.where(days.weekday >= 5, P("arrival_weekend_weight"), 1.0)
    day_idx = rng.choice(len(days), N, p=dw / dw.sum())
    hr = np.clip(rng.normal(P("arrival_hour_mean"), P("arrival_hour_sd"), N), P("arrival_hour_min"), P("arrival_hour_max"))
    ts = days[day_idx].values + (np.round(hr * 60) * 60e9).astype("timedelta64[ns]")
    ci = rng.choice(C, N, p=wts)
    value = np.clip(np.round(lognorm(rng, P("order_value_median"), P("order_value_sigma"), N), 2),
                    P("order_value_min"), P("order_value_max"))
    po = rng.permutation(900000)[:N] + 100000
    is_dup = rng.random(N) < P("dup_p")
    is_dup[0] = False
    src = (rng.random(N) * np.arange(N)).astype(int)
    off = rng.uniform(P("dup_offset_min_days"), P("dup_offset_max_days"), N)
    last = (end - pd.Timedelta(minutes=1)).to_datetime64()
    for i in np.flatnonzero(is_dup):
        j = src[i]
        ci[i], po[i], value[i] = ci[j], po[j], value[j]
        ts[i] = min(ts[j] + np.timedelta64(int(off[i] * 86400), "s"), last)
    ts = ts.astype("datetime64[m]").astype("datetime64[ns]")
    big = value > P("risk_value_cut")
    ptypes = P.lst("hidden_types")
    d = {
        "customer_idx": ci, "po_number": [f"PO-{x}" for x in po], "order_ts": ts, "order_value": value,
        "flag_entry": rng.random(N) < np.where(big, P("flag_p_large"), P("flag_p_small")),
        "flag_reason": rng.choice(P.lst("flag_reasons"), N),
        "missing_credit": rng.random(N) < P("missing_credit_p"),
        "is_dup": is_dup, "dup_src_idx": src, "dup_caught_u": rng.random(N),
        "hidden": rng.random(N) < np.where(big, P("hidden_p_large"), P("hidden_p_small")),
        "hidden_type": rng.choice(ptypes, N, p=P.lst("hidden_type_weights", float)),
        "hidden_catch_u": rng.random(N),
        "hidden_delay_days": rng.uniform(P("hidden_delay_min_days"), P("hidden_delay_max_days"), N),
        "credit_hold_surface_hours": rng.uniform(P("credit_hold_surface_min_hours"), P("credit_hold_surface_max_hours"), N),
        "rework_wait_hours": lognorm(rng, P("rework_wait_median_hours"), P("rework_wait_sigma"), N),
        "dispute_days": np.clip(lognorm(rng, P("dispute_days_median"), P("dispute_days_sigma"), N),
                                P("dispute_days_min"), P("dispute_days_max")),
        "dispute_adj": rng.uniform(P("dispute_adj_min"), P("dispute_adj_max"), N),
        "service_hours": lognorm(rng, P("service_median_hours"), P("service_sigma"), N),
        "credit_lookup_hours": lognorm(rng, P("credit_lookup_median_hours"), P("credit_lookup_sigma"), N),
        "flag_handling_hours": lognorm(rng, P("flag_handling_median_hours", "asis"), P("flag_handling_sigma", "asis"), N),
        "long_hold": rng.random(N) < P("long_hold_p"),
        "long_hold_hours": lognorm(rng, P("long_hold_median_hours"), P("long_hold_sigma"), N),
        "sla_adhere_u": rng.random(N), "sla_within_u": rng.random(N),
        "pick_hours": lognorm(rng, P("pick_median_hours"), P("pick_sigma"), N),
        "backorder": rng.random(N) < P("backorder_p"),
        "backorder_days": rng.uniform(P("backorder_min_days"), P("backorder_max_days"), N),
        "invoice_prep_days": lognorm(rng, P("invoice_prep_median_days"), P("invoice_prep_sigma"), N),
    }
    u = rng.random(N)
    d["inv_extra_batches"] = (u < P("inv_delay_p")).astype(int) + (u < P("inv_delay2_p")).astype(int)
    d["pay_noise_days"] = rng.normal(0, P("pay_noise_sd"), N)
    d["pay_tail_days"] = (rng.random(N) < P("pay_tail_p")) * rng.exponential(P("pay_tail_mean_days"), N)
    d["approver_u"], d["carrier_u"] = rng.random(N), rng.random(N)
    d["sales_rep"] = rng.choice(P.lst("sales_reps"), N)
    O = pd.DataFrame(d)
    O = O.iloc[np.argsort(O.order_ts.values, kind="stable")].reset_index(drop=True)
    new_id = np.empty(N, int)  # old position -> new position
    new_id[np.argsort(d["order_ts"], kind="stable")] = np.arange(N)
    O.insert(0, "order_id", [f"ORD-{i + 1:05d}" for i in range(N)])
    O["customer_id"] = cust.customer_id.to_numpy()[O.pop("customer_idx")]
    src_new = new_id[O.pop("dup_src_idx").to_numpy()]
    O["dup_of"] = np.where(O.is_dup, [f"ORD-{j + 1:05d}" for j in src_new], "")
    return {"seed": seed, "customers": cust, "orders": O}


# ---------------------------------------------------------------- AS-IS process
def build_asis(lat, P):
    clk, O = Clock(P), lat["orders"]
    Cu = lat["customers"].set_index("customer_id")
    end = pd.Timestamp(P("as_of_date")) + pd.Timedelta(days=1)
    cc, fc, ar, wh, cus = (P(x) for x in ("resource_credit_controller", "resource_finance_controller",
                                          "resource_ar_clerk", "resource_warehouse", "resource_customer"))
    appr, aw = P.lst("asis_approvers", scenario="asis"), np.cumsum(P.lst("asis_approver_weights", float, "asis"))
    carriers = P.lst("carriers")
    cut, N = P("ship_cutoff_hour"), len(O)
    horizon = end + pd.Timedelta(days=500)
    days = pd.date_range(P("calendar_epoch"), horizon)
    batches = days[days.weekday.isin(P.lst("invoice_batch_weekdays", int))] + pd.Timedelta(hours=P("invoice_batch_hour"))
    runs = {k: run_dates(k, P("calendar_epoch"), horizon) for k in P.lst("payment_runs")}

    # one manual FIFO queue in working hours; hold = flag review and long holds (do not block the server)
    arr = np.array([clk.to_w(t) for t in O.order_ts])
    svc = (O.service_hours + np.where(O.missing_credit, O.credit_lookup_hours, 0)).to_numpy()
    hold = (np.where(O.flag_entry, O.flag_handling_hours, 0) + np.where(O.long_hold, O.long_hold_hours, 0))
    dec_w, free = np.empty(N), 0.0
    for i in np.argsort(arr, kind="stable"):
        free = max(free, arr[i]) + svc[i]
        dec_w[i] = free + hold[i]

    ap, ex, sh, inv, pay = [], [], [], [], []
    for i, o in enumerate(O.to_dict("records")):
        oid, c = o["order_id"], Cu.loc[o["customer_id"]]
        dec_ts = clk.from_w(dec_w[i])
        rejected = o["is_dup"] and o["dup_caught_u"] < P("dup_catch_rate")
        who = cc if o["flag_entry"] else appr[min(int(np.searchsorted(aw, o["approver_u"])), len(appr) - 1)]
        why = ("Duplicate of " + o["dup_of"] if rejected else "Flag cleared after credit review" if o["flag_entry"]
               else "Credit data checked manually" if o["missing_credit"] else "Within credit limit; standard review")
        ap.append(dict(order_id=oid, queue_entered_ts=o["order_ts"], decision_ts=dec_ts, approver=who,
                       decision="rejected" if rejected else "approved", reason=why, step="initial"))
        if o["flag_entry"]:
            ex.append(dict(order_id=oid, exception_type=o["flag_reason"], known_at_entry="Y",
                           recorded_ts=o["order_ts"], resolved_ts=dec_ts))
        if rejected:
            continue
        rel_w = dec_w[i]
        if o["hidden"] and o["hidden_type"] == "credit_hold":
            exc = clk.from_w(rel_w + o["credit_hold_surface_hours"])
            rel_w = clk.to_w(exc) + o["rework_wait_hours"]
            re = clk.from_w(rel_w)
            ex.append(dict(order_id=oid, exception_type="credit_hold", known_at_entry="N", recorded_ts=exc, resolved_ts=re))
            ap.append(dict(order_id=oid, queue_entered_ts=exc, decision_ts=re, approver=cc, decision="approved",
                           reason="Re-approved after credit hold", step="credit_hold_reapproval"))
        ready = clk.from_w(rel_w + o["pick_hours"] + (o["backorder_days"] * clk.L if o["backorder"] else 0))
        sd = ready.normalize() if ready.hour + ready.minute / 60 <= cut else next_bday(ready)
        ship = sd + pd.Timedelta(hours=cut)
        sh.append(dict(order_id=oid, shipped_ts=ship, carrier=carriers[int(o["carrier_u"] * len(carriers))]))
        ready_inv = (ship + pd.Timedelta(days=o["invoice_prep_days"])).round("min").as_unit(batches.unit)
        k = np.searchsorted(batches, ready_inv) + o["inv_extra_batches"]
        it = batches[k]
        due = it + pd.Timedelta(days=int(c.terms_days))
        amount, corr = o["order_value"], None
        target = due.normalize() + pd.Timedelta(days=round(c.lateness_bias + o["pay_noise_days"] + o["pay_tail_days"]))
        if o["hidden"] and o["hidden_type"] != "credit_hold":
            exc = (it + pd.Timedelta(days=o["hidden_delay_days"])).round("min")
            re = clk.from_w(clk.to_w(exc) + o["rework_wait_hours"])
            corr = (re + pd.Timedelta(days=o["dispute_days"])).round("min")
            amount = round(o["order_value"] * (1 - o["dispute_adj"]), 2)
            ex.append(dict(order_id=oid, exception_type=o["hidden_type"], known_at_entry="N", recorded_ts=exc, resolved_ts=corr))
            ap.append(dict(order_id=oid, queue_entered_ts=exc, decision_ts=re, approver=fc, decision="approved",
                           reason="Credit note approved", step="credit_note_approval"))
            target = max(target, corr.normalize() + pd.Timedelta(days=P("pay_after_correction_days")))
        target = max(target, it.normalize() + pd.Timedelta(days=P("pay_min_days_after_invoice")))
        r = runs[c.payment_run]
        paid = r[np.searchsorted(r, target)] + pd.Timedelta(hours=P("payment_hour"))
        done = corr is not None and corr < end
        inv.append(dict(order_id=oid, invoice_ts=it, due_ts=due, terms_days=int(c.terms_days),
                        amount=amount if done or corr is None else o["order_value"], original_amount=o["order_value"],
                        corrected="Y" if done else "N", corrected_ts=corr if done else pd.NaT))
        pay.append(dict(order_id=oid, payment_ts=paid, amount=amount, payment_run=c.payment_run))

    def tab(rows, tcol, key):  # keep only events recorded before the as-of date; stable ids
        t = pd.DataFrame(rows)
        t = t[t[tcol] < end].sort_values([tcol, "order_id"], kind="stable").reset_index(drop=True)
        t.insert(0, key, [f"{key[:3].upper()}-{j + 1:05d}" for j in range(len(t))])
        return t

    A = tab(ap, "decision_ts", "approval_id")
    E = tab(ex, "recorded_ts", "exception_id")
    E.loc[E.resolved_ts >= end, "resolved_ts"] = pd.NaT
    S = tab(sh, "shipped_ts", "shipment_id")
    I = tab(inv, "invoice_ts", "invoice_id")
    Pm = tab(pay, "payment_ts", "payment_id")
    Pm.insert(2, "invoice_id", Pm.order_id.map(I.set_index("order_id").invoice_id))
    O2 = O.merge(lat["customers"][["customer_id", "customer_name", "credit_limit"]], on="customer_id")
    orders = pd.DataFrame({
        "order_id": O2.order_id, "customer_id": O2.customer_id, "customer_name": O2.customer_name,
        "po_number": O2.po_number, "order_ts": O2.order_ts, "order_value": O2.order_value,
        "credit_limit": np.where(O2.missing_credit, np.nan, O2.credit_limit),
        "entry_flag": np.where(O2.flag_entry, "Y", "N"), "flag_reason": np.where(O2.flag_entry, O2.flag_reason, ""),
        "sales_rep": O2.sales_rep})
    names = {"initial": {"approved": "Order Approved", "rejected": "Order Rejected"}}
    ev = [orders.assign(activity="Order Received", resource=cus)[["order_id", "activity", "order_ts", "resource"]].set_axis(["case_id", "activity", "timestamp", "resource"], axis=1)]
    def add(df, act, tcol, res):
        ev.append(pd.DataFrame({"case_id": df.order_id, "activity": act, "timestamp": df[tcol], "resource": res}))
    rep = orders.set_index("order_id").sales_rep
    add(E[E.known_at_entry == "Y"], "Exception Flagged", "recorded_ts", E[E.known_at_entry == "Y"].order_id.map(rep))
    add(E[E.known_at_entry == "N"], "Exception Raised", "recorded_ts",
        np.where(E[E.known_at_entry == "N"].exception_type == "credit_hold", cc, cus))
    act = A.apply(lambda r: names["initial"][r.decision] if r.step == "initial" else
                  "Order Re-approved" if r.step == "credit_hold_reapproval" else "Credit Note Approved", axis=1)
    add(A, act, "decision_ts", A.approver)
    add(S, "Goods Shipped", "shipped_ts", wh)
    add(I, "Invoice Issued", "invoice_ts", ar)
    add(I[I.corrected == "Y"], "Invoice Corrected", "corrected_ts", ar)
    add(Pm, "Payment Received", "payment_ts", cus)
    EV = pd.concat(ev).sort_values(["timestamp", "case_id"], kind="stable").reset_index(drop=True)
    cust = lat["customers"][["customer_id", "customer_name", "segment", "region", "terms_days", "payment_run", "credit_limit"]]
    return dict(customers=cust, orders=orders, approvals=A, shipments=S, invoices=I, payments=Pm,
                exceptions=E, event_log=EV)


# ---------------------------------------------------------------- planted messiness (own random stream)
def add_messiness(clean, seed, P):
    rng = np.random.default_rng(seed + P("mess_seed_offset"))
    T = {k: v.copy() for k, v in clean.items()}
    fmt = lambda s: s.dt.strftime(FMT).fillna("")
    pick = lambda n, rate: rng.random(n) < rate
    O, C = T["orders"], T["customers"]
    # customer names typed inconsistently on orders
    m = pick(len(O), P("mess_name_rate"))
    forms = [str.upper, lambda s: " " + s, lambda s: s + "  ", lambda s: s.replace(" ", "  ", 1), str.lower]
    O.loc[m, "customer_name"] = [forms[rng.integers(len(forms))](s) for s in O.loc[m, "customer_name"]]
    m = pick(len(C), P("mess_customer_text_rate"))
    C.loc[m, "customer_name"] = C.loc[m, "customer_name"] + " "
    m = pick(len(C), P("mess_customer_text_rate"))
    C.loc[m, "region"] = C.loc[m, "region"].map({"IL": "Illinois", "IN": "in", "WI": "Wisconsin"})
    # blanks in non-key fields
    C.loc[pick(len(C), P("mess_blank_rate")), "segment"] = ""
    O.loc[pick(len(O), P("mess_blank_rate")), "sales_rep"] = ""
    T["shipments"].loc[pick(len(T["shipments"]), P("mess_blank_rate")), "carrier"] = ""
    # mixed date formats in one column
    s = fmt(O.order_ts)
    m = pick(len(O), P("mess_us_date_rate"))
    s[m] = O.order_ts[m].dt.strftime("%m/%d/%Y %H:%M")
    O["order_ts"] = s
    Pm = T["payments"]
    s = fmt(Pm.payment_ts)
    m = pick(len(Pm), P("mess_alt_paydate_rate"))
    s[m] = Pm.payment_ts[m].dt.strftime("%d-%b-%Y %H:%M")
    Pm["payment_ts"] = s
    for k, cols in dict(approvals=["queue_entered_ts", "decision_ts"], shipments=["shipped_ts"],
                        invoices=["invoice_ts", "due_ts", "corrected_ts"], exceptions=["recorded_ts", "resolved_ts"],
                        event_log=["timestamp"]).items():
        for col in cols:
            T[k][col] = fmt(T[k][col])
    O["credit_limit"] = O.credit_limit.map(lambda x: "" if pd.isna(x) else f"{x:.0f}")
    EV = T["event_log"]
    dup = EV.iloc[rng.choice(len(EV), P("mess_event_dup_rows"), replace=False)]
    T["event_log"] = pd.concat([EV, dup]).sort_index(kind="stable").reset_index(drop=True)
    return T


def to_csv(T):
    return {k: v.to_csv(index=False, lineterminator="\n", float_format="%.2f") for k, v in T.items()}


# ---------------------------------------------------------------- checks and summary
def check(lat, clean, messy, P):
    O, A, S, I, Pm, E, EV = (clean[k] for k in ("orders", "approvals", "shipments", "invoices", "payments", "exceptions", "event_log"))
    ids = set(O.order_id)
    for t in (A, S, I, Pm, E, EV.rename(columns={"case_id": "order_id"})):
        assert set(t.order_id) <= ids, "order_id not in orders"
    assert O.customer_id.isin(clean["customers"].customer_id).all()
    assert I.order_id.is_unique and S.order_id.is_unique and Pm.invoice_id.is_unique
    assert Pm.invoice_id.isin(I.invoice_id).all()
    m = Pm.merge(I, on="invoice_id")
    assert (m.amount_x - m.amount_y).abs().max() <= 0.01, "payment differs from invoice"
    ch = O.set_index("order_id")[["order_ts"]]
    ch["approved"] = A[(A.step == "initial") & (A.decision == "approved")].set_index("order_id").decision_ts
    ch["shipped"] = S.set_index("order_id").shipped_ts
    ch["invoiced"] = I.set_index("order_id").invoice_ts
    ch["paid"] = Pm.set_index("order_id").payment_ts
    for a, b in zip(ch.columns[:-1], ch.columns[1:]):
        assert (ch[b].isna() | ch[a].notna()).all(), f"{b} without {a}"
        assert (ch[b].isna() | ch[a].isna() | (ch[b] >= ch[a])).all(), f"{b} before {a}"
    rej = set(A[A.decision == "rejected"].order_id)
    assert rej and not rej & set(S.order_id), "rejected order was shipped"
    assert (E.recorded_ts >= E.order_id.map(O.set_index("order_id").order_ts)).all()
    assert (E.resolved_ts.isna() | (E.resolved_ts >= E.recorded_ts)).all()
    assert (I.corrected_ts.isna() | (I.corrected_ts >= I.invoice_ts)).all()
    assert (A.decision_ts.dt.weekday < 5).all() and (A.decision_ts.dt.hour + A.decision_ts.dt.minute / 60).between(P("work_start_hour"), P("work_end_hour")).all()
    assert (S.shipped_ts.dt.weekday < 5).all() and (S.shipped_ts.dt.hour == P("ship_cutoff_hour")).all()
    assert I.invoice_ts.dt.weekday.isin(P.lst("invoice_batch_weekdays", int)).all()
    assert (Pm.payment_ts.dt.weekday < 5).all()
    wk = Pm[Pm.payment_run == "weekly_fri"]
    assert (wk.payment_ts.dt.weekday == 4).all(), "weekly payer paid off-run"
    assert add_working_days("2026-03-06 10:00", 1) == pd.Timestamp("2026-03-09 10:00")  # Fri -> Mon
    assert add_working_days("2026-03-07 10:00", 1) == pd.Timestamp("2026-03-10 00:00")  # Sat -> Tue 00:00
    for k in ("customers", "orders", "approvals", "shipments", "invoices", "payments", "exceptions"):
        assert len(messy[k]) == len(clean[k])
    assert len(messy["event_log"]) == len(EV) + P("mess_event_dup_rows")
    o = messy["orders"].order_ts
    assert o.str.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$").any() and o.str.match(r"\d\d/\d\d/\d{4} \d\d:\d\d$").any()
    assert o.str.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$|\d\d/\d\d/\d{4} \d\d:\d\d$").all()


def summary(clean, P):
    O, A, S, I, Pm, E = (clean[k] for k in ("orders", "approvals", "shipments", "invoices", "payments", "exceptions"))
    end = pd.Timestamp(P("as_of_date")) + pd.Timedelta(days=1)
    rej = set(A[A.decision == "rejected"].order_id)
    d = O[~O.order_id.isin(rej)].set_index("order_id")[["order_ts", "order_value", "entry_flag"]].copy()
    d["appr"] = A[(A.step == "initial") & (A.decision == "approved")].set_index("order_id").decision_ts
    d["ship"] = S.set_index("order_id").shipped_ts
    d = d.join(I.set_index("order_id")[["invoice_ts", "due_ts", "corrected"]]).join(Pm.set_index("order_id").payment_ts)
    p = d.dropna(subset=["payment_ts"])
    days = lambda a, b: (p[b] - p[a]).dt.total_seconds().div(86400)
    st = {"approval": days("order_ts", "appr"), "fulfilment": days("appr", "ship"), "invoicing": days("ship", "invoice_ts"),
          "terms": days("invoice_ts", "due_ts"), "late payment (signed)": days("due_ts", "payment_ts")}
    print("Mean days per stage (paid orders, n=%d):" % len(p), {k: round(v.mean(), 2) for k, v in st.items()})
    print("O2C mean %.1f d" % days("order_ts", "payment_ts").mean())
    print("Open at as-of: %.1f%% of %d non-rejected orders; unapproved at as-of %.1f%%" %
          (100 * d.payment_ts.isna().mean(), len(d), 100 * d.appr.isna().mean()))
    print("Rejected duplicates:", len(rej), "| entry-flag rate %.1f%%" % (100 * (O.entry_flag == "Y").mean()))
    post = E[E.known_at_entry == "N"]
    appd = len(d.dropna(subset=["appr"]))
    small = O[(O.order_value <= P("auto_approve_threshold")) & (O.entry_flag == "N") & O.credit_limit.notna() & ~O.order_id.isin(rej)]
    print("Post-approval exception rate %.1f%% of approved; on small clean-looking orders %.1f%%; invoices corrected %.1f%%" %
          (100 * len(post) / appd, 100 * small.order_id.isin(post.order_id).mean(), 100 * (I.corrected == "Y").mean()))
    pi = p.invoice_ts
    late = (p.payment_ts > p.due_ts)
    i2p = days("invoice_ts", "payment_ts")
    print("Late share (paid after due) %.1f%%; invoice-to-paid mean %.1f d (all paid), %.1f d (invoices issued in first 6 months)" %
          (100 * late.mean(), i2p.mean(), i2p[pi < pi.min() + pd.Timedelta(days=182)].mean()))
    print("Approval days median %.2f, p90 %.2f" % (st["approval"].median(), st["approval"].quantile(0.9)))


def main(seed=None):
    P = Params()
    seed = P("published_seed") if seed is None else seed
    out = ROOT / "data" / ("raw" if seed == P("published_seed") else f"raw_seed{seed}")
    lat = draw_latents(seed, P)
    clean = build_asis(lat, P)
    messy = add_messiness(clean, seed, P)
    check(lat, clean, messy, P)
    out.mkdir(parents=True, exist_ok=True)
    for k, txt in to_csv(messy).items():
        (out / f"{k}.csv").write_text(txt, encoding="utf-8", newline="")
    again = to_csv(add_messiness(build_asis(draw_latents(seed, P), P), seed, P))  # determinism: same seed, identical files
    for k, txt in again.items():
        assert (out / f"{k}.csv").read_bytes() == txt.encode("utf-8"), f"{k}.csv not reproducible"
    print("seed", seed, "->", out)
    for k, v in messy.items():
        print(f"  {k}: {len(v)} rows")
    a = clean["orders"].order_ts
    print("order dates", a.min(), "to", a.max(), "| as-of", P("as_of_date"))
    summary(clean, P)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
