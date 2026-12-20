#!/usr/bin/env bash
# Merge the two seed-range halves of main and chr1, then verify hashes and answers.
set -euo pipefail
cd /home/uoap/UOAP-migration-20261214/uoap
export PATH=/home/uoap/envs/uoap/bin:$PATH
python3 scripts/merge_runs.py runs/main runs/main_a runs/main_b
python3 tools/summarize.py runs/main
python3 tools/datasets.py --check-run runs/main
python3 scripts/verify_answers.py runs/main main
python3 scripts/merge_runs.py runs/chr1 runs/chr1_a runs/chr1_b
python3 tools/summarize.py runs/chr1
python3 tools/datasets.py --check-run runs/chr1
python3 scripts/verify_answers.py runs/chr1 chr1
