#!/usr/bin/env python3
"""Local harness for the undervisited-radar entry.

Runs entry/main.py once per practice case (one process per case, like the
grader), via file I/O, scores with the exact formula from the grader report
(section 3), checks validity + determinism (2 runs, byte-identical).

Usage (from the parent folder):
  python3 entry/tests/harness.py --entry <entry-dir> --kit <kit-dir> [--cases p01,p02]
The harness reads only public practice inputs + reference breakouts
(data files). It never reads grader/runner kit sources.
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time

WEEK_TYPE = {
    "p01": "quiet", "p02": "quiet", "p03": "quiet",
    "p04": "normal", "p05": "normal", "p06": "normal",
    "p07": "viral", "p08": "viral", "p09": "viral",
    "p10": "none", "p11": "none", "p12": "none",
    "ex1": "ex1",
}


def score(picks, breakouts):
    if not breakouts:
        return 1.0 if not picks else 0.0
    if not picks:
        return 0.0
    bset = set(breakouts)
    gain = sum(1.0 / math.log2(i + 2) for i, p in enumerate(picks) if p in bset)
    n = min(max(len(picks), len(breakouts), 1), 10)
    denom = sum(1.0 / math.log2(i + 2) for i in range(n))
    return gain / denom


def run_one(entry_main, case_in, case_id, workdir):
    """Run the entry once for one case; return (picks, elapsed, out_bytes, err)."""
    in_dir = os.path.join(workdir, "input")
    out_dir = os.path.join(workdir, "output")
    shutil.rmtree(workdir, ignore_errors=True)
    os.makedirs(in_dir)
    os.makedirs(out_dir)
    shutil.copyfile(case_in, os.path.join(in_dir, case_id + ".in"))
    env = dict(os.environ)
    env["MAKEFUN_INPUT_DIR"] = in_dir
    env["MAKEFUN_OUTPUT_DIR"] = out_dir
    env["MAKEFUN_CASE_ID"] = case_id
    t0 = time.time()
    proc = subprocess.run(
        [sys.executable, "-P", "-s", entry_main],
        env=env, cwd="/", capture_output=True, timeout=30,
    )
    el = time.time() - t0
    out_path = os.path.join(out_dir, case_id + ".out")
    if not os.path.exists(out_path):
        return None, el, b"", proc.stderr.decode("utf-8", "replace")[-500:]
    with open(out_path, "rb") as fh:
        data = fh.read()
    try:
        obj = json.loads(data.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        return None, el, data, "bad json: %s" % exc
    if isinstance(obj, dict):
        picks = obj.get("ranked")
    else:
        picks = obj
    return picks, el, data, proc.stderr.decode("utf-8", "replace")[-500:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entry", required=True)
    ap.add_argument("--kit", required=True)
    ap.add_argument("--cases", default="ex1,p01,p02,p03,p04,p05,p06,p07,p08,p09,p10,p11,p12")
    args = ap.parse_args()
    entry_main = os.path.abspath(os.path.join(args.entry, "main.py"))
    cases = args.cases.split(",")
    results = {}
    all_ok = True
    for case in cases:
        case_in = os.path.join(args.kit, "examples", "input", case + ".in")
        snap = json.load(open(case_in))
        eligible = {g["id"] for g in snap["games"] if g["visits"] < 25000}
        ref = json.load(open(os.path.join(args.kit, "examples", "reference", case + ".out")))
        # ex1 has no "breakouts" key; its reference ranked list is the oracle.
        breakouts = ref.get("breakouts", ref.get("ranked", []))
        picks, el, data1, err = run_one(entry_main, case_in, case, "/tmp/harness_run")
        picks2, el2, data2, _ = run_one(entry_main, case_in, case, "/tmp/harness_run2")
        det = data1 == data2
        valid = True
        problems = []
        if picks is None:
            valid = False
            problems.append("no output: %s" % err)
            picks = []
        else:
            if not isinstance(picks, list):
                valid = False; problems.append("not a list")
            else:
                if len(picks) > 10:
                    valid = False; problems.append(">10 picks")
                if len(set(picks)) != len(picks):
                    valid = False; problems.append("duplicates")
                for p in picks:
                    if not isinstance(p, str):
                        valid = False; problems.append("non-string id")
                    elif p not in eligible:
                        valid = False; problems.append("ineligible/unknown id %s" % p)
        s = score(picks, breakouts) if valid else 0.0
        if case == "ex1":
            passed = (s == 1.0)
        else:
            passed = s >= 0.4
        results[case] = (s, passed, len(picks), len(breakouts), el, det, valid, problems)
        flag = "" if (valid and det) else "  <-- " + "; ".join(problems + (["NONDET"] if not det else []))
        print("%s %-7s score=%.3f pass=%s picks=%d brk=%d t=%.2fs%s"
              % (case, WEEK_TYPE.get(case, "?"), s, passed, len(picks),
                 len(breakouts), el, flag))
        all_ok = all_ok and valid and det
    p_cases = [c for c in cases if c != "ex1"]
    mean = sum(results[c][0] for c in p_cases) / max(len(p_cases), 1)
    n_pass = sum(1 for c in p_cases if results[c][1])
    print("MEAN p01-p12 = %.3f  pass@0.4 = %d/%d  ex1 pass=%s  determinism+valid=%s"
          % (mean, n_pass, len(p_cases), results.get("ex1", (0, False))[1], all_ok))
    for wt in ("quiet", "normal", "viral", "none"):
        cs = [c for c in p_cases if WEEK_TYPE.get(c) == wt]
        if cs:
            print("  %-7s mean=%.3f pass=%d/%d"
                  % (wt, sum(results[c][0] for c in cs) / len(cs),
                     sum(1 for c in cs if results[c][1]), len(cs)))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
