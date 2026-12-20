#!/usr/bin/env python3
"""Merge non-overlapping seed-range run directories into one query-level dataset.

Usage: merge_runs.py OUT DIR [DIR ...]
Each source run must have a valid COMPLETE file for its raw.csv. Rows are
concatenated without changing any timing fields. The merged directory gets a
fresh raw.csv, COMPLETE, copied manifests and merge_info.json.
"""
import csv
import datetime
import hashlib
import json
import shutil
import sys
from pathlib import Path


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    out = Path(sys.argv[1])
    sources = [Path(x) for x in sys.argv[2:]]
    if out.exists():
        raise SystemExit(f"output exists: {out}")
    if not sources:
        raise SystemExit("no sources")
    header = None
    all_rows = []
    seen_queries = set()
    info = {
        "merged_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "sources": [],
    }
    for src in sources:
        comp = (src / "COMPLETE").read_text(encoding="ascii").strip()
        actual = sha(src / "raw.csv")
        if comp != actual:
            raise SystemExit(f"COMPLETE mismatch in {src}")
        with (src / "raw.csv").open(encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            if header is None:
                header = reader.fieldnames
            elif header != reader.fieldnames:
                raise SystemExit(f"header mismatch in {src}")
            rows = list(reader)
        queries = {r["query"] for r in rows}
        if seen_queries & queries:
            raise SystemExit(f"duplicate queries between runs: {sorted(seen_queries & queries)[:3]}")
        seen_queries |= queries
        all_rows.extend(rows)
        info["sources"].append(
            {
                "dir": str(src),
                "rows": len(rows),
                "queries": len(queries),
                "raw_sha256": actual,
                "manifest": json.loads((src / "manifest.json").read_text(encoding="utf-8")),
            }
        )
    out.mkdir(parents=True)
    with (out / "raw.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=header)
        writer.writeheader()
        writer.writerows(all_rows)
    merged_hash = sha(out / "raw.csv")
    (out / "COMPLETE").write_text(merged_hash + "\n", encoding="ascii")
    info["merged_raw_sha256"] = merged_hash
    info["merged_rows"] = len(all_rows)
    info["merged_queries"] = len(seen_queries)
    (out / "merge_info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    for src in sources:
        shutil.copy2(src / "manifest.json", out / (src.name + "_manifest.json"))
    merged_manifest = {
        "merged": True,
        "sources": [str(s) for s in sources],
        "source_manifests": [s.name + "_manifest.json" for s in sources],
        "merged_raw_sha256": merged_hash,
        "merged_rows": len(all_rows),
        "merged_queries": len(seen_queries),
        "note": "Non-overlapping seed-range halves merged without changing any timing row. "
                "See merge_info.json for the original manifests and hashes.",
    }
    (out / "manifest.json").write_text(json.dumps(merged_manifest, indent=2), encoding="utf-8")
    print("merged", len(sources), "runs ->", out, "rows", len(all_rows), "queries", len(seen_queries),
          "sha256", merged_hash)


if __name__ == "__main__":
    main()
