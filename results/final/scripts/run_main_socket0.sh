#!/usr/bin/env bash
# Main synthetic experiment, pinned to physical cores 0-7 (socket 0, no SMT).
set -euo pipefail
cd /home/uoap/UOAP-migration-20261214/uoap
source /opt/rh/devtoolset-11/enable
export PATH=/home/uoap/envs/uoap/bin:$PATH
export OMP_PLACES=cores OMP_PROC_BIND=close
export THREADS=1,2,4,8
echo "START $(date -Is) pid=$$ $(grep Cpus_allowed_list /proc/self/status)"
taskset -c 0-7 bash formal.sh runs/main
echo "END $(date -Is)"
