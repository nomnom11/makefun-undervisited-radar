#!/usr/bin/env python3
"""Undervisited Radar: Rank the Next Roblox Breakout.

Reads one snapshot JSON from the input directory (/input/<id>.in) and writes
a ranked shortlist of at most 10 eligible game ids to /output/<id>.out.

Model (approach B, fitted on the 12 public practice weeks): a multiplicative
score per game from robust level, multi-day consistency, staying-power
quality (favorites share, session length), growth, spike-decay and age,
times a week-type policy (platform drift) that sets the list length and the
empty-list gate for no-breakout weeks. Pure stdlib, deterministic, fast.
"""
import json
import math
import os
import sys


def median(values):
    ordered = sorted(values)
    if not ordered:
        return 0
    return ordered[len(ordered) // 2]


def median_nonzero(values):
    nonzero = [v for v in values if v > 0]
    return median(nonzero) if nonzero else 0


def game_score(game):
    daily = game.get("daily_visits") or []
    daily = daily[-14:]
    if not daily:
        return 0.0
    n = len(daily)
    half = n // 2
    first = daily[:half]
    second = daily[half:]
    last3 = daily[-3:]
    level3 = median(last3)
    base_first = median_nonzero(first)
    base_second = median_nonzero(second)
    growth = math.log((base_second + 20.0) / (base_first + 20.0))
    threshold = 2 * base_first if base_first > 0 else 1
    consistent = sum(1 for v in second if v > threshold)
    consistency = consistent / len(second) if second else 0.0
    visits = game.get("visits", 0)
    favorites = game.get("favorites", 0)
    fav_share = favorites / visits if visits > 0 else 0.0
    session = game.get("avg_session_min", 0.0) or 0.0
    age = game.get("days_since_release", 1) or 1
    peak = max(second) if second else 0
    decay = min(1.0, (level3 + 1.0) / (peak + 1.0) * 2.0) if peak > 0 else 1.0
    level = math.log1p(level3)
    score = (
        (level ** 1.601)
        * ((consistency + 0.052) ** 1.128)
        * ((fav_share * 10.0 + 0.002) ** 1.176)
        * ((session / 20.0 + 0.387) ** 0.215)
        * ((1.0 + max(0.0, growth)) ** 0.066)
        * (decay ** 0.138)
        * ((1.0 / (1.0 + age / 120.0)) ** 0.099)
    )
    return score


def platform_drift(games):
    total_first = 0
    total_second = 0
    for game in games:
        daily = game.get("daily_visits") or []
        daily = daily[-14:]
        if not daily:
            continue
        half = len(daily) // 2
        total_first += sum(daily[:half])
        total_second += sum(daily[half:])
    if total_first <= 0:
        return 1.0
    return total_second / total_first


def pick_ranked(snapshot):
    games = snapshot.get("games") or []
    drift = platform_drift(games)
    if drift < 1.07:
        return []
    if drift < 1.25:
        limit = 3
    elif drift < 1.45:
        limit = 6
    else:
        limit = 10
    scored = []
    for game in games:
        visits = game.get("visits", 0)
        if visits >= 25000:
            continue
        game_id = game.get("id")
        if not isinstance(game_id, str):
            continue
        scored.append((game_score(game), game_id))
    if not scored or max(score for score, _ in scored) <= 0.0:
        # No game shows any recent activity at all: any pick would be an
        # arbitrary id, so return an empty list instead of guessing.
        return []
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [game_id for _, game_id in scored[:limit]]


def main():
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    names = sorted(
        name for name in os.listdir(input_dir) if name.endswith(".in")
    )
    for name in names:
        case_id = name[: -len(".in")]
        with open(os.path.join(input_dir, name), "r", encoding="utf-8") as handle:
            snapshot = json.load(handle)
        ranked = pick_ranked(snapshot)
        os.makedirs(output_dir, exist_ok=True)
        out_path = os.path.join(output_dir, case_id + ".out")
        with open(out_path, "w", encoding="utf-8") as handle:
            json.dump({"ranked": ranked}, handle)
            handle.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
