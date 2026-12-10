"""Draws the deck's charts from the SQL results. Run after helpers.py: python report/charts.py"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from helpers import engine, run  # noqa: E402

OUT = ROOT / "report" / "charts"
RED, AMBER, GREEN, GREY, TEXT = "#b3261e", "#c98a00", "#1a6e34", "#8a8f98", "#1c1e21"
plt.rcParams.update({"font.family": ["Helvetica", "Arial"], "font.size": 13, "axes.spines.top": False, "text.color": TEXT,
                     "axes.spines.right": False, "axes.edgecolor": "#c4c8cf", "axes.labelcolor": TEXT, "svg.fonttype": "path"})


def scatter(eng):
    d = run("scorecard", eng)
    fig, ax = plt.subplots(figsize=(11, 4.9))
    ax.axhline(0, color=TEXT, lw=1)
    for flag, color, marker in [("Lost money", RED, "o"), ("Too close", AMBER, "s"), ("Made money", GREEN, "^")]:
        g = d[d.flag == flag]
        ax.scatter(g.uplift * 100, g.net_margin / 1000, c=color, marker=marker, s=75, edgecolor="white", lw=1.2, label=f"{flag} ({len(g)})")
    ax.set_xlabel("Sales lift, %")
    ax.set_ylabel("Margin against no promotion, $k")
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(OUT / "lift_vs_margin.svg")


def waterfall(eng):
    r = run("where_money_goes", eng).set_index("flag").loc["Lost money"]
    parts = [("Margin on\nextra units", r.extra_margin), ("Discount on units\nthat would have\nsold anyway", r.discount_on_base),
             ("Discount on\nextra units", r.discount_on_extra), ("Retailer\nfees", r.fees),
             ("Two weeks\nafter", r.weeks_after), ("Result", r.net_margin)]
    fig, ax = plt.subplots(figsize=(11, 4.9))
    at = 0
    for i, (name, v) in enumerate(parts):
        start = 0 if name == "Result" else at
        ax.bar(i, v / 1000, bottom=start / 1000, width=0.55, color=RED if name == "Result" else (GREEN if v > 0 else GREY))
        ax.text(i, max(start, start + v) / 1000 + 14, ("−" if v < 0 else "") + f"${abs(v) / 1000:,.0f}k", ha="center", weight="bold")
        at = start + v
    ax.axhline(0, color=TEXT, lw=1)
    ax.set_xticks(range(len(parts)), [p[0] for p in parts])
    ax.tick_params(axis="x", length=0)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.spines["bottom"].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "where_money_goes.svg")


def cost_rise(eng):
    d = run("cost_rise_effect", eng).set_index("period")
    b, a = d.loc["Before the cost rise"], d.loc["After the cost rise"]
    bars = [(f"Before the rise", b.lost, b.promos, GREY), ("After, on January's cost sheet", a.lost_at_january_cost, a.promos, GREY),
            ("After, on the current cost", a.lost, a.promos, RED)]
    fig, ax = plt.subplots(figsize=(11, 3.6))
    for i, (name, v, n, c) in enumerate(reversed(bars)):
        ax.barh(i, v, height=0.5, color=c)
        ax.text(v + 0.2, i, f"{v:.0f} of {n:.0f} lost money", va="center", weight="bold")
    ax.set_yticks(range(3), [x[0] for x in reversed(bars)])
    ax.tick_params(axis="y", length=0)
    ax.set_xticks([])
    ax.set_xlim(0, 21)
    ax.spines["bottom"].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "cost_rise.svg")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    eng = engine()
    scatter(eng), waterfall(eng), cost_rise(eng)
