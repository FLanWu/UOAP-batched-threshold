"""Thread-scaling (8/16/32 threads) and NUMA-placement experiment."""
import csv, datetime, hashlib, io, json, os, platform, random, statistics, subprocess, sys
from pathlib import Path

REV = Path("/home/uoap/UOAP-revision-20261222")
ORIG = Path("/home/uoap/UOAP-migration-20261214/uoap")
OUT = REV / "experiments" / "thread_numa"
EXE = REV / "code" / "build" / "uoap"
PY = "/home/uoap/envs/uoap/bin/python"
sys.path.insert(0, str(ORIG / "tools"))
from run import validate, sha  # noqa: E402

SEEDS = list(range(71001, 71006))
METHODS = ["B3", "K", "D"]
CONFIGS = [(8, "0-7", "socket0-half", 16), (16, "0-15", "socket0-all", 16), (32, "0-31", "two-sockets", 32)]
S, FACTOR, WAVE, BLOCK, WARM, REPS = 32, 2, 16, 262144, 1, 10
RAW_HEAD = ("method,n,m,threads,B,S,factor,G,seed,rep,d,end,start,U,W,"
            "sample_end,starts,O,step,blocks,ks,processed,sample_chars,"
            "sample_ms,plan_ms,search_ms,merge_ms,total_ms,rss_kib").split(",")
EXTRA = ["query", "case", "core_set", "placement", "sha256", "q_sha256", "input"]


def capture(cmd):
    try:
        return subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT, errors="replace")
    except Exception:
        return "unavailable"


