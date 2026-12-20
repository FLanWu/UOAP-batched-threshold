#!/usr/bin/env bash
# Position/applicability experiment: early, late and unrelated query positions.
set -euo pipefail
cd /home/uoap/UOAP-migration-20261214/uoap
source /opt/rh/devtoolset-11/enable
export PATH=/home/uoap/envs/uoap/bin:$PATH
export OMP_PLACES=cores OMP_PROC_BIND=close
echo "START $(date -Is) affinity=$(grep Cpus_allowed_list /proc/self/status)"
python3 tools/run.py --out runs/position --n 100000000 --m 256 \
  --regimes early,late,unrelated --cases 10 --seed 81001 --edits 4 \
  --threads 1,8 --samples 32 --warm 2 --reps 10
python3 tools/summarize.py runs/position
echo "END $(date -Is)"
