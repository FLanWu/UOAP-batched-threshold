#!/usr/bin/env python3
"""Post-hoc answer check for a run directory against data/answers.csv.

Usage: verify_answers.py RUN_DIR DATASET
"""
import csv
import sys
from collections import Counter
from pathlib import Path

run = Path(sys.argv[1])
dataset = sys.argv[2]
base = Path(__file__).resolve().parents[1] / "data"
with (base / "answers.csv").open(encoding="utf-8", newline="") as f:
    golden = {
        Path(r["query"]).stem: (r["d_star"], r["end_exclusive"], r["start"])
        for r in csv.DictReader(f)
        if r["dataset"] == dataset
    }
with (run / "raw.csv").open(encoding="utf-8", newline="") as f:
    rows = list(csv.DictReader(f))
seen = {}
bad = []
configs = {}
for r in rows:
    key = r["query"]
    val = (r["d"], r["end"], r["start"])
    if key not in golden:
        bad.append(("unknown_query", key))
    elif val != golden[key]:
        bad.append(("answer", key, val, golden[key]))
    seen[key] = val
    configs.setdefault(key, set()).add((r["method"], r["threads"], r["S_requested"]))
missing = sorted(set(golden) - set(seen))
print("dataset", dataset, "queries_expected", len(golden), "queries_seen", len(seen),
      "rows", len(rows), "bad", len(bad))
for item in bad[:5]:
    print("BAD", item)
if missing:
    print("MISSING", missing[:5], "total", len(missing))
counts = Counter(len(v) for v in configs.values())
print("configs_per_query_histogram", dict(sorted(counts.items())))
print("row_counts_per_query", sorted(set(Counter(r["query"] for r in rows).values())))
if bad or missing:
    raise SystemExit(1)
print("ANSWERS_OK")
