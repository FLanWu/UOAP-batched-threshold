"""Small pattern-length sweep for the UOAP revision (2026-12-22).

Uses the frozen main texts (seeds 71001-71010, n=100000000) and the same
deterministic query/mutation routine as tools/run.py.  For each query it
runs B0 once as an independent Edlib reference and B3/K/D with 1 warm-up
and 10 measured repetitions at 8 threads, S=32, B=262144, G=16.
"""
import csv, datetime, hashlib, io, json, os, platform, random, statistics
import subprocess, sys
from pathlib import Path

REV = Path("/home/uoap/UOAP-revision-20261222")
ORIG = Path("/home/uoap/UOAP-migration-20261214/uoap")
CODE = REV / "code"
TOOLS = CODE / "tools"
sys.path.insert(0, str(TOOLS))
from run import query, mutate, sha, validate  # noqa: E402

OUT = REV / "experiments" / "m_sweep"
EXE = CODE / "build" / "uoap"
PY = "/home/uoap/envs/uoap/bin/python"
SEEDS = list(range(71001, 71011))
MS = [64, 128, 256, 512]
BLOCK, WAVE, FACTOR, SAMPLES = 262144, 16, 2, 32
THREADS, WARM, REPS = 8, 1, 10
METHODS = ["B3", "K", "D"]
RAW_HEAD = ("method,n,m,threads,B,S,factor,G,seed,rep,d,end,start,U,W,"
            "sample_end,starts,O,step,blocks,ks,processed,sample_chars,"
            "sample_ms,plan_ms,search_ms,merge_ms,total_ms,rss_kib").split(",")
EXTRA = ("case,query,kind,edits,regime,source,source_covered,sha256,"
         "q_sha256,S_requested,order,schedule,input").split(",")


def capture(cmd):
    try:
        return subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT, errors="replace")
    except (OSError, subprocess.CalledProcessError):
        return "unavailable"


def quant(xs, q):
    xs = sorted(xs)
    i = q * (len(xs) - 1)
    j = int(i)
    return xs[j] + (i - j) * (xs[min(j + 1, len(xs) - 1)] - xs[j])


def bootstrap_interval(xs):
    if len(xs) < 10:
        return "", ""
    gen = random.Random(20261214)
    draws = [statistics.median(gen.choices(xs, k=len(xs))) for _ in range(5000)]
    return quant(draws, 0.025), quant(draws, 0.975)


def median_sd(xs):
    return statistics.median(xs), (statistics.stdev(xs) if len(xs) > 1 else 0.0)


