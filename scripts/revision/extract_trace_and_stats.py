"""Extract batched-threshold traces and richer statistics from existing runs.

Outputs are derived only from the already-verified raw.csv files; every derived
value is cross-checked against the recorded processed count and K/D traces.
"""
import csv, json, math, os, random, statistics, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUNS = ROOT.parents[1] / "results" / "final" / "runs"
OUT = ROOT.parent / "results"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from uoap_run_orig import validate  # noqa: E402

PRIMARY_RUNS = [
    "main", "chr1", "sources", "position",
    "ablation_b262144_g8", "ablation_b262144_g16", "ablation_b262144_g32",
    "ablation_b262144_g64", "ablation_b8192_g16", "ablation_b1048576_g16",
]


def quant(xs, q):
    xs = sorted(xs)
    i = q * (len(xs) - 1)
    j = int(i)
    return xs[j] + (i - j) * (xs[min(j + 1, len(xs) - 1)] - xs[j])


def interval(xs):
    if len(xs) < 10:
        return "", ""
    gen = random.Random(20261214)
    draws = [statistics.median(gen.choices(xs, k=len(xs))) for _ in range(5000)]
    return quant(draws, 0.025), quant(draws, 0.975)


def dataset_label(run, r):
    if run == "main":
        return "synthetic-main"
    if run in ("chr1", "sources"):
        return run
    if run == "position":
        return "position-" + r["regime"]
    if run.startswith("ablation_"):
        return f"ablation-B{r['B']}-G{r['G']}"
    return run


def scan_trace(r, method):
    n, B, step, J, G = (int(r[k]) for k in ("n", "B", "step", "blocks", "G"))
    U = int(r["U"])
    ks = list(map(int, r["ks"].split(";")))
    nb = (J + G - 1) // G
    if method == "B3":
        if len(ks) != 1:
            raise ValueError("B3 threshold count")
        ks = ks * nb
    elif len(ks) != nb:
        raise ValueError("threshold count")
    rows = []
    for j, k in enumerate(ks):
        lo, hi = j * G, min((j + 1) * G, J)
        total = 0
        for i in range(lo, hi):
            a0 = i * step
            b = min(n, a0 + B)
            length = b - a0
            if method == "D" and i > 0:
                length -= (U - k)
            if length <= 0:
                raise ValueError("non-positive block length")
            total += length
        rows.append((j, k, hi - lo, total))
    if sum(x[3] for x in rows) != int(r["processed"]):
        raise ValueError("derived scan total != processed")
    return rows, nb


