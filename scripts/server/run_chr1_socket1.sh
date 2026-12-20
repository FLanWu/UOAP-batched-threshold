#!/usr/bin/env bash
# chr1 external validation, pinned to physical cores 16-23 (socket 1, no SMT).
set -euo pipefail
cd /home/uoap/UOAP-migration-20261214/uoap
source /opt/rh/devtoolset-11/enable
export PATH=/home/uoap/envs/uoap/bin:$PATH
export OMP_PLACES=cores OMP_PROC_BIND=close
echo "START $(date -Is) pid=$$ $(grep Cpus_allowed_list /proc/self/status)"
taskset -c 16-23 python3 tools/run.py --frozen-set chr1 --out runs/chr1 --exe build/uoap \
  --samples 32 --threads 1,2,4,8 --warm 2 --reps 10 --block 262144
python3 tools/summarize.py runs/chr1
echo "END $(date -Is)"
