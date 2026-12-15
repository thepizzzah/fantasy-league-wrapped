---
name: fantasy-league-wrapped
description: Builds a "League Wrapped", a year-in-review recap of a fantasy football regular season as one scrolling web page for the group chat. It covers standings, luck, start/sit mistakes, box-score records, ranked trades, the draft, injuries, awards, and a clickable report card for every team. It works with Sleeper, ESPN and Yahoo leagues, using real league data. Use it whenever someone wants a season recap, year in review, end-of-season awards, power rankings with roasts, report cards, "wrapped", or fun stats for their fantasy football league, even if they don't say "wrapped". Also use it for one-off league stat questions like "who left the most points on their bench", "rank all our trades" or "who scored the most TDs in a week".
---

# Fantasy League Wrapped

Build a recap of a fantasy football league's regular season that the whole league will enjoy. It's one long scrolling page that is bold, colorful and roasts everyone, and every number on it is real.

## 1. Get the league

Find out three things:

- **The platform:** Sleeper, ESPN or Yahoo.
- **The league ID.** It's the number in the league's web address.
- **The league type:** redraft, keeper or dynasty. For keeper and dynasty leagues, also ask anything about the format that changes the jokes, such as how many rookie draft rounds there are.

## 2. Pull and compute the data

All the math runs on one file in a shared format, `league.json`. Getting that file depends on the platform.

**Sleeper:** run the script. It uses Sleeper's public API and needs no login.

```bash
python scripts/fetch_sleeper.py <league_id> --out wrapped-data
```

It makes about 30 API calls and caches them in `wrapped-data/raw`. It also checks that box-score stats times the league's scoring reproduce every starter's points.

**ESPN or Yahoo:** read `references/data-format.md` and build `wrapped-data/league.json` yourself. The file explains the format and how to get the data:

- through a fantasy-league connector, if you have one (the easiest route)
- through ESPN's public API
- through Yahoo's API, if the user has their own Yahoo developer app

Never ask the user for passwords, cookies or tokens in chat.

**Then, for every platform:**

```bash
python scripts/compute_stats.py wrapped-data/league.json
```

This writes `wrapped-data/stats.json`. It warns when a team's starter points don't add up to its weekly score. If it prints any `WARNING`, find out why before building anything. If the league has no box-score stats (`has_box_scores` is false), skip the box-score section rather than guessing.

What `stats.json` contains:

- **`teams`**: for each manager:
  - record, points for and against, points-for rank
  - all-play record, expected wins and luck
  - best and worst weeks
  - best-lineup points, points left on bench, lineup efficiency, lineup losses and best-lineup record
  - worst sits
  - season box-score totals
  - unique starters by position
  - zero-point starts
- **Weekly and game data:**
  - `games`: every matchup, sorted closest first
  - `weekly`: each week's high and low scorer
- **Player and stat records:**
  - `top_player_games`: the best single starter games of the year
  - `one_man_army`: weeks a single player outscored, or nearly outscored, a whole team
  - `bench_vs_start`: players started regularly who scored more on the bench
  - `player_week_records` and `team_week_records`: single-week records for TDs, rushing and receiving yards, receptions, fumbles and INTs, with the lowest team weeks
- **Moves and rosters:**
  - `trades`: each side's haul, scored by starter points after the trade; future picks are listed but not scored
  - `waiver_adds`, `faab_spent` and `biggest_bids`
  - `nfl_team_stacks` and `injured_now`, from current rosters
  - `draft`: every pick of the season's latest draft, with starts and points

Read through it and look for the stories. The best material is usually at the player level:

- one player outscoring a whole team
- 0-point starters
- a big game left on the bench
- a trade that backfired
- a waiver pickup flipped right before it went off

Don't stop at team totals. If you need something the script doesn't compute, work it out from `league.json`.

## 3. Build the page

Write one self-contained HTML file with inline CSS and JS and no external images. It should scroll, not click through like a slideshow. Make it feel like a year-end "wrapped" recap from a music app:

- every section is a full-width band in its own bold color
- huge display type for the key numbers
- numbers count up as you scroll, and content reveals on scroll
- a thin progress bar and dot navigation on the right
- it works on a phone, with no sideways scrolling at 375px wide

Sections, in this order. Skip any the data can't support.

1. **Title screen.** League name, season, "Regular season · Weeks 1–N", and the league type.
2. **By the numbers.** Total points, games, trades, draft picks, unspent FAAB.
3. **Top 5 single games.**
4. **One-man army.** A single player outscoring an entire team. Report a near miss as a near miss.
5. **Highs and lows.** Highest and lowest scores, closest game, biggest blowout.
6. **Weekly crowns.** A strip with one cell per week, showing that week's top and bottom team.
7. **Luck.** A diverging bar chart of actual wins minus all-play expected wins.
8. **Starts vs sits.** Efficiency bars, points left on the bench, record → best-lineup record, and cards for the worst sits. Add one line of fine print: best lineup uses hindsight, and backup QBs inflate bench totals.
9. **Box score.** Top starter-TD weeks; single-week records for rushing yards, receiving yards and receptions (team and player, plus the lowest team week); season bar charts for TDs, fumbles (total and lost) and INTs thrown.
10. **Odds and ends.** NFL team stacks, waiver king, FAAB (most and least), biggest bid and what happened next, most starters used, most QBs or TEs started.
11. **Draft revisited.** Busts, steals and first-rounders who never started.
12. **Trades.** List every trade, ranked by how much the winner got. Show both sides' hauls and points, and the winner, with "so far" when future picks are still unresolved.
13. **Injury ward.** Players on IR, Out or Suspended per team at the end of the regular season.
14. **Hall of Shame.** Exactly one painful start per team.
15. **Awards.** About 12 superlatives: points king, best and worst coach, luckiest, most robbed, trade addict, waiver king, and so on.
16. **Your team, wrapped.** A button for every manager plus "Next team". Each team shows:
    - its record and stat tiles
    - its worst sit
    - a report card with letter grades for Draft, Trades, Lineups, Luck and Health, plus an overall grade
    - a Good column and a Bad column
17. **Outro.** Who made the playoffs, and one send-off line.

## 4. Rules the league will hold you to

- **It's for the whole league.** Don't spotlight the person who asked. Highlight no team, open the team picker on the top seed rather than the requester's team, and give everyone about the same number of digs. Mention the requester's team only where the facts put it, like any other team.
- **Regular season only.** Label it that way. Leave out anything about the current week's lineups, such as "he's starting an injured player this week": it's stale by Sunday. Injury lists are "as of the end of the regular season".
- **Use the real format.** In dynasty leagues everyone keeps their whole roster, so don't say "kept". Describe the draft as the rookie draft, with its real number of rounds.
- **Every number must check out.** Use `stats.json` or `league.json`, never memory. Watch for claims that are true on the bench but not as a starter: "one double-digit game all year" might really be "one double-digit start". If you can't confirm something, cut it.
- **Grades are judgment calls.** Tell the user so they can adjust them before sharing.
- **Roast the fantasy football, not the people.** Bad trades, bad sits and bad luck are fair game. Real-life insults are not.

## 5. Deliver

Check the page at desktop and phone widths: no console errors, and at 375px no element extends past the screen edge (a hidden overflow can cut content off without any sideways scroll). Check every team in the team picker. If you have a way to publish it as a shareable link, such as an artifact or page publishing tool, publish it and tell the user how to make the link public. Otherwise give them the HTML file; it opens in any browser.

When the user asks for changes or more stats, put the new stat in the section it belongs to. Don't change sections that already work.
