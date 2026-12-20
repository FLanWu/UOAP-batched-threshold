#!/usr/bin/env bash
# Position/applicability experiment, seed-range split.
# Usage: run_position_split.sh OUT SEED CASES
set -euo pipefail
out="$1"
seed="$2"
cases="$3"
cd /home/uoap/UOAP-migration-20261214/uoap
source /opt/rh/devtoolset-11/enable
export PATH=/home/uoap/envs/uoap/bin:$PATH
export OMP_PLACES=cores OMP_PROC_BIND=close
echo "START $(date -Is) out=$out seed=$seed cases=$cases affinity=$(grep Cpus_allowed_list /proc/self/status)"
python3 tools/run.py --out "$out" --n 100000000 --m 256 \
  --regimes early,late,unrelated --cases "$cases" --seed "$seed" --edits 4 \
  --threads 1,8 --samples 32 --warm 2 --reps 10 --block 262144 --wave 16 \
  --factor 2 --schedule static
python3 tools/summarize.py "$out"
echo "END $(date -Is) out=$out"
