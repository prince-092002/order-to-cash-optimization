"""Secondary business case. Reads assumptions.csv (never edited here) and the simulator (read-only import).

Run: python financial-analysis/business_case.py   Writes outputs/scenarios.csv, sensitivity.csv, break_even.csv.
One-time cash is working capital: it is shown on its own line and never enters net benefit, ROI or payback.
"""
import csv
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))
import generate as G  # noqa: E402
import simulate as S  # noqa: E402

SCEN = ["conservative", "base", "optimistic"]
MINUTES = [10, 20, 30, 39, 44]
LABELS = {"Verified", "Modeled", "Illustrative assumption", "Unverified"}
NOT_RECOVERABLE, UNDEFINED = "not recoverable", "undefined"


def load_assumptions(path=HERE / "assumptions.csv"):
    with open(path, newline="", encoding="utf-8") as f:
        return {r["name"]: r for r in csv.DictReader(f)}


def scenario_inputs(A, sc):
    out = {}
    for k, r in A.items():
        try:
            out[k] = float(r[sc])
        except (TypeError, ValueError):
            out[k] = None  # blank or text: caught by check()
    return out


def check(i):
    for k in ("staff_cost_per_hour", "analyst_cost_per_hour", "benefit_realization_rate", "build_hours", "staff_training_hours",
              "support_hours_per_year", "user_licences", "licence_price_per_user_month", "unattended_licences",
              "unattended_price_per_month"):
        v = i.get(k)
        if v is None or math.isnan(v):
            raise ValueError(f"missing input: {k}")
        if v < 0:
            raise ValueError(f"negative input: {k} = {v}")
    if i["benefit_realization_rate"] > 1:
        raise ValueError(f"benefit_realization_rate must be a share from 0 to 1, got {i['benefit_realization_rate']}")


def licences(i):
    return 12 * (i["user_licences"] * i["licence_price_per_user_month"] + i["unattended_licences"] * i["unattended_price_per_month"])


def metrics(i, s):
    """i: assumption values; s: simulator results (hours, financing, cash, days). Exact formulas from the brief."""
    check(i)
    for k in ("hours", "financing", "cash", "days"):
        if s.get(k) is None or math.isnan(s[k]):
            raise ValueError(f"missing simulation result: {k}")
    cap = s["hours"] * i["staff_cost_per_hour"] * i["benefit_realization_rate"]
    maint = i["support_hours_per_year"] * i["analyst_cost_per_hour"] + licences(i)
    impl = i["build_hours"] * i["analyst_cost_per_hour"] + i["staff_training_hours"] * i["staff_cost_per_hour"]
    net = cap + s["financing"] - maint
    flags = []
    if impl == 0:
        roi = UNDEFINED
        flags.append("implementation cost is 0: ROI undefined")
    else:
        roi = (net - impl) / impl * 100
    payback = NOT_RECOVERABLE if net <= 0 else impl / net * 12
    return dict(capacity_benefit=cap, maintenance=maint, implementation=impl, net_benefit=net, roi_pct=roi,
                payback_months=payback, three_year=3 * net - impl, flags=flags)


def break_even(i, s):
    """Base-case needs for net = 0, payback in 12 months (net = implementation), three-year total = 0 (net = impl / 3)."""
    m = metrics(i, s)
    impl, maint, fin = m["implementation"], m["maintenance"], s["financing"]
    targets = {"net benefit = 0": 0.0, "payback in 12 months": impl, "three-year total = 0": impl / 3}
    rows = []
    for name, tgt in targets.items():
        need_cap = tgt + maint - fin
        per_hour = i["staff_cost_per_hour"] * i["benefit_realization_rate"]
        hours = need_cap / per_hour if per_hour else math.inf
        rate = need_cap / (s["hours"] * i["staff_cost_per_hour"]) if s["hours"] * i["staff_cost_per_hour"] else math.inf
        support = (m["capacity_benefit"] + fin - licences(i) - tgt) / i["analyst_cost_per_hour"]
        rows.append((name, "hours released per year", s["hours"], hours,
                     "not reachable (more than all approver hours today)" if hours > s["touch_asis"]
                     else "met at base" if s["hours"] >= hours else "reachable"))
        rows.append((name, "benefit realization rate", i["benefit_realization_rate"], rate,
                     "not reachable (above 100%)" if rate > 1
                     else "met at base" if i["benefit_realization_rate"] >= rate else "reachable"))
        rows.append((name, "support hours per year", i["support_hours_per_year"], support,
                     "not reachable (needs below 0 hours)" if support < 0
                     else "met at base" if i["support_hours_per_year"] <= support else "reachable"))
    return rows


def run_simulation(minutes, P=None):
    """Mean over the 30 seeds, medium scenario, latents redrawn, review median overridden (as simulate.py's break-even code)."""
    P = P or G.Params()
    Q = S.override(P, {("service_median_hours", "all"): minutes / 60})
    sim, rows = S.Sim(Q), []
    for sd in range(P("seed_first"), P("seed_last") + 1):
        lat = G.draw_latents(sd, Q)
        rows.append(sim.compare(sim.simulate(lat), sim.simulate(lat, "medium"), "medium"))
    mean = lambda f: sum(f(r) for r in rows) / len(rows)
    return dict(days=mean(lambda r: r["h1_days_saved"]), cash=mean(lambda r: r["one_time_cash_freed"]),
                financing=mean(lambda r: r["annual_financing_saving"]),
                hours=mean(lambda r: r["touch_hours_asis"] - r["touch_hours_tobe"]),
                touch_asis=mean(lambda r: r["touch_hours_asis"]))


