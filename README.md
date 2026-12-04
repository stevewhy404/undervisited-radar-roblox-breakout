# Undervisited Radar: Rank the Next Roblox Breakout

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/stevewhy404/undervisited-radar-roblox-breakout/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/stevewhy404/undervisited-radar-roblox-breakout/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

A make.fun entry for **Undervisited Radar: Rank the Next Roblox Breakout**
($500 USDC, 15 paid places). `main.py` (Python 3.13, standard library only)
reads one Roblox snapshot from `/input/<id>.in` and writes a ranked shortlist
of at most 10 eligible game ids (under 25,000 visits) to `/output/<id>.out`.

## How it ranks

- **Projected 30-day total.** Each game's recent daily level (mean of the
  last 3 days) is grown at its fitted log-slope — capped at 0.30/day, with
  the growth rate fading 3% a day — and added to its current visits. Games
  projected past 100,000 visits score highest. Slopes come from a log fit
  over all 14 days for established games, and over the nonzero days only
  for new launches (shrunk, since 2–4 points are noisy).
- **Staying power.** Last day at its 14-day max, favorites share, and
  average session length — the signals of a breakout that lasts rather
  than a one-day spike that fades.
- **Spike penalty.** An established game whose recent level is one huge
  day gets penalized: that is the spike archetype, and it fades.
- **Week climate.** The platform-wide drift of total daily visits
  separates weeks where nothing broke out (drift ~0 or negative) from
  breakout weeks. In a no-breakout week the answer is the empty list —
  the only passing answer there. Otherwise the list length adapts to how
  many established games are growing steadily: quiet weeks get at most
  4 picks, normal weeks 7, viral weeks 10.

## Local results

Tested with the kit's own checker on all 13 public examples:
**11 of 13 pass at their bar (84/100 dev points)** — the example, p02,
p03, p05, p06, p07, p08, p09, and all three no-breakout weeks (p10–p12,
answered with the empty list). p01 scores 0.25 and p04 0.37 against the
0.4 bar. Runs in ~0.05 s per case, far inside the 2 s cap.

## Run it

```sh
python3 main.py <snapshot.in> <answer.out>
# or, as the grader does (no arguments):
MAKEFUN_INPUT_DIR=/input MAKEFUN_OUTPUT_DIR=/output python3 main.py
```
