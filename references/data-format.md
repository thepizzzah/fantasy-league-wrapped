# league.json: the shared data format

`scripts/compute_stats.py` reads one file, `league.json`, and doesn't care which platform it came from:

- **Sleeper:** `scripts/fetch_sleeper.py` writes the file for you.
- **ESPN and Yahoo:** you build it yourself. See "Getting the data" below.

## Format

```json
{
  "platform": "espn",
  "league": {
    "name": "League name", "season": "2026", "weeks": 14,
    "type": "redraft | keeper | dynasty",
    "playoff_teams": 6,
    "roster_slots": ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "K", "DEF"]
  },
  "teams": { "1": { "name": "Manager or team name", "team_name": "optional" } },
  "players": { "p123": { "name": "Player Name", "pos": "WR", "nfl_team": "MIA", "injury": "IR" } },
  "matchups": [
    { "week": 1, "team": "1", "matchup_id": 1, "score": 112.4,
      "starters": [ { "player": "p123", "slot": "WR", "points": 18.2 } ],
      "bench":    [ { "player": "p456", "points": 4.0 } ] }
  ],
  "player_stats": { "1": { "p123": { "td": 1, "pass_td": 0, "pass_yd": 0, "rush_yd": 3, "rec_yd": 96,
                                     "rec": 7, "fum": 0, "fum_lost": 0, "pass_int": 0 } } },
  "rosters": { "1": ["p123", "p456"] },
  "transactions": [
    { "type": "trade | waiver | free_agent", "week": 3, "time": 1757000000000,
      "teams": ["1", "2"], "adds": { "p123": "2" }, "drops": { "p123": "1" }, "bid": 0,
      "picks": [ { "season": "2027", "round": 2, "original_team": "1", "to": "2" } ],
      "faab":  [ { "to": "1", "amount": 10 } ] }
  ],
  "draft": [ { "pick": 1, "round": 1, "team": "4", "original_team": "4", "player": "p789" } ]
}
```

### Rules

**Required:** `league`, `teams`, `players` and `matchups`. Everything else is optional; a section with no data is skipped on the page.

**Team keys.** Use any team ID as the key, as long as the same ID is used everywhere in the file. `name` is the label the page shows; use the manager's name, since that's who gets roasted.

**Matchups.** There is one entry per team per regular-season week.
- Two teams that played each other share a `matchup_id`.
- `score` must equal the sum of the starters' points. The script warns when it doesn't.
- `bench` is needed for every start/sit stat, so don't skip it.

**Slot and position names.** `QB RB WR TE K DEF`, plus these flex slots:

| Slot | Who can fill it |
|---|---|
| `FLEX` | RB, WR, TE |
| `SUPER_FLEX` | QB, RB, WR, TE |
| `WRRB_FLEX` | WR, RB |
| `REC_FLEX` | WR, TE |

- List lineup slots only. Leave out bench, IR and taxi.
- Defense is always `DEF`, for both position and slot.

**`player_stats`** holds box-score numbers by week, then player. Starters are enough.
- `td` is every touchdown the player scored.
- Leave the whole section out if you can't get real stats. Don't estimate.

**`rosters`** means current rosters. They feed the injury ward and NFL team stacks.

**`draft`** is the season's draft: the rookie draft in a dynasty or keeper league.
- `original_team` is whose pick it was originally. Traded picks are matched through it.

## Getting the data

### Use a fantasy connector if you have one

Fantasy-league connectors or MCP tools often cover ESPN, Yahoo and Sleeper. Use one if it's available.

- **Bench points.** Some tools list starters only. Look for a call that returns a team's roster for a given week with points, because bench points are needed.
- **Call count.** Count the calls first. A full season can be about weeks × teams roster calls. If that's a lot, tell the user before starting.

### ESPN, using the public API

Base URL:

`https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/{year}/segments/0/leagues/{leagueId}`

Choose what comes back by adding `?view=` parameters:

