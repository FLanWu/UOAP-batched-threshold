#!/usr/bin/env python3
"""Server-side scheduler for the remaining UOAP experiment stages.

The four seed-range runs main_a/main_b/chr1_a/chr1_b are already running.
This script waits for them, merges/checks them, launches sources and the
position experiment on the freed core groups, merges those, and finally runs
the block/wave ablations. Every step is logged to logs/orchestrator.log.
"""
import datetime
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

BASE = Path("/home/uoap/UOAP-migration-20261214/uoap")
PY = "/home/uoap/envs/uoap/bin/python"
ENV = os.environ.copy()
ENV["PATH"] = "/home/uoap/envs/uoap/bin:" + ENV.get("PATH", "")
ENV["OMP_PLACES"] = "cores"
ENV["OMP_PROC_BIND"] = "close"
LOGS = BASE / "logs"
LOGS.mkdir(exist_ok=True)

GROUPS = {"g0": "0-7", "g1": "8-15", "g2": "16-23", "g3": "24-31"}


def log(msg):
    stamp = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    print(f"[{stamp}] {msg}", flush=True)


def log_path(name):
    return LOGS / f"{name}.log"


def done(name):
    logf = log_path(name)
    if not (BASE / "runs" / name / "COMPLETE").exists() or not logf.exists():
        return False
    try:
        return "END " in logf.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False


def wait_done(names, timeout_hours=6.0):
    start = time.time()
    last_report = 0.0
    while not all(done(n) for n in names):
        for n in names:
            if done(n):
                continue
            logf = log_path(n)
            if logf.exists():
                text = logf.read_text(encoding="utf-8", errors="replace")
                if "Traceback (most recent call last)" in text:
                    raise RuntimeError(f"traceback in {n}; see {logf}")
        if time.time() - start > timeout_hours * 3600:
            raise RuntimeError(f"timeout waiting for {names}")
        if time.time() - last_report > 300:
            parts = []
            for n in names:
                f = BASE / "runs" / n / "raw.csv"
                rows = sum(1 for _ in f.open(encoding="utf-8", errors="replace")) - 1 if f.exists() else 0
                parts.append(f"{n}:{'done' if done(n) else 'running'}({rows})")
            log("waiting " + " ".join(parts))
            last_report = time.time()
        time.sleep(20)
    log("completed " + " ".join(names))


def launch(script, args, cores, name):
    logf = log_path(name)
    f = logf.open("w", encoding="utf-8")
    cmd = ["taskset", "-c", cores, "bash", str(BASE / "scripts" / script)] + [str(a) for a in args]
    log("LAUNCH " + " ".join(cmd))
    subprocess.Popen(cmd, cwd=BASE, env=ENV, stdout=f, stderr=subprocess.STDOUT,
                     start_new_session=True)


def run(cmd, label, check=True):
    log(f"RUN {label}: {' '.join(cmd)}")
    r = subprocess.run(cmd, cwd=BASE, env=ENV, text=True, capture_output=True)
    if r.stdout.strip():
        log(f"OUT {label}: " + r.stdout.strip()[-2000:])
    if r.stderr.strip():
        log(f"ERR {label}: " + r.stderr.strip()[-2000:])
    if check and r.returncode:
        raise RuntimeError(f"{label} failed with rc={r.returncode}")
    return r


def merge(kind, parts, verify=True):
    out = f"runs/{kind}"
    if (BASE / out / "COMPLETE").exists():
        log(f"merge {kind}: already present")
        return
    run([PY, "scripts/merge_runs.py", out] + [f"runs/{p}" for p in parts], f"merge {kind}")
    run([PY, "tools/summarize.py", out], f"summarize {kind}")
    if verify:
        run([PY, "tools/datasets.py", "--check-run", out], f"check-run {kind}")
        run([PY, "scripts/verify_answers.py", out, kind], f"answers {kind}")


def main():
    log("orchestrator start")
    # 1. main halves -> merge -> sources on socket 0 groups
    wait_done(["main_a", "main_b"])
    merge("main", ["main_a", "main_b"], verify=True)
    launch("run_external_split.sh", ["runs/sources_a", "sources", "91001", "10"], GROUPS["g0"], "sources_a")
    launch("run_external_split.sh", ["runs/sources_b", "sources", "91011", "10"], GROUPS["g1"], "sources_b")

    # 2. chr1 halves -> merge -> position on socket 1 groups
    wait_done(["chr1_a", "chr1_b"])
    merge("chr1", ["chr1_a", "chr1_b"], verify=True)
    launch("run_position_split.sh", ["runs/position_a", "81001", "5"], GROUPS["g2"], "position_a")
    launch("run_position_split.sh", ["runs/position_b", "81006", "5"], GROUPS["g3"], "position_b")

    # 3. sources -> merge (main groups become free)
    wait_done(["sources_a", "sources_b"])
    merge("sources", ["sources_a", "sources_b"], verify=True)

    # 4. position -> merge (chr1 groups become free)
    wait_done(["position_a", "position_b"])
    merge("position", ["position_a", "position_b"], verify=False)

    # 5. four block/wave ablations concurrently, then the fifth
    configs = [
        ("ablation_b8192_g16", "8192", "16", "g0"),
        ("ablation_b262144_g16", "262144", "16", "g1"),
        ("ablation_b1048576_g16", "1048576", "16", "g2"),
        ("ablation_b262144_g8", "262144", "8", "g3"),
    ]
    for name, block, wave, group in configs:
        launch("run_ablation.sh", [f"runs/{name}", block, wave, "82001", "5"], GROUPS[group], name)
    wait_done([c[0] for c in configs])
    launch("run_ablation.sh", ["runs/ablation_b262144_g32", "262144", "32", "82001", "5"],
           GROUPS["g0"], "ablation_b262144_g32")
    wait_done(["ablation_b262144_g32"])

    (LOGS / "orchestrator.done").write_text(
        datetime.datetime.now().astimezone().isoformat(timespec="seconds") + "\n", encoding="ascii"
    )
    log("orchestrator ALL DONE")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("ORCHESTRATOR FAILED")
        log(traceback.format_exc())
        raise
