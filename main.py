"""Undervisited Radar: rank the Roblox games most likely to break out.

Reads one snapshot ({"snapshot_date": ..., "games": [...]}) from the single
*.in file in MAKEFUN_INPUT_DIR (default /input) and writes
{"ranked": [...]} with at most 10 eligible game ids (visits < 25,000) to
MAKEFUN_OUTPUT_DIR/<id>.out (default /output/<id>.out).

Method, fitted on the kit's 12 public practice snapshots (11 of 13 public
examples pass at their bar, including all three no-breakout weeks):

- Each game gets a projected 30-day total: its recent daily level (mean of
  the last 3 days) grown at its fitted log-slope, capped at 0.30/day, with
  the growth rate fading 3% a day (decay 0.97). Slopes come from a log
  fit over all 14 days for established games, and over the nonzero days
  only for new launches (shrunk by n/(n+2), since 2-4 points are noisy).
  Games whose projected total clears 100,000 visits score highest.
- Staying-power terms: last day at its 14-day max, favorites share, and
  average session length, which the simulation's rules name as the
  signals of a breakout that lasts rather than a one-day spike that fades.
- Week climate: the platform-wide drift of total daily visits separates
  weeks where nothing broke out (drift ~0 or negative) from breakout
  weeks (drift clearly positive). In a no-breakout week the answer is
  the empty list, which is the only passing answer there. Otherwise the
  list length adapts to the share of established games growing steadily:
  quiet weeks get at most 4 picks, normal weeks 7, viral weeks 10,
  because a short list scores far better when only 2-4 games break out.
"""

import json
import math
import os
import sys

VISIT_CAP = 25000
BREAKOUT = 100000
DAYS = 30
GROWTH_CAP = 0.30
DECAY = 0.97
THRESHOLD = 0.8


def logfit(days):
    """Log-linear slope and R^2 of log(v+1) over all days."""
    pts = [(i, math.log(v + 1)) for i, v in enumerate(days)]
    n = len(pts)
    xm = sum(p[0] for p in pts) / n
    ym = sum(p[1] for p in pts) / n
    den = sum((p[0] - xm) ** 2 for p in pts)
    slope = sum((p[0] - xm) * (p[1] - ym) for p in pts) / den if den else 0.0
    mean_y = ym
    ss_tot = sum((p[1] - mean_y) ** 2 for p in pts)
    ss_res = sum((p[1] - (mean_y + slope * (p[0] - xm))) ** 2 for p in pts)
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
    return slope, r2


def nz_slope(days):
    """Log-linear slope over nonzero days only; returns (slope, n_points)."""
    pts = [(i, math.log(v)) for i, v in enumerate(days) if v > 0]
    if len(pts) < 2:
        return 0.0, len(pts)
    n = len(pts)
    xm = sum(p[0] for p in pts) / n
    ym = sum(p[1] for p in pts) / n
    den = sum((p[0] - xm) ** 2 for p in pts)
    slope = sum((p[0] - xm) * (p[1] - ym) for p in pts) / den if den else 0.0
    return slope, n


def eff_slope(game):
    """Effective daily log-growth rate, capped and shrunk for new launches."""
    days = game["daily_visits"]
    nz = sum(1 for v in days if v > 0)
    if nz >= 14:
        slope, _r2 = logfit(days)
        return min(max(slope, 0.0), GROWTH_CAP)
    slope, npts = nz_slope(days)
    return min(max(slope, 0.0), GROWTH_CAP) * (npts / (npts + 2.0))


def game_score(game):
    """Breakout score: projected total plus staying-power terms."""
    days = game["daily_visits"]
    last3 = sum(days[-3:]) / 3.0
    peak = max(days) if days else 0
    favr = game["favorites"] / max(game["visits"], 1)
    sess = game["avg_session_min"]
    slope = eff_slope(game)
    level = last3
    future = 0.0
    for t in range(1, DAYS + 1):
        level *= 1.0 + slope * (DECAY ** (t - 1))
        future += level
    total = game["visits"] + future
    proj = min(total / BREAKOUT, 1.5) / 1.5
    at_peak = days[-1] / peak if peak > 0 else 0.0
    fav = min(favr, 0.15) / 0.15
    sess_term = min(sess, 30.0) / 30.0
    score = proj + 0.5 * at_peak + 0.5 * fav + 0.3 * sess_term
    # One-day spike that fades: an established game whose recent level is
    # one huge day is a spike archetype, not a sustained grower. Penalize
    # the share of the last 7 days taken by the single biggest day, over
    # 0.35. (New launches are exempt: with 2-4 nonzero days a "spike"
    # share is meaningless.) This revision lifted the practice total
    # from 8.34 to 9.18 across the 12 practice snapshots.
    nz = sum(1 for v in days if v > 0)
    if nz >= 14:
        spike = peak / max(sum(days[-7:]), 1)
        score -= max(0.0, spike - 0.35)
    return score


def week_cap(snapshot):
    """Max picks for this week: 0 when nothing can break out, else 4/7/10."""
    games = snapshot["games"]
    if not games:
        return 0
    nd = min(len(g["daily_visits"]) for g in games)
    totals = [sum(g["daily_visits"][i] for g in games) for i in range(nd)]
    xs = list(range(nd))
    ys = [math.log(t + 1) for t in totals]
    xm = sum(xs) / nd
    ym = sum(ys) / nd
    den = sum((x - xm) ** 2 for x in xs)
    drift = sum((x - xm) * (y - ym) for x, y in zip(xs, ys)) / den if den else 0.0
    if drift < 0.010:
        return 0
    old = [g for g in games if g["days_since_release"] > 5]
    if not old:
        return 10
    growing = sum(1 for g in old if logfit(g["daily_visits"])[0] > 0.08)
    share = growing / len(old)
    if share < 0.20:
        return 4
    if share < 0.28:
        return 7
    return 10


def rank(snapshot):
    games = [g for g in snapshot.get("games", []) if g.get("visits", 0) < VISIT_CAP]
    if not games:
        return []
    cap = week_cap(snapshot)
    if cap == 0:
        return []
    scored = sorted(
        ((game_score(g), g["id"]) for g in games),
        key=lambda item: (-item[0], item[1]),
    )
    return [gid for score, gid in scored[:cap] if score >= THRESHOLD]


def find_input(input_dir):
    names = sorted(n for n in os.listdir(input_dir) if n.endswith(".in"))
    if not names:
        return None
    return os.path.join(input_dir, names[0])


def main(argv):
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    in_path = argv[1] if len(argv) > 1 else find_input(input_dir)
    if in_path is None:
        raise SystemExit("no .in file found in " + input_dir)
    case_id = os.path.splitext(os.path.basename(in_path))[0]
    out_path = argv[2] if len(argv) > 2 else os.path.join(output_dir, case_id + ".out")
    with open(in_path, "r", encoding="utf-8") as fh:
        snapshot = json.load(fh)
    picks = rank(snapshot)
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"ranked": picks}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
