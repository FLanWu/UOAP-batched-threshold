#!/usr/bin/env bash
# Main synthetic experiment, seed-range split (protocol permits non-overlapping ranges).
# Usage: run_main_split.sh OUT SEED CASES
set -euo pipefail
out="$1"
seed="$2"
cases="$3"
cd /home/uoap/UOAP-migration-20261214/uoap
source /opt/rh/devtoolset-11/enable
export PATH=/home/uoap/envs/uoap/bin:$PATH
export OMP_PLACES=cores OMP_PROC_BIND=close
echo "START $(date -Is) out=$out seed=$seed cases=$cases affinity=$(grep Cpus_allowed_list /proc/self/status)"
python3 tools/run.py --out "$out" --n 100000000 --m 64,256 --regimes random --edits 4 \
  --seed "$seed" --cases "$cases" --threads 1,2,4,8 --samples 32,0 --factor 2 \
  --block 262144 --wave 16 --schedule static --warm 2 --reps 10
python3 tools/summarize.py "$out"
echo "END $(date -Is) out=$out"