def main():
    OUT.mkdir(parents=True, exist_ok=False)
    (OUT / "inputs").mkdir()
    manifest = {
        "purpose": "thread scaling 8/16/32 and dual-socket placement",
        "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "configs": [{"threads": t, "cores": c, "placement": p, "G": g} for t, c, p, g in CONFIGS],
        "n": 100000000, "m": 256, "block": BLOCK, "wave": WAVE,
        "samples": S, "factor": FACTOR, "warm": WARM, "reps": REPS,
        "methods": METHODS, "seeds": SEEDS,
        "exe_sha256": sha(EXE.read_bytes()),
        "lscpu": capture(["lscpu"]),
        "numactl": capture(["which", "numactl"]),
        "python": sys.version,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    # expected answers from existing main run
    expected = {}
    with (ORIG / "runs" / "main" / "raw.csv").open(encoding="utf8", newline="") as f:
        for r in csv.DictReader(f):
            if (r["m"] == "256" and r["threads"] == "8" and r["S_requested"] == "32"
                    and r["method"] in METHODS and r["query"] in {f"{x}_256_random_4" for x in SEEDS}):
                expected[(r["query"], r["method"])] = (r["d"], r["end"], r["start"])
    base_env = os.environ.copy()
    base_env.update(OMP_DYNAMIC="FALSE", OMP_SCHEDULE="static",
                    OMP_PLACES="cores", OMP_PROC_BIND="close")
    med = {}
    with (OUT / "raw.csv").open("x", newline="", encoding="utf8") as fp:
        writer = None
        for case, seed in enumerate(SEEDS):
            tpath = ORIG / "runs" / "main_a" / "inputs" / f"t{seed}.bin"
            qpath = ORIG / "data" / "datasets" / "main" / f"{seed}_256_random_4.bin"
            t = tpath.read_bytes(); q = qpath.read_bytes()
            thash, qhash = hashlib.sha256(t).hexdigest(), hashlib.sha256(q).hexdigest()
            for threads, cores, placement, wave in CONFIGS:
                for method in METHODS:
                    cmd = ["taskset", "-c", cores, str(EXE), method, str(tpath), str(qpath),
                           str(BLOCK), str(S), str(FACTOR), str(wave), str(threads),
                           str(seed + 1000000007), str(WARM), str(REPS)]
                    proc = subprocess.run(cmd, env=base_env, capture_output=True, text=True)
                    if proc.stderr:
                        print("STDERR", cmd, proc.stderr, flush=True)
                    if proc.returncode:
                        raise RuntimeError((cmd, proc.stderr))
                    rows = list(csv.DictReader(io.StringIO(proc.stdout)))
                    if len(rows) != REPS:
                        raise ValueError(("incomplete", method, seed, threads))
                    for r in rows:
                        validate(r)
                        r.update(query=f"{seed}_256_random_4", case=case, core_set=cores,
                                 placement=placement, sha256=thash, q_sha256=qhash,
                                 input=tpath.name)
                        if (r["d"], r["end"], r["start"]) != expected[(r["query"], method)]:
                            raise ValueError(("answer mismatch", r["query"], method, threads))
                        if writer is None:
                            writer = csv.DictWriter(fp, fieldnames=RAW_HEAD + EXTRA, extrasaction="ignore")
                            writer.writeheader()
                        writer.writerow(r)
                    fp.flush()
                    times = [float(x["total_ms"]) for x in rows]
                    med[(seed, threads, method)] = statistics.median(times)
                    print("DONE", seed, threads, method, f"{med[(seed,threads,method)]:.3f}", flush=True)
    # per-query and aggregate tables
    # write clean per_query separately
    with (OUT / "per_query.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["case", "query", "threads", "core_set", "placement", "G", "B3_ms", "K_ms", "D_ms",
                    "B3_over_D", "B3_over_K", "K_over_D", "B3_vs_8", "K_vs_8", "D_vs_8"])
        for case, seed in enumerate(SEEDS):
            q = f"{seed}_256_random_4"
            for threads, cores, placement, wave in CONFIGS:
                b3, k, d = (med[(seed, threads, m)] for m in METHODS)
                ref = {m: med[(seed, 8, m)] for m in METHODS}
                w.writerow([case, q, threads, cores, placement, wave, f"{b3:.6f}", f"{k:.6f}", f"{d:.6f}",
                            f"{b3/d:.6f}", f"{b3/k:.6f}", f"{k/d:.6f}",
                            f"{ref['B3']/b3:.6f}", f"{ref['K']/k:.6f}", f"{ref['D']/d:.6f}"])
    with (OUT / "paired.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["threads", "cores", "placement", "G", "contrast", "queries", "median", "mean", "min", "max"])
        for threads, cores, placement, wave in CONFIGS:
            for field, label in [("B3_over_D", "B3_over_D"), ("B3_over_K", "B3_over_K"), ("K_over_D", "K_over_D")]:
                vals = []
                for seed in SEEDS:
                    b3, k, d = (med[(seed, threads, m)] for m in METHODS)
                    vals.append({"B3_over_D": b3/d, "B3_over_K": b3/k, "K_over_D": k/d}[field])
                w.writerow([threads, cores, placement, wave, label, len(vals),
                            f"{statistics.median(vals):.6f}", f"{statistics.mean(vals):.6f}",
                            f"{min(vals):.6f}", f"{max(vals):.6f}"])
    with (OUT / "speedup.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["threads", "cores", "placement", "G", "method", "queries", "median_speedup_vs_8", "mean_speedup_vs_8", "min", "max"])
        for threads, cores, placement, wave in CONFIGS:
            for m in METHODS:
                vals = [med[(seed, 8, m)] / med[(seed, threads, m)] for seed in SEEDS]
                w.writerow([threads, cores, placement, wave, m, len(vals), f"{statistics.median(vals):.6f}",
                            f"{statistics.mean(vals):.6f}", f"{min(vals):.6f}", f"{max(vals):.6f}"])
    digest = sha((OUT / "raw.csv").read_bytes())
    (OUT / "COMPLETE").write_text(digest + "\n", encoding="utf8")
    print("COMPLETE", digest)


if __name__ == "__main__":
    main()
