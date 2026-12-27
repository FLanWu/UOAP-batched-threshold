"""Aggregate batch_trace_wide.csv into per-dataset/batch medians and IQRs."""
import csv, statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TRACE = ROOT.parent / "results" / "trace" / "batch_trace_wide.csv"
OUT = ROOT.parent / "results" / "trace" / "trace_summary.csv"


def quant(xs, q):
    xs = sorted(xs)
    i = q * (len(xs) - 1)
    j = int(i)
    return xs[j] + (i - j) * (xs[min(j + 1, len(xs) - 1)] - xs[j])


def main():
    groups = defaultdict(list)
    with TRACE.open(encoding="utf8", newline="") as f:
        for r in csv.DictReader(f):
            key = (r["dataset"], r["run"], r["m"], r["regime"], r["B"], r["G"], r["batch"])
            groups[key].append(r)
    out = []
    for key in sorted(groups, key=lambda k: (k[0], k[1], int(k[2]), k[3], int(k[4]),
                                              int(k[5]), int(k[6]))):
        ds, run, m, regime, B, G, batch = key
        rs = groups[key]
        k = [float(x["k_K"]) for x in rs]
        u = [float(x["U"]) for x in rs]
        scan_k = [float(x["scan_K"]) for x in rs]
        scan_d = [float(x["scan_D"]) for x in rs]
        scan_b3 = [float(x["scan_B3"]) for x in rs]
        cum_k = [float(x["cum_scan_K"]) for x in rs]
        cum_d = [float(x["cum_scan_D"]) for x in rs]
        cum_b3 = [float(x["cum_scan_B3"]) for x in rs]
        saving_pct = [100.0 * (a - b) / a for a, b in zip(cum_k, cum_d)]
        batch_saving_pct = [100.0 * (a - b) / a for a, b in zip(scan_k, scan_d)]
        batch_saved = [a - b for a, b in zip(scan_k, scan_d)]
        cum_saved = [a - b for a, b in zip(cum_k, cum_d)]
        progress = [float(x["progress"]) for x in rs]
        out.append([
            ds, run, m, regime, B, G, batch, len(rs), statistics.median(progress),
            statistics.median(k), quant(k, 0.25), quant(k, 0.75),
            statistics.median(u), statistics.median([a / b for a, b in zip(k, u)]),
            statistics.median(scan_b3), statistics.median(scan_k), statistics.median(scan_d),
            statistics.median(cum_b3), statistics.median(cum_k), statistics.median(cum_d),
            statistics.median(saving_pct), statistics.median(batch_saving_pct),
            statistics.median(batch_saved), statistics.median(cum_saved),
        ])
    with OUT.open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow([
            "dataset", "run", "m", "regime", "B", "G", "batch", "queries",
            "progress", "median_k", "k_p25", "k_p75", "median_U", "median_k_over_U",
            "median_scan_B3", "median_scan_K", "median_scan_D",
            "median_cum_B3", "median_cum_K", "median_cum_D",
            "median_cum_saving_pct_K_minus_D", "median_batch_saving_pct_K_minus_D",
            "median_batch_saved_chars_K_minus_D", "median_cum_saved_chars_K_minus_D",
        ])
        w.writerows(out)
    print("TRACE_SUMMARY_ROWS", len(out))


if __name__ == "__main__":
    main()
