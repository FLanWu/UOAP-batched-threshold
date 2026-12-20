#!/usr/bin/env bash
# External corpus experiment, seed-range split.
# Usage: run_external_split.sh OUT chr1|sources SEED CASES
set -euo pipefail
out="$1"
mode="$2"
seed="$3"
cases="$4"
cd /home/uoap/UOAP-migration-20261214/uoap
source /opt/rh/devtoolset-11/enable
export PATH=/home/uoap/envs/uoap/bin:$PATH
export OMP_PLACES=cores OMP_PROC_BIND=close
if [ "$mode" = "chr1" ]; then
  input="--fasta data/chr1.fa"
elif [ "$mode" = "sources" ]; then
  input="--raw data/sources"
else
  echo "unknown mode: $mode" >&2
  exit 2
fi
echo "START $(date -Is) out=$out mode=$mode seed=$seed cases=$cases affinity=$(grep Cpus_allowed_list /proc/self/status)"
python3 tools/run.py --out "$out" $input --n 100000000 --m 64,256 --regimes random --edits 4 \
  --seed "$seed" --cases "$cases" --threads 1,2,4,8 --samples 32 --factor 2 \
  --block 262144 --wave 16 --schedule static --warm 2 --reps 10
python3 tools/summarize.py "$out"
echo "END $(date -Is) out=$out"
