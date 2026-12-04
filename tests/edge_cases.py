#!/usr/bin/env python3
"""Synthetic edge-case tests for the entry (no kit data needed).

Builds tiny snapshots in /tmp, runs entry/main.py once per case via file I/O,
and checks: exit 0, valid JSON output, <=10 picks, only eligible ids, no
duplicates, deterministic 2x byte-identical, and fast (<1s).
"""
import json
import os
import shutil
import subprocess
import sys
import time

ENTRY = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "main.py"))


def game(gid, visits, fav, sess, age, daily):
    return {"id": gid, "name": "G" + gid, "creator": "c",
            "visits": visits, "favorites": fav, "avg_session_min": sess,
            "days_since_release": age, "daily_visits": daily}


def run_case(case_id, snapshot):
    base = "/tmp/edge_" + case_id
    shutil.rmtree(base, ignore_errors=True)
    in_dir = os.path.join(base, "input")
    out_dir = os.path.join(base, "output")
    os.makedirs(in_dir)
    os.makedirs(out_dir)
    with open(os.path.join(in_dir, case_id + ".in"), "w") as fh:
        json.dump(snapshot, fh)
    env = dict(os.environ)
    env["MAKEFUN_INPUT_DIR"] = in_dir
    env["MAKEFUN_OUTPUT_DIR"] = out_dir
    results = []
    for _ in range(2):
        t0 = time.time()
        proc = subprocess.run([sys.executable, "-P", "-s", ENTRY],
                              env=env, cwd="/", capture_output=True, timeout=30)
        el = time.time() - t0
        out_path = os.path.join(out_dir, case_id + ".out")
        data = open(out_path, "rb").read() if os.path.exists(out_path) else b""
        results.append((proc.returncode, el, data, proc.stderr.decode("utf-8", "replace")[-200:]))
    (rc1, el1, data1, err1), (_, el2, data2, _) = results
    assert rc1 == 0, "exit != 0: %s" % err1
    assert data1 == data2, "non-deterministic output"
    assert el1 < 1.0 and el2 < 1.0, "too slow: %.2fs" % el1
    obj = json.loads(data1.decode("utf-8"))
    picks = obj["ranked"] if isinstance(obj, dict) else obj
    assert isinstance(picks, list) and len(picks) <= 10, "bad picks: %r" % picks
    assert len(set(picks)) == len(picks), "duplicate picks"
    eligible = {g["id"] for g in snapshot["games"] if g["visits"] < 25000}
    for p in picks:
        assert p in eligible, "ineligible pick %s" % p
    return picks


def main():
    cases = {
        "empty": {"snapshot_date": "2026-12-04", "games": []},
        "all_ineligible": {"snapshot_date": "2026-12-04", "games": [
            game("g1", 30000, 100, 10.0, 20, [100] * 14),
            game("g2", 25000, 100, 10.0, 20, [100] * 14)]},
        "all_zero_daily": {"snapshot_date": "2026-12-04", "games": [
            game("g1", 100, 5, 10.0, 30, [0] * 14),
            game("g2", 200, 9, 12.0, 30, [0] * 14)]},
        "age_one_day": {"snapshot_date": "2026-12-04", "games": [
            game("g1", 500, 40, 15.0, 1, [0] * 13 + [500]),
            game("g2", 300, 30, 15.0, 1, [0] * 13 + [300])]},
        "mixed": {"snapshot_date": "2026-12-04", "games": [
            game("g1", 5000, 400, 18.0, 20, [100, 120, 130, 150, 170, 200, 220, 260, 300, 350, 400, 450, 500, 550]),
            game("g2", 24000, 300, 5.0, 90, [800] * 14),
            game("g3", 26000, 300, 5.0, 90, [900] * 14)]},
    }
    for case_id, snapshot in cases.items():
        picks = run_case(case_id, snapshot)
        print("%-16s picks=%s" % (case_id, picks))
    print("EDGE CASES OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
