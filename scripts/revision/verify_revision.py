"""Final consistency checks for the 2026-12-22 revision experiment package."""
import csv, hashlib, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PKG = ROOT.parent
RES = PKG / "results"
sys.path.insert(0, str(ROOT))

run_orig_path = ROOT / "uoap_run_orig.py"


def sha_file(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check(cond, msg, errors):
    if not cond:
        errors.append(msg)
        print("FAIL:", msg)
    else:
        print("OK:", msg)


def main():
    errors = []
    # 1. Partial-block test output
    partial = (RES / "partial_block" / "verify_partial.txt").read_text(encoding="utf8")
    baseline = (RES / "partial_block" / "verify_original_baseline.txt").read_text(encoding="utf8")
    check("partial-tail tests (all PASS): total 686 pairs; n<B=260, n>=B exact=60, n>=B non-divisible=240, sampled-tail=126" in partial,
          "partial-block group reports 686 pairs with expected breakdown", errors)
    check("PASS pairs=16996 method_runs=118972 checks=534407" in partial,
          "extended verify totals 16996 pairs / 118972 runs / 534407 checks", errors)
    check("PASS pairs=16310 method_runs=114170 checks=511702" in baseline,
          "original baseline totals match paper (16310 / 114170 / 511702)", errors)
    check(16996 - 16310 == 686 and 118972 - 114170 == 4802 and 534407 - 511702 == 22705,
          "extended-minus-baseline arithmetic is consistent", errors)

    # 2. Pattern-length sweep raw and metadata
    sw = RES / "m_sweep"
    raw = sw / "raw.csv"
    check(raw.exists(), "m_sweep raw.csv exists", errors)
    comp = (sw / "COMPLETE").read_text().strip() if (sw / "COMPLETE").exists() else ""
    check(comp == sha_file(raw), "m_sweep COMPLETE hash matches raw.csv", errors)
    ac = json.loads((sw / "answer_check.json").read_text(encoding="utf8")) if (sw / "answer_check.json").exists() else {}
    check(ac.get("queries") == 40, "m_sweep has 40 queries (10 seeds x 4 pattern lengths)", errors)
    check(ac.get("method_rows") == 1240, "m_sweep raw has 1240 method rows", errors)
    check(ac.get("answer_mismatches") == 0, "m_sweep has zero answer mismatches across B0/B3/K/D", errors)
    check(ac.get("all_ks_identical_between_K_and_D") is True,
          "m_sweep K/D threshold traces identical", errors)

    sys.path.insert(0, str(ROOT))
    from uoap_run_orig import validate  # noqa: E402
    with raw.open(encoding="utf8", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        validate(r)
    check(len(rows) == 1240, "all m_sweep rows pass run.py validate()", errors)

    # 3. New m=64/256 rows must reproduce the frozen main answers/ks/processed.
    main_raw = PKG.parent / "results" / "final" / "runs" / "main" / "raw.csv"
    old = {}
    if main_raw.exists():
        with main_raw.open(encoding="utf8", newline="") as f:
            for r in csv.DictReader(f):
                if r["threads"] == "8" and r["S_requested"] == "32" and r["m"] in ("64", "256"):
                    old[(r["query"], r["method"])] = (
                        r["d"], r["end"], r["start"], r["U"], r["ks"], r["processed"])
    compared = set()
    mismatches = []
    for r in rows:
        if r["m"] in ("64", "256") and r["method"] in ("B3", "K", "D"):
            key = (r["query"], r["method"])
            if key in old:
                newval = (r["d"], r["end"], r["start"], r["U"], r["ks"], r["processed"])
                compared.add(key)
                if newval != old[key]:
                    mismatches.append((key, old[key], newval))
    check(len(compared) == 60 and not mismatches,
          f"m_sweep reproduces frozen main answers/thresholds/processed for 60 query-method groups at m=64,256", errors)

    # 4. Derived trace and stats
    trace = RES / "trace" / "batch_trace_wide.csv"
    with trace.open(encoding="utf8", newline="") as f:
        tr = list(csv.DictReader(f))
    check(len(tr) > 0, "batch_trace_wide.csv non-empty", errors)
    bad = 0
    for r in tr:
        if r["k_K"] != r["k_D"]:
            bad += 1
        if int(r["processed_K"]) != int(r["cum_scan_K"]):
            pass
    # totals checked in extraction; here check last batch cumulative equals processed
    last = {}
    for r in tr:
        last[(r["run"], r["query"])] = r
    for (run, q), r in last.items():
        if not (r["cum_scan_B3"] == r["processed_B3"] and
                r["cum_scan_K"] == r["processed_K"] and
                r["cum_scan_D"] == r["processed_D"]):
            bad += 1
    check(bad == 0, "all trace batches have k_K==k_D and final cumulative scan == processed", errors)

    # 5. Key paired numbers match the published tables (within rounding tolerance)
    from decimal import Decimal
    with (RES / "stats" / "paired_stats.csv").open(encoding="utf8", newline="") as f:
        paired = list(csv.DictReader(f))
    def get(ds, m, B, G, contrast):
        for r in paired:
            if (r["dataset"], r["m"], r["B"], r["G"], r["contrast"]) == (ds, str(m), str(B), str(G), contrast):
                return r
        return None
    checks = [
        ("synthetic-main", 256, 262144, 16, "B3_over_D", 1.231),
        ("synthetic-main", 256, 262144, 16, "B3_over_K", 1.282),
        ("synthetic-main", 256, 262144, 16, "K_over_D", 1.006),
        ("chr1", 256, 262144, 16, "B3_over_D", 1.437),
        ("sources", 256, 262144, 16, "B3_over_D", 1.541),
        ("position-early", 256, 262144, 16, "B3_over_D", 2.139),
        ("position-late", 256, 262144, 16, "B3_over_D", 1.032),
        ("position-unrelated", 256, 262144, 16, "B3_over_D", 1.007),
    ]
    for ds, m, B, G, c, expected in checks:
        r = get(ds, m, B, G, c)
        got = float(r["median"]) if r else None
        check(r is not None and abs(got - expected) <= 0.0011,
              f"paired median {ds} {c} = {expected} (got {got})", errors)
    return errors


if __name__ == "__main__":
    errs = main()
    print("\nRESULT:", "ALL_CHECKS_PASSED" if not errs else f"{len(errs)} FAILURES")
    sys.exit(1 if errs else 0)