| Need | View and options |
|---|---|
| League name, slot counts, number of weeks, playoff teams | `mSettings`: `settings.name`, `rosterSettings.lineupSlotCounts`, `scheduleSettings.matchupPeriodCount`, `scheduleSettings.playoffTeamCount` |
| Teams and managers | `mTeam`: `teams[].id`, `owners`, `location`/`nickname`/`name`, and `members[].displayName` |
| One week's lineups and points | `mMatchupScore` and `mBoxscore` with `scoringPeriodId={week}`, plus the header `x-fantasy-filter: {"schedule":{"filterMatchupPeriodIds":{"value":[week]}}}` |
| Current rosters and injuries | `mRoster` |
| Draft | `mDraftDetail`: `draftDetail.picks[]` |
| Adds, drops and trades | `mTransactions2` with `scoringPeriodId={week}` |

For a week's lineups:
- Each `schedule[]` item has `home` and `away`.
- Each side has `teamId`, `totalPoints` and `rosterForCurrentScoringPeriod.entries[]`.
- Each entry has `lineupSlotId` and `playerPoolEntry.appliedStatTotal` (the player's points).
- The player is at `playerPoolEntry.player`, with `fullName`, `defaultPositionId`, `proTeamId`, `injuryStatus`, and `stats[]` (use the item with that `scoringPeriodId` and `statSourceId` 0).

To look up player names (for example, drafted players who never played): `.../seasons/{year}/players?view=players_wl`.

**Lineup slot IDs:**

| ID | Slot |
|---|---|
| 0 | QB |
| 2 | RB |
| 3 | WRRB_FLEX |
| 4 | WR |
| 5 | REC_FLEX |
| 6 | TE |
| 7 | SUPER_FLEX |
| 16 | DEF |
| 17 | K |
| 23 | FLEX |
| 20 | bench |
| 21 | IR |

**Position IDs:** 1 QB, 2 RB, 3 WR, 4 TE, 5 K, 16 DEF.

**Box-score stat IDs:**

| ID | Stat |
|---|---|
| 3 | pass_yd |
| 4 | pass_td |
| 20 | pass_int |
| 24 | rush_yd |
| 25 | rush_td |
| 42 | rec_yd |
| 43 | rec_td |
| 53 | rec |
| 68 | fum |
| 72 | fum_lost |

`td` = 4 + 25 + 43, plus any return or defensive TDs.

**NFL team (`proTeamId`):**

| ID | Team | ID | Team | ID | Team | ID | Team |
|---|---|---|---|---|---|---|---|
| 1 | ATL | 10 | TEN | 19 | NYG | 28 | WSH |
| 2 | BUF | 11 | IND | 20 | NYJ | 29 | CAR |
| 3 | CHI | 12 | KC | 21 | PHI | 30 | JAX |
| 4 | CIN | 13 | LV | 22 | ARI | 33 | BAL |
| 5 | CLE | 14 | LAR | 23 | PIT | 34 | HOU |
| 6 | DAL | 15 | MIA | 24 | LAC | | |
| 7 | DEN | 16 | MIN | 25 | SF | | |
| 8 | DET | 17 | NE | 26 | SEA | | |
| 9 | GB | 18 | NO | 27 | TB | | |

**Public vs private leagues.** Public leagues work with no login. Private leagues also need the `espn_s2` and `SWID` cookies.
- If the league is private, have the user store those cookies in environment variables themselves, and have your script read them from there.
- Never ask for the cookies in chat, and never write them into a file.

**ESPN changes these fields sometimes.** Check a real response before trusting a field. Then run `compute_stats.py` and make sure it prints no warnings.

### Yahoo

Yahoo's Fantasy API needs OAuth, so a fantasy connector is the easy route.

Without a connector, the user needs their own Yahoo developer app. They sign in themselves; you never handle their password or tokens. The useful resources, under `https://fantasysports.yahooapis.com/fantasy/v2/`:

| Need | Resource |
|---|---|
| Settings | `league/nfl.l.{leagueId}/settings` |
| Teams | `league/nfl.l.{leagueId}/teams` |
| Weekly results | `league/nfl.l.{leagueId}/scoreboard;week={w}` |
| Weekly lineups with points | `team/{team_key}/roster;week={w}/players/stats;type=week;week={w}` (`selected_position` tells starter from bench) |
| Adds, drops and trades | `league/nfl.l.{leagueId}/transactions` |
| Draft | `league/nfl.l.{leagueId}/draftresults` |

### Checking your file

Run `compute_stats.py`. Look at every warning, and fix the file until there are none or you understand why each one remains.

Then spot-check a few numbers against the platform's own site: one team's record, one weekly score and one player's points.
