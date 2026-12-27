# Benefits and Applicability Boundaries of Batched Threshold Updating for Optimal Approximate Substring Matching on Long Texts

This repository contains the implementation, query and answer data, timing records, and result summaries for the paper of the same title. The study examines how a feasible upper bound can be tightened at batch boundaries during block-parallel approximate substring matching, and characterizes the conditions under which the resulting gain is useful.

## Repository layout

```text
code/                  C++17/OpenMP implementation, Edlib sources, tools and tests
code/data/             Query sets, answers, dataset notes and small generated inputs
results/final/         Raw timings, summaries, paired ratios, manifests and logs
results/revision/      Revision additions: m sweep, partial-tail tests, traces and statistics
scripts/               Analysis and run-verification scripts; revision scripts in scripts/revision/
```

No server login name, password, private key, or local monitoring script is included.

## Key reported results

- Main setting: text length \(n=10^8\), pattern length \(m=256\), eight threads, \(S=32\).
- D versus static B3: median paired ratio 1.231 (95% resampling interval 1.112--1.597).
- K versus static B3: 1.282 (1.116--1.587); K/D: 1.006.
- Single-thread K versus B3: 1.271.
- chr1 and sources: B3/D = 1.437 and 1.541; early-position queries: 2.139.
- At \(m=64\): no gain (B3/D = B3/K = 0.999).
- Block/batch ablation: \(G=64\) gives B3/D = 1.243; a 1 MiB block gives 1.241.
- Verification: 16,996 inputs, 118,972 method calls, 534,407 checks, including 686 partial-tail/non-divisible cases; PASS.
- Pattern-length sweep (10 seeds, 8 threads, S=32): B3/D mean 0.999 at m=64; 1.277 at m=128, 1.371 at m=256, and 1.541 at m=512.
- Thread scaling (5 seeds, G=16 for 8/16 threads and G=32 for 32 threads): 16 threads give 1.99x over 8 threads; 32 threads give 3.25x (B3) and about 3.9x (K/D).
- Active-word instrumentation (5 queries, 1 thread): B3/K median active 64-bit word ratio 1.52 (range 1.06--2.91); K/D 1.0001.
- Large clipped-tail run (n=99,700,000, 5 seeds): final blocks 225,880--227,400 bytes (86--87% of B), zero answer mismatches, median B3/D=1.374 and K/D=1.021.

The exact tables and per-query records are in `results/final/result_tables.md` and `results/final/runs/`. Revision experiments (partial-tail tests, pattern-length sweep, batch traces, and query-level statistics) are documented in `results/revision/`; the sweep manifest and `answer_check.json` record its parameters and zero-mismatch verification.

## Data and large files

The complete experiment uses texts of \(10^8\) bytes. The repository includes:

- all query files and query/answer CSV files for the formal runs;
- the 10 MB pilot texts (`pilot/t1701.bin`, `pilot/t1702.bin`);
- raw timings, summaries, paired ratios, manifests, COMPLETE files and logs.

The following large source inputs are not included:

- `data/original/chr1.fna.gz` (about 65 MB);
- `data/original/sources.100MB.gz` (about 24 MB);
- the 20 generated main texts `t*.bin` (about 2 GB uncompressed).

They can be obtained from the official sources listed in `code/data/README.md` and regenerated with `code/tools/datasets.py`.

## Reproduction

Requirements: Linux, GCC with OpenMP, Python 3.13, and the vendored Edlib source. The code is run from `code/`.

```bash
cd code
bash build.sh
python3 tools/datasets.py          # after placing the original compressions in data/original/
bash formal.sh runs/main
python3 tools/datasets.py --check-run runs/main
python3 ../scripts/server/verify_all.py runs
```

See `code/README.md` and `code/data/README.md` for dataset construction, seed rules, sampling positions, and individual experiment commands.

## Third-party material

Edlib is included under its MIT license; see `code/vendor/LICENSE` and `code/vendor/PROVENANCE.md`.
