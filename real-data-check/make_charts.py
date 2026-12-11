"""Two charts from outputs/*.csv (no numbers typed in), same style as business-documents/images/make_charts.py."""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
OUT = HERE / "images"
BLUE, ORANGE, GREY, TXT = "#0072B2", "#E69F00", "#8C8C8C", "#222222"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 17})


def chart(fname, title, labels, values, colors, fmt, notes=None, xmax=None):
    OUT.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(16, 7), dpi=100)
    y = range(len(labels))
    ax.barh(y, values, color=colors, height=0.6)
    ax.set_yticks(list(y), labels, fontsize=18, color=TXT)
    ax.invert_yaxis()
    ax.set_xlim(0, xmax or max(values) * 1.3)
    ax.xaxis.set_visible(False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)
    for i, v in enumerate(values):
        ax.text(v + max(values) * 0.015, i, fmt(v) + (f"  ({notes[i]})" if notes and notes[i] else ""),
                va="center", fontsize=19, fontweight="bold", color=TXT)
    fig.suptitle(title, x=0.01, ha="left", fontsize=23, fontweight="bold", color=TXT)
    fig.text(0.01, 0.02, "Source: City of Los Angeles open data, fiscal year 2026", fontsize=13, color=GREY)
    fig.subplots_adjust(left=0.37, right=0.97, top=0.84, bottom=0.12)
    fig.savefig(OUT / fname, facecolor="white")
    plt.close(fig)


sz = pd.read_csv(HERE / "outputs" / "size_comparison.csv").set_index("size_band")
lp = pd.read_csv(HERE / "outputs" / "late_payment.csv").iloc[0]
n = int(lp.invoices)
chart("paid-on-time.png", "Nine in ten real invoices were paid on time",
      [f"Paid by the due date", "Paid late"], [100 - lp.pct_late, lp.pct_late], [BLUE, ORANGE],
      lambda v: f"{v:.1f}% of {n:,} invoices", xmax=150)

small = sz.loc["Up to $2,500"]
chart("small-orders.png", "Small orders are most of the paperwork but little of the money",
      ["Share of invoices\n(up to $2,500)", "Share of the money\n(up to $2,500)"],
      [small.pct_of_invoices, small.pct_of_dollars], [BLUE, GREY], lambda v: f"{v:.1f}%", xmax=100)
