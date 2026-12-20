#!/usr/bin/env bash
# After the main run: verify frozen input hashes and golden answers.
set -euo pipefail
cd /home/uoap/UOAP-migration-20261214/uoap
export PATH=/home/uoap/envs/uoap/bin:$PATH
python3 tools/datasets.py --check-run runs/main
python3 scripts/verify_answers.py runs/main main
