# Fantasy League Wrapped

A Claude skill that turns your fantasy football league's regular season into a "wrapped"-style recap page you can send to the group chat. It works with **Sleeper, ESPN and Yahoo** leagues.

**[See the live demo →](https://thepizzzah.github.io/fantasy-league-wrapped/demo/)** (a real 12-team dynasty season, with names changed)

[![League Wrapped demo](images/hero.png)](https://thepizzzah.github.io/fantasy-league-wrapped/demo/)

| One player vs a whole team | Starts vs sits | A report card for every team |
|---|---|---|
| ![One player outscored a whole team](images/one-player.png) | ![Lineup efficiency for every manager](images/starts-vs-sits.png) | ![Team report card](images/report-card.png) |

It uses your league's real data to build one scrolling page:

- **Results:** top games, weekly highs and lows, luck (all-play vs actual record)
- **Lineups:** start/sit mistakes and points left on the bench
- **Box-score records:** TDs, yards, receptions, fumbles and INTs
- **Moves:** every trade, ranked; the draft revisited; waiver and FAAB stats
- **Roster:** the injury ward and NFL team stacks
- **Fun:** a Hall of Shame, awards, and a clickable report card for every team with letter grades

## Install

Claude Code:

```bash
git clone https://github.com/thepizzzah/fantasy-league-wrapped ~/.claude/skills/fantasy-league-wrapped
```

Claude.ai or the desktop app: download this repo as a zip and upload it where you manage your skills.

You need Python 3 (standard library only).

## Use

Ask Claude something like:

> Make a league wrapped for my Sleeper league 123456789012345678. It's a dynasty league.

> Do a season recap for our ESPN league 1234567.

## How it gets the data

Everything is computed from one file in a shared format, `league.json` (see [references/data-format.md](references/data-format.md)).

| Platform | How the data gets into `league.json` |
|---|---|
| Sleeper | `scripts/fetch_sleeper.py` pulls it from Sleeper's public API. No login needed. |
| ESPN | Claude builds it with a fantasy-league connector, if you have one, or from ESPN's public API. Private leagues need your own `espn_s2` and `SWID` cookies, which you set as environment variables yourself. |
| Yahoo | Claude builds it with a fantasy-league connector, since Yahoo's API needs a sign-in. Without one, you need your own Yahoo developer app. |

Then `scripts/compute_stats.py` works out every stat:

```bash
python scripts/fetch_sleeper.py <league_id> --out wrapped-data   # Sleeper only
python scripts/compute_stats.py wrapped-data/league.json
```

It warns if any team's starter points don't add up to its weekly score. The Sleeper script also checks that box-score stats times your league's scoring reproduce every starter's points.

## Notes

- **Testing.** Sleeper support has been tested end to end on a real league. ESPN and Yahoo use the same stats script, but the data step depends on what Claude can reach, so check the warnings and spot-check a few numbers.
- **Hindsight lineups.** "Best lineup" uses hindsight and your league's real roster slots. Backup QBs inflate bench totals, so lineup losses and worst sits are the fairer stats.
- **Trades.** Trades are scored by the points the new players scored as starters for their new team. Future picks can't be scored yet.

MIT licensed.
