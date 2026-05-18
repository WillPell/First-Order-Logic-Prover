from __future__ import annotations
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

CSV = Path("primary_final.csv")
OUT = Path("figures")
OUT.mkdir(exist_ok=True)

BASELINE = "baseline (Algorithm 2)"
IMPROVED = "improved (both enhancements)"
BRANCH_OFF = "improved   – branch lookahead off"
MEMO_OFF = "improved   – memoisation off"
EXACT_MEMO = "improved   – exact memo only (no subsumption)"

REASON_ORDER = ["closed", "step_limit", "time_limit", "recursion_error"]
REASON_COLOURS = {
    "closed":          "#2ca02c",
    "step_limit":      "#d62728",
    "time_limit":      "#ff7f0e",
    "recursion_error": "#7f7f7f",
}

plt.rcParams.update({
    "font.size":        10,
    "axes.titlesize":   11,
    "axes.labelsize":   10,
    "figure.dpi":       120,
    "savefig.bbox":     "tight",
    "savefig.format":   "svg",
})


def load_rows():
    with CSV.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def fig_outcome_stack(rows):
    methods = [BASELINE, IMPROVED]
    counts = {m: {r: 0 for r in REASON_ORDER} for m in methods}
    for r in rows:
        if r["method"] in counts:
            counts[r["method"]][r["reason"]] += 1

    fig, ax = plt.subplots(figsize=(5.5, 3.5))
    x = np.arange(len(methods))
    bottom = np.zeros(len(methods))
    for reason in REASON_ORDER:
        heights = [counts[m][reason] for m in methods]
        ax.bar(x, heights, bottom=bottom, label=reason,
               color=REASON_COLOURS[reason], edgecolor="white", linewidth=0.5)
        for i, (h, b) in enumerate(zip(heights, bottom)):
            if h >= 15:
                ax.text(i, b + h / 2, str(h), ha="center", va="center",
                        fontsize=9, color="white", fontweight="bold")
        bottom += np.array(heights)
    ax.set_xticks(x)
    ax.set_xticklabels(["Baseline\n(Algorithm 2)", "Improved\n(both enhancements)"])
    ax.set_ylabel("Number of problems")
    total = sum(counts[BASELINE].values())
    ax.set_title(f"Per-problem outcome distribution (primary, {total} problems)")
    ax.legend(loc="center left", bbox_to_anchor=(1.02, 0.5), frameon=False)
    fig.savefig(OUT / "fig_outcome_stack.svg")
    plt.close(fig)


def fig_ablation_cov(rows):
    methods = [BASELINE, IMPROVED, BRANCH_OFF, MEMO_OFF, EXACT_MEMO]
    labels = ["Baseline", "Improved\n(both)", "– branch\nlookahead",
              "– memo-\nisation", "– subsumption\n(exact memo only)"]
    solved = []
    for m in methods:
        n = sum(1 for r in rows
                if r["method"] == m and r["proven"] == "True"
                and r["expected_proven"] == "True")
        solved.append(n)

    fig, ax = plt.subplots(figsize=(6.5, 3.5))
    colours = ["#7f7f7f", "#2ca02c", "#d62728", "#ff7f0e", "#ffbb78"]
    bars = ax.bar(labels, solved, color=colours, edgecolor="white", linewidth=0.5)
    for b, n in zip(bars, solved):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 2,
                str(n), ha="center", fontsize=9)
    ax.axhline(solved[1], color="#2ca02c", linestyle="--", linewidth=0.7,
               alpha=0.5)
    ax.set_ylabel("Tautologies solved (of 353)")
    ax.set_title("Ablation: contribution of each improvement")
    ax.set_ylim(0, max(solved) + 30)
    fig.savefig(OUT / "fig_ablation_cov.svg")
    plt.close(fig)


def fig_scatter_loglog(rows):
    by_line = defaultdict(dict)
    for r in rows:
        if r["method"] in (BASELINE, IMPROVED):
            by_line[r["line"]][r["method"]] = r

    bx, iy = [], []
    for d in by_line.values():
        b = d.get(BASELINE); i = d.get(IMPROVED)
        if not b or not i: continue
        if b["proven"] != "True" or i["proven"] != "True": continue
        if b["expected_proven"] != "True": continue
        bt = max(float(b["time_ms"]), 0.01)
        it = max(float(i["time_ms"]), 0.01)
        bx.append(bt); iy.append(it)

    fig, ax = plt.subplots(figsize=(5.0, 5.0))
    ax.scatter(bx, iy, s=18, alpha=0.55, color="#1f77b4", edgecolor="none")
    lo = min(min(bx), min(iy))
    hi = max(max(bx), max(iy))
    ax.plot([lo, hi], [lo, hi], "k--", linewidth=0.8, label="y = x")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("Baseline wall-clock per proof (ms)")
    ax.set_ylabel("Improved wall-clock per proof (ms)")
    ax.set_title(f"Per-formula wall-clock on the both-solved subset (n={len(bx)})")
    below = sum(1 for b, i in zip(bx, iy) if i < b)
    ax.text(0.04, 0.96,
            f"{below}/{len(bx)} ({100*below/len(bx):.0f}%) below the line\n"
            f"→ improved closes faster",
            transform=ax.transAxes, va="top", fontsize=9,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="white",
                      edgecolor="#aaaaaa"))
    ax.legend(loc="lower right", frameon=False)
    ax.grid(True, which="both", alpha=0.2)
    fig.savefig(OUT / "fig_scatter_loglog.svg")
    plt.close(fig)


def main():
    rows = load_rows()
    fig_outcome_stack(rows)
    fig_ablation_cov(rows)
    fig_scatter_loglog(rows)
    print(f"Wrote 3 SVGs to {OUT}/")


if __name__ == "__main__":
    main()
