"""Regenerate the four v5 paper figures with 8 pt Times New Roman at final width.

Figures are saved at exactly 3.08 in wide (= 0.88 * 252 pt / 72) with no
bbox cropping, so matplotlib's 8 pt text remains 8 pt when inserted at
width=0.88\\columnwidth in the paper.
"""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parent
for _candidate in (
    ROOT.parent / "results",
    ROOT.parent.parent / "results" / "revision",
    ROOT.parent.parent / "results",
):
    if (_candidate / "m_sweep" / "paired.csv").exists():
        RES = _candidate
        break
else:
    raise SystemExit("experiment results directory not found")
OUT = (ROOT.parent / "figures_v5"
       if (ROOT.parent / "results").exists()
       else ROOT.parent.parent / "figures_v5")
OUT.mkdir(exist_ok=True)

W_IN = 3.08
plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman"],
    "mathtext.fontset": "stix",
    "font.size": 8,
    "axes.labelsize": 8,
    "axes.titlesize": 8,
    "legend.fontsize": 8,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "axes.unicode_minus": False,
    "figure.dpi": 150,
    "savefig.dpi": 300,
})

COLORS = {"B3/D": "#18726f", "B3/K": "#1e4194", "K/D": "#a7482c"}


def read_csv(path):
    with open(path, encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def save(fig, stem):
    # Do not crop: final width stays 3.08 in so 8 pt fonts stay 8 pt in PDF.
    fig.savefig(OUT / f"{stem}.png", dpi=300)
    plt.close(fig)
    print("WROTE", stem, (OUT / f"{stem}.png").stat().st_size)


def fig1():
    fig, ax = plt.subplots(figsize=(W_IN, 1.40))
    ax.set_xlim(0, 10)
    ax.set_ylim(-0.3, 4)
    ax.axis("off")
    ax.text(0.85, 2.925, "K", ha="right", va="center", fontsize=8, fontweight="bold")
    ax.add_patch(Rectangle((1.0, 2.7), 1.4, 0.45, facecolor="#bddbd7", edgecolor="none"))
    ax.add_patch(Rectangle((2.4, 2.7), 5.4, 0.45, facecolor="#d6e5ef", edgecolor="none"))
    ax.text(1.7, 3.25, "Overlap", ha="center", fontsize=8, color="#1d4d4a")
    ax.text(5.1, 3.25, "New text", ha="center", fontsize=8, color="#23415e")
    ax.text(0.85, 0.775, "D", ha="right", va="center", fontsize=8, fontweight="bold")
    ax.add_patch(Rectangle((1.0, 0.55), 1.0, 0.45, facecolor="#edcfb6", edgecolor="none"))
    ax.add_patch(Rectangle((2.0, 0.55), 0.4, 0.45, facecolor="#bddbd7", edgecolor="none"))
    ax.add_patch(Rectangle((2.4, 0.55), 5.4, 0.45, facecolor="#d6e5ef", edgecolor="none"))
    ax.text(1.5, 1.0, "Omitted", ha="center", fontsize=8, color="#7a4a21")
    ax.annotate("", xy=(1.0, 0.42), xytext=(2.0, 0.42),
                arrowprops=dict(arrowstyle="<->", lw=0.8, color="#7a4a21"))
    ax.text(1.5, 0.02, r"$U-k_j$", ha="center", fontsize=8, color="#7a4a21")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01)
    save(fig, "fig1_kd_blocks")


def fig_m_sweep():
    rows = read_csv(RES / "m_sweep" / "paired.csv")
    ms = sorted({int(r["m"]) for r in rows})
    fig, ax = plt.subplots(figsize=(W_IN, 2.05))
    for contrast, label in (("B3/D", "B3_over_D"), ("B3/K", "B3_over_K"),
                            ("K/D", "K_over_D")):
        sub = {int(r["m"]): r for r in rows if r["ratio"] == label}
        ys = [float(sub[m]["mean"]) for m in ms]
        sds = [float(sub[m]["sd"]) for m in ms]
        ax.errorbar(ms, ys, yerr=sds, marker="o", ms=3.5, lw=1.2, capsize=2,
                    color=COLORS[contrast], label=contrast)
    ax.axhline(1.0, color="#999999", lw=0.8, ls="--")
    ax.set_xscale("log", base=2)
    ax.set_xticks(ms)
    ax.set_xticklabels([str(m) for m in ms])
    ax.set_xlabel("Pattern length m")
    ax.set_ylabel("Paired time ratio (mean ± SD, n = 10)")
    ax.set_title("Pattern-length sweep (n = $10^8$, 8 threads, S = 32)")
    ax.legend(frameon=False, loc="upper left", handlelength=1.0)
    ax.grid(axis="y", color="#e5e5e5", lw=0.5)
    fig.tight_layout(pad=0.25)
    save(fig, "fig_rev_m_sweep")