def main():
    (OUT / "trace").mkdir(parents=True, exist_ok=True)
    (OUT / "stats").mkdir(parents=True, exist_ok=True)
    trace_path = OUT / "trace" / "batch_trace_wide.csv"
    method_stats_path = OUT / "stats" / "method_stats.csv"
    paired_path = OUT / "stats" / "paired_stats.csv"
    validation_path = OUT / "stats" / "answer_consistency.csv"
    inventory_path = OUT / "stats" / "run_inventory.json"
    per_query_path = OUT / "stats" / "per_query_metrics.csv"

    trace_rows = []
    method_rows = []
    paired_rows = []
    validation_rows = []
    per_query_rows = []
    inventory = {}

    for run in PRIMARY_RUNS:
        run_dir = RUNS / run
        raw_path = run_dir / "raw.csv"
        if not raw_path.exists():
            raise FileNotFoundError(raw_path)
        raw_bytes = raw_path.read_bytes()
        import hashlib
        digest = hashlib.sha256(raw_bytes).hexdigest()
        complete_path = run_dir / "COMPLETE"
        complete = complete_path.read_text().strip() if complete_path.exists() else ""
        with raw_path.open(encoding="utf8", newline="") as f:
            all_rows = list(csv.DictReader(f))
        for r in all_rows:
            validate(r)
        # primary config: 8 threads, S=32
        rows = [r for r in all_rows if r["threads"] == "8" and r["S_requested"] == "32"]
        if not rows:
            continue
        # group query/method/repetitions
        groups = defaultdict(list)
        for r in rows:
            groups[(r["query"], r["method"])].append(r)
        # validation per run
        answers = defaultdict(set)
        for (q, method), rs in groups.items():
            if len(rs) != 10:
                raise ValueError(f"expected 10 reps for {run} {q} {method}")
            # deterministic fields identical across reps
            first = rs[0]
            for field in ("d", "end", "start", "U", "ks", "processed", "blocks", "step", "O"):
                if any(x[field] != first[field] for x in rs):
                    raise ValueError(f"non-deterministic {field}: {run} {q} {method}")
            answers[q].add((first["d"], first["end"], first["start"]))
        mismatches = sum(1 for v in answers.values() if len(v) != 1)
        validation_rows.append([
            run, len(all_rows), len(rows), len(answers), len(groups),
            int(digest == complete), mismatches,
        ])
        inventory[run] = {
            "rows": len(all_rows), "primary_rows": len(rows),
            "queries": len(answers), "query_method_groups": len(groups),
            "hash_ok": digest == complete, "answer_mismatches": mismatches,
        }

        # query-level medians for method stats and paired stats
        qmed = {}
        qrep = {}
        config_of = {}
        for (q, method), rs in groups.items():
            times = [float(x["total_ms"]) for x in rs]
            qmed[(q, method)] = statistics.median(times)
            qrep[(q, method)] = (times, statistics.mean(times),
                                 statistics.stdev(times) if len(times) > 1 else 0.0)
            config_of[q] = rs[0]
        configs_seen = set()
        for q, r in config_of.items():
            key = (dataset_label(run, r), run, int(r["m"]), r["regime"],
                   int(r["B"]), int(r["G"]))
            configs_seen.add(key)
        for key in sorted(configs_seen):
            ds, run_name, m, regime, B, G = key
            qs = sorted(q for q, r in config_of.items()
                        if dataset_label(run, r) == ds and int(r["m"]) == m
                        and r["regime"] == regime and int(r["B"]) == B and int(r["G"]) == G)
            for method in ("B3", "K", "D", "B2"):
                vals = [qmed[(q, method)] for q in qs if (q, method) in qmed]
                if not vals:
                    continue
                reps_means, reps_sds = [], []
                for q in qs:
                    if (q, method) in qrep:
                        reps_means.append(qrep[(q, method)][1])
                        reps_sds.append(qrep[(q, method)][2])
                method_rows.append([
                    ds, run_name, m, regime, B, G, method, len(vals),
                    statistics.mean(vals), statistics.stdev(vals) if len(vals) > 1 else 0.0,
                    statistics.median(vals), quant(vals, 0.25), quant(vals, 0.75),
                    min(vals), max(vals),
                    statistics.mean(reps_means), statistics.mean(reps_sds),
                ])
            for a, b, contrast in [("B3", "D", "B3_over_D"), ("B3", "K", "B3_over_K"),
                                   ("K", "D", "K_over_D"), ("B2", "B3", "B2_over_B3")]:
                vals = [qmed[(q, a)] / qmed[(q, b)] for q in qs
                        if (q, a) in qmed and (q, b) in qmed]
                if len(vals) < 2:
                    continue
                lo, hi = interval(vals)
                p25, p75 = quant(vals, 0.25), quant(vals, 0.75)
                iqr = p75 - p25
                outliers = sum(1 for x in vals if x < p25 - 1.5 * iqr or x > p75 + 1.5 * iqr)
                paired_rows.append([
                    ds, run_name, m, regime, B, G, contrast, len(vals),
                    statistics.mean(vals), statistics.stdev(vals),
                    statistics.median(vals), p25, p75, lo, hi,
                    min(vals), max(vals), outliers,
                ])

        # per-query method medians, within-query mean/SD and paired ratios
        for q in sorted(config_of):
            r = config_of[q]
            row = [dataset_label(run, r), run, int(r["m"]), r["regime"],
                   int(r["B"]), int(r["G"]), q, int(r["U"]), int(r["d"]),
                   int(r["end"]), int(r["start"])]
            for method in ("B3", "K", "D", "B2"):
                if (q, method) in qmed:
                    _, mmean, msd = qrep[(q, method)]
                    row += [qmed[(q, method)], mmean, msd]
                else:
                    row += ["", "", ""]
            for a, b in [("B3", "D"), ("B3", "K"), ("K", "D"), ("B2", "B3")]:
                row.append(qmed[(q, a)] / qmed[(q, b)]
                           if (q, a) in qmed and (q, b) in qmed else "")
            per_query_rows.append(row)

        # batched threshold trace for m=256 B3/K/D (and m=64 for main sanity)
        trace_qs = sorted({q for (q, method), rs in groups.items()
                           if method == "B3" and int(rs[0]["m"]) == 256})
        for q in trace_qs:
            rmap = {m: groups[(q, m)][0] for m in ("B3", "K", "D") if (q, m) in groups}
            if set(rmap) != {"B3", "K", "D"}:
                continue
            r = rmap["B3"]
            tr = {m: scan_trace(rmap[m], m) for m in ("B3", "K", "D")}
            nb = tr["B3"][1]
            if len(tr["K"][0]) != nb or len(tr["D"][0]) != nb:
                raise ValueError("batch count mismatch")
            if [x[1] for x in tr["K"][0]] != [x[1] for x in tr["D"][0]]:
                raise ValueError("K/D threshold mismatch")
            if any(x[1] != int(r["U"]) for x in tr["B3"][0]):
                raise ValueError("B3 threshold not U")
            cum = {"B3": 0, "K": 0, "D": 0}
            ds = dataset_label(run, r)
            for j in range(nb):
                for mth in ("B3", "K", "D"):
                    cum[mth] += tr[mth][0][j][3]
                k = tr["K"][0][j][1]
                trace_rows.append([
                    ds, run, q, int(r["m"]), r["regime"], int(r["B"]), int(r["G"]),
                    int(r["U"]), int(r["d"]), int(r["end"]), int(r["start"]),
                    int(r["blocks"]), int(r["step"]), int(r["O"]),
                    j, j * int(r["G"]), min((j + 1) * int(r["G"]), int(r["blocks"])),
                    j / (nb - 1) if nb > 1 else 0.0, nb,
                    tr["B3"][0][j][1], tr["K"][0][j][1], tr["D"][0][j][1],
                    tr["B3"][0][j][3], tr["K"][0][j][3], tr["D"][0][j][3],
                    cum["B3"], cum["K"], cum["D"],
                    int(rmap["B3"]["processed"]), int(rmap["K"]["processed"]),
                    int(rmap["D"]["processed"]),
                ])

    def write(path, head, rows):
        with path.open("w", newline="", encoding="utf8") as f:
            w = csv.writer(f)
            w.writerow(head)
            w.writerows(rows)

    write(trace_path, [
        "dataset", "run", "query", "m", "regime", "B", "G", "U", "d", "end", "start",
        "blocks", "step", "O", "batch", "block_lo", "block_hi", "progress", "n_batches",
        "k_B3", "k_K", "k_D", "scan_B3", "scan_K", "scan_D",
        "cum_scan_B3", "cum_scan_K", "cum_scan_D",
        "processed_B3", "processed_K", "processed_D"], trace_rows)
    write(method_stats_path, [
        "dataset", "run", "m", "regime", "B", "G", "method", "queries",
        "mean_ms", "sd_ms", "median_ms", "p25_ms", "p75_ms", "min_ms", "max_ms",
        "mean_rep_mean_ms", "mean_rep_sd_ms"], method_rows)
    write(paired_path, [
        "dataset", "run", "m", "regime", "B", "G", "contrast", "queries",
        "mean", "sd", "median", "p25", "p75", "lo95", "hi95", "min", "max",
        "iqr_outliers"], paired_rows)
    write(validation_path, [
        "run", "all_rows", "primary_rows", "queries", "query_method_groups",
        "complete_hash_ok", "answer_mismatches"], validation_rows)
    pq_head = ["dataset", "run", "m", "regime", "B", "G", "query", "U", "d",
               "end", "start"]
    for method in ("B3", "K", "D", "B2"):
        pq_head += [f"median_ms_{method}", f"mean_ms_{method}", f"sd_ms_{method}"]
    pq_head += ["ratio_B3_D", "ratio_B3_K", "ratio_K_D", "ratio_B2_B3"]
    write(per_query_path, pq_head, per_query_rows)
    inventory_path.write_text(json.dumps(inventory, indent=2), encoding="utf8")
    print("TRACE_ROWS", len(trace_rows))
    print("METHOD_STATS_ROWS", len(method_rows))
    print("PAIRED_ROWS", len(paired_rows))
    print("VALIDATION_ROWS", len(validation_rows))
    print("PER_QUERY_ROWS", len(per_query_rows))
    print("ALL_DERIVED_CHECKS_PASSED")


if __name__ == "__main__":
    main()
