"""D4: AS-IS and TO-BE (low/medium/high) on the same per-order latents, seeds seed_first..seed_last.

Times are float days since the epoch Monday (calendar_epoch), rounded to the minute, so the whole run is vectorised.
AS-IS must reproduce generate.build_asis (cross-checked against the SQL model in run_all.py).
TO-BE: auto-approve rule; FIFO queue on the remaining orders with the same latents; only would-be SLA breaches
are rescued (sla_adhere_u < sla_adherence); hidden exceptions caught at entry become flagged (no later rework).
Shipping cut-off, invoice batches and payment runs apply to both states, so savings can be absorbed.
"""
import copy
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate as G

OUT = G.ROOT / "outputs"
H1_MIN_DAYS, H3_MAX_RATE = 2.0, 0.01  # frozen in docs/requirements.md section 9 (not in parameters.csv)
SC = ["low", "medium", "high"]
STAGES = ["approval", "fulfilment", "invoicing", "terms", "late"]
CONTROLLABLE = ["approval", "fulfilment", "invoicing", "late"]
# Sensitivity grids: analysis design, not model parameters. (parameter, scenario row, values, needs latent redraw)
SWEEPS = [("auto_approve_threshold", "all", [500, 1000, 2500, 5000, 10000, 25000], False),
          ("sla_adherence", "medium", [0, 0.25, 0.5, 0.7, 0.85, 0.95, 1.0], False),
          ("hidden_catch_at_entry", "medium", [0, 0.15, 0.35, 0.55, 0.75, 0.9, 1.0], False),
          ("checklist_saving_hours", "medium", [0, 1, 3, 5, 7, 8], False),
          ("hidden_p_small", "all", [0.005, 0.01, 0.02, 0.035, 0.05, 0.07], True),
          ("service_median_hours", "all", [0.4, 0.5, 0.65, 0.68, 0.7, 0.72, 0.73, 0.74, 0.75], True),
          ("long_hold_p", "all", [0, 0.03, 0.07, 0.15, 0.25], True)]
SCENARIO_SPAN = {"sla_adherence", "hidden_catch_at_entry", "checklist_saving_hours"}  # have low/high values in the file


def override(P, over):
    Q = copy.copy(P)
    Q.t = dict(P.t)
    for k, v in over.items():
        Q.t[k] = str(v)
    return Q