def summarize():
    groups = {}
    with (OUT / "raw.csv").open(encoding="utf8", newline="") as f:
        for r in csv.DictReader(f):
            validate(r)
            key = (int(r["case"]), r["query"], int(r["m"]), r["method"])
            groups.setdefault(key, []).append(r)
    per_query_rows = []
    per_query = {}
    answers = {}
    ks_seen = {}
    checks = 0
    mismatches = 0
    for key, rows in sorted(groups.items()):
        case, name, m, method = key
        r = rows[0]
        ans = (int(r["d"]), int(r["end"]), int(r["start"]))
        answers.setdefault(name, set()).add(ans)
        if method in ("K", "D"):
            ks = r["ks"]
            if ks_seen.setdefault(name, ks) != ks:
                mismatches += 1
        checks += len(rows)
        times = [float(x["total_ms"]) for x in rows]
        med = statistics.median(times)
        mean = statistics.mean(times)
        sd = statistics.stdev(times) if len(times) > 1 else 0.0
        per_query[(name, method)] = med
        per_query_rows.append([
            case, name, int(r["n"]), m, r["regime"], r["edits"], method,
            int(r["threads"]), int(r["S_requested"]), int(r["d"]),
            int(r["end"]), int(r["start"]), int(r["U"]), int(r["processed"]),
            len(rows), min(times), med, max(times), mean, sd,
            r["ks"], int(r["blocks"]), int(r["step"]), int(r["O"]),
        ])
    mismatches += sum(1 for v in answers.values() if len(v) != 1)
    with (OUT / "per_query.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["case", "query", "n", "m", "regime", "edits", "method",
                    "threads", "S_requested", "d", "end", "start", "U",
                    "processed", "reps", "min_ms", "median_ms", "max_ms",
                    "mean_ms", "sd_ms", "ks", "blocks", "step", "O"])
        w.writerows(per_query_rows)

    method_summary = []
    for m in MS:
        for method in METHODS:
            meds = [v for (name, method2), v in per_query.items()
                    if method2 == method and int(name.split("_")[1]) == m]
            method_summary.append([
                m, method, len(meds), statistics.mean(meds), statistics.stdev(meds),
                statistics.median(meds), min(meds), max(meds),
                quant(meds, 0.25), quant(meds, 0.75),
            ])
    with (OUT / "summary.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["m", "method", "queries", "mean_ms", "sd_ms", "median_ms",
                    "min_ms", "max_ms", "p25_ms", "p75_ms"])
        w.writerows(method_summary)

    paired_rows = []
    for m in MS:
        names = sorted({k[0] for k in per_query if int(k[0].split("_")[1]) == m})
        for a, b, label in [("B3", "D", "B3_over_D"), ("B3", "K", "B3_over_K"),
                            ("K", "D", "K_over_D")]:
            vals = [per_query[(name, a)] / per_query[(name, b)] for name in names]
            mean, sd = statistics.mean(vals), statistics.stdev(vals)
            lo, hi = bootstrap_interval(vals)
            paired_rows.append([
                m, label, len(vals), mean, sd, statistics.median(vals),
                quant(vals, 0.25), quant(vals, 0.75), lo, hi,
                min(vals), max(vals),
            ])
    with (OUT / "paired.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["m", "ratio", "queries", "mean", "sd", "median", "p25",
                    "p75", "lo95", "hi95", "min", "max"])
        w.writerows(paired_rows)

    check = {
        "queries": len(answers),
        "expected_queries": len(SEEDS) * len(MS),
        "method_rows": checks,
        "expected_rows": len(SEEDS) * len(MS) * (len(METHODS) * REPS + 1),
        "answer_mismatches": mismatches,
        "all_answers_equal_across_METHODS_and_B0": mismatches == 0,
        "all_ks_identical_between_K_and_D": mismatches == 0,
        "raw_sha256": sha((OUT / "raw.csv").read_bytes()),
        "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    (OUT / "answer_check.json").write_text(json.dumps(check, indent=2), encoding="utf8")
    (OUT / "COMPLETE").write_text(check["raw_sha256"] + "\n", encoding="utf8")
    print("OK", json.dumps(check), flush=True)
    return check


def main():
    OUT.mkdir(parents=True, exist_ok=False)
    (OUT / "inputs").mkdir()
    manifest = {
        "purpose": "pattern-length sweep for revision 2026-12-22",
        "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "args": {"seeds": SEEDS, "m": MS, "block": BLOCK, "wave": WAVE,
                 "factor": FACTOR, "samples": SAMPLES, "threads": THREADS,
                 "warm": WARM, "reps": REPS, "methods": METHODS,
                 "reference": "B0", "schedule": "static"},
        "exe_sha256": sha(EXE.read_bytes()),
        "python": sys.version,
        "system": platform.platform(),
        "lscpu": capture(["lscpu"]),
        "affinity": sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    env = os.environ.copy()
    env.update(OMP_DYNAMIC="FALSE", OMP_SCHEDULE="static",
               OMP_PLACES="cores", OMP_PROC_BIND="close")
    frozen_queries = ORIG / "data" / "datasets" / "main"
    expected_text_sha = {}
    with (ORIG / "data" / "datasets" / "main" / "queries.csv").open(encoding="utf8", newline="") as f:
        for r in csv.DictReader(f):
            expected_text_sha[int(r["seed"])] = r["input_sha256"]

    with (OUT / "raw.csv").open("x", newline="", encoding="utf8") as fp:
        writer = None
        for case, seed in enumerate(SEEDS):
            tpath = ORIG / "runs" / "main_a" / "inputs" / f"t{seed}.bin"
            if not tpath.exists():
                raise FileNotFoundError(tpath)
            t = tpath.read_bytes()
            thash = hashlib.sha256(t).hexdigest()
            if thash != expected_text_sha[seed]:
                raise ValueError(f"input hash mismatch for seed {seed}")
            for m in MS:
                name = f"{seed}_{m}_random_4"
                rng = random.Random(f"q:{seed}:{m}:random")
                p, start = query(t, m, "random", rng, False)
                q = mutate(p, 4, random.Random(f"mut:{seed}:{m}:random:4"), False)
                qhash = hashlib.sha256(q).hexdigest()
                qpath = OUT / "inputs" / f"{name}.bin"
                qpath.write_bytes(q)
                if m in (64, 256):
                    frozen = frozen_queries / f"{name}.bin"
                    if not frozen.exists() or sha(frozen.read_bytes()) != qhash:
                        raise ValueError(f"frozen query mismatch: {name}")
                jobs = [("B0", 1, 0)]
                order = [("B3", THREADS, SAMPLES), ("K", THREADS, SAMPLES),
                         ("D", THREADS, SAMPLES)]
                random.Random("order:" + name).shuffle(order)
                jobs.extend(order)
                answers = set()
                traces = {}
                for order_index, (method, nt, s) in enumerate(jobs):
                    cmd = [str(EXE), method, str(tpath), str(qpath), str(BLOCK),
                           str(s), str(FACTOR), str(WAVE), str(nt),
                           str(seed + 1000000007), str(0 if method == "B0" else WARM),
                           str(1 if method == "B0" else REPS)]
                    proc = subprocess.run(cmd, env=env, capture_output=True, text=True)
                    if proc.stderr:
                        print("STDERR", cmd, proc.stderr, flush=True)
                    if proc.returncode:
                        raise RuntimeError((cmd, proc.stderr))
                    rows = list(csv.DictReader(io.StringIO(proc.stdout)))
                    expected_reps = 1 if method == "B0" else REPS
                    if len(rows) != expected_reps:
                        raise ValueError(f"incomplete repeats: {name} {method}")
                    for r in rows:
                        validate(r)
                        r.update(case=case, query=name, kind="synthetic",
                                 edits=4, regime="random", source=start,
                                 source_covered="", sha256=thash, q_sha256=qhash,
                                 S_requested=s, order=order_index,
                                 schedule="static", input=tpath.name)
                        if method != "B0":
                            starts = list(map(int, r["starts"].split(";"))) if r["starts"] else []
                            r["source_covered"] = int(any(x <= start and start + m <= x + int(r["W"])
                                                           for x in starts))
                        answers.add((int(r["d"]), int(r["end"]), int(r["start"])))
                        if method in ("K", "D"):
                            if traces.setdefault(method, r["ks"]) != r["ks"]:
                                raise ValueError(f"threshold trajectory changed: {name} {method}")
                        if writer is None:
                            writer = csv.DictWriter(fp, fieldnames=RAW_HEAD + EXTRA,
                                                    extrasaction="ignore")
                            writer.writeheader()
                        writer.writerow(r)
                    fp.flush()
                if len(answers) != 1:
                    raise ValueError(f"answer mismatch: {name} {answers}")
                print("DONE", name, sorted(answers)[0], flush=True)
    summarize()


if __name__ == "__main__":
    main()
