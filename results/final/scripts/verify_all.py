#!/usr/bin/env python3
"""Final structural verification for all UOAP result directories.

Usage: verify_all.py [RUNS_ROOT]  (default: runs)
Checks raw/COMPLETE hashes, query counts, configuration counts, repeat counts
and agreement of (d,end,start) across all methods for each query.
"""
import csv
import hashlib
import sys
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else BASE / "runs"

EXPECT = {
    "main": (40, 12800, 32, 10),
    "chr1": (40, 7600, 19, 10),
    "sources": (40, 7600, 19, 10),
    "pilot_frozen": (8, 600, 25, 3),
    "position": (30, 3300, 11, 10),
    "ablation_b8192_g16": (5, 550, 11, 10),
    "ablation_b262144_g16": (5, 550, 11, 10),
    "ablation_b1048576_g16": (5, 550, 11, 10),
    "ablation_b262144_g8": (5, 550, 11, 10),
    "ablation_b262144_g32": (5, 550, 11, 10),
    "ablation_b262144_g64": (5, 550, 11, 10),
}


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def check(name, expected):
    d = ROOT / name
    raw = d / "raw.csv"
    if not raw.exists() or not (d / "COMPLETE").exists():
        print(f"{name}: MISSING raw.csv or COMPLETE")
        return False
    if sha(raw) != (d / "COMPLETE").read_text(encoding="ascii").strip():
        print(f"{name}: COMPLETE hash mismatch")
        return False
    with raw.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    queries = {}
    configs = Counter()
    answers = {}
    for r in rows:
        q = r["query"]
        queries[q] = queries.get(q, 0) + 1
        configs[(q, r["method"], r["threads"], r["S_requested"])] += 1
        a = (r["d"], r["end"], r["start"])
        answers.setdefault(q, a)
        if answers[q] != a:
            print(f"{name}: answer disagreement on {q}")
            return False
    nq, nrows, nconfig, nreps = expected
    ok = (
        len(queries) == nq
        and len(rows) == nrows
        and set(queries.values()) == {nconfig * nreps}
        and set(configs.values()) == {nreps}
        and len(configs) == nq * nconfig
    )
    print(f"{name}: queries={len(queries)} rows={len(rows)} configs_per_query={nconfig} "
          f"reps_per_config={sorted(set(configs.values()))} rows_per_query={sorted(set(queries.values()))} "
          f"{'OK' if ok else 'MISMATCH'}")
    return ok


def main():
    all_ok = True
    for name, expected in EXPECT.items():
        if (ROOT / name).exists():
            all_ok &= check(name, expected)
        else:
            print(f"{name}: not present")
            all_ok = False
    print("ALL_OK" if all_ok else "SOME_CHECKS_FAILED")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
