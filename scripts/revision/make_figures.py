"""Draft revision figures from verified experiment outputs (not paper files)."""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
RES = ROOT.parent / "results"
OUT = ROOT.parent / "figures"
OUT.mkdir(exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 8.5,
    "axes.labelsize": 8.5,
    "axes.titlesize": 9,
    "legend.fontsize": 7.5,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.dpi": 150,
    "savefig.dpi": 300,
})

COLORS = {"B3/D": "#18726f", "B3/K": "#1e4194", "K/D": "#a7482c",
          "B3": "#777777", "K": "#1e4194", "D": "#18726f"}


def read_csv(path):
    with open(path, encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def save(fig, stem):
    fig.savefig(OUT / f"{stem}.png", bbox_inches="tight")
    fig.savefig(OUT / f"{stem}.svg", bbox_inches="tight")
    plt.close(fig)
    print("WROTE", stem)


def fig_m_sweep():
    rows = read_csv(RES / "m_sweep" / "paired.csv")
    ms = sorted({int(r["m"]) for r in rows})
    fig, ax = plt.subplots(figsize=(3.8, 2.2))
    for contrast, label in (("B3/D", "B3_over_D"), ("B3/K", "B3_over_K"),
                            ("K/D", "K_over_D")):
        sub = {int(r["m"]): r for r in rows if r["ratio"] == label}
        if not sub:
            continue
        ys = [float(sub[m]["mean"]) for m in ms]
        sds = [float(sub[m]["sd"]) for m in ms]
        ax.errorbar(ms, ys, yerr=sds, marker="o", ms=4, lw=1.4, capsize=2.5,
                    color=COLORS[contrast], label=contrast)
    ax.axhline(1.0, color="#999999", lw=0.9, ls="--")
    ax.set_xscale("log", base=2)
    ax.set_xticks(ms)
    ax.set_xticklabels([str(m) for m in ms])
    ax.set_xlabel("Pattern length m")
    ax.set_ylabel("Paired time ratio (mean ± SD, n = 10)")
    ax.set_title("Pattern-length sweep (n = 10$^8$, 8 threads, S = 32)")
    ax.legend(frameon=False, loc="upper left")
    ax.grid(axis="y", color="#e5e5e5", lw=0.5)
    save(fig, "fig_rev_m_sweep")


def fig_threshold_trace():
    rows = read_csv(RES / "trace" / "trace_summary.csv")
    scenarios = [
        ("synthetic-main", "Synthetic main (random)"),
        ("position-early", "Early-position"),
        ("position-late", "Late-position"),
        ("position-unrelated", "Unrelated"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(4.2, 3.0), sharex=True, sharey=True)
    for ax, (ds, title) in zip(axes.flat, scenarios):
        sub = sorted([r for r in rows if r["dataset"] == ds], key=lambda r: int(r["batch"]))
        x = [int(r["batch"]) for r in sub]
        med = [float(r["median_k"]) for r in sub]
        lo = [float(r["k_p25"]) for r in sub]
        hi = [float(r["k_p75"]) for r in sub]
        u = float(sub[0]["median_U"])
        ax.step(x, med, where="post", color=COLORS["K"], lw=1.5,
                label="K and D threshold $k_j$ (median)")
        ax.fill_between(x, lo, hi, step="post", color=COLORS["K"], alpha=0.18,
                        label="K/D IQR")
        ax.hlines(u, x[0], x[-1], color=COLORS["B3"], lw=1.2, ls="--",
                  label="B3 threshold U (median)")
        ax.set_title(title, fontsize=8.5)
        ax.set_xlabel("Batch index")
        ax.set_ylabel("Threshold")
        ax.grid(axis="y", color="#e5e5e5", lw=0.5)
        ax.set_ylim(bottom=0)
    pass  # caption explains line styles
    fig.suptitle("Batch-threshold propagation (m = 256, 8 threads, S = 32; K ≡ D)",
                 fontsize=8.5)
    fig.tight_layout()
    save(fig, "fig_rev_threshold_trace")


def fig_scan_saving():
    rows = read_csv(RES / "trace" / "trace_summary.csv")
    scenarios = [
        ("synthetic-main", "Synthetic main"),
        ("position-early", "Early-position"),
        ("position-late", "Late-position"),
        ("position-unrelated", "Unrelated"),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(4.2, 2.3))
    for ds, title in scenarios:
        sub = sorted([r for r in rows if r["dataset"] == ds], key=lambda r: int(r["batch"]))
        x = [int(r["batch"]) for r in sub]
        axes[0].plot(x, [float(r["median_cum_saved_chars_K_minus_D"]) for r in sub],
                     marker="o", ms=2.5, lw=1.2, label=title)
        axes[1].plot(x, [float(r["median_cum_saving_pct_K_minus_D"]) for r in sub],
                     marker="o", ms=2.5, lw=1.2, label=title)
    axes[0].set_xlabel("Batch index")
    axes[0].set_ylabel("Cumulative characters saved (K − D)")
    axes[0].set_title("Processed-character saving by overlap shrinking")
    axes[1].set_xlabel("Batch index")
    axes[1].set_ylabel("Saved fraction of scanned input (%)")
    axes[1].set_title("Relative saving (note the % scale)")
    for ax in axes:
        ax.grid(axis="y", color="#e5e5e5", lw=0.5)
    axes[0].legend(frameon=False, fontsize=6.5)
    fig.tight_layout()
    save(fig, "fig_rev_scan_saving")


def fig_paired_distributions():
    rows = read_csv(RES / "stats" / "per_query_metrics.csv")
    selectors = [
        ("Main m=256", "synthetic-main", "256", "262144", "16", "B3_D"),
        ("chr1", "chr1", "256", "262144", "16", "B3_D"),
        ("sources", "sources", "256", "262144", "16", "B3_D"),
        ("early", "position-early", "256", "262144", "16", "B3_D"),
        ("late", "position-late", "256", "262144", "16", "B3_D"),
        ("unrelated", "position-unrelated", "256", "262144", "16", "B3_D"),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(4.3, 2.7))
    groups = []
    labels = []
    for label, ds, m, B, G, col in selectors:
        vals = [float(r[f"ratio_{col}"]) for r in rows
                if r["dataset"] == ds and r["m"] == m and r["B"] == B and r["G"] == G]
        groups.append(vals)
        labels.append(label)
    bp = axes[0].boxplot(groups, tick_labels=labels, patch_artist=True, widths=0.55,
                         showfliers=False, medianprops=dict(color="black", lw=1.0))
    for patch in bp["boxes"]:
        patch.set_facecolor("#d8e7ea")
        patch.set_edgecolor("#4d6d73")
    rng = np.random.default_rng(20261222)
    for i, vals in enumerate(groups, 1):
        axes[0].scatter(i + rng.uniform(-0.13, 0.13, len(vals)), vals, s=10,
                        color="#18726f", alpha=0.8, zorder=3)
        axes[0].scatter([i], [np.mean(vals)], marker="D", s=22, color="#a7482c", zorder=4)
    axes[0].axhline(1.0, color="#999999", lw=0.9, ls="--")
    axes[0].set_ylabel("Per-query B3/D ratio", fontsize=8)
    axes[0].set_title("Real corpora and positions", fontsize=8.5)
    axes[0].tick_params(axis="x", rotation=30, labelsize=7)
    axes[0].grid(axis="y", color="#e5e5e5", lw=0.5)

    abl = [
        ("G=8", "262144", "8"), ("G=16", "262144", "16"),
        ("G=32", "262144", "32"), ("G=64", "262144", "64"),
        ("B=8KiB", "8192", "16"), ("B=1MiB", "1048576", "16"),
    ]
    groups, labels = [], []
    for label, B, G in abl:
        vals = [float(r["ratio_B3_D"]) for r in rows
                if r["dataset"].startswith("ablation-") and r["B"] == B and r["G"] == G]
        groups.append(vals)
        labels.append(label)
    bp = axes[1].boxplot(groups, tick_labels=labels, patch_artist=True, widths=0.55,
                         showfliers=False, medianprops=dict(color="black", lw=1.0))
    for patch in bp["boxes"]:
        patch.set_facecolor("#eee0d6")
        patch.set_edgecolor("#8a6048")
    for i, vals in enumerate(groups, 1):
        axes[1].scatter(i + rng.uniform(-0.11, 0.11, len(vals)), vals, s=12,
                        color="#a7482c", alpha=0.85, zorder=3)
        axes[1].scatter([i], [np.mean(vals)], marker="D", s=22, color="#18726f", zorder=4)
    axes[1].axhline(1.0, color="#999999", lw=0.9, ls="--")
    axes[1].set_ylabel("Per-query B3/D ratio", fontsize=8)
    axes[1].set_title("Block/batch ablations", fontsize=8.5)
    axes[1].tick_params(axis="x", rotation=30, labelsize=7)
    axes[1].grid(axis="y", color="#e5e5e5", lw=0.5)
    fig.tight_layout()
    save(fig, "fig_rev_paired_distributions")


def fig_ablation_errorbars():
    rows = read_csv(RES / "stats" / "paired_stats.csv")
    fig, axes = plt.subplots(1, 2, figsize=(4.2, 2.3))
    g_data = {}
    b_data = {}
    for r in rows:
        if not r["dataset"].startswith("ablation-"):
            continue
        contrast = r["contrast"]
        B, G = int(r["B"]), int(r["G"])
        rec = (B, G, float(r["mean"]), float(r["sd"]), float(r["median"]))
        if contrast == "B3_over_D":
            if G in (8, 16, 32, 64) and B == 262144:
                g_data[G] = rec
            if B in (8192, 262144, 1048576) and G == 16:
                b_data[B] = rec
    if g_data:
        xs = sorted(g_data)
        axes[0].errorbar(xs, [g_data[x][2] for x in xs], yerr=[g_data[x][3] for x in xs],
                         marker="o", lw=1.4, capsize=3, color=COLORS["B3/D"])
        axes[0].set_xticks(xs)
        axes[0].set_xlabel("Batch size G (blocks per batch)")
        axes[0].set_ylabel("B3/D ratio (mean ± SD, n = 5)")
        axes[0].set_title("B = 256 KiB")
    if b_data:
        xs = sorted(b_data)
        labels = {8192: "8 KiB", 262144: "256 KiB", 1048576: "1 MiB"}
        axes[1].errorbar(range(len(xs)), [b_data[x][2] for x in xs],
                         yerr=[b_data[x][3] for x in xs], marker="o", lw=1.4,
                         capsize=3, color=COLORS["B3/D"])
        axes[1].set_xticks(range(len(xs)))
        axes[1].set_xticklabels([labels[x] for x in xs])
        axes[1].set_xlabel("Block size B")
        axes[1].set_ylabel("B3/D ratio (mean ± SD, n = 5)")
        axes[1].set_title("G = 16")
    for ax in axes:
        ax.axhline(1.0, color="#999999", lw=0.9, ls="--")
        ax.grid(axis="y", color="#e5e5e5", lw=0.5)
    fig.tight_layout()
    save(fig, "fig_rev_ablation_errorbars")


if __name__ == "__main__":
    fig_m_sweep()
    fig_threshold_trace()
    fig_scan_saving()
    fig_paired_distributions()
    fig_ablation_errorbars()