class Sim:
    def __init__(s, P):
        s.P, s.ws, s.we = P, P("work_start_hour"), P("work_end_hour")
        s.L = s.we - s.ws
        s.ep = np.datetime64(P("calendar_epoch"), "D")
        dn = lambda x: int((np.datetime64(x, "D") - s.ep) / np.timedelta64(1, "D"))
        s.end = dn(P("as_of_date")) + 1
        s.ndays = s.end - dn(P("order_window_start"))
        hz = s.end + 500
        d = np.arange(hz + 1)
        s.batches = d[np.isin(d % 7, P.lst("invoice_batch_weekdays", int))] + P("invoice_batch_hour") / 24
        stop = str(s.ep + np.timedelta64(hz, "D"))
        s.runs = {k: ((G.run_dates(k, P("calendar_epoch"), stop).values.astype("datetime64[D]") - s.ep)
                      / np.timedelta64(1, "D")).astype(int) for k in P.lst("payment_runs")}

    # --- working-hours clock (Mon-Fri); w = working hours since the epoch
    rm = staticmethod(lambda t: np.round(t * 1440) / 1440)
    bd = staticmethod(lambda d: (d // 7) * 5 + np.minimum(d % 7, 5))
    nbd = staticmethod(lambda d: d + np.where(d % 7 == 4, 3, np.where(d % 7 == 5, 2, 1)))
    pbd = staticmethod(lambda d: d - np.where(d % 7 == 0, 3, np.where(d % 7 == 6, 2, 1)))

    def to_w(s, t):
        d = np.floor(t); h = (t - d) * 24; w = d % 7
        wkend, late = w >= 5, (w < 5) & (h >= s.we)
        d1 = np.where(wkend, d + 7 - w, np.where(late, s.nbd(d), d))
        h1 = np.where(wkend | late, s.ws, np.maximum(h, s.ws))
        return s.bd(d1) * s.L + (h1 - s.ws)

    def from_w(s, w):
        k = np.floor(w / s.L)
        return s.rm((k // 5) * 7 + k % 5 + (s.ws + w - k * s.L) / 24)

    def wfloor(s, t):  # latest working-clock position at or before t
        d = np.floor(t); h = (t - d) * 24; w = d % 7
        dd = np.where(w >= 5, d - (w - 4), np.where(h < s.ws, s.pbd(d), d))
        closed = (w >= 5) | (h < s.ws) | (h >= s.we)
        # outside working hours: the last minute before closing (closing time itself would map to the next morning)
        return np.where(closed, s.bd(dd) * s.L + s.L - 1 / 60, s.bd(d) * s.L + (h - s.ws))

    def deadline(s, t):  # requirements s5: weekend start = Monday 00:00; same clock time n working days later
        d = np.floor(t)
        start = np.where(d % 7 >= 5, d + 7 - d % 7, t)
        dd = np.floor(start)
        k = s.bd(dd) + s.P("sla_working_days")
        return s.rm((k // 5) * 7 + k % 5 + (start - dd))

    def simulate(s, lat, sc=None):
        P, O, L = s.P, lat["orders"], s.L
        cu = lat["customers"].set_index("customer_id").loc[O.customer_id]
        g = lambda c: O[c].to_numpy()
        t0 = (g("order_ts").astype("datetime64[m]") - s.ep.astype("datetime64[m]")).astype(np.int64) / 1440
        N, value, dup = len(O), g("order_value"), g("is_dup")
        rej = dup & (g("dup_caught_u") < P("dup_catch_rate"))
        flag, hid = g("flag_entry"), g("hidden")
        caught, auto = np.zeros(N, bool), np.zeros(N, bool)
        fh = g("flag_handling_hours")
        if sc:
            caught = hid & (g("hidden_catch_u") < P("hidden_catch_at_entry", sc))
            flag = flag | caught
            auto = (value <= P("auto_approve_threshold")) & ~flag & ~g("missing_credit") & ~dup
            fh = np.where(flag, np.maximum(P("tobe_flag_handling_min_hours"), fh - P("checklist_saving_hours", sc)), fh)
        hid_eff = hid & ~caught
        arr = s.to_w(t0)
        svc = g("service_hours") + np.where(g("missing_credit"), g("credit_lookup_hours"), 0)
        hold = np.where(flag, fh, 0) + np.where(g("long_hold"), g("long_hold_hours"), 0)
        man = ~auto
        dec_w, free = np.zeros(N), 0.0
        idx = np.flatnonzero(man)
        for i in idx[np.argsort(arr[idx], kind="stable")]:  # same FIFO queue as AS-IS, on non-auto orders only
            free = max(free, arr[i]) + svc[i]
            dec_w[i] = free + hold[i]
        dl = s.deadline(t0)
        dec_t = np.full(N, np.nan)
        dec_t[man] = s.from_w(dec_w[man])
        resc = np.zeros(N, bool)
        if sc:
            resc = man & (dec_t > dl) & (g("sla_adhere_u") < P("sla_adherence", sc))
            dec_w[resc] = np.maximum(s.wfloor(dl[resc]), arr[resc])
            dec_t[resc] = s.from_w(dec_w[resc])
            assert not (resc & (t0 < dl) & (dec_t > dl)).any(), "rescued order still decided after its deadline"
            dec_t[auto] = s.rm(t0[auto] + P("tobe_auto_decision_minutes") / 1440)
            dec_w[auto] = s.to_w(dec_t[auto])
        appr = np.where(rej, np.nan, dec_t)
        # fulfilment: credit holds re-approve before release; ship on working days at the cut-off
        ch = hid_eff & (g("hidden_type") == "credit_hold")
        exc = s.from_w(dec_w + g("credit_hold_surface_hours"))
        rel = np.where(ch, s.to_w(exc) + g("rework_wait_hours"), dec_w)
        ready = s.from_w(rel + g("pick_hours") + np.where(g("backorder"), g("backorder_days") * L, 0))
        rd = np.floor(ready)
        ship = np.where((ready - rd) * 24 <= P("ship_cutoff_hour"), rd, s.nbd(rd)) + P("ship_cutoff_hour") / 24
        k = np.searchsorted(s.batches, s.rm(ship + g("invoice_prep_days"))) + g("inv_extra_batches")
        inv = s.batches[k]
        due = inv + cu.terms_days.to_numpy()
        dm = hid_eff & ~ch                                    # disputes: credit note, corrected invoice, later payment
        exc2 = s.rm(inv + g("hidden_delay_days"))
        corr = s.rm(s.from_w(s.to_w(exc2) + g("rework_wait_hours")) + g("dispute_days"))
        tgt = np.floor(due) + np.round(cu.lateness_bias.to_numpy() + g("pay_noise_days") + g("pay_tail_days"))
        tgt = np.where(dm, np.maximum(tgt, np.floor(corr) + P("pay_after_correction_days")), tgt)
        tgt = np.maximum(tgt, np.floor(inv) + P("pay_min_days_after_invoice"))
        paid = np.zeros(N)
        for kind, r in s.runs.items():
            m = (cu.payment_run == kind).to_numpy()
            paid[m] = r[np.searchsorted(r, tgt[m])]
        paid = paid + P("payment_hour") / 24
        touch_h = svc[man].sum() + flag.sum() * P("touch_minutes_flag_review") / 60 + auto.sum() * P("touch_minutes_auto") / 60
        return dict(t0=t0, appr=appr, ship=ship, inv=inv, due=due, paid=paid, corr=corr, dm=dm, rej=rej, auto=auto,
                    man=man, hid=hid, hid_eff=hid_eff, caught=caught, flag=flag, dec_t=dec_t, dl=dl, resc=resc,
                    value=value, touch_h=touch_h, elig=(value <= P("auto_approve_threshold")) & ~g("flag_entry")
                    & ~g("missing_credit") & ~dup)

    def stages(s, r, m):
        f = {"approval": r["appr"] - r["t0"], "fulfilment": r["ship"] - r["appr"], "invoicing": r["inv"] - r["ship"],
             "terms": r["due"] - r["inv"], "late": r["paid"] - r["due"], "o2c": r["paid"] - r["t0"]}
        return {k: float(np.mean(v[m])) if m.any() else np.nan for k, v in f.items()}

    def kpis(s, r):  # KPI-05/06/07 for one state
        e = s.end
        breach = np.where(r["man"], (r["dec_t"] > r["dl"]) | (r["dec_t"] >= e), False)
        issued = ~r["rej"] & (r["inv"] < e)
        paid = ~r["rej"] & (r["paid"] < e)
        return dict(kpi05=breach[r["man"]].mean(), kpi06=(r["dm"] & issued & (r["corr"] < e))[issued].mean(),
                    kpi07=(r["paid"] <= r["due"])[paid].mean(), open_share=1 - paid[~r["rej"]].mean())

    def compare(s, a, b, sc):
        pop = ~a["rej"] & (a["paid"] < s.end) & (b["paid"] < s.end)  # paid in both states, rejected duplicates excluded
        sa, sb = s.stages(a, pop), s.stages(b, pop)
        P, au = s.P, b["auto"]
        rev = a["value"][~a["rej"]].sum()
        saved = sa["o2c"] - sb["o2c"]
        row = dict(scenario=sc, n_pop=int(pop.sum()), o2c_asis=sa["o2c"], o2c_tobe=sb["o2c"], h1_days_saved=saved)
        row.update({f"asis_{k}": sa[k] for k in STAGES})
        row.update({f"tobe_{k}": sb[k] for k in STAGES})
        row.update({f"save_{k}": sa[k] - sb[k] for k in STAGES})
        row.update(auto_share=au.mean(), h3_rate=b["hid_eff"][au].mean() if au.any() else np.nan,
                   h3_asis_same_orders=a["hid"][au].mean() if au.any() else np.nan,
                   asis_rule_eligible_rate=a["hid"][a["elig"]].mean(), n_auto=int(au.sum()),
                   n_auto_later_exc=int(b["hid_eff"][au].sum()), n_caught_at_entry=int(b["caught"].sum()),
                   n_rescued=int(b["resc"].sum()))
        ka, kb = s.kpis(a), s.kpis(b)
        row.update({f"asis_{k}": v for k, v in ka.items()})
        row.update({f"tobe_{k}": v for k, v in kb.items()})
        daily = rev / s.ndays
        row.update(annual_order_value=rev, one_time_cash_freed=saved * daily,
                   annual_financing_saving=saved * daily * P("financing_rate_annual"),
                   touch_hours_asis=a["touch_h"], touch_hours_tobe=b["touch_h"])
        return row


def stats(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    h = 1.96 * x.std(ddof=1) / np.sqrt(len(x))
    return x.mean(), x.min(), x.max(), x.mean() - h, x.mean() + h


def crossing(xs, ys, thr):  # first x where y crosses thr, in either direction (linear interpolation); None if never
    for x0, y0, x1, y1 in zip(xs, ys, xs[1:], ys[1:]):
        if (y0 - thr) * (y1 - thr) < 0 or y1 == thr:
            return x0 + (thr - y0) * (x1 - x0) / (y1 - y0)
    return None


def status(ys, ok, x):
    return f"crosses at {x:.4g}" if x is not None else "passes throughout" if all(map(ok, ys)) else "fails throughout"


def run(P=None, log=print):
    P = P or G.Params()
    OUT.mkdir(exist_ok=True)
    seeds = range(P("seed_first"), P("seed_last") + 1)
    S = Sim(P)
    lats, rows, asis = {}, [], []
    for sd in seeds:
        lats[sd] = lat = G.draw_latents(sd, P)
        a = S.simulate(lat)
        m = ~a["rej"] & (a["paid"] < S.end)
        k = S.kpis(a)
        asis.append(dict(seed=sd, scenario="asis", n_pop=int(m.sum()), **{f"asis_{c}": v for c, v in S.stages(a, m).items()},
                         **{f"asis_{c}": v for c, v in k.items()}))
        for sc in SC:
            rows.append(dict(seed=sd, **S.compare(a, S.simulate(lat, sc), sc)))
    R = pd.concat([pd.DataFrame(asis), pd.DataFrame(rows)], ignore_index=True)
    R.to_csv(OUT / "scenario_results.csv", index=False, float_format="%.6g")
    T = R[R.scenario != "asis"]

    # ---- hypothesis verdict (pre-registered; medium scenario) ----
    note = "The verdict follows from our assumptions; it is not evidence about a real company."
    med = T[T.scenario == "medium"]
    h = []
    def add(hid, sc, metric, thr, x, verdict, text):
        m, lo, hi, cl, ch_ = stats(x)
        h.append(dict(hypothesis=hid, scenario=sc, metric=metric, threshold=thr, mean_30_seeds=m, range_min_across_30_seeds=lo,
                      range_max_across_30_seeds=hi, ci95_of_mean_low=cl, ci95_of_mean_high=ch_, verdict=verdict, note=text))
    for sc in SC:
        t = T[T.scenario == sc]
        pre = "pre-registered" if sc == "medium" else "context only, not pre-registered"
        add("H1", sc, "mean O2C days saved (AS-IS minus TO-BE, same paid orders)", f">= {H1_MIN_DAYS}", t.h1_days_saved,
            "PASS" if t.h1_days_saved.mean() >= H1_MIN_DAYS else "FAIL", pre)
        add("H3", sc, "share of auto-approved orders later found to have an exception", f"<= {H3_MAX_RATE}", t.h3_rate,
            "PASS" if t.h3_rate.mean() <= H3_MAX_RATE else "FAIL",
            f"{pre}; AS-IS rate for the same auto-approved orders {100 * t.h3_asis_same_orders.mean():.2f}% (identical by construction); "
            f"AS-IS rate across all rule-eligible orders {100 * t.asis_rule_eligible_rate.mean():.2f}%")
    gap = med[["asis_approval"]].squeeze() - med[["asis_fulfilment", "asis_invoicing", "asis_late"]].max(axis=1)
    means = {k: med[f"asis_{k}"].mean() for k in CONTROLLABLE}
    top = max(means, key=means.get)
    add("H2", "medium", "AS-IS approval days minus largest other controllable stage", "> 0", gap,
        "PASS" if gap.mean() > 0 else "FAIL",
        f"largest controllable stage in AS-IS: {top} ({means[top]:.2f} d); approval {means['approval']:.2f} d; "
        f"approval largest in {(gap > 0).sum()} of {len(gap)} seeds" + ("" if top == "approval" else f"; recommend {top} first"))
    v = {r["hypothesis"]: r["verdict"] for r in h if r["scenario"] == "medium"}
    rec = "Pilot" if v["H1"] == "PASS" and v["H3"] == "PASS" else "Do not pilot" if v["H3"] == "FAIL" else "Do not prioritise"
    h.append(dict(hypothesis="RECOMMENDATION", scenario="medium", metric="section 9 rule", threshold="H1 and H3 pass = Pilot",
                  verdict=rec, note=note))
    A = R[R.scenario == "asis"]
    pd.DataFrame({"stage": STAGES, "controllable": [k != "terms" for k in STAGES],
                  "mean_days_30_seeds": [A[f"asis_{k}"].mean() for k in STAGES],
                  "range_min_across_30_seeds": [A[f"asis_{k}"].min() for k in STAGES],
                  "range_max_across_30_seeds": [A[f"asis_{k}"].max() for k in STAGES],
                  "mean_days_h2_population": [med[f"asis_{k}"].mean() for k in STAGES],
                  "basis": "AS-IS, orders paid at the as-of date, rejected duplicates excluded; h2 population = paid in both states (medium)"}
                 ).to_csv(OUT / "asis_stage_means.csv", index=False, float_format="%.6g")
    pd.DataFrame(h).to_csv(OUT / "hypothesis_verdict.csv", index=False, float_format="%.6g")

    # ---- money case (illustrative) ----
    g = T.groupby("scenario").mean(numeric_only=True).reindex(SC)
    mc = pd.DataFrame({"scenario": SC, "days_saved_to_cash": g.h1_days_saved.values,
                       "annual_order_value_usd": g.annual_order_value.values,
                       "one_time_cash_freed_usd": g.one_time_cash_freed.values,
                       "annual_financing_saving_usd": g.annual_financing_saving.values,
                       "approver_touch_hours_asis": g.touch_hours_asis.values,
                       "approver_touch_hours_tobe": g.touch_hours_tobe.values})
    mc["approver_touch_hours_change"] = mc.approver_touch_hours_tobe - mc.approver_touch_hours_asis
    mc["label"] = "ILLUSTRATIVE: " + note
    mc.to_csv(OUT / "money_case.csv", index=False, float_format="%.6g")

    # ---- sensitivity and break-even (medium scenario, other values at their file settings) ----
    sens, be = [], []
    def medium(Q, redraw):
        SQ = Sim(Q)
        h1, h3, ap = [], [], []
        for sd in seeds:
            lat = G.draw_latents(sd, Q) if redraw else lats[sd]
            r = SQ.compare(SQ.simulate(lat), SQ.simulate(lat, "medium"), "medium")
            h1.append(r["h1_days_saved"]); h3.append(r["h3_rate"]); ap.append(r["asis_approval"])
        return float(np.mean(h1)), float(np.nanmean(h3)), float(np.mean(ap))
    for name, scen, vals, redraw in SWEEPS:
        res = [medium(override(P, {(name, scen): x}), redraw) for x in vals]
        for x, (a1, a3, aa) in zip(vals, res):
            sens.append(dict(parameter=name, value=x, h1_days_saved=a1, h3_rate=a3, asis_approval_days=aa,
                             h1_pass=a1 >= H1_MIN_DAYS, h3_pass=a3 <= H3_MAX_RATE))
        ys1, ys3 = [r[0] for r in res], [r[1] for r in res]
        x1, x3 = crossing(vals, ys1, H1_MIN_DAYS), crossing(vals, ys3, H3_MAX_RATE)
        extra = {}
        if name == "service_median_hours" and x1 is not None:  # AS-IS approval days where H1 flips
            extra = dict(asis_approval_days_at_h1_crossing=medium(override(P, {(name, scen): x1}), True)[2],
                         review_time_increase_pct_at_h1_crossing=100 * (x1 / P(name) - 1))
        span = (P(name, "low"), P(name, "high")) if name in SCENARIO_SPAN else None
        inside = lambda x: None if x is None or span is None else bool(min(span) <= x <= max(span))
        be.append(dict(parameter=name, tested_min=vals[0], tested_max=vals[-1], h1_at_min=ys1[0], h1_at_max=ys1[-1],
                       h1_crossing_value=x1 if x1 is not None else "none in tested range", h1_status=status(ys1, lambda y: y >= H1_MIN_DAYS, x1),
                       h1_crossing_in_low_high_span=inside(x1), h3_at_min=ys3[0], h3_at_max=ys3[-1],
                       h3_crossing_value=x3 if x3 is not None else "none in tested range", h3_status=status(ys3, lambda y: y <= H3_MAX_RATE, x3),
                       h3_crossing_in_low_high_span=inside(x3), **extra,
                       label="EXPLORATORY: does not change the pre-registered verdict"))
    corner = {(n, s_): vals[-1] for n, s_, vals, _ in SWEEPS if n in ("auto_approve_threshold", "sla_adherence", "hidden_catch_at_entry", "checklist_saving_hours")}
    c1, c3, _ = medium(override(P, corner), False)
    be.append(dict(parameter="CORNER: threshold, SLA rescue, entry catch and checklist all at the top of their tested range",
                   tested_min="", tested_max="", h1_at_max=c1, h3_at_max=c3,
                   h1_status="H1 passes" if c1 >= H1_MIN_DAYS else "H1 still fails at the corner",
                   h3_status="H3 passes" if c3 <= H3_MAX_RATE else "H3 still fails at the corner",
                   label="EXPLORATORY: does not change the pre-registered verdict"))
    pd.DataFrame(sens).to_csv(OUT / "sensitivity.csv", index=False, float_format="%.6g")
    pd.DataFrame(be).to_csv(OUT / "breakeven.csv", index=False, float_format="%.6g")
    return R, pd.DataFrame(h), pd.DataFrame(be), mc


if __name__ == "__main__":
    R, H, B, M = run()
    print(H.iloc[:, :9].to_string())
