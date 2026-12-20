#!/usr/bin/env bash
# Exploratory ablation: vary block length B or batch size G on synthetic text.
# Usage: run_ablation.sh OUT BLOCK WAVE [SEED] [CASES]
set -euo pipefail
out="$1"
block="$2"
wave="$3"
seed="${4:-82001}"
cases="${5:-5}"
cd /home/uoap/UOAP-migration-20261214/uoap
source /opt/rh/devtoolset-11/enable
export PATH=/home/uoap/envs/uoap/bin:$PATH
export OMP_PLACES=cores OMP_PROC_BIND=close
echo "START $(date -Is) out=$out block=$block wave=$wave seed=$seed cases=$cases affinity=$(grep Cpus_allowed_list /proc/self/status)"
python3 tools/run.py --out "$out" --n 100000000 --m 256 --regimes random --edits 4 \
  --seed "$seed" --cases "$cases" --threads 1,8 --samples 32 --block "$block" \
  --wave "$wave" --warm 2 --reps 10 --schedule static
python3 tools/summarize.py "$out"
echo "END $(date -Is) out=$out"
