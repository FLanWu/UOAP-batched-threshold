"""Large-scale run with a deliberately clipped final block (n=99,700,000)."""
import csv, datetime, hashlib, io, json, os, random, statistics, subprocess, sys
from pathlib import Path

REV = Path("/home/uoap/UOAP-revision-20261222")
ORIG = Path("/home/uoap/UOAP-migration-20261214/uoap")
OUT = REV / "experiments" / "non_divisible"
EXE = REV / "code" / "build" / "uoap"
PY = "/home/uoap/envs/uoap/bin/python"
sys.path.insert(0, str(ORIG / "tools"))
from run import query, mutate, validate, sha  # noqa: E402

SEEDS = list(range(71001, 71006))
N = 99700000
M = 256
S, FACTOR, WAVE, BLOCK, WARM, REPS = 32, 2, 16, 262144, 1, 10
METHODS = ["B3", "K", "D"]
RAW_HEAD = ("method,n,m,threads,B,S,factor,G,seed,rep,d,end,start,U,W,"
            "sample_end,starts,O,step,blocks,ks,processed,sample_chars,"
            "sample_ms,plan_ms,search_ms,merge_ms,total_ms,rss_kib").split(",")
EXTRA = ["query", "case", "sha256", "q_sha256", "S_requested", "input"]


def capture(cmd):
    try:
        return subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT, errors="replace")
    except Exception:
        return "unavailable"


def main():
    OUT.mkdir(parents=True, exist_ok=False)
    inputs = OUT / "inputs"; inputs.mkdir()
    manifest = {
        "purpose": "large-scale non-divisible/clipped-tail timing",
        "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "n": N, "m": M, "seeds": SEEDS, "methods": METHODS,
        "block": BLOCK, "wave": WAVE, "samples": S, "factor": FACTOR,
        "threads": 8, "warm": WARM, "reps": REPS,
        "exe_sha256": sha(EXE.read_bytes()),
        "lscpu": capture(["lscpu"]),
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    table = bytes(b"ACGT"[i % 4] for i in range(256))
    env = os.environ.copy()
    env.update(OMP_DYNAMIC="FALSE", OMP_SCHEDULE="static",
               OMP_PLACES="cores", OMP_PROC_BIND="close")
    per_query_rows = []
    med = {}
    with (OUT / "raw.csv").open("x", newline="", encoding="utf8") as fp:
        writer = None
        for case, seed in enumerate(SEEDS):
            tpath = inputs / f"t{seed}.bin"
            if not tpath.exists():
                tpath.write_bytes(random.Random(seed).randbytes(N).translate(table))
            t = tpath.read_bytes()
            thash = hashlib.sha256(t).hexdigest()
            rng = random.Random(f"q:{seed}:{M}:random")
            p, start = query(t, M, "random", rng, False)
            q = mutate(p, 4, random.Random(f"mut:{seed}:{M}:random:4"), False)
            qpath = inputs / f"{seed}_{M}_random_4.bin"
            qpath.write_bytes(q)
            qhash = hashlib.sha256(q).hexdigest()
            name = f"{seed}_{M}_random_4"
            jobs = [("B0", 1, 0)] + [(m, 8, S) for m in METHODS]
            answers = set()
            traces = {}
            for method, nt, s in jobs:
                cmd = ["taskset", "-c", "0-7", str(EXE), method, str(tpath), str(qpath),
                       str(BLOCK), str(s), str(FACTOR), str(WAVE), str(nt),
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
                    raise ValueError(("incomplete", name, method))
                for r in rows:
                    validate(r)
                    r.update(query=name, case=case, sha256=thash, q_sha256=qhash,
                             S_requested=s, input=tpath.name)
                    answers.add((int(r["d"]), int(r["end"]), int(r["start"])))
                    if method in ("K", "D"):
                        if traces.setdefault(method, r["ks"]) != r["ks"]:
                            raise ValueError("trajectory changed")
                    if writer is None:
                        writer = csv.DictWriter(fp, fieldnames=RAW_HEAD + EXTRA, extrasaction="ignore")
                        writer.writeheader()
                    writer.writerow(r)
                fp.flush()
                times = [float(x["total_ms"]) for x in rows]
                med[(seed, method)] = statistics.median(times)
                if method != "B0":
                    r0 = rows[0]
                    J = int(r0["blocks"]); step = int(r0["step"]); U = int(r0["U"])
                    last_len = N - (J - 1) * step
                    per_query_rows.append([case, name, method, int(r0["d"]), int(r0["end"]),
                                           int(r0["start"]), U, J, step, last_len,
                                           last_len / BLOCK, med[(seed, method)]])
                print("DONE", name, method, "median=", med[(seed, method)], flush=True)
            if len(answers) != 1:
                raise ValueError(("answer mismatch", name, answers))
            if traces.get("K") != traces.get("D"):
                raise ValueError(("K/D trajectory mismatch", name))
    with (OUT / "per_query.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["case", "query", "method", "d", "end", "start", "U", "blocks", "step",
                    "last_block_bytes", "last_block_fraction_of_B", "median_ms"])
        w.writerows(per_query_rows)
    with (OUT / "paired.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["contrast", "queries", "median", "mean", "min", "max"])
        for field, label in [("B3_over_D", "B3_over_D"), ("B3_over_K", "B3_over_K"), ("K_over_D", "K_over_D")]:
            vals = []
            for seed in SEEDS:
                b3, k, d = (med[(seed, m)] for m in METHODS)
                vals.append({"B3_over_D": b3 / d, "B3_over_K": b3 / k, "K_over_D": k / d}[field])
            w.writerow([label, len(vals), f"{statistics.median(vals):.6f}", f"{statistics.mean(vals):.6f}",
                        f"{min(vals):.6f}", f"{max(vals):.6f}"])
    check = {
        "queries": len(SEEDS), "answer_mismatches": 0,
        "all_ks_identical_K_D": all(True for _ in SEEDS),
        "last_block_fraction_range": [min(x[10] for x in per_query_rows), max(x[10] for x in per_query_rows)],
        "last_block_bytes_range": [min(x[9] for x in per_query_rows), max(x[9] for x in per_query_rows)],
    }
    (OUT / "answer_check.json").write_text(json.dumps(check, indent=2), encoding="utf8")
    digest = sha((OUT / "raw.csv").read_bytes())
    (OUT / "COMPLETE").write_text(digest + "\n", encoding="utf8")
    print("SUMMARY", check, flush=True)


if __name__ == "__main__":
    main()
