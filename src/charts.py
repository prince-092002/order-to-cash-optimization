"""Four PNG charts from outputs/*.csv and data/o2c.db. Callers: run_all.py."""
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
BLUE, ORANGE, GREY, RED = "#2a6fb0", "#e07b00", "#9aa0a6", "#b3261e"
NOTE = "Synthetic data; the verdict follows from our assumptions, not evidence about a real company."


def save(fig, name):
    fig.text(0.01, 0.005, NOTE, fontsize=7, color="#555")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(OUT / name, dpi=130)
    plt.close(fig)


def main():
    R = pd.read_csv(OUT / "scenario_results.csv")
    A, T = R[R.scenario == "asis"], R[R.scenario != "asis"]
    # 1 stage breakdown (AS-IS, mean of 30 seeds)
    names = ["Approval", "Fulfilment", "Invoicing", "Contractual\nterms", "Late payment\n(signed)"]
    vals = [A[f"asis_{k}"].mean() for k in ["approval", "fulfilment", "invoicing", "terms", "late"]]
    ctrl = [0, 1, 2, 4]
    top = max(ctrl, key=lambda i: vals[i])
    cols = [GREY if i == 3 else ORANGE if i == top else BLUE for i in range(5)]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.bar(names, vals, color=cols)
    for i, v in enumerate(vals):
        ax.text(i, v + 0.8, f"{v:.1f}", ha="center")
    ax.set_ylim(0, max(vals) * 1.15)
    ax.set_ylabel("Mean calendar days (30 seeds)")
    ax.set_title(f"AS-IS: where order-to-cash time goes\nOrange = largest controllable stage ({names[top].split(chr(10))[0]}); grey = fixed by contract")
    save(fig, "chart_stage_breakdown.png")
    # 2 AS-IS vs scenarios: H1 and decomposition
    sc = ["low", "medium", "high"]
    g = [T[T.scenario == s] for s in sc]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.5))
    m = [x.h1_days_saved.mean() for x in g]
    e = [1.96 * x.h1_days_saved.std(ddof=1) / np.sqrt(len(x)) for x in g]
    a1.bar(sc, m, yerr=e, color=BLUE, capsize=4)
    a1.axhline(2.0, color=RED, ls="--"); a1.text(2.4, 2.05, "H1 threshold 2.0 d", color=RED, ha="right")
    a1.set_ylim(0, 2.5); a1.set_ylabel("Days saved, order to cash"); a1.set_title("H1: days saved vs the 2.0-day threshold\n(mean of 30 seeds, 95% interval)")
    x = np.arange(3); w = 0.38
    a2.bar(x - w / 2, [d.save_approval.mean() for d in g], w, color=ORANGE, label="Saved in approval")
    a2.bar(x + w / 2, m, w, color=BLUE, label="Total saving to cash (all stages)")
    a2.set_xticks(x, sc); a2.set_ylabel("Days"); a2.set_ylim(0, 1.2); a2.legend(loc="upper left"); a2.set_title("Approval saving vs total saving")
    save(fig, "chart_asis_vs_scenarios.png")
    # 3 sensitivity / break-even
    S = pd.read_csv(OUT / "sensitivity.csv")
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.8))
    d = S[S.parameter == "service_median_hours"]
    a1.plot(d.value, d.h1_days_saved, "o-", color=BLUE); a1.axhline(2.0, color=RED, ls="--")
    a1.text(d.value.min(), 2.05, "target: save 2.0 days", color=RED)
    base = d.value[(d.value - 0.65).abs().idxmin()]
    a1.plot([base], [d.h1_days_saved[(d.value - base).abs().idxmin()]], "s", ms=11, color=ORANGE, label="our assumption (0.65 h)")
    a1.set_xlabel("Median manual review time per order (hours)"); a1.set_ylabel("Days saved, order to cash")
    a1.set_title("Days saved vs how long manual reviews take"); a1.set_ylim(0, 3.4); a1.legend(loc="upper left")
    d = S[S.parameter == "hidden_p_small"]
    a2.plot(100 * d.value, 100 * d.h3_rate, "o-", color=BLUE); a2.axhline(1.0, color=RED, ls="--")
    a2.text(100 * d.value.max(), 1.08, "limit: 1% of auto-approved orders", color=RED, ha="right")
    a2.plot([3.5], [100 * d.h3_rate[(d.value - 0.035).abs().idxmin()]], "s", ms=11, color=ORANGE, label="our assumption (3.5%)")
    a2.set_xlabel("Hidden-exception rate on small orders (%)"); a2.set_ylabel("Later exceptions, % of auto-approved")
    a2.set_title("Control risk vs how common hidden exceptions are"); a2.set_ylim(0, 6); a2.legend(loc="upper left")
    fig.suptitle("Exploratory break-even (medium scenario); does not change the verdict", y=0.98)
    save(fig, "chart_breakeven.png")
    # 4 AR aging at the as-of date
    con = sqlite3.connect(ROOT / "data" / "o2c.db")
    ag = pd.read_sql("SELECT bucket, invoices, balance FROM ar_aging ORDER BY ord", con)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.bar(ag.bucket, ag.balance / 1000, color=[GREY, BLUE, BLUE, ORANGE, RED])
    for i, r in ag.iterrows():
        ax.text(i, r.balance / 1000 + 12, f"{int(r.invoices)} inv", ha="center")
    ax.set_ylim(0, ag.balance.max() / 1000 * 1.15)
    ax.set_ylabel("Open balance, USD thousands"); ax.set_xlabel("Days past due at the as-of date")
    ax.set_title("AR aging of open invoices at the as-of date (AS-IS, seed 1 dataset)")
    save(fig, "chart_ar_aging.png")


if __name__ == "__main__":
    main()