def check_money_case(sims):
    """The 39-minute run must reproduce the saved medium row of outputs/money_case.csv."""
    with open(ROOT / "outputs" / "money_case.csv", newline="", encoding="utf-8") as f:
        r = next(x for x in csv.DictReader(f) if x["scenario"] == "medium")
    s = sims[39]
    for got, key, want in ((s["days"], "days", r["days_saved_to_cash"]), (s["cash"], "cash", r["one_time_cash_freed_usd"]),
                           (s["financing"], "financing", r["annual_financing_saving_usd"]),
                           (s["hours"], "hours", -float(r["approver_touch_hours_change"]))):
        assert math.isclose(got, float(want), rel_tol=1e-4), f"39-minute {key}: {got} != money_case.csv {want}"


def simulate_all(P=None):
    sims = {m: run_simulation(m, P) for m in MINUTES}
    check_money_case(sims)
    return sims


def build_tables(A, sims):
    I = {sc: scenario_inputs(A, sc) for sc in SCEN}
    for sc in SCEN:
        I[sc]["_sim"] = sims[int(I[sc]["review_minutes_median"])]
    M = {sc: metrics({k: v for k, v in I[sc].items() if k != "_sim"}, I[sc]["_sim"]) for sc in SCEN}
    S_ = {sc: I[sc]["_sim"] for sc in SCEN}
    rows = [[k, r["unit"], r["label"], *[A[k][sc] for sc in SCEN]] for k, r in A.items()]
    f2 = lambda x: x if isinstance(x, str) else f"{x:.2f}"
    def add(name, unit, label, vals, nd=2):
        rows.append([name, unit, label, *[v if isinstance(v, str) else f"{v:.{nd}f}" for v in vals]])
    add("days_saved_to_cash", "days", "Modeled", [S_[sc]["days"] for sc in SCEN], 4)
    add("hours_released", "hours per year", "Modeled", [S_[sc]["hours"] for sc in SCEN], 1)
    add("annual_financing_saving", "USD per year", "Modeled", [S_[sc]["financing"] for sc in SCEN])
    add("capacity_benefit", "USD per year", "Modeled", [M[sc]["capacity_benefit"] for sc in SCEN])
    add("annual_maintenance", "USD per year", "Modeled", [M[sc]["maintenance"] for sc in SCEN])
    add("implementation_cost", "USD once", "Modeled", [M[sc]["implementation"] for sc in SCEN])
    add("annual_net_benefit", "USD per year", "Modeled", [M[sc]["net_benefit"] for sc in SCEN])
    add("first_year_roi_pct", "percent", "Modeled", [M[sc]["roi_pct"] for sc in SCEN])
    add("payback_months", "months", "Modeled", [M[sc]["payback_months"] for sc in SCEN])
    add("three_year_cumulative", "USD, undiscounted", "Modeled", [M[sc]["three_year"] for sc in SCEN])
    add("one_time_cash_freed_working_capital_not_profit", "USD once", "Modeled", [S_[sc]["cash"] for sc in SCEN])
    scen = [["metric", "unit", "label", *SCEN], *rows]

    base = {k: v for k, v in I["base"].items() if k != "_sim"}
    def outcome(inp):
        m = metrics(inp, sims[int(inp["review_minutes_median"])])
        return [f2(m["net_benefit"]), f2(m["payback_months"]), f2(m["three_year"])]
    sens = [["group", "input", "setting", "value", "net_benefit", "payback_months", "three_year_total"]]
    for k in base:
        if A[k]["conservative"] == A[k]["optimistic"]:
            continue
        for sc in ("conservative", "optimistic"):
            sens.append(["one_at_a_time", k, sc, A[k][sc], *outcome({**base, k: I[sc][k]})])
    for m in MINUTES:
        sens.append(["review_time", "review_minutes_median", "base", str(m), *outcome({**base, "review_minutes_median": m})])

    be = [["target", "needed_variable", "base_value", "needed_value", "status"]]
    for t, v, b, n, st in break_even(base, S_["base"]):
        nd = 4 if "rate" in v else 2
        be.append([t, v, f"{b:.{nd}f}", f"{n:.{nd}f}", st])
    return scen, sens, be


def write(tables, outdir=HERE / "outputs"):
    outdir.mkdir(exist_ok=True)
    for name, t in zip(("scenarios", "sensitivity", "break_even"), tables):
        with open(outdir / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            csv.writer(f, lineterminator="\n").writerows(t)


def main():
    scen, sens, be = tables = build_tables(load_assumptions(), simulate_all())
    write(tables)
    show = ("days_saved_to_cash", "hours_released", "capacity_benefit", "annual_maintenance", "implementation_cost",
            "annual_net_benefit", "first_year_roi_pct", "payback_months", "three_year_cumulative",
            "one_time_cash_freed_working_capital_not_profit")
    print(f"{'metric':50}{'conservative':>14}{'base':>14}{'optimistic':>14}")
    for r in scen[1:]:
        if r[0] in show:
            print(f"{r[0]:50}{r[3]:>14}{r[4]:>14}{r[5]:>14}")
    print("\nBreak-even (base case)")
    for r in be[1:]:
        print(f"{r[0]:24}{r[1]:28}{r[2]:>10}{r[3]:>12}  {r[4]}")


if __name__ == "__main__":
    main()
