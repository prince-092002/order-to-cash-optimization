"""Draws one plain-language chart from the existing result files (no numbers typed in)."""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
stages = pd.read_csv(ROOT / "outputs" / "asis_stage_means.csv").set_index("stage")["mean_days_30_seeds"]

BLUE, ORANGE, GREY, TXT = "#0072B2", "#E69F00", "#8C8C8C", "#222222"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 17})


def chart(fname, title, labels, values, colors, fmt, notes=None, xmax=None):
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
        ax.text(v + max(values) * 0.015, i, fmt(v), va="center", fontsize=19, fontweight="bold", color=TXT)
        if notes and notes[i]:
            ax.text(v / 2, i, notes[i], va="center", ha="center", fontsize=18, color="white")
    fig.suptitle(title, x=0.01, ha="left", fontsize=23, fontweight="bold", color=TXT)
    fig.text(0.01, 0.02, "Illustrative figures from simulated data", fontsize=13, color=GREY)
    fig.subplots_adjust(left=0.37, right=0.97, top=0.84, bottom=0.12)
    fig.savefig(OUT / fname, facecolor="white")
    plt.close(fig)


order = ["approval", "fulfilment", "invoicing", "terms", "late"]
labels = ["Waiting for approval", "Picking and shipping", "Sending the invoice",
          "Agreed payment terms", "Customers paying late"]
cols = [GREY if s == "terms" else ORANGE if s == "approval" else BLUE for s in order]
chart("where-the-days-go.png", "In the model, approval takes one day out of 46",
      labels, [stages[s] for s in order], cols, lambda v: f"{v:.1f} days",
      notes=["", "", "", "set by contract", ""], xmax=stages.max() * 1.25)
