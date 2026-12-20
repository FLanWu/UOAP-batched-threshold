#!/usr/bin/env bash
# Concise progress report for the UOAP runs on the server.
set -uo pipefail
cd /home/uoap/UOAP-migration-20261214/uoap
date -Is
for d in runs/*; do
  [ -d "$d" ] || continue
  if [ -f "$d/COMPLETE" ]; then
    printf '%-28s DONE rows=%s\n' "$d" "$(wc -l < "$d/raw.csv" 2>/dev/null || echo 0)"
  elif [ -f "$d/raw.csv" ]; then
    printf '%-28s RUNNING rows=%s\n' "$d" "$(wc -l < "$d/raw.csv" 2>/dev/null || echo 0)"
  else
    printf '%-28s NOTSTARTED\n' "$d"
  fi
done
echo "runner_procs=$(pgrep -fc 'tools/run.py' || true)"
ps -eo pid,psr,etime,cmd | grep -E 'tools/run.py|formal.sh' | grep -v grep | sed -n '1,8p'