def fig_threshold_trace():
    rows = read_csv(RES / "trace" / "trace_summary.csv")
    scenarios = [
        ("synthetic-main", "Synthetic main"),
        ("position-early", "Early-position"),
        ("position-late", "Late-position"),
        ("position-unrelated", "Unrelated"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(W_IN, 2.85), sharex=True, sharey=True)
    for ax, (ds, title) in zip(axes.flat, scenarios):
        sub = sorted([r for r in rows if r["dataset"] == ds], key=lambda r: int(r["batch"]))
        x = [int(r["batch"]) for r in sub]
        med = [float(r["median_k"]) for r in sub]
        lo = [float(r["k_p25"]) for r in sub]
        hi = [float(r["k_p75"]) for r in sub]
        u = float(sub[0]["median_U"])
        ax.step(x, med, where="post", color=COLORS["K/D"], lw=1.2)
        ax.fill_between(x, lo, hi, step="post", color=COLORS["K/D"], alpha=0.18)
        ax.hlines(u, x[0], x[-1], color="#777777", lw=1.0, ls="--")
        ax.set_title(title)
        ax.set_xlabel("Batch index")
        ax.set_ylabel("Threshold")
        ax.grid(axis="y", color="#e5e5e5", lw=0.5)
        ax.set_ylim(bottom=0)
        ax.tick_params(length=2.5, pad=1.5)
    fig.tight_layout(pad=0.25, h_pad=0.4, w_pad=0.5)
    save(fig, "fig_rev_threshold_trace")


def fig_paired_distributions():
    rows = read_csv(RES / "stats" / "per_query_metrics.csv")
    selectors = [
        ("Main", "synthetic-main", "256", "262144", "16"),
        ("chr1", "chr1", "256", "262144", "16"),
        ("sources", "sources", "256", "262144", "16"),
        ("Early", "position-early", "256", "262144", "16"),
        ("Late", "position-late", "256", "262144", "16"),
        ("unrelated", "position-unrelated", "256", "262144", "16"),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(W_IN, 2.05))
    groups, labels = [], []
    for label, ds, m, B, G in selectors:
        vals = [float(r["ratio_B3_D"]) for r in rows
                if r["dataset"] == ds and r["m"] == m and r["B"] == B and r["G"] == G]
        groups.append(vals); labels.append(label)
    bp = axes[0].boxplot(groups, tick_labels=labels, patch_artist=True, widths=0.55,
                         showfliers=False, medianprops=dict(color="black", lw=0.9))
    for patch in bp["boxes"]:
        patch.set_facecolor("#d8e7ea"); patch.set_edgecolor("#4d6d73")
    rng = np.random.default_rng(20261222)
    for i, vals in enumerate(groups, 1):
        axes[0].scatter(i + rng.uniform(-0.12, 0.12, len(vals)), vals, s=5,
                        color="#18726f", alpha=0.8, zorder=3)
        axes[0].scatter([i], [np.mean(vals)], marker="D", s=14, color="#a7482c", zorder=4)
    axes[0].axhline(1.0, color="#999999", lw=0.8, ls="--")
    axes[0].set_ylabel("Per-query B3/D ratio")
    axes[0].set_title("Real corpora and positions")
    axes[0].tick_params(axis="x", rotation=45, labelsize=8, length=2.5, pad=1)
    for lab in axes[0].get_xticklabels():
        lab.set_ha("right")
    axes[0].grid(axis="y", color="#e5e5e5", lw=0.5)

    abl = [("G=8", "262144", "8"), ("G=16", "262144", "16"),
           ("G=32", "262144", "32"), ("G=64", "262144", "64"),
           ("8 KiB", "8192", "16"), ("1 MiB", "1048576", "16")]
    groups, labels = [], []
    for label, B, G in abl:
        vals = [float(r["ratio_B3_D"]) for r in rows
                if r["dataset"].startswith("ablation-") and r["B"] == B and r["G"] == G]
        groups.append(vals); labels.append(label)
    bp = axes[1].boxplot(groups, tick_labels=labels, patch_artist=True, widths=0.55,
                         showfliers=False, medianprops=dict(color="black", lw=0.9))
    for patch in bp["boxes"]:
        patch.set_facecolor("#eee0d6"); patch.set_edgecolor("#8a6048")
    for i, vals in enumerate(groups, 1):
        axes[1].scatter(i + rng.uniform(-0.1, 0.1, len(vals)), vals, s=6,
                        color="#a7482c", alpha=0.85, zorder=3)
        axes[1].scatter([i], [np.mean(vals)], marker="D", s=14, color="#18726f", zorder=4)
    axes[1].axhline(1.0, color="#999999", lw=0.8, ls="--")
    axes[1].set_ylabel("Per-query B3/D ratio")
    axes[1].set_title("Block/batch ablations")
    axes[1].tick_params(axis="x", rotation=45, labelsize=8, length=2.5, pad=1)
    for lab in axes[1].get_xticklabels():
        lab.set_ha("right")
    axes[1].grid(axis="y", color="#e5e5e5", lw=0.5)
    fig.tight_layout(pad=0.25, w_pad=0.5)
    save(fig, "fig_rev_paired_distributions")


if __name__ == "__main__":
    fig1()
    fig_m_sweep()
    fig_threshold_trace()
    fig_paired_distributions()
