#!/usr/bin/env bash
# Primary run on a reserved Linux node, from the directory containing build/.
set -euo pipefail
export OMP_PLACES="${OMP_PLACES:-cores}" OMP_PROC_BIND="${OMP_PROC_BIND:-close}"
threads="${THREADS:-1,2,4,8}"
out="${1:-runs/main}"
python3 tools/run.py --out "$out" --n 100000000 --m 64,256 \
  --regimes random --edits 4 --seed 71001 --cases 20 \
  --threads "$threads" --samples 32,0 --factor 2 --block 262144 \
  --wave 16 --schedule static --warm 2 --reps 10
python3 tools/summarize.py "$out"
