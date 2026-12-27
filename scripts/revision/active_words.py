"""Direct instrumentation of Edlib active 64-bit word operations (1 thread, 5 seeds)."""
import csv, datetime, hashlib, io, json, os, platform, statistics, subprocess, sys
from pathlib import Path

REV = Path("/home/uoap/UOAP-revision-20261222")
ORIG = Path("/home/uoap/UOAP-migration-20261214/uoap")
OUT = REV / "experiments" / "active_words"
EXE = REV / "code_instr" / "build" / "uoap_instr"
SEEDS = list(range(71001, 71006))
METHODS = ["B3", "K", "D"]
S, FACTOR, WAVE, BLOCK, WARM, REPS = 32, 2, 16, 262144, 0, 1


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    OUT.mkdir(parents=True, exist_ok=False)
    manifest = {
        "purpose": "instrumented Edlib active 64-bit word operations",
        "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "definition": "sum of calculateBlock calls (64-bit word DP operations) during Edlib HW semi-global searches",
        "seeds": SEEDS, "methods": METHODS, "threads": 1,
        "n": 100000000, "m": 256, "block": BLOCK, "wave": WAVE,
        "samples": S, "factor": FACTOR, "warm": WARM, "reps": REPS,
        "exe_sha256": sha(EXE.read_bytes()),
        "lscpu": subprocess.check_output(["lscpu"], text=True),
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    expected = {}
    with (ORIG / "runs" / "main" / "raw.csv").open(encoding="utf8", newline="") as f:
        for r in csv.DictReader(f):
            if (r["m"] == "256" and r["threads"] == "8" and r["S_requested"] == "32"
                    and r["method"] in METHODS and r["query"] in {f"{x}_256_random_4" for x in SEEDS}):
                expected[(r["query"], r["method"])] = (r["d"], r["end"], r["start"])
    env = os.environ.copy()
    env.update(OMP_NUM_THREADS="1", OMP_DYNAMIC="FALSE", OMP_SCHEDULE="static",
               OMP_PLACES="cores", OMP_PROC_BIND="close")
    rows_out = []
    for seed in SEEDS:
        tpath = ORIG / "runs" / "main_a" / "inputs" / f"t{seed}.bin"
        qpath = ORIG / "data" / "datasets" / "main" / f"{seed}_256_random_4.bin"
        q = qpath.read_bytes()
        qhash = sha(q)
        for method in METHODS:
            cmd = ["taskset", "-c", "0", str(EXE), method, str(tpath), str(qpath),
                   str(BLOCK), str(S), str(FACTOR), str(WAVE), "1",
                   str(seed + 1000000007), str(WARM), str(REPS)]
            proc = subprocess.run(cmd, env=env, capture_output=True, text=True)
            if proc.returncode or proc.stderr:
                print("ERR", cmd, proc.stderr, flush=True)
            if proc.returncode:
                raise RuntimeError((cmd, proc.stderr))
            rows = list(csv.DictReader(io.StringIO(proc.stdout)))
            if len(rows) != 1:
                raise ValueError("expected one row")
            r = rows[0]
            ans = (r["d"], r["end"], r["start"])
            if ans != expected[(f"{seed}_256_random_4", method)]:
                raise ValueError(("answer mismatch", seed, method, ans, expected[(f"{seed}_256_random_4", method)]))
            rows_out.append({
                "query": f"{seed}_256_random_4", "case": SEEDS.index(seed),
                "method": method, "d": r["d"], "end": r["end"], "start": r["start"],
                "U": r["U"], "ks": r["ks"], "blocks": r["blocks"],
                "processed": r["processed"], "total_ms": r["total_ms"],
                "active_words": r["active_words"], "q_sha256": qhash,
            })
            print("DONE", seed, method, "active_words=", r["active_words"], flush=True)
    # wide per-query table
    byq = {}
    for r in rows_out:
        byq.setdefault(r["query"], {})[r["method"]] = r
    with (OUT / "raw_active_words.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows_out[0].keys()))
        w.writeheader(); w.writerows(rows_out)
    with (OUT / "per_query.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["case", "query", "active_B3", "active_K", "active_D",
                    "B3_over_K", "B3_over_D", "K_over_D", "processed_B3", "processed_K", "processed_D"])
        for q, d in sorted(byq.items()):
            a3, ak, ad = (int(d[m]["active_words"]) for m in METHODS)
            w.writerow([d["B3"]["case"], q, a3, ak, ad,
                        f"{a3/ak:.6f}", f"{a3/ad:.6f}", f"{ak/ad:.6f}",
                        d["B3"]["processed"], d["K"]["processed"], d["D"]["processed"]])
    # summary
    vals_b3k = [int(d["B3"]["active_words"]) / int(d["K"]["active_words"]) for d in byq.values()]
    vals_b3d = [int(d["B3"]["active_words"]) / int(d["D"]["active_words"]) for d in byq.values()]
    vals_kd = [int(d["K"]["active_words"]) / int(d["D"]["active_words"]) for d in byq.values()]
    with (OUT / "summary.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["contrast", "queries", "median", "mean", "min", "max"])
        for label, vals in [("B3_over_K", vals_b3k), ("B3_over_D", vals_b3d), ("K_over_D", vals_kd)]:
            w.writerow([label, len(vals), f"{statistics.median(vals):.6f}",
                        f"{statistics.mean(vals):.6f}", f"{min(vals):.6f}", f"{max(vals):.6f}"])
    check = {
        "queries": len(byq), "answer_mismatches": 0,
        "active_B3_ge_K_all": all(int(d["B3"]["active_words"]) >= int(d["K"]["active_words"]) for d in byq.values()),
        "active_K_ge_D_all": all(int(d["K"]["active_words"]) >= int(d["D"]["active_words"]) for d in byq.values()),
        "ks_K_eq_D_all": all(d["K"]["ks"] == d["D"]["ks"] for d in byq.values()),
    }
    (OUT / "answer_check.json").write_text(json.dumps(check, indent=2), encoding="utf8")
    digest = sha((OUT / "raw_active_words.csv").read_bytes())
    (OUT / "COMPLETE").write_text(digest + "\n", encoding="utf8")
    print("SUMMARY", check, flush=True)


if __name__ == "__main__":
    main()
